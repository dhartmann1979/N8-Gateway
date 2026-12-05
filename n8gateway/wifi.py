#!/usr/bin/env python3
"""N8 Gateway – WLAN-Verwaltung: Netze suchen, verbinden, gespeicherte Netze, IP-Adresse, Rückfall.

Eine Datei, nur Standardbibliothek, zwei Aufgaben:

* Bausteine (Parser, Prüfungen) – nutzt auch das Webinterface (ohne root).
* root-Helfer – aufgerufen über ``/opt/n8gateway/n8g-wifi.sh BEFEHL`` (sudo, siehe install.sh). Eingaben kommen als
  JSON auf stdin (Passwörter nie in der Befehlszeile), die Antwort ist eine Zeile JSON auf stdout.

    status                       Schnittstelle, Verbindung, Signal, IP, gespeicherte Netze, LAN, XR819-Treiber, letzte Änderung
    scan                         Netze in Reichweite (SSID, Signal, Kanal, Band, Verschlüsselung)
    connect  {ssid, password, security, hidden}       Netz speichern, ganz nach oben setzen und verbinden
    save     {ssid, old_ssid, password, security, hidden, auto}   Profil anlegen/bearbeiten, ohne umzuschalten
    forget   {ssid}              gespeichertes Netz löschen
    priority {order: [ssid …]}   Reihenfolge = Priorität (oben = zuerst)
    ip       {mode: dhcp|static, address, prefix, gateway, dns}
    country  {country}           Ländercode (DE …) – bestimmt die erlaubten Kanäle
    apply-run                    (intern) führt eine vorbereitete Änderung aus – läuft als eigener systemd-Dienst

Schutz gegen Aussperren: Jede Änderung wird vorbereitet, die alten Dateien gesichert, dann angewandt und geprüft. Kommt
die Verbindung nicht (falsches Passwort, Netz weg, IP passt nicht), schreibt der Helfer die alte Konfiguration zurück
und verbindet wieder wie vorher. Angefasst wird nur die WLAN-Schnittstelle – LAN (eth0) bleibt unberührt.

Netzwerk-Stack: DietPi/Debian = ifupdown + wpa_supplicant (/etc/network/interfaces, /etc/wpa_supplicant/wpa_supplicant.conf).
Läuft NetworkManager (z. B. Raspberry Pi OS), arbeitet der Helfer mit nmcli und eigenen Verbindungsdateien.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

# ---------------------------------------------------------------- Pfade (Umgebungsvariablen nur für die Tests)
ETC = os.environ.get("N8G_WIFI_ETC", "/etc")
SYS = os.environ.get("N8G_WIFI_SYS", "/sys")
STATE = os.environ.get("N8G_WIFI_STATE", "/var/lib/n8gateway/wifi")
APP = os.environ.get("N8G_WIFI_APP", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UNIT = "n8gateway-wifi-apply"
CHECK_TIMEOUT = float(os.environ.get("N8G_WIFI_TIMEOUT", "60"))    # so lange auf die neue Verbindung warten (XR819 ist langsam)
POLL = float(os.environ.get("N8G_WIFI_POLL", "2"))


def wpa_path() -> str:
    return os.path.join(ETC, "wpa_supplicant", "wpa_supplicant.conf")


def ifaces_path() -> str:
    return os.path.join(ETC, "network", "interfaces")


def nm_dir() -> str:
    return os.path.join(ETC, "NetworkManager", "system-connections")


# ---------------------------------------------------------------- Prüfungen (auch im Webinterface)
IFACE_RE = re.compile(r"^(wlan[0-9]{1,2}|wl[a-z0-9]{1,13})$")
COUNTRY_RE = re.compile(r"^[A-Z]{2}$")
SECURITIES = ("wpa", "sae", "open")


def valid_ssid(s: Any) -> bool:
    if not isinstance(s, str) or not s:
        return False
    b = s.encode("utf-8")
    return 1 <= len(b) <= 32 and not any(c in s for c in "\x00\r\n")


def valid_password(p: Any, security: str = "wpa") -> bool:
    if security == "open":
        return p in (None, "")
    # WPA-Passphrase: 8–63 druckbare ASCII-Zeichen (oder 64 Hex-Zeichen = fertiger Schlüssel)
    if not isinstance(p, str):
        return False
    if len(p) == 64 and re.fullmatch(r"[0-9a-fA-F]{64}", p):
        return security == "wpa"
    return 8 <= len(p) <= 63 and all(0x20 <= ord(c) <= 0x7E for c in p)


def valid_ipv4(a: Any) -> bool:
    try:
        ip = ipaddress.IPv4Address(str(a))
    except ValueError:
        return False
    return not (ip.is_loopback or ip.is_multicast or ip.is_unspecified or str(ip).endswith(".255"))


def check_ip_config(d: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], str]:
    """Prüft eine IP-Einstellung; gibt (bereinigt, '') oder (None, Fehlertext) zurück."""
    mode = str(d.get("mode") or "dhcp")
    if mode == "dhcp":
        return {"mode": "dhcp"}, ""
    if mode != "static":
        return None, "Unbekannte Betriebsart (dhcp oder static)"
    addr, gw = str(d.get("address") or "").strip(), str(d.get("gateway") or "").strip()
    try:
        prefix = int(d.get("prefix") or 24)
    except (TypeError, ValueError):
        return None, "Präfix muss eine Zahl zwischen 8 und 30 sein"
    if not 8 <= prefix <= 30:
        return None, "Präfix muss eine Zahl zwischen 8 und 30 sein"
    if not valid_ipv4(addr):
        return None, "Ungültige IP-Adresse"
    net = ipaddress.IPv4Interface(f"{addr}/{prefix}").network
    if ipaddress.IPv4Address(addr) in (net.network_address, net.broadcast_address):
        return None, "Die IP-Adresse ist Netz- oder Broadcast-Adresse"
    if gw:
        if not valid_ipv4(gw):
            return None, "Ungültiges Gateway"
        if ipaddress.IPv4Address(gw) not in net:
            return None, f"Das Gateway {gw} liegt nicht im Netz {net}"
        if gw == addr:
            return None, "Gateway und IP-Adresse sind gleich"
    dns_in = d.get("dns") or []
    if isinstance(dns_in, str):
        dns_in = [x for x in re.split(r"[\s,;]+", dns_in) if x]
    dns = []
    for x in dns_in[:3]:
        try:
            ipaddress.ip_address(str(x))
        except ValueError:
            return None, f"Ungültiger DNS-Server: {x}"
        dns.append(str(x))
    return {"mode": "static", "address": addr, "prefix": prefix, "gateway": gw, "dns": dns}, ""


def prefix_to_mask(p: int) -> str:
    return str(ipaddress.IPv4Network(f"0.0.0.0/{p}").netmask)


def mask_to_prefix(m: str) -> int:
    try:
        return ipaddress.IPv4Network(f"0.0.0.0/{m}").prefixlen
    except ValueError:
        return 24


# ---------------------------------------------------------------- Funkdaten
def psk_hex(ssid: str, passphrase: str) -> str:
    """WPA-PSK aus Passphrase (wie wpa_passphrase): PBKDF2-HMAC-SHA1, 4096 Runden, 32 Byte."""
    return hashlib.pbkdf2_hmac("sha1", passphrase.encode(), ssid.encode("utf-8"), 4096, 32).hex()


def freq_channel(f: Any) -> Tuple[Optional[int], str]:
    try:
        f = int(float(f))
    except (TypeError, ValueError):
        return None, ""
    if f == 2484:
        return 14, "2,4 GHz"
    if 2412 <= f <= 2472:
        return (f - 2407) // 5, "2,4 GHz"
    if 5150 <= f <= 5925:
        return (f - 5000) // 5, "5 GHz"
    if 5925 < f <= 7125:
        return (f - 5950) // 5, "6 GHz"
    return None, ""


def dbm_pct(dbm: Optional[float]) -> Optional[int]:
    if dbm is None:
        return None
    return max(0, min(100, int(round(2 * (dbm + 100)))))


def pct_dbm(pct: Optional[int]) -> Optional[int]:
    return None if pct is None else int(round(pct / 2 - 100))


def sec_from_flags(flags: str) -> str:
    """wpa_cli-Flags bzw. nmcli-SECURITY → wpa3 | wpa2 | wpa | wep | enterprise | open"""
    f = flags.upper()
    if "EAP" in f or "802.1X" in f:
        return "enterprise"
    if "SAE" in f or "WPA3" in f:
        return "wpa2/wpa3" if ("PSK" in f and "WPA2" in f) or "WPA2" in f else "wpa3"
    if "WPA2" in f or "RSN" in f:
        return "wpa2"
    if "WPA" in f:
        return "wpa"
    if "WEP" in f:
        return "wep"
    return "open"


def _unescape_iw(s: str) -> str:
    raw = re.sub(rb"\\x([0-9a-fA-F]{2})", lambda m: bytes([int(m.group(1), 16)]), s.encode("utf-8", "surrogateescape"))
    return raw.decode("utf-8", "replace")


def parse_wpa_scan(text: str) -> List[Dict[str, Any]]:
    """wpa_cli scan_results: bssid / frequency / signal level / flags / ssid (Tabulator getrennt)"""
    out = []
    for line in text.splitlines():
        p = line.split("\t")
        if len(p) < 4 or not re.fullmatch(r"[0-9a-fA-F:]{17}", p[0]):
            continue
        try:
            freq, sig = int(p[1]), float(p[2])
        except ValueError:
            continue
        out.append({"bssid": p[0].lower(), "freq": freq, "dbm": sig, "security": sec_from_flags(p[3]),
                    "ssid": _unescape_iw(p[4]) if len(p) > 4 else ""})
    return out


def parse_iw_scan(text: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    cur: Optional[Dict[str, Any]] = None
    auth = ""
    for line in text.splitlines():
        m = re.match(r"^BSS ([0-9a-fA-F:]{17})", line)
        if m:
            if cur:
                cur["security"] = _iw_sec(cur, auth)
                out.append(cur)
            cur, auth = {"bssid": m.group(1).lower(), "freq": 0, "dbm": None, "ssid": "", "_priv": False, "_wpa": False, "_rsn": False}, ""
            continue
        if cur is None:
            continue
        s = line.strip()
        if s.startswith("freq:"):
            try:
                cur["freq"] = int(float(s.split(":", 1)[1]))
            except ValueError:
                pass
        elif s.startswith("signal:"):
            m2 = re.search(r"(-?\d+(?:\.\d+)?)\s*dBm", s)
            cur["dbm"] = float(m2.group(1)) if m2 else None
        elif s.startswith("SSID:"):
            cur["ssid"] = _unescape_iw(line.split("SSID:", 1)[1].strip())
        elif s.startswith("capability:") and "Privacy" in s:
            cur["_priv"] = True
        elif s.startswith("RSN:"):
            cur["_rsn"] = True
        elif s.startswith("WPA:"):
            cur["_wpa"] = True
        elif "Authentication suites:" in s:
            auth += " " + s.split(":", 1)[1]
    if cur:
        cur["security"] = _iw_sec(cur, auth)
        out.append(cur)
    for c in out:
        for k in ("_priv", "_wpa", "_rsn"):
            c.pop(k, None)
    return out


def _iw_sec(c: Dict[str, Any], auth: str) -> str:
    a = auth.upper()
    if "802.1X" in a or "IEEE 802.1X" in a:
        return "enterprise"
    if "SAE" in a:
        return "wpa2/wpa3" if "PSK" in a else "wpa3"
    if c["_rsn"]:
        return "wpa2"
    if c["_wpa"]:
        return "wpa"
    return "wep" if c["_priv"] else "open"


def nm_split(line: str) -> List[str]:
    """nmcli -t -e yes: Felder mit ':' getrennt, '\\:' und '\\\\' maskiert"""
    out, cur, esc = [], "", False
    for ch in line:
        if esc:
            cur += ch
            esc = False
        elif ch == "\\":
            esc = True
        elif ch == ":":
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return out


def parse_nm_scan(text: str) -> List[Dict[str, Any]]:
    """nmcli -t -e yes -f IN-USE,BSSID,SSID,CHAN,FREQ,SIGNAL,SECURITY dev wifi list"""
    out = []
    for line in text.splitlines():
        p = nm_split(line)
        if len(p) < 7:
            continue
        try:
            pct = int(p[5])
        except ValueError:
            continue
        freq = re.match(r"(\d+)", p[4])
        out.append({"bssid": p[1].lower(), "ssid": p[2], "freq": int(freq.group(1)) if freq else 0, "dbm": pct_dbm(pct),
                    "pct": pct, "security": sec_from_flags(p[6]) if p[6].strip() and p[6].strip() != "--" else "open",
                    "in_use": p[0].strip() == "*"})
    return out


def merge_scan(bss: List[Dict[str, Any]], known: List[str], current: str = "") -> Tuple[List[Dict[str, Any]], int]:
    """Je SSID der stärkste Zugangspunkt; versteckte Netze (ohne Namen) nur gezählt."""
    by: Dict[str, Dict[str, Any]] = {}
    hidden = 0
    for b in bss:
        if not b.get("ssid") or b["ssid"].strip("\x00") == "":
            hidden += 1
            continue
        dbm = b.get("dbm")
        e = by.get(b["ssid"])
        ch, band = freq_channel(b.get("freq"))
        bands = set(e["bands"]) if e else set()
        if band:
            bands.add(band)
        if e is None or (dbm is not None and (e["dbm"] is None or dbm > e["dbm"])):
            e = {"ssid": b["ssid"], "bssid": b.get("bssid", ""), "dbm": dbm, "pct": b.get("pct", dbm_pct(dbm)), "freq": b.get("freq"),
                 "channel": ch, "band": band, "security": b.get("security", "open"), "aps": (e["aps"] if e else 0)}
        e["aps"] += 1
        e["bands"] = sorted(bands)
        by[b["ssid"]] = e
    nets = list(by.values())
    for n in nets:
        n["known"] = n["ssid"] in known
        n["current"] = n["ssid"] == current
        n["supported"] = n["security"] not in ("enterprise", "wep")
    nets.sort(key=lambda n: (not n["current"], -(n["dbm"] if n["dbm"] is not None else -200)))
    return nets, hidden


# ---------------------------------------------------------------- wpa_supplicant.conf
def _unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        return v[1:-1]
    if v.startswith('P"') and v.endswith('"'):
        return v[2:-1].encode().decode("unicode_escape", "replace")
    if re.fullmatch(r"(?:[0-9a-fA-F]{2})+", v):
        try:
            return bytes.fromhex(v).decode("utf-8")
        except UnicodeDecodeError:
            return bytes.fromhex(v).decode("latin-1")
    return v


def quote_ssid(s: str) -> str:
    if all(0x20 <= ord(c) <= 0x7E for c in s) and '"' not in s and "\\" not in s:
        return f'"{s}"'
    return s.encode("utf-8").hex()          # Sonderzeichen/Umlaute: als Hex, so versteht wpa_supplicant jeden Namen


def parse_wpa_conf(text: str) -> Tuple[List[str], List[List[Tuple[str, str]]]]:
    """→ (Kopfzeilen außerhalb der network-Blöcke, Liste von Netzen als [(schlüssel, rohwert) …])"""
    head: List[str] = []
    nets: List[List[Tuple[str, str]]] = []
    cur: Optional[List[Tuple[str, str]]] = None
    for line in text.splitlines():
        s = line.strip()
        if cur is None:
            if re.match(r"^network\s*=\s*\{", s):
                cur = []
                continue
            head.append(line)
        else:
            if s == "}":
                nets.append(cur)
                cur = None
            elif s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                cur.append((k.strip(), v.strip()))
    if cur is not None:
        nets.append(cur)
    while head and not head[-1].strip():
        head.pop()
    return head, nets


def render_wpa_conf(head: List[str], nets: List[List[Tuple[str, str]]]) -> str:
    out = list(head) + [""]
    for n in nets:
        out.append("network={")
        out += [f"\t{k}={v}" for k, v in n]
        out += ["}", ""]
    return "\n".join(out).rstrip("\n") + "\n"


def net_get(n: List[Tuple[str, str]], key: str) -> Optional[str]:
    for k, v in n:
        if k == key:
            return v
    return None


def net_set(n: List[Tuple[str, str]], key: str, val: Optional[str]) -> None:
    for i, (k, _) in enumerate(n):
        if k == key:
            if val is None:
                del n[i]
            else:
                n[i] = (k, val)
            return
    if val is not None:
        n.append((key, val))


def net_ssid(n: List[Tuple[str, str]]) -> str:
    return _unquote(net_get(n, "ssid") or "")


def net_security(n: List[Tuple[str, str]]) -> str:
    km = (net_get(n, "key_mgmt") or "").upper()
    if "SAE" in km and "PSK" not in km:
        return "sae"
    if km == "NONE":
        return "wep" if net_get(n, "wep_key0") else "open"
    if "EAP" in km:
        return "enterprise"
    return "wpa"


def head_country(head: List[str]) -> str:
    for l in head:
        m = re.match(r"^\s*country\s*=\s*([A-Za-z]{2})\s*$", l)
        if m:
            return m.group(1).upper()
    return ""


def head_set_country(head: List[str], cc: str) -> List[str]:
    out, done = [], False
    for l in head:
        if re.match(r"^\s*country\s*=", l):
            if not done:
                out.append(f"country={cc}")
                done = True
            continue
        out.append(l)
    if not done:
        out.append(f"country={cc}")
    return out


DEFAULT_HEAD = ["ctrl_interface=DIR=/run/wpa_supplicant GROUP=netdev", "update_config=1", "country=DE", "ap_scan=1"]


def saved_list(nets: List[List[Tuple[str, str]]], current: str = "") -> List[Dict[str, Any]]:
    out = []
    for i, n in enumerate(nets):
        try:
            prio = int(net_get(n, "priority") or 0)
        except ValueError:
            prio = 0
        ssid = net_ssid(n)
        out.append({"ssid": ssid, "priority": prio, "security": net_security(n), "hidden": (net_get(n, "scan_ssid") or "0") == "1",
                    "current": bool(current) and ssid == current, "disabled": (net_get(n, "disabled") or "0") == "1", "_i": i})
    # wpa_supplicant: höhere Priorität zuerst, bei Gleichstand die Reihenfolge in der Datei
    out.sort(key=lambda x: (-x["priority"], x["_i"]))
    for x in out:
        x.pop("_i")
    return out


def reprioritize(nets: List[List[Tuple[str, str]]], order: List[str]) -> List[List[Tuple[str, str]]]:
    """Reihenfolge nach SSID-Liste (oben zuerst), Rest dahinter in bisheriger Reihenfolge; Priorität n … 1."""
    current = saved_list(nets)
    names = [s for s in order if any(x["ssid"] == s for x in current)]
    names += [x["ssid"] for x in current if x["ssid"] not in names]
    by = {net_ssid(n): n for n in nets}
    res = []
    for i, s in enumerate(names):
        n = by[s]
        net_set(n, "priority", str(len(names) - i))
        res.append(n)
    return res


def make_network(ssid: str, password: str, security: str, hidden: bool, old: Optional[List[Tuple[str, str]]] = None) -> List[Tuple[str, str]]:
    n: List[Tuple[str, str]] = [(k, v) for k, v in (old or []) if k not in ("ssid", "psk", "sae_password", "key_mgmt", "ieee80211w",
                                                                              "scan_ssid", "disabled", "wep_key0", "wep_tx_keyidx")]
    n.insert(0, ("ssid", quote_ssid(ssid)))
    if hidden:
        n.append(("scan_ssid", "1"))
    if security == "open":
        n.append(("key_mgmt", "NONE"))
    elif security == "sae":
        n += [("key_mgmt", "SAE"), ("ieee80211w", "2"), ("sae_password", '"' + password + '"')]
    else:
        n.append(("key_mgmt", "WPA-PSK"))
        n.append(("psk", password.lower() if len(password) == 64 else psk_hex(ssid, password)))
    return n


# ---------------------------------------------------------------- /etc/network/interfaces (ifupdown)
STANZA = ("iface", "auto", "mapping", "source", "source-directory", "rename")


def _is_stanza(line: str) -> bool:
    w = line.split()
    return bool(w) and (w[0] in STANZA or w[0].startswith("allow-"))


def find_iface_block(lines: List[str], ifn: str) -> Optional[Tuple[int, int]]:
    """(Start, Ende exklusiv) des Blocks „iface IF inet …“; Kommentare/Leerzeilen am Ende gehören nicht dazu."""
    start = None
    for i, l in enumerate(lines):
        w = l.split()
        if len(w) >= 3 and w[0] == "iface" and w[1] == ifn and w[2] == "inet":
            start = i
            break
    if start is None:
        return None
    end = start + 1
    while end < len(lines) and not _is_stanza(lines[end]):
        end += 1
    while end > start + 1 and (not lines[end - 1].strip() or lines[end - 1].lstrip().startswith("#")):
        end -= 1
    return start, end


def ip_from_interfaces(text: str, ifn: str) -> Dict[str, Any]:
    lines = text.splitlines()
    b = find_iface_block(lines, ifn)
    if not b:
        return {"mode": "dhcp", "configured": False}
    w = lines[b[0]].split()
    cfg: Dict[str, Any] = {"mode": "static" if len(w) > 3 and w[3] == "static" else "dhcp", "configured": True}
    addr, mask, gw, dns = "", "", "", []
    for l in lines[b[0] + 1:b[1]]:
        p = l.split()
        if len(p) < 2 or p[0].startswith("#"):
            continue
        if p[0] == "address":
            addr = p[1]
        elif p[0] == "netmask":
            mask = p[1]
        elif p[0] == "gateway":
            gw = p[1]
        elif p[0] == "dns-nameservers":
            dns = p[1:]
    if "/" in addr:
        addr, pre = addr.split("/", 1)
        prefix = int(pre) if pre.isdigit() else 24
    else:
        prefix = mask_to_prefix(mask) if mask else 24
    cfg.update({"address": addr, "prefix": prefix, "gateway": gw, "dns": dns})
    return cfg


def set_wlan_stanza(text: str, ifn: str, ip: Dict[str, Any], wpa_conf: str, dns_lines: bool = True) -> str:
    """Schreibt nur den Block der WLAN-Schnittstelle neu (andere Blöcke, z. B. eth0, bleiben Zeichen für Zeichen gleich).
    Sorgt für „allow-hotplug IF“ (DietPi schaltet WLAN mit „#allow-hotplug“ ab) und „wpa-conf“."""
    lines = text.splitlines()
    b = find_iface_block(lines, ifn)
    keep: List[str] = []
    if b:
        for l in lines[b[0] + 1:b[1]]:
            p = l.split()
            k = p[0].lstrip("#") if p else ""
            if k in ("address", "netmask", "gateway", "dns-nameservers", "wpa-conf", "wpa-roam", "broadcast", "network"):
                continue
            keep.append(l)
    block = [f"iface {ifn} inet {'static' if ip.get('mode') == 'static' else 'dhcp'}"]
    if ip.get("mode") == "static":
        block += [f"address {ip['address']}", f"netmask {prefix_to_mask(int(ip['prefix']))}"]
        if ip.get("gateway"):
            block.append(f"gateway {ip['gateway']}")
        if ip.get("dns") and dns_lines:
            block.append("dns-nameservers " + " ".join(ip["dns"]))
    block += keep + [f"wpa-conf {wpa_conf}"]
    if b:
        lines[b[0]:b[1]] = block
    else:
        lines += ["", "# WLAN (N8 Gateway)"] + block
    # allow-hotplug IF aktiv (auskommentierte Zeile wieder einschalten, sonst ergänzen – vor dem iface-Block)
    hp = [i for i, l in enumerate(lines) if re.match(rf"^\s*#?\s*(allow-hotplug|auto)\s+.*\b{re.escape(ifn)}\b", l)]
    if any(not lines[i].lstrip().startswith("#") for i in hp):
        pass
    elif hp:
        lines[hp[0]] = f"allow-hotplug {ifn}"
    else:
        i = find_iface_block(lines, ifn)[0]  # type: ignore[index]
        lines.insert(i, f"allow-hotplug {ifn}")
    return "\n".join(lines).rstrip("\n") + "\n"


# ---------------------------------------------------------------- NetworkManager-Verbindungsdatei
def nm_keyfile(name: str, ssid: str, password: str, security: str, hidden: bool, ifn: str, priority: int,
               ip: Optional[Dict[str, Any]] = None, uuid: str = "", auto: bool = True) -> str:
    import uuid as _u
    s = ["[connection]", f"id={name}", f"uuid={uuid or _u.uuid4()}", "type=wifi", f"interface-name={ifn}",
         f"autoconnect-priority={priority}"] + ([] if auto else ["autoconnect=false"]) + [ "", "[wifi]", "mode=infrastructure", f"ssid={_nm_ssid(ssid)}"]
    if hidden:
        s.append("hidden=true")
    if security != "open":
        s += ["", "[wifi-security]", f"key-mgmt={'sae' if security == 'sae' else 'wpa-psk'}",
              f"psk={password if security == 'sae' or len(password) == 64 else psk_hex(ssid, password)}"]
    ip = ip or {"mode": "dhcp"}
    if ip.get("mode") == "static":
        s += ["", "[ipv4]", "method=manual", f"address1={ip['address']}/{ip['prefix']}" + (f",{ip['gateway']}" if ip.get("gateway") else "")]
        if ip.get("dns"):
            s.append("dns=" + ";".join(ip["dns"]) + ";")
    else:
        s += ["", "[ipv4]", "method=auto"]
    s += ["", "[ipv6]", "method=auto", ""]
    return "\n".join(s)


def _nm_ssid(ssid: str) -> str:
    if all(0x20 <= ord(c) <= 0x7E for c in ssid) and not any(c in ssid for c in ";\\") and ssid.strip() == ssid:
        return ssid
    return ";".join(str(b) for b in ssid.encode("utf-8")) + ";"      # Bytes als Liste – keyfile-Format für beliebige Namen


def nm_name(ssid: str) -> str:
    return "n8g-" + (re.sub(r"[^A-Za-z0-9._-]+", "_", ssid).strip("_")[:40] or "wlan")


# ================================================================= root-Helfer
Runner = Callable[..., Tuple[int, str]]


def _run(cmd: List[str], timeout: float = 30, input: Optional[str] = None) -> Tuple[int, str]:  # noqa: A002
    env = dict(os.environ, LC_ALL="C")
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=input, env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except FileNotFoundError:
        return 127, f"{cmd[0]}: nicht gefunden"
    except subprocess.TimeoutExpired:
        return 124, "Zeitüberschreitung"


run: Runner = _run       # Tests ersetzen das durch Attrappen
sleep = time.sleep


def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def read(path: str) -> Optional[str]:
    try:
        with open(path, encoding="utf-8", errors="surrogateescape") as f:
            return f.read()
    except OSError:
        return None


def write_atomic(path: str, text: str, mode: int = 0o600) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.n8g-tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def wifi_ifaces() -> List[str]:
    try:
        names = sorted(os.listdir(os.path.join(SYS, "class", "net")))
    except OSError:
        return []
    return [n for n in names if os.path.isdir(os.path.join(SYS, "class", "net", n, "wireless"))
            or os.path.exists(os.path.join(SYS, "class", "net", n, "phy80211"))]


def wifi_iface() -> str:
    ifs = wifi_ifaces()
    return "wlan0" if "wlan0" in ifs else (ifs[0] if ifs else "wlan0")


def backend() -> str:
    if have("nmcli") and run(["systemctl", "is-active", "NetworkManager"], 5)[1].strip() == "active":
        return "networkmanager"
    return "ifupdown"


def ipv4_of(ifn: str) -> List[str]:
    rc, out = run(["ip", "-4", "-o", "addr", "show", "dev", ifn], 5)
    return re.findall(r"inet (\d+\.\d+\.\d+\.\d+/\d+)", out) if rc == 0 else []


def default_route() -> Tuple[str, str]:
    rc, out = run(["ip", "-4", "route", "show", "default"], 5)
    m = re.search(r"default via (\S+) dev (\S+)", out)
    return (m.group(1), m.group(2)) if m else ("", "")


def lan_info(wifi: List[str]) -> List[Dict[str, Any]]:
    out = []
    try:
        names = sorted(os.listdir(os.path.join(SYS, "class", "net")))
    except OSError:
        names = []
    for n in names:
        if n == "lo" or n in wifi or not re.match(r"^(eth|en|usb|end)", n):
            continue
        state = (read(os.path.join(SYS, "class", "net", n, "operstate")) or "").strip()
        out.append({"iface": n, "up": state == "up", "ipv4": ipv4_of(n)})
    return out


def link_info(ifn: str) -> Dict[str, Any]:
    """iw dev IF link → SSID, BSSID, Frequenz, Signal"""
    rc, out = run(["iw", "dev", ifn, "link"], 5)
    d: Dict[str, Any] = {}
    if rc != 0 or "Not connected" in out:
        return d
    m = re.search(r"Connected to ([0-9a-fA-F:]{17})", out)
    if m:
        d["bssid"] = m.group(1).lower()
    for key, rx in (("ssid", r"^\s*SSID: (.*)$"), ("freq", r"^\s*freq: ([\d.]+)"), ("dbm", r"^\s*signal: (-?\d+)"),
                    ("rate", r"^\s*tx bitrate: ([\d.]+ \S+)")):
        m = re.search(rx, out, re.M)
        if m:
            d[key] = m.group(1)
    if "ssid" in d:
        d["ssid"] = _unescape_iw(d["ssid"].strip())
    if "freq" in d:
        d["freq"] = int(float(d["freq"]))
    if "dbm" in d:
        d["dbm"] = int(d["dbm"])
    return d


def wpa_status(ifn: str) -> Dict[str, str]:
    rc, out = run(["wpa_cli", "-i", ifn, "status"], 5)
    if rc != 0:
        return {}
    return dict(l.split("=", 1) for l in out.splitlines() if "=" in l)


def xr819() -> Optional[Dict[str, Any]]:
    sh = os.path.join(APP, "scripts", "n8g-wlan.sh")
    if not os.path.isfile(sh) or run(["bash", sh, "detect"], 10)[0] != 0:
        return None
    rc, out = run(["bash", sh, "status", "--json"], 20)
    for line in reversed(out.strip().splitlines()):
        if line.startswith("{"):
            try:
                d = json.loads(line)
            except ValueError:
                break
            log = read("/var/lib/n8gateway/wlan.log") or ""
            d["log"] = log.strip().splitlines()[-8:]
            return d
    return {"chip": "xr819", "error": out.strip()[-200:]}


def rfkill_blocked() -> bool:
    try:
        for n in os.listdir(os.path.join(SYS, "class", "rfkill")):
            base = os.path.join(SYS, "class", "rfkill", n)
            if (read(os.path.join(base, "type")) or "").strip() == "wlan" and (read(os.path.join(base, "soft")) or "0").strip() == "1":
                return True
    except OSError:
        pass
    return False


# ---------------------------------------------------------------- Zustand der Änderungen
def state_file(name: str) -> str:
    return os.path.join(STATE, name)


def _state_dir() -> None:
    os.makedirs(STATE, mode=0o700, exist_ok=True)
    os.chmod(STATE, 0o700)


def put_json(name: str, d: Dict[str, Any]) -> None:
    _state_dir()
    write_atomic(state_file(name), json.dumps(d, ensure_ascii=False), 0o600)


def get_json(name: str) -> Optional[Dict[str, Any]]:
    t = read(state_file(name))
    try:
        return json.loads(t) if t else None
    except ValueError:
        return None


def apply_running() -> bool:
    if not os.path.exists(state_file("pending.json")):
        return False
    if os.environ.get("N8G_WIFI_TEST"):
        return True
    return run(["systemctl", "is-active", UNIT], 5)[1].strip() in ("active", "activating")


# ---------------------------------------------------------------- Status / Suche
def cmd_status(_: Dict[str, Any]) -> Dict[str, Any]:
    ifs = wifi_ifaces()
    ifn = wifi_iface()
    be = backend()
    gw, gw_dev = default_route()
    d: Dict[str, Any] = {"ok": True, "backend": be, "iface": ifn, "present": ifn in ifs, "ifaces": ifs,
                         "rfkill": rfkill_blocked(), "lan": lan_info(ifs), "uplink": gw_dev, "router": gw,
                         "dietpi_disabled": os.path.exists(os.path.join(ETC, "modprobe.d", "dietpi-disable_wifi.conf")),
                         "xr819": xr819(), "apply": get_json("state.json") if apply_running() else None, "last": get_json("result.json")}
    link = link_info(ifn) if d["present"] else {}
    ipv4 = ipv4_of(ifn) if d["present"] else []
    if be == "networkmanager":
        d.update(_nm_status(ifn, link))
    else:
        head, nets = parse_wpa_conf(read(wpa_path()) or "")
        ws = wpa_status(ifn) if d["present"] else {}
        ssid = link.get("ssid") or (ws.get("ssid", "") if ws.get("wpa_state") == "COMPLETED" else "")
        d["wpa_state"] = ws.get("wpa_state", "")
        d["networks"] = saved_list(nets, ssid)
        d["country"] = head_country(head)
        d["ip"] = ip_from_interfaces(_ifaces_text_with(ifn)[1], ifn)
        d["ssid"] = ssid
        d["config_file"] = wpa_path()
        d["wpa_running"] = bool(ws)
    ch, band = freq_channel(link.get("freq"))
    d.update({"connected": bool(d.get("ssid")) and bool(ipv4), "ipv4": ipv4, "bssid": link.get("bssid", ""), "freq": link.get("freq"),
              "channel": ch, "band": band, "dbm": link.get("dbm"), "pct": dbm_pct(link.get("dbm")), "rate": link.get("rate", ""),
              "mac": (read(os.path.join(SYS, "class", "net", ifn, "address")) or "").strip()})
    d["state"] = ("connected" if d["connected"] else "connecting" if d.get("ssid") or d.get("wpa_state") in ("ASSOCIATING", "4WAY_HANDSHAKE", "AUTHENTICATING", "SCANNING")
                  else "down" if not d["present"] else "disconnected")
    return d


def cmd_scan(_: Dict[str, Any]) -> Dict[str, Any]:
    ifn = wifi_iface()
    if ifn not in wifi_ifaces():
        return {"ok": False, "message": "Keine WLAN-Schnittstelle gefunden"}
    be = backend()
    bss: List[Dict[str, Any]] = []
    if be == "networkmanager":
        rc, out = run(["nmcli", "-t", "-e", "yes", "-f", "IN-USE,BSSID,SSID,CHAN,FREQ,SIGNAL,SECURITY", "dev", "wifi", "list",
                       "ifname", ifn, "--rescan", "yes"], 40)
        bss = parse_nm_scan(out) if rc == 0 else []
        known = [n["ssid"] for n in _nm_saved()]
    else:
        rc, out = run(["wpa_cli", "-i", ifn, "scan"], 10)
        if rc == 0 and "OK" in out:
            for _ in range(6):
                sleep(1.5)
                rc2, out2 = run(["wpa_cli", "-i", ifn, "scan_results"], 10)
                bss = parse_wpa_scan(out2) if rc2 == 0 else []
                if bss and _ >= 2:
                    break
        if not bss:     # ohne laufenden wpa_supplicant: iw (Schnittstelle dafür hochfahren)
            run(["ip", "link", "set", ifn, "up"], 10)
            for _ in range(3):
                rc, out = run(["iw", "dev", ifn, "scan"], 40)
                if rc == 0:
                    bss = parse_iw_scan(out)
                    break
                sleep(2)      # „Device or resource busy“: wpa_supplicant sucht gerade selbst
            if rc != 0 and not bss:
                return {"ok": False, "message": "Suche fehlgeschlagen: " + out.strip()[-160:]}
        known = [net_ssid(n) for n in parse_wpa_conf(read(wpa_path()) or "")[1]]
    nets, hidden = merge_scan(bss, known, link_info(ifn).get("ssid", ""))
    return {"ok": True, "iface": ifn, "networks": nets, "hidden": hidden, "time": time.time()}


# ---------------------------------------------------------------- Änderungen vorbereiten
def _ifaces_text_with(ifn: str) -> Tuple[str, str]:
    """(Datei, Inhalt) mit dem iface-Block der Schnittstelle – /etc/network/interfaces oder interfaces.d/*"""
    main = ifaces_path()
    cands = [main]
    dd = os.path.join(os.path.dirname(main), "interfaces.d")
    try:
        cands += [os.path.join(dd, f) for f in sorted(os.listdir(dd)) if not f.startswith(".")]
    except OSError:
        pass
    for f in cands:
        t = read(f)
        if t and find_iface_block(t.splitlines(), ifn):
            return f, t
    return main, read(main) or ""


def _dns_mode() -> str:
    return "resolvconf" if have("resolvconf") else "file"


def lockout_risk(ifn: str) -> bool:
    """True, wenn das Gateway ohne WLAN nicht mehr erreichbar wäre (kein LAN mit IPv4)."""
    return not any(l["up"] and l["ipv4"] for l in lan_info(wifi_ifaces() or [ifn]))


def _plan(kind: str, desc: str, files: Dict[str, Optional[str]], activate: str, check: str, target: str = "",
          extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if apply_running():
        return {"ok": False, "message": "Es läuft schon eine WLAN-Änderung – bitte kurz warten"}
    ifn = wifi_iface()
    plan = {"kind": kind, "desc": desc, "iface": ifn, "backend": backend(), "files": files, "activate": activate, "check": check,
            "target": target, "time": time.time(), **(extra or {})}
    put_json("pending.json", plan)
    put_json("state.json", {"phase": "wartet", "desc": desc, "kind": kind, "target": target, "started": time.time()})
    return start_apply()


def start_apply() -> Dict[str, Any]:
    sr = shutil.which("systemd-run")
    if sr and not os.environ.get("N8G_WIFI_SYNC"):
        py = sys.executable or "/usr/bin/python3"
        rc, out = run([sr, "--no-block", "--collect", f"--unit={UNIT}", "-p", "Description=N8 Gateway – WLAN-Änderung anwenden (mit Rückfall)",
                       py, "-I", os.path.abspath(__file__), "apply-run"], 20)
        if rc != 0:
            os.unlink(state_file("pending.json"))
            return {"ok": False, "message": "WLAN-Änderung ließ sich nicht starten: " + out.strip()[-200:]}
        return {"ok": True, "started": True, "message": "Wird angewandt – Verbindung wird geprüft, bei Fehler geht es automatisch zurück"}
    r = apply_run()
    return {**r, "started": False}


def _current_ssid(ifn: str) -> str:
    return link_info(ifn).get("ssid", "")


def cmd_connect(d: Dict[str, Any]) -> Dict[str, Any]:
    ssid, pw, sec = d.get("ssid"), d.get("password") or "", str(d.get("security") or "wpa")
    hidden = bool(d.get("hidden"))
    if not valid_ssid(ssid):
        return {"ok": False, "message": "Ungültiger Netzname (1–32 Byte)"}
    sec = {"wpa2": "wpa", "wpa2/wpa3": "wpa", "wpa3": "sae"}.get(sec, sec)
    if sec not in SECURITIES:
        return {"ok": False, "message": "Diese Verschlüsselung wird nicht unterstützt (WEP/Enterprise)"}
    ifn = wifi_iface()
    if ifn not in wifi_ifaces():
        return {"ok": False, "message": "Keine WLAN-Schnittstelle gefunden"}
    if backend() == "networkmanager":
        return _nm_connect(ssid, pw, sec, hidden, ifn)
    text = read(wpa_path())
    head, nets = parse_wpa_conf(text or "")
    if not text:
        head = list(DEFAULT_HEAD)
    old = next((n for n in nets if net_ssid(n) == ssid), None)
    if not pw and old is not None and sec != "open" and net_security(old) == sec:
        new = [(k, v) for k, v in old if k not in ("disabled",)]          # gespeichertes Passwort weiter nutzen
        if hidden:
            net_set(new, "scan_ssid", "1")
    else:
        if not valid_password(pw, sec):
            return {"ok": False, "message": "Passwort: 8–63 Zeichen (Buchstaben, Ziffern, Satzzeichen)" if sec != "open" else "Offenes Netz braucht kein Passwort"}
        new = make_network(ssid, pw, sec, hidden, old)
    nets = [n for n in nets if net_ssid(n) != ssid] + [new]
    nets = reprioritize(nets, [ssid])
    files: Dict[str, Optional[str]] = {wpa_path(): render_wpa_conf(head, nets)}
    f, t = _ifaces_text_with(ifn)
    ipcfg = ip_from_interfaces(t, ifn)
    nt = set_wlan_stanza(t, ifn, ipcfg if ipcfg.get("configured") else {"mode": "dhcp"}, wpa_path(), _dns_mode() == "resolvconf")
    if nt != t:
        files[f] = nt
    return _plan("connect", f"Verbinden mit „{ssid}“", files, "restart", "target", ssid)


def cmd_save(d: Dict[str, Any]) -> Dict[str, Any]:
    """WLAN-Profil anlegen oder bearbeiten (Name, Passwort, Sicherheit, versteckt, automatisch verbinden) – ohne umzuschalten.
    Neue Profile kommen ans Ende der Liste. Betrifft die Änderung das gerade verbundene Netz (neues Passwort, umbenannt,
    „automatisch“ aus), wird neu verbunden und geprüft – mit Rückfall."""
    ssid, old_ssid = d.get("ssid"), d.get("old_ssid") or d.get("ssid")
    pw, sec, hidden, auto = d.get("password") or "", str(d.get("security") or "wpa"), bool(d.get("hidden")), d.get("auto", True) is not False
    sec = {"wpa2": "wpa", "wpa2/wpa3": "wpa", "wpa3": "sae"}.get(sec, sec)
    if not valid_ssid(ssid) or not valid_ssid(old_ssid):
        return {"ok": False, "message": "Ungültiger Netzname (1–32 Byte)"}
    if sec not in SECURITIES:
        return {"ok": False, "message": "Diese Verschlüsselung wird nicht unterstützt (WEP/Enterprise)"}
    if pw and not valid_password(pw, sec):
        return {"ok": False, "message": "Passwort: 8–63 Zeichen (Buchstaben, Ziffern, Satzzeichen)"}
    ifn = wifi_iface()
    cur = _current_ssid(ifn)
    if backend() == "networkmanager":
        return _nm_save(ssid, old_ssid, pw, sec, hidden, auto, ifn)
    text = read(wpa_path())
    head, nets = parse_wpa_conf(text or "")
    if not text:
        head = list(DEFAULT_HEAD)
    old = next((n for n in nets if net_ssid(n) == old_ssid), None)
    if ssid != old_ssid and any(net_ssid(n) == ssid for n in nets):
        return {"ok": False, "message": f"Ein Profil „{ssid}“ gibt es schon"}
    if old is None and d.get("old_ssid") and d.get("old_ssid") != ssid:
        return {"ok": False, "message": f"„{old_ssid}“ ist nicht gespeichert"}
    keep_key = not pw and old is not None and net_security(old) == sec and ssid == old_ssid
    if sec != "open" and not pw and not keep_key:
        return {"ok": False, "message": "Passwort: 8–63 Zeichen (Buchstaben, Ziffern, Satzzeichen)"}
    if keep_key:
        new = [(k, v) for k, v in old if k not in ("scan_ssid", "disabled")]   # type: ignore[union-attr]
        if hidden:
            new.append(("scan_ssid", "1"))
    else:
        new = make_network(ssid, pw, sec, hidden, old)
    if not auto:
        new.append(("disabled", "1"))
    order = [x["ssid"] for x in saved_list(nets)]
    if old is not None:
        nets = [new if n is old else n for n in nets]
        order = [ssid if x == old_ssid else x for x in order]
    else:
        nets.append(new)
        order.append(ssid)
    nets = reprioritize(nets, order)
    touches_cur = bool(cur) and old_ssid == cur and (bool(pw) or ssid != old_ssid or not auto or sec != net_security(old or []))
    if touches_cur and not auto and len(nets) == 1 and lockout_risk(ifn):
        return {"ok": False, "message": "Das ist das einzige Netz und kein LAN ist verbunden – das Gateway wäre danach nicht mehr erreichbar. Erst ein anderes Netz verbinden oder ein LAN-Kabel stecken."}
    desc = f"Profil „{ssid}“ gespeichert" if old is not None else f"Profil „{ssid}“ angelegt"
    files: Dict[str, Optional[str]] = {wpa_path(): render_wpa_conf(head, nets)}
    if touches_cur:
        return _plan("save", desc, files, "restart", "target" if auto else "any", ssid if auto else "", {"was_connected": True})
    return _plan("save", desc, files, "reconfigure", "none", ssid)


def cmd_forget(d: Dict[str, Any]) -> Dict[str, Any]:
    ssid = d.get("ssid")
    if not valid_ssid(ssid):
        return {"ok": False, "message": "Ungültiger Netzname"}
    ifn = wifi_iface()
    cur = _current_ssid(ifn)
    if backend() == "networkmanager":
        return _nm_forget(ssid, ifn, cur)
    head, nets = parse_wpa_conf(read(wpa_path()) or "")
    rest = [n for n in nets if net_ssid(n) != ssid]
    if len(rest) == len(nets):
        return {"ok": False, "message": f"„{ssid}“ ist nicht gespeichert"}
    if ssid == cur:
        if not rest and lockout_risk(ifn):
            return {"ok": False, "message": "Das ist das einzige Netz und kein LAN ist verbunden – das Gateway wäre danach nicht mehr erreichbar. Erst ein anderes Netz verbinden oder ein LAN-Kabel stecken."}
        check = "any" if rest else "none"
        act = "restart"
    else:
        check, act = "none", "reconfigure"
    return _plan("forget", f"„{ssid}“ löschen", {wpa_path(): render_wpa_conf(head, rest)}, act, check)


def cmd_priority(d: Dict[str, Any]) -> Dict[str, Any]:
    order = d.get("order")
    if not isinstance(order, list) or not all(valid_ssid(s) for s in order) or len(order) > 64:
        return {"ok": False, "message": "Ungültige Reihenfolge"}
    if backend() == "networkmanager":
        return _nm_priority(order)
    head, nets = parse_wpa_conf(read(wpa_path()) or "")
    return _plan("priority", "Reihenfolge der Netze", {wpa_path(): render_wpa_conf(head, reprioritize(nets, order))}, "reconfigure", "none")


def cmd_ip(d: Dict[str, Any]) -> Dict[str, Any]:
    ip, err = check_ip_config(d)
    if ip is None:
        return {"ok": False, "message": err}
    ifn = wifi_iface()
    cur = _current_ssid(ifn)
    if backend() == "networkmanager":
        return _nm_ip(ip, ifn, cur)
    f, t = _ifaces_text_with(ifn)
    files: Dict[str, Optional[str]] = {f: set_wlan_stanza(t, ifn, ip, wpa_path(), _dns_mode() == "resolvconf")}
    if ip["mode"] == "static" and ip.get("dns") and _dns_mode() == "file":
        files[os.path.join(ETC, "resolv.conf")] = "# N8 Gateway – DNS für WLAN mit fester IP\n" + "".join(f"nameserver {x}\n" for x in ip["dns"])
    desc = "IP-Adresse: automatisch (DHCP)" if ip["mode"] == "dhcp" else f"IP-Adresse: {ip['address']}/{ip['prefix']}"
    return _plan("ip", desc, files, "restart", "any" if cur else "none", cur, {"ip": ip})


def cmd_country(d: Dict[str, Any]) -> Dict[str, Any]:
    cc = str(d.get("country") or "").upper()
    if not COUNTRY_RE.match(cc):
        return {"ok": False, "message": "Ländercode bitte mit zwei Buchstaben (z. B. DE)"}
    if backend() == "networkmanager":
        rc, out = run(["iw", "reg", "set", cc], 10)
        return {"ok": rc == 0, "message": f"Ländercode {cc} gesetzt" if rc == 0 else out.strip()[-200:]}
    text = read(wpa_path())
    head, nets = parse_wpa_conf(text or "")
    if not text:
        head = list(DEFAULT_HEAD)
    cur = _current_ssid(wifi_iface())
    return _plan("country", f"Ländercode {cc}", {wpa_path(): render_wpa_conf(head_set_country(head, cc), nets)},
                 "restart" if cur else "reconfigure", "any" if cur else "none", cur)


# ---------------------------------------------------------------- Änderung anwenden – mit Rückfall
def _phase(p: str, plan: Dict[str, Any]) -> None:
    st = get_json("state.json") or {}
    st.update({"phase": p, "desc": plan.get("desc"), "kind": plan.get("kind"), "target": plan.get("target", ""), "t": time.time()})
    put_json("state.json", st)


def _activate(plan: Dict[str, Any], how: str) -> str:
    ifn = plan["iface"]
    if plan["backend"] == "networkmanager":
        run(["nmcli", "con", "reload"], 20)
        con = plan.get("nm_up")
        if how == "rollback":
            con = plan.get("nm_prev")
        if con:
            rc, out = run(["nmcli", "-w", "45", "con", "up", con, "ifname", ifn], 60)
            return out.strip()[-200:]
        return ""
    if how != "rollback" and plan["activate"] == "reconfigure":
        rc, out = run(["wpa_cli", "-i", ifn, "reconfigure"], 15)
        if rc == 0 and "OK" in out:
            return ""
    run(["ifdown", "--force", ifn], 40)
    run(["ip", "addr", "flush", "dev", ifn], 10)
    rc, out = run(["ifup", ifn], 90)
    return out.strip()[-300:] if rc != 0 else ""


def _connected(plan: Dict[str, Any]) -> Tuple[bool, str, List[str]]:
    ifn = plan["iface"]
    link = link_info(ifn)
    ssid = link.get("ssid", "")
    if not ssid and plan["backend"] != "networkmanager":
        ws = wpa_status(ifn)
        if ws.get("wpa_state") == "COMPLETED":
            ssid = ws.get("ssid", "")
    return bool(ssid), ssid, ipv4_of(ifn)


def _wait(plan: Dict[str, Any], target: str, timeout: float) -> Tuple[bool, str, List[str]]:
    t0 = time.monotonic()
    ok, ssid, ips = False, "", []
    while True:
        ok, ssid, ips = _connected(plan)
        if ok and ips and (not target or ssid == target):
            return True, ssid, ips
        if time.monotonic() - t0 >= timeout:
            return False, ssid, ips
        sleep(POLL)


def apply_run() -> Dict[str, Any]:
    plan = get_json("pending.json")
    if not plan:
        return {"ok": False, "message": "Keine vorbereitete Änderung"}
    backup: Dict[str, Optional[Dict[str, Any]]] = {}
    res: Dict[str, Any] = {"desc": plan["desc"], "kind": plan["kind"], "target": plan.get("target", ""), "time": time.time()}
    try:
        _phase("schreibe", plan)
        for path, content in plan["files"].items():
            old = read(path)
            mode = 0o600
            try:
                mode = os.stat(path).st_mode & 0o777
            except OSError:
                mode = 0o644 if "/network/" in path or path.endswith("resolv.conf") else 0o600
            backup[path] = None if old is None else {"text": old, "mode": mode}
            if content is None:
                if old is not None:
                    os.unlink(path)
            else:
                write_atomic(path, content, mode)
        put_json("backup.json", {"files": backup})
        _phase("verbinde", plan)
        err = _activate(plan, "apply")
        if plan["check"] == "none":
            res.update({"ok": True, "message": f"{plan['desc']}: übernommen"})
            return res
        _phase("prüfe", plan)
        target = plan.get("target", "") if plan["check"] == "target" else ""
        ok, ssid, ips = _wait(plan, target, CHECK_TIMEOUT)
        if ok:
            res.update({"ok": True, "ssid": ssid, "ipv4": ips, "message": f"{plan['desc']}: verbunden" + (f" – IP {ips[0].split('/')[0]}" if ips else "")})
            return res
        # ---- Rückfall
        _phase("zurück", plan)
        code = "none" if not ssid else "other" if target and ssid != target else "noip"
        why = {"none": "kein Netz verbunden", "other": f"verbunden mit „{ssid}“ statt „{target}“", "noip": "keine IP-Adresse bekommen"}[code]
        for path, b in backup.items():
            if b is None:
                try:
                    os.unlink(path)
                except OSError:
                    pass
            else:
                write_atomic(path, b["text"], b["mode"])
        if plan["backend"] == "networkmanager":
            for rm in plan.get("nm_delete_on_fail", []):
                run(["nmcli", "con", "delete", rm], 20)
        _activate(plan, "rollback")
        back, bssid, bips = _wait(plan, "", CHECK_TIMEOUT / 2) if plan.get("was_connected", True) else (False, "", [])
        res.update({"ok": False, "rolled_back": True, "reason": why, "reason_code": code, "detail": err, "back": back,
                    "message": f"{plan['desc']}: keine Verbindung ({why}) – alte Einstellung wiederhergestellt"
                               + (f", wieder verbunden mit „{bssid}“" if back else ""),
                    "ssid": bssid, "ipv4": bips})
        return res
    except Exception as e:  # noqa: BLE001 – auf keinen Fall halb geschriebene Dateien hinterlassen
        for path, b in backup.items():
            try:
                if b is None:
                    os.unlink(path)
                else:
                    write_atomic(path, b["text"], b["mode"])
            except OSError:
                pass
        res.update({"ok": False, "rolled_back": bool(backup), "message": f"{plan['desc']}: Fehler ({e}) – alte Einstellung wiederhergestellt"})
        return res
    finally:
        put_json("result.json", res)
        for f in ("pending.json", "state.json"):
            try:
                os.unlink(state_file(f))
            except OSError:
                pass
        _log(res)


def _log(res: Dict[str, Any]) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + ("OK " if res.get("ok") else "FEHLER ") + str(res.get("message", ""))
    try:
        _state_dir()
        with open(state_file("wifi.log"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
        lines = (read(state_file("wifi.log")) or "").splitlines()
        if len(lines) > 300:
            write_atomic(state_file("wifi.log"), "\n".join(lines[-200:]) + "\n")
    except OSError:
        pass
    run(["logger", "-t", "n8g-wifi", "--", line], 5)


# ---------------------------------------------------------------- NetworkManager
def _nm_saved() -> List[Dict[str, Any]]:
    rc, out = run(["nmcli", "-t", "-e", "yes", "-f", "NAME,UUID,TYPE,AUTOCONNECT-PRIORITY,DEVICE,FILENAME,AUTOCONNECT", "con", "show"], 15)
    res = []
    for line in out.splitlines() if rc == 0 else []:
        p = nm_split(line)
        if len(p) < 6 or p[2] not in ("802-11-wireless", "wifi"):
            continue
        rc2, o2 = run(["nmcli", "-g", "802-11-wireless.ssid,802-11-wireless-security.key-mgmt,802-11-wireless.hidden", "con", "show", p[1]], 10)
        g = (o2.splitlines() + ["", "", ""])[:3]
        km = g[1].strip()
        res.append({"ssid": g[0].replace("\\:", ":"), "name": p[0], "uuid": p[1], "priority": int(p[3]) if p[3].lstrip("-").isdigit() else 0,
                    "security": "sae" if km == "sae" else "open" if not km else "enterprise" if "eap" in km else "wpa",
                    "hidden": g[2].strip() == "yes", "device": p[4], "file": p[5], "auto": (p[6] if len(p) > 6 else "yes") != "no"})
    res.sort(key=lambda x: -x["priority"])
    return res


def _nm_status(ifn: str, link: Dict[str, Any]) -> Dict[str, Any]:
    saved = _nm_saved()
    active = next((s for s in saved if s["device"] == ifn), None)
    ssid = link.get("ssid") or (active["ssid"] if active else "")
    ip: Dict[str, Any] = {"mode": "dhcp"}
    if active:
        rc, out = run(["nmcli", "-g", "ipv4.method,ipv4.addresses,ipv4.gateway,ipv4.dns", "con", "show", active["uuid"]], 10)
        g = (out.splitlines() + ["", "", "", ""])[:4]
        if g[0].strip() == "manual" and "/" in g[1]:
            a, p = g[1].split(",")[0].strip().split("/")
            ip = {"mode": "static", "address": a, "prefix": int(p), "gateway": g[2].strip(), "dns": [x for x in re.split(r"[,\s]+", g[3]) if x]}
    rc, reg = run(["iw", "reg", "get"], 5)
    m = re.search(r"country (\w\w):", reg)
    return {"ssid": ssid, "networks": [{"ssid": s["ssid"], "priority": s["priority"], "security": s["security"], "hidden": s["hidden"],
                                         "current": s["ssid"] == ssid and bool(ssid), "disabled": not s.get("auto", True)} for s in saved],
            "ip": ip, "country": m.group(1) if m else "", "config_file": nm_dir()}


def _nm_connect(ssid: str, pw: str, sec: str, hidden: bool, ifn: str) -> Dict[str, Any]:
    saved = _nm_saved()
    old = next((s for s in saved if s["ssid"] == ssid), None)
    if not pw and sec != "open":
        if not old:
            return {"ok": False, "message": "Passwort fehlt"}
        prio = max([s["priority"] for s in saved] + [0]) + 1
        run(["nmcli", "con", "mod", old["uuid"], "connection.autoconnect-priority", str(prio)], 10)
        cur = next((s for s in saved if s["device"] == ifn), None)
        return _plan("connect", f"Verbinden mit „{ssid}“", {}, "nm", "target", ssid,
                     {"nm_up": old["uuid"], "nm_prev": cur["uuid"] if cur else "", "was_connected": bool(cur)})
    if not valid_password(pw, sec):
        return {"ok": False, "message": "Passwort: 8–63 Zeichen (Buchstaben, Ziffern, Satzzeichen)"}
    prio = max([s["priority"] for s in saved] + [0]) + 1
    name = nm_name(ssid)
    path = os.path.join(nm_dir(), name + ".nmconnection")
    files: Dict[str, Optional[str]] = {path: nm_keyfile(name, ssid, pw, sec, hidden, ifn, prio)}
    if old and old["file"] and os.path.abspath(old["file"]) != os.path.abspath(path) and old["file"].startswith(nm_dir()):
        files[old["file"]] = None       # alte Verbindung gleichen Namens ersetzen (bei Rückfall kommt sie wieder)
    cur = next((s for s in saved if s["device"] == ifn), None)
    return _plan("connect", f"Verbinden mit „{ssid}“", files, "nm", "target", ssid,
                 {"nm_up": name, "nm_prev": cur["uuid"] if cur else "", "was_connected": bool(cur)})


def _nm_save(ssid: str, old_ssid: str, pw: str, sec: str, hidden: bool, auto: bool, ifn: str) -> Dict[str, Any]:
    saved = _nm_saved()
    old = next((s for s in saved if s["ssid"] == old_ssid), None)
    if ssid != old_ssid and any(s["ssid"] == ssid for s in saved):
        return {"ok": False, "message": f"Ein Profil „{ssid}“ gibt es schon"}
    if not pw and sec != "open":
        if not old:
            return {"ok": False, "message": "Passwort fehlt"}
        for k, v in (("connection.autoconnect", "yes" if auto else "no"), ("802-11-wireless.hidden", "yes" if hidden else "no")):
            run(["nmcli", "con", "mod", old["uuid"], k, v], 10)
        res = {"ok": True, "message": f"Profil „{ssid}“ gespeichert", "kind": "save", "target": ssid, "time": time.time()}
        put_json("result.json", res)
        return res
    if not valid_password(pw, sec):
        return {"ok": False, "message": "Passwort: 8–63 Zeichen (Buchstaben, Ziffern, Satzzeichen)"}
    prio = old["priority"] if old else min([s["priority"] for s in saved] + [1]) - 1
    name = nm_name(ssid)
    files: Dict[str, Optional[str]] = {os.path.join(nm_dir(), name + ".nmconnection"): nm_keyfile(name, ssid, pw, sec, hidden, ifn, prio, auto=auto)}
    if old and old["file"].startswith(nm_dir()) and os.path.abspath(old["file"]) != os.path.abspath(os.path.join(nm_dir(), name + ".nmconnection")):
        files[old["file"]] = None
    return _plan("save", f"Profil „{ssid}“ gespeichert", files, "nm", "none", ssid)


def _nm_forget(ssid: str, ifn: str, cur: str) -> Dict[str, Any]:
    saved = _nm_saved()
    s = next((x for x in saved if x["ssid"] == ssid), None)
    if not s:
        return {"ok": False, "message": f"„{ssid}“ ist nicht gespeichert"}
    if ssid == cur and len(saved) == 1 and lockout_risk(ifn):
        return {"ok": False, "message": "Das ist das einzige Netz und kein LAN ist verbunden – das Gateway wäre danach nicht mehr erreichbar."}
    rc, out = run(["nmcli", "con", "delete", s["uuid"]], 20)
    res = {"ok": rc == 0, "message": f"„{ssid}“ gelöscht" if rc == 0 else out.strip()[-200:], "desc": f"„{ssid}“ löschen", "time": time.time()}
    put_json("result.json", res)
    return res


def _nm_priority(order: List[str]) -> Dict[str, Any]:
    saved = _nm_saved()
    names = [s for s in order if any(x["ssid"] == s for x in saved)] + [x["ssid"] for x in saved if x["ssid"] not in order]
    for i, s in enumerate(names):
        u = next(x["uuid"] for x in saved if x["ssid"] == s)
        run(["nmcli", "con", "mod", u, "connection.autoconnect-priority", str(len(names) - i)], 10)
    res = {"ok": True, "message": "Reihenfolge gespeichert", "desc": "Reihenfolge der Netze", "time": time.time()}
    put_json("result.json", res)
    return res


def _nm_ip(ip: Dict[str, Any], ifn: str, cur: str) -> Dict[str, Any]:
    saved = _nm_saved()
    act = next((s for s in saved if s["device"] == ifn), None)
    if not act or not act["file"].startswith(nm_dir()):
        return {"ok": False, "message": "Erst mit einem WLAN verbinden – die IP-Einstellung gehört zur aktiven Verbindung"}
    text = read(act["file"]) or ""
    secs = re.split(r"(?m)^(?=\[)", text)
    secs = [s for s in secs if not s.startswith("[ipv4]")]
    if ip["mode"] == "static":
        v4 = "[ipv4]\nmethod=manual\naddress1=" + f"{ip['address']}/{ip['prefix']}" + (f",{ip['gateway']}" if ip.get("gateway") else "") + "\n"
        if ip.get("dns"):
            v4 += "dns=" + ";".join(ip["dns"]) + ";\n"
    else:
        v4 = "[ipv4]\nmethod=auto\n"
    new = "".join(s if s.endswith("\n\n") or not s else s.rstrip("\n") + "\n\n" for s in secs).rstrip("\n") + "\n\n" + v4
    desc = "IP-Adresse: automatisch (DHCP)" if ip["mode"] == "dhcp" else f"IP-Adresse: {ip['address']}/{ip['prefix']}"
    return _plan("ip", desc, {act["file"]: new}, "nm", "any", cur, {"nm_up": act["uuid"], "nm_prev": act["uuid"], "ip": ip})


# ---------------------------------------------------------------- Aufruf
COMMANDS: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {
    "status": cmd_status, "scan": cmd_scan, "connect": cmd_connect, "save": cmd_save, "forget": cmd_forget, "priority": cmd_priority,
    "ip": cmd_ip, "country": cmd_country}


def main(argv: List[str]) -> int:
    if not argv:
        print(json.dumps({"ok": False, "message": "Aufruf: n8g-wifi.sh status|scan|connect|save|forget|priority|ip|country"}))
        return 2
    cmd = argv[0]
    if os.geteuid() != 0 and not os.environ.get("N8G_WIFI_TEST"):
        print(json.dumps({"ok": False, "message": "nur als root (über sudo)"}))
        return 1
    if cmd == "apply-run":
        r = apply_run()
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r.get("ok") else 1
    if cmd not in COMMANDS or len(argv) > 1:
        print(json.dumps({"ok": False, "message": f"unbekannter Aufruf: {' '.join(argv)[:60]}"}, ensure_ascii=False))
        return 2
    data: Dict[str, Any] = {}
    if cmd not in ("status", "scan"):
        raw = sys.stdin.read(65536) if not sys.stdin.isatty() else ""
        try:
            data = json.loads(raw) if raw.strip() else {}
        except ValueError:
            data = {}
        if not isinstance(data, dict):
            data = {}
    try:
        r = COMMANDS[cmd](data)
    except Exception as e:  # noqa: BLE001
        r = {"ok": False, "message": f"Fehler: {e}"}
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
