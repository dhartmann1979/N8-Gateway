"""📶 WLAN-Verwaltung: Parser, Prüfungen, Änderung mit Rückfall (Attrappen statt System) und Webinterface."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from n8gateway import wifi  # noqa: E402

DIETPI_WPA = """# Grid computing … DietPi
ctrl_interface=DIR=/run/wpa_supplicant GROUP=netdev
update_config=1
country=DE
ap_scan=1

network={
\tssid="Werkstatt"
\tscan_ssid=1
\tkey_mgmt=WPA-PSK
\tpsk="werkstatt-pass"
}
"""

DIETPI_IFACES = """# Location: /etc/network/interfaces
# Please modify network settings via: dietpi-config
# Or create your own drop-ins in: /etc/network/interfaces.d/

# Drop-in configs
source interfaces.d/*

# Ethernet
allow-hotplug eth0
iface eth0 inet dhcp
address 192.168.0.100
netmask 255.255.255.0
gateway 192.168.0.1
#dns-nameservers 9.9.9.9 149.112.112.112

# WiFi
#allow-hotplug wlan0
iface wlan0 inet dhcp
address 192.168.0.100
netmask 255.255.255.0
gateway 192.168.0.1
#dns-nameservers 9.9.9.9 149.112.112.112
pre-up iw dev wlan0 set power_save off
post-down iw dev wlan0 set power_save on
wpa-conf /etc/wpa_supplicant/wpa_supplicant.conf
"""

IW_SCAN = """BSS c8:0e:14:5a:21:7f(on wlan0) -- associated
\tTSF: 1 usec
\tfreq: 2437.0
\tsignal: -54.00 dBm
\tcapability: ESS Privacy ShortSlotTime (0x0411)
\tSSID: N8schicht-Funk
\tRSN:\t * Version: 1
\t\t * Group cipher: CCMP
\t\t * Authentication suites: PSK SAE
BSS 11:22:33:44:55:66(on wlan0)
\tfreq: 5180
\tsignal: -71.00 dBm
\tcapability: ESS Privacy
\tSSID: Caf\\xc3\\xa9 Gast
\tWPA:\t * Version: 1
\t\t * Authentication suites: PSK
BSS 22:22:33:44:55:66(on wlan0)
\tfreq: 2412
\tsignal: -80.00 dBm
\tcapability: ESS
\tSSID: Offen
BSS 33:22:33:44:55:66(on wlan0)
\tfreq: 2412
\tsignal: -60.00 dBm
\tcapability: ESS Privacy
\tSSID: Firma
\tRSN:\t * Version: 1
\t\t * Authentication suites: IEEE 802.1X
"""


def test_psk_vector():
    # IEEE 802.11i Anhang H.4: Passphrase „password“, SSID „IEEE“
    assert wifi.psk_hex("IEEE", "password") == "f42c6fc52df0ebef9ebb4b90b38a5f902e83fe1b135a70e23aed762e9710a12e"


def test_wpa_conf_roundtrip_and_priority():
    head, nets = wifi.parse_wpa_conf(DIETPI_WPA)
    assert wifi.head_country(head) == "DE" and len(nets) == 1 and wifi.net_ssid(nets[0]) == "Werkstatt"
    new = wifi.make_network("Café Ü", "geheim123", "wpa", False)
    assert wifi.net_get(new, "ssid") == "Café Ü".encode().hex()          # Umlaute als Hex
    assert wifi.net_get(new, "psk") == wifi.psk_hex("Café Ü", "geheim123")  # nie Klartext
    nets = wifi.reprioritize(nets + [new], ["Café Ü"])
    text = wifi.render_wpa_conf(head, nets)
    assert "geheim123" not in text and text.startswith("# Grid") and "ctrl_interface=DIR=/run/wpa_supplicant GROUP=netdev" in text
    h2, n2 = wifi.parse_wpa_conf(text)
    lst = wifi.saved_list(n2, "Werkstatt")
    assert [x["ssid"] for x in lst] == ["Café Ü", "Werkstatt"] and lst[1]["current"] and lst[1]["hidden"]
    assert wifi.render_wpa_conf(h2, n2) == text
    sae = wifi.make_network("X", "abcdefgh", "sae", True)
    assert ("key_mgmt", "SAE") in sae and ("ieee80211w", "2") in sae and ("scan_ssid", "1") in sae
    assert wifi.net_security(sae) == "sae" and wifi.net_security(wifi.make_network("O", "", "open", False)) == "open"
    assert wifi.head_set_country(["country=DE", "x=1"], "AT") == ["country=AT", "x=1"]


def test_interfaces_only_wlan_block_changes():
    st = {"mode": "static", "address": "192.168.1.50", "prefix": 24, "gateway": "192.168.1.1", "dns": ["9.9.9.9"]}
    out = wifi.set_wlan_stanza(DIETPI_IFACES, "wlan0", st, "/etc/wpa_supplicant/wpa_supplicant.conf")
    eth = lambda t: t.split("# WiFi")[0]  # noqa: E731
    assert eth(out) == eth(DIETPI_IFACES)                                   # LAN bleibt Zeichen für Zeichen gleich
    assert "allow-hotplug wlan0\niface wlan0 inet static\naddress 192.168.1.50\nnetmask 255.255.255.0\ngateway 192.168.1.1\ndns-nameservers 9.9.9.9" in out
    assert "#allow-hotplug wlan0" not in out and "pre-up iw dev wlan0 set power_save off" in out and out.count("wpa-conf") == 1
    cfg = wifi.ip_from_interfaces(out, "wlan0")
    assert cfg["mode"] == "static" and cfg["address"] == "192.168.1.50" and cfg["prefix"] == 24 and cfg["dns"] == ["9.9.9.9"]
    back = wifi.set_wlan_stanza(out, "wlan0", {"mode": "dhcp"}, "/etc/wpa_supplicant/wpa_supplicant.conf")
    assert "iface wlan0 inet dhcp" in back and "192.168.1.50" not in back and eth(back) == eth(DIETPI_IFACES)
    # ohne WLAN-Block: wird angehängt
    new = wifi.set_wlan_stanza("auto lo\niface lo inet loopback\n", "wlan0", {"mode": "dhcp"}, "/w.conf")
    assert new.endswith("allow-hotplug wlan0\niface wlan0 inet dhcp\nwpa-conf /w.conf\n") and new.startswith("auto lo\niface lo inet loopback\n")


def test_scan_parsers():
    bss = wifi.parse_iw_scan(IW_SCAN)
    assert [b["ssid"] for b in bss] == ["N8schicht-Funk", "Café Gast", "Offen", "Firma"]
    assert [b["security"] for b in bss] == ["wpa2/wpa3", "wpa", "open", "enterprise"] and bss[0]["dbm"] == -54 and bss[1]["freq"] == 5180
    wpa = wifi.parse_wpa_scan("bssid / frequency / signal level / flags / ssid\n"
                              "c8:0e:14:5a:21:7f\t2437\t-54\t[WPA2-PSK-CCMP][ESS]\tN8schicht-Funk\n"
                              "aa:0e:14:5a:21:7f\t2462\t-40\t[WPA2-PSK-CCMP][ESS]\tN8schicht-Funk\n"
                              "bb:0e:14:5a:21:7f\t5500\t-82\t[RSN-SAE-CCMP][ESS]\tNachbar\n"
                              "cc:0e:14:5a:21:7f\t2412\t-90\t[ESS]\t\n")
    nets, hidden = wifi.merge_scan(wpa, ["Nachbar"], "N8schicht-Funk")
    assert hidden == 1 and [n["ssid"] for n in nets] == ["N8schicht-Funk", "Nachbar"]
    assert nets[0]["aps"] == 2 and nets[0]["dbm"] == -40 and nets[0]["channel"] == 11 and nets[0]["current"]
    assert nets[1]["security"] == "wpa3" and nets[1]["known"] and nets[1]["band"] == "5 GHz" and nets[1]["channel"] == 100
    nm = wifi.parse_nm_scan("*:C8\\:0E\\:14\\:5A\\:21\\:7F:Mein\\:Netz:6:2437 MHz:80:WPA2\n :AA\\:BB\\:CC\\:DD\\:EE\\:FF:Offen:1:2412 MHz:30:\n")
    assert nm[0]["ssid"] == "Mein:Netz" and nm[0]["in_use"] and nm[0]["pct"] == 80 and nm[0]["security"] == "wpa2" and nm[1]["security"] == "open"
    assert wifi.freq_channel(2484) == (14, "2,4 GHz") and wifi.dbm_pct(-50) == 100 and wifi.dbm_pct(-100) == 0


def test_validation():
    assert wifi.valid_ssid("A" * 32) and not wifi.valid_ssid("A" * 33) and not wifi.valid_ssid("a\nb") and not wifi.valid_ssid("")
    assert wifi.valid_password("12345678") and not wifi.valid_password("1234567") and not wifi.valid_password("x" * 64)
    assert wifi.valid_password("ab" * 32) and not wifi.valid_password("ab" * 32, "sae")
    assert not wifi.valid_password("abc\ndefgh") and not wifi.valid_password("pässwort1") and wifi.valid_password("", "open")
    ok, _ = wifi.check_ip_config({"mode": "static", "address": "192.168.1.50", "prefix": 24, "gateway": "192.168.1.1", "dns": "9.9.9.9, 1.1.1.1"})
    assert ok == {"mode": "static", "address": "192.168.1.50", "prefix": 24, "gateway": "192.168.1.1", "dns": ["9.9.9.9", "1.1.1.1"]}
    for bad in ({"mode": "static", "address": "192.168.1.0", "prefix": 24}, {"mode": "static", "address": "10.0.0.5", "prefix": 24, "gateway": "10.0.1.1"},
                {"mode": "static", "address": "x", "prefix": 24}, {"mode": "static", "address": "10.0.0.5", "prefix": 31},
                {"mode": "static", "address": "10.0.0.5", "dns": ["evil;rm"]}, {"mode": "bridge"}):
        assert wifi.check_ip_config(bad)[0] is None, bad


# ---------------------------------------------------------------- Änderung anwenden – mit Attrappen statt System
class FakeNet:
    """Simuliert wpa_supplicant + DHCP: verbindet sich mit dem höchsten gespeicherten Netz in Reichweite, wenn der Schlüssel passt."""
    def __init__(self, aps, lan=True):
        self.aps = aps            # ssid → Passwort
        self.lan = lan
        self.ssid = ""
        self.calls = []

    def associate(self):
        _, nets = wifi.parse_wpa_conf(wifi.read(wifi.wpa_path()) or "")
        self.ssid = ""
        for n in wifi.saved_list(nets):
            raw = next(x for x in nets if wifi.net_ssid(x) == n["ssid"])
            pw = self.aps.get(n["ssid"])
            if pw is not None and wifi.net_get(raw, "psk") == wifi.psk_hex(n["ssid"], pw):
                self.ssid = n["ssid"]
                return

    def run(self, cmd, timeout=30, input=None):  # noqa: A002
        self.calls.append(cmd)
        c = " ".join(cmd)
        if c.startswith("systemctl is-active"):
            return 3, "inactive"
        if c == "ip -4 route show default":
            return 0, "default via 192.168.178.1 dev wlan0 proto dhcp" if self.ssid else ""
        if c.startswith("ip -4 -o addr show dev"):
            if cmd[-1] == "wlan0":
                return 0, "3: wlan0    inet 192.168.178.57/24 brd 192.168.178.255 scope global wlan0" if self.ssid else ""
            return 0, "2: eth0    inet 192.168.0.40/24 brd 192.168.0.255 scope global eth0" if self.lan else ""
        if c == "iw dev wlan0 link":
            return (0, f"Connected to c8:0e:14:5a:21:7f (on wlan0)\n\tSSID: {self.ssid}\n\tfreq: 2437\n\tsignal: -54 dBm\n\ttx bitrate: 65.0 MBit/s\n"
                    if self.ssid else "Not connected.")
        if c.startswith("ifup"):
            self.associate()
            return 0, ""
        if c.startswith("wpa_cli -i wlan0 reconfigure"):
            self.associate()
            return 0, "OK"
        if c.startswith("wpa_cli -i wlan0 status"):
            return 0, f"wpa_state=COMPLETED\nssid={self.ssid}\n" if self.ssid else "wpa_state=DISCONNECTED\n"
        return 0, ""


@pytest.fixture
def sysroot(tmp_path, monkeypatch):
    etc, sysd, state = tmp_path / "etc", tmp_path / "sys", tmp_path / "state"
    (etc / "wpa_supplicant").mkdir(parents=True)
    (etc / "network").mkdir()
    (etc / "wpa_supplicant" / "wpa_supplicant.conf").write_text(wifi.render_wpa_conf(*wifi.parse_wpa_conf(DIETPI_WPA.replace('psk="werkstatt-pass"', "psk=" + wifi.psk_hex("Werkstatt", "werkstatt-pass")))))
    (etc / "network" / "interfaces").write_text(DIETPI_IFACES)
    (sysd / "class" / "net" / "wlan0" / "wireless").mkdir(parents=True)
    (sysd / "class" / "net" / "eth0").mkdir(parents=True)
    (sysd / "class" / "net" / "eth0" / "operstate").write_text("up\n")
    for k, v in (("ETC", str(etc)), ("SYS", str(sysd)), ("STATE", str(state)), ("APP", str(tmp_path / "app")), ("CHECK_TIMEOUT", 0.05)):
        monkeypatch.setattr(wifi, k, v)
    monkeypatch.setattr(wifi, "sleep", lambda s: None)
    monkeypatch.setattr(wifi, "have", lambda c: False)
    monkeypatch.setenv("N8G_WIFI_SYNC", "1")
    net = FakeNet({"Werkstatt": "werkstatt-pass", "N8schicht-Funk": "richtig-123"})
    monkeypatch.setattr(wifi, "run", net.run)
    net.associate()
    return etc, net


def test_connect_success(sysroot):
    etc, net = sysroot
    assert net.ssid == "Werkstatt"
    r = wifi.cmd_connect({"ssid": "N8schicht-Funk", "password": "richtig-123", "security": "wpa2"})
    assert r["ok"] and not r.get("rolled_back") and net.ssid == "N8schicht-Funk" and "192.168.178.57" in r["message"]
    conf = (etc / "wpa_supplicant" / "wpa_supplicant.conf").read_text()
    assert "richtig-123" not in conf and conf.index("N8schicht-Funk") < conf.index("Werkstatt")
    ifaces = (etc / "network" / "interfaces").read_text()
    assert "allow-hotplug wlan0\n" in ifaces and ifaces.split("# WiFi")[0] == DIETPI_IFACES.split("# WiFi")[0]
    assert ["ifdown", "--force", "wlan0"] in net.calls and not any("eth0" in c for c in net.calls if c[0] in ("ifdown", "ifup"))
    assert (Path(wifi.STATE) / "result.json").exists() and not (Path(wifi.STATE) / "pending.json").exists()
    assert oct((Path(wifi.STATE)).stat().st_mode & 0o777) == "0o700"
    st = wifi.cmd_status({})
    assert st["connected"] and st["ssid"] == "N8schicht-Funk" and st["pct"] == 92 and st["channel"] == 6 and st["last"]["ok"]
    assert [n["ssid"] for n in st["networks"]] == ["N8schicht-Funk", "Werkstatt"] and st["lan"][0]["iface"] == "eth0"
    assert "psk" not in json.dumps(st) and st["ip"]["mode"] == "dhcp" and st["xr819"] is None
    # gespeichertes Netz ohne Passwort erneut verbinden
    r = wifi.cmd_connect({"ssid": "Werkstatt", "password": "", "security": "wpa"})
    assert r["ok"] and net.ssid == "Werkstatt"


def test_connect_wrong_password_rolls_back(sysroot):
    etc, net = sysroot
    before = {p: p.read_text() for p in (etc / "wpa_supplicant" / "wpa_supplicant.conf", etc / "network" / "interfaces")}
    r = wifi.cmd_connect({"ssid": "N8schicht-Funk", "password": "falsch-123", "security": "wpa"})
    assert not r["ok"] and r["rolled_back"] and "wiederhergestellt" in r["message"] and "Werkstatt" in r["message"]
    assert {p: p.read_text() for p in before} == before                     # alte Dateien zurück, Zeichen für Zeichen
    assert net.ssid == "Werkstatt"                                          # und wieder im alten Netz
    assert "FEHLER" in (Path(wifi.STATE) / "wifi.log").read_text()


def test_static_ip_and_forget(sysroot, monkeypatch):
    etc, net = sysroot
    r = wifi.cmd_ip({"mode": "static", "address": "192.168.178.80", "prefix": 24, "gateway": "192.168.178.1", "dns": ["192.168.178.1"]})
    assert r["ok"]
    assert "address 192.168.178.80" in (etc / "network" / "interfaces").read_text()
    assert (etc / "resolv.conf").read_text().endswith("nameserver 192.168.178.1\n")       # ohne resolvconf: DNS direkt
    assert wifi.cmd_status({})["ip"]["mode"] == "static"
    # einziges Netz löschen ohne LAN → abgelehnt (Schutz gegen Aussperren)
    net.lan = False
    (Path(wifi.SYS) / "class" / "net" / "eth0" / "operstate").write_text("down\n")
    r = wifi.cmd_forget({"ssid": "Werkstatt"})
    assert not r["ok"] and "nicht mehr erreichbar" in r["message"]
    net.lan = True
    (Path(wifi.SYS) / "class" / "net" / "eth0" / "operstate").write_text("up\n")
    r = wifi.cmd_forget({"ssid": "Werkstatt"})
    assert r["ok"] and "Werkstatt" not in (etc / "wpa_supplicant" / "wpa_supplicant.conf").read_text()
    assert not wifi.cmd_forget({"ssid": "gibtsnicht"})["ok"]


def test_priority_and_country(sysroot):
    etc, net = sysroot
    wifi.cmd_connect({"ssid": "N8schicht-Funk", "password": "richtig-123", "security": "wpa"})
    r = wifi.cmd_priority({"order": ["Werkstatt", "N8schicht-Funk"]})
    assert r["ok"] and [n["ssid"] for n in wifi.cmd_status({})["networks"]] == ["Werkstatt", "N8schicht-Funk"]
    assert ["wpa_cli", "-i", "wlan0", "reconfigure"] in net.calls
    assert wifi.cmd_country({"country": "AT"})["ok"] and "country=AT" in (etc / "wpa_supplicant" / "wpa_supplicant.conf").read_text()
    assert not wifi.cmd_country({"country": "DE;x"})["ok"] and not wifi.cmd_priority({"order": "x"})["ok"]


def test_concurrent_apply_refused(sysroot, monkeypatch):
    wifi.put_json("pending.json", {"x": 1})
    monkeypatch.setenv("N8G_WIFI_TEST", "1")
    r = wifi.cmd_connect({"ssid": "N8schicht-Funk", "password": "richtig-123", "security": "wpa"})
    assert not r["ok"] and "läuft schon" in r["message"]


def test_helper_cli(monkeypatch, capsys):
    monkeypatch.setenv("N8G_WIFI_TEST", "1")
    assert wifi.main(["rm", "-rf"]) == 2 and "unbekannter Aufruf" in capsys.readouterr().out
    assert wifi.main(["status", "--evil"]) == 2
    assert wifi.main([]) == 2


def test_sudoers_and_install():
    sh = (ROOT / "install.sh").read_text()
    for w in ("status", "scan", "connect", "forget", "priority", "ip", "country"):
        assert w in sh.split("n8g-wifi.sh $w")[0] or f"n8g-wifi.sh {w}" in sh
    assert '"wifi": true' in sh and "n8g-wifi.sh *" not in sh                      # keine Platzhalter in sudoers
    w = (ROOT / "n8g-wifi.sh").read_text()
    assert "python3 -I" in w.replace('"$PY" -I', "python3 -I") and "systemd-run" in w and os.access(ROOT / "n8g-wifi.sh", os.X_OK)


# ---------------------------------------------------------------- Webinterface
def test_web_endpoints(monkeypatch):
    from tests.test_web_security import login, make_client
    c, bridge = make_client()
    calls = []

    async def fake(cmd, data=None, timeout=90):
        calls.append((cmd, data))
        if cmd == "status":
            return {"ok": True, "ipv4": ["10.9.8.7/24"], "networks": []}
        return {"ok": True, "started": True, "message": "ok"}
    monkeypatch.setattr(bridge.system, "wifi", fake)
    H = {"X-N8": "1"}
    assert c.get("/api/admin/wifi").status_code == 401
    assert c.post("/api/admin/wifi/connect", json={"ssid": "x", "password": "12345678"}, headers=H).status_code in (401, 403)
    login(c)
    d = c.get("/api/admin/wifi").json()
    assert d["ok"] and d["via_wlan"] is False
    r = c.post("/api/admin/wifi/connect", json={"ssid": "Werkstatt", "password": "geheim123", "security": "wpa2/wpa3", "hidden": 1}, headers=H).json()
    assert r["ok"] and calls[-1] == ("connect", {"ssid": "Werkstatt", "password": "geheim123", "security": "wpa", "hidden": True})
    for bad in ({"ssid": "", "password": "12345678"}, {"ssid": "x" * 40, "password": "12345678"}, {"ssid": "a", "password": "kurz"},
                {"ssid": "a", "password": "12345678", "security": "wep"}):
        assert c.post("/api/admin/wifi/connect", json=bad, headers=H).status_code == 400, bad
    assert c.post("/api/admin/wifi/forget", json={"ssid": "Werkstatt"}, headers=H).json()["ok"] and calls[-1] == ("forget", {"ssid": "Werkstatt"})
    assert c.post("/api/admin/wifi/priority", json={"order": ["a", "b"]}, headers=H).json()["ok"]
    assert c.post("/api/admin/wifi/priority", json={"order": "a"}, headers=H).status_code == 400
    assert c.post("/api/admin/wifi/ip", json={"mode": "static", "address": "10.0.0.5", "prefix": 24, "gateway": "10.0.0.1"}, headers=H).json()["ok"]
    assert calls[-1] == ("ip", {"mode": "static", "address": "10.0.0.5", "prefix": 24, "gateway": "10.0.0.1", "dns": []})
    assert c.post("/api/admin/wifi/ip", json={"mode": "static", "address": "10.0.0.5", "prefix": 24, "gateway": "10.0.1.1"}, headers=H).status_code == 400
    assert c.post("/api/admin/wifi/country", json={"country": "at"}, headers=H).json()["ok"] and calls[-1] == ("country", {"country": "AT"})
    assert c.post("/api/admin/wifi/country", json={"country": "XYZ"}, headers=H).status_code == 400


def test_system_wifi_not_enabled(tmp_path):
    import asyncio

    from n8gateway.system import System
    s = System(str(tmp_path))
    r = asyncio.run(s.wifi("status"))
    assert not r["ok"] and r["missing"]
    assert asyncio.run(s.wifi("rm"))["message"] == "unbekannter Befehl"


def test_profiles_save_edit_auto(sysroot):
    etc, net = sysroot
    conf = etc / "wpa_supplicant" / "wpa_supplicant.conf"
    # neues Profil anlegen: kommt ans Ende, Gateway bleibt im aktuellen Netz (kein ifdown)
    r = wifi.cmd_save({"ssid": "N8schicht-Funk", "password": "richtig-123", "security": "wpa", "auto": True})
    assert r["ok"] and net.ssid == "Werkstatt" and not any(c[0] == "ifdown" for c in net.calls)
    assert [n["ssid"] for n in wifi.cmd_status({})["networks"]] == ["Werkstatt", "N8schicht-Funk"]
    assert not wifi.cmd_save({"ssid": "Werkstatt", "old_ssid": "N8schicht-Funk", "password": "", "security": "wpa"})["ok"]   # Name schon vergeben
    assert not wifi.cmd_save({"ssid": "Neu", "security": "wpa", "password": ""})["ok"]                                        # Passwort fehlt
    # bearbeiten: umbenennen mit neuem Passwort, Position bleibt
    assert wifi.cmd_save({"ssid": "Funk-2", "old_ssid": "N8schicht-Funk", "password": "andere-123", "security": "wpa"})["ok"]
    lst = wifi.cmd_status({})["networks"]
    assert [n["ssid"] for n in lst] == ["Werkstatt", "Funk-2"] and "N8schicht-Funk" not in conf.read_text()
    # automatisch aus für ein nicht verbundenes Profil: disabled=1, keine Neuverbindung
    assert wifi.cmd_save({"ssid": "Funk-2", "old_ssid": "Funk-2", "password": "", "security": "wpa", "auto": False})["ok"]
    assert "disabled=1" in conf.read_text() and wifi.cmd_status({})["networks"][1]["disabled"]
    # Passwort des verbundenen Profils falsch geändert → neu verbunden, geprüft, Rückfall
    before = conf.read_text()
    r = wifi.cmd_save({"ssid": "Werkstatt", "old_ssid": "Werkstatt", "password": "falsch-123", "security": "wpa"})
    assert not r["ok"] and r["rolled_back"] and conf.read_text() == before and net.ssid == "Werkstatt"
    # umschalten setzt disabled zurück
    net.aps["Funk-2"] = "andere-123"
    assert wifi.cmd_connect({"ssid": "Funk-2", "password": "", "security": "wpa"})["ok"] and net.ssid == "Funk-2" and "disabled=1" not in conf.read_text()


def test_web_save_profile(monkeypatch):
    from tests.test_web_security import login, make_client
    c, bridge = make_client()
    calls = []

    async def fake(cmd, data=None, timeout=90):
        calls.append((cmd, data))
        return {"ok": True}
    monkeypatch.setattr(bridge.system, "wifi", fake)
    login(c)
    H = {"X-N8": "1"}
    assert c.post("/api/admin/wifi/save", json={"ssid": "Neu", "password": "geheim123", "auto": False}, headers=H).json()["ok"]
    assert calls[-1] == ("save", {"ssid": "Neu", "password": "geheim123", "security": "wpa", "hidden": False, "auto": False})
    assert c.post("/api/admin/wifi/save", json={"ssid": "B", "old_ssid": "A", "security": "wpa3"}, headers=H).json()["ok"]
    assert calls[-1] == ("save", {"ssid": "B", "password": "", "security": "sae", "hidden": False, "auto": True, "old_ssid": "A"})
    assert c.post("/api/admin/wifi/save", json={"ssid": "B", "old_ssid": "x\ny"}, headers=H).status_code == 400
