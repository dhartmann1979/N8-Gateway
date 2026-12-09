"""🗂️ CPS – Kanal-Programmier-Software des N8 Gateways (wie die CPS eines Handfunkgeräts, nur im Webinterface).

Was hier steht, kann das Funkmodul wirklich (SA818 / SA868S, nur analoges FM – kein DMR):

* Betriebsart: **Freifunk** (lizenzfrei: PMR446 auf 70 cm, Freenet auf 2 m – feste Kanäle, 12,5 kHz) oder **AFU**
  (Amateurfunk, Frequenz frei im Band). Umschaltbar im Admin-Menü und hier.
* Sendeleistung: nur die Stufen, die das Modul hat. SA868S: niedrig/hoch per AT-Befehl. SA818: H/L-Pin auf der Platine
  (keine Software-Umschaltung). Ein mW-Regler wäre gelogen – das Modul kennt keine Zwischenwerte.
* Kanalspeicher (analog FM) mit Import aus Frequenzlisten (CHIRP-CSV, CSV, JSON) und RepeaterMap-Listen.
* Bandpläne (eingebaut: vereinfachter IARU-Region-1-Bandplan 2 m/70 cm, eigener per CSV/JSON).
* Grundeinstellungen als Profile sichern, als Voreinstellung festlegen, laden, als Datei exportieren und importieren.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
import time

from . import sa818

FORMAT = "n8-gateway-cps"
FORMAT_VERSION = 1
MAX_IMPORT = 1024 * 1024           # 1 MB Text je Import
MAX_CHANNELS = 500
MAX_PROFILES = 20


class CpsError(Exception):
    """Meldung für den Admin."""


# ------------------------------------------------------------------ Betriebsarten und Grenzen
# Grenzwerte aus den Allgemeinzuteilungen (ERP = abgestrahlt, mit Antennengewinn). Freenet: 1 W ERP, PMR446: 500 mW ERP.
# Beide erlauben auch Digitalfunk (DMR/dPMR) – das SA818/SA868S kann aber nur analoges FM, darum gibt es hier nur FM.
SERVICES = {
    "pmr446": {"title": "PMR446", "band": "70cm", "max_mw": 500, "list": "pmr446", "modes": ["FM analog"],
               "note": "16 Kanäle 446,00625–446,19375 MHz, 12,5 kHz, höchstens 500 mW ERP"},
    "freenet": {"title": "Freenet", "band": "2m", "max_mw": 1000, "list": "freenet", "modes": ["FM analog"],
                "note": "6 Kanäle 149,0250–149,1125 MHz, 12,5 kHz, höchstens 1 W ERP"},
    "afu": {"title": "Amateurfunk (AFU)", "band": None, "max_mw": None, "list": None, "modes": ["FM analog"],
            "note": "Frequenz frei im Amateurfunkband, Leistung nach Zulassungsklasse – nur mit eigenem Rufzeichen"},
}

# Leistungsstufen laut Datenblatt (NiceRF). Werte am Antennenanschluss, nicht ERP.
POWER_LEVELS = {
    "sa868s": {"switch": "at", "source": "Datenblatt NiceRF SA868S V1.7",
               "levels": {"low": {"dbm": "24–26 dBm", "mw": (251, 398)}, "high": {"dbm": "31–33 dBm", "mw": (1259, 1995)}}},
    "sa818": {"switch": "pin", "source": "Datenblatt NiceRF SA818/SA818S",
              "levels": {"low": {"dbm": "27 dBm ± 1 dB", "mw": (398, 631)}, "high": {"dbm": "≈ 30 dBm", "mw": (1000, 1000)}}},
}


def service_of(c: dict) -> str:
    """free + 70 cm → pmr446, free + 2 m → freenet, sonst afu."""
    if (c.get("op") or "free") == "afu":
        return "afu"
    return "freenet" if sa818.band_of(c) == "2m" else "pmr446"


def fmt_mw(mw: float) -> str:
    return f"{mw / 1000:.2f}".replace(".", ",").rstrip("0").rstrip(",") + " W" if mw >= 1000 else f"{int(round(mw))} mW"


def power_info(c: dict, caps: dict) -> dict:
    """Welche Leistungsstufen gibt es, welche sind in der Betriebsart erlaubt, welche ist aktiv – ehrlich nach Hardware."""
    fam = caps.get("family") or "sa818"
    pl = POWER_LEVELS["sa868s" if fam == "sa868s" else "sa818"]
    svc = service_of(c)
    limit = SERVICES[svc]["max_mw"]
    at = pl["switch"] == "at"
    active = ("high" if sa818.tx_power_high(c) else "low") if at else None
    levels = []
    for lid, lv in pl["levels"].items():
        lo, hi = lv["mw"]
        allowed, why = True, ""
        if limit is not None and hi > limit:
            allowed = False
            why = (f"über {fmt_mw(limit)} – in {SERVICES[svc]['title']} nicht erlaubt" if lo > limit else
                   f"kann laut Datenblatt bis {fmt_mw(hi)} liefern – über der Grenze von {fmt_mw(limit)}")
        levels.append({"id": lid, "title": "niedrig" if lid == "low" else "hoch", "dbm": lv["dbm"],
                       "range": fmt_mw(lo) if lo == hi else f"{fmt_mw(lo)}–{fmt_mw(hi)}", "allowed": allowed, "why": why,
                       "active": active == lid})
    if at:
        how = "Per AT-Befehl umschaltbar (erstes Feld von AT+DMOSETGROUP)."
    else:
        how = ("Das SA818 schaltet die Leistung nur über den H/L-Pin (Pin 7): offen = hoch, auf Masse = niedrig. Das ist eine "
               "Lötbrücke/Leitung auf der Platine – die Software kann es nicht umstellen.")
    warn = ""
    if not at and limit is not None:
        low = pl["levels"]["low"]["mw"]
        warn = (f"{SERVICES[svc]['title']}: H/L-Pin auf Masse legen (niedrig). " +
                (f"Selbst „niedrig“ kann laut Datenblatt bis {fmt_mw(low[1])} liefern – Antenne ohne Gewinn verwenden, damit "
                 f"{fmt_mw(limit)} ERP eingehalten werden." if low[1] > limit else ""))
    return {"service": svc, "limit_mw": limit, "limit": fmt_mw(limit) if limit else "nach Zulassung",
            "switch": pl["switch"], "source": pl["source"], "levels": levels, "how": how, "warn": warn,
            "fine": False, "fine_note": "Feine mW-Werte kann das Modul nicht – nur die gezeigten Stufen."}


# Start im AFU-Modus, wenn noch keine AFU-Frequenz bekannt ist: ein FM-Simplex-Kanal (nicht die Anruffrequenz)
AFU_START = {"2m": "145.2875", "70cm": "433.4500"}


def switch_op(c: dict, op: str) -> dict:
    """Werte für die Umschaltung Freifunk ⇄ AFU. Lizenzfrei immer niedrige Leistung; AFU startet auf der zuletzt
    benutzten AFU-Frequenz oder in der Bandmitte."""
    if op not in ("free", "afu"):
        raise CpsError("Betriebsart „free“ (Freifunk) oder „afu“")
    band = sa818.band_of(c)
    lo, hi = sa818.AFU_RANGES[band]
    out = {"op": op}
    if op == "free":
        out["tx_power"] = "low"
        if (c.get("op") or "free") == "afu":
            out["afu_last"] = {"tx_freq": c.get("tx_freq"), "rx_freq": c.get("rx_freq"), "bandwidth": c.get("bandwidth", 0)}
        return out

    def inband(v) -> bool:  # noqa: ANN001
        try:
            return lo <= float(str(v).replace(",", ".")) <= hi
        except (TypeError, ValueError):
            return False
    last = c.get("afu_last") or {}
    if inband(last.get("tx_freq")) and inband(last.get("rx_freq") or last.get("tx_freq")):
        out.update(tx_freq=last["tx_freq"], rx_freq=last.get("rx_freq") or last["tx_freq"], bandwidth=int(last.get("bandwidth") or 0))
    elif not (inband(c.get("tx_freq")) and inband(c.get("rx_freq"))):
        mid = AFU_START[band]
        out.update(tx_freq=mid, rx_freq=mid)
    return out


# ------------------------------------------------------------------ Kanalspeicher (nur analog FM)
CHANNEL_KEYS = ("name", "service", "channel", "tx_freq", "rx_freq", "tx_tone_type", "tx_tone", "rx_tone_type", "rx_tone",
                "bandwidth", "tx_power", "squelch", "locator", "place", "note", "source")


def _f(v) -> float:  # noqa: ANN001
    s = str(v if v is not None else "").strip().replace(",", ".").replace(" ", "")
    s = re.sub(r"(?i)mhz$", "", s)
    if not s:
        raise ValueError("leer")
    x = float(s)
    if x > 10000:                  # in kHz oder Hz angegeben
        x = x / 1000 if x < 10_000_000 else x / 1_000_000
    return x


def channel_check(ch: dict, band: str, caps: dict | None = None) -> dict:
    """Einen Kanal prüfen und vereinheitlichen. Freifunk-Kanäle müssen in der festen Liste stehen, AFU-Kanäle im Band."""
    out = {k: ch.get(k) for k in CHANNEL_KEYS if k in ch}
    svc = out.get("service") or "afu"
    if svc not in SERVICES:
        raise CpsError(f"Unbekannte Betriebsart „{svc}“")
    out["service"] = svc
    out["name"] = str(out.get("name") or "").strip()[:24]
    for side in ("tx", "rx"):
        t = (out.get(side + "_tone_type") or "none").lower()
        out[side + "_tone_type"] = t if t in ("none", "ctcss", "dcs") else "none"
        out[side + "_tone"] = str(out.get(side + "_tone") or ("88.5" if t != "dcs" else "023N"))
        sa818.tone_code(out[side + "_tone_type"], out[side + "_tone"])          # wirft Sa818Error bei Unsinn
    if svc == "afu":
        try:
            tx = _f(out.get("tx_freq"))
            rx = _f(out.get("rx_freq") or out.get("tx_freq"))
        except ValueError:
            raise CpsError(f"Kanal „{out['name']}“: Frequenz fehlt oder ist keine Zahl") from None
        lo, hi = sa818.AFU_RANGES[band]
        for f in (tx, rx):
            if not lo <= f <= hi:
                raise CpsError(f"Kanal „{out['name'] or f'{f:.4f}'}“: {f:.4f} MHz liegt nicht im Amateurfunkband {band} ({lo:.0f}–{hi:.0f} MHz)")
        out["tx_freq"], out["rx_freq"] = f"{tx:.4f}", f"{rx:.4f}"
        out["bandwidth"] = 1 if int(out.get("bandwidth") or 0) and (caps or {}).get("bandwidth_25", True) else 0
        out["tx_power"] = "high" if out.get("tx_power") == "high" else "low"
        out.pop("channel", None)
    else:
        if SERVICES[svc]["band"] != band:
            raise CpsError(f"{SERVICES[svc]['title']} gibt es nur auf {SERVICES[svc]['band']} – das Modul ist für {band}")
        chans = dict(sa818.CHANNEL_LISTS[band]["channels"])
        try:
            n = int(out.get("channel") or 0)
        except (TypeError, ValueError):
            n = 0
        if n not in chans:
            try:
                f = _f(out.get("tx_freq") or out.get("rx_freq"))
                n = next((k for k, v in chans.items() if abs(float(v) - f) < 0.0007), 0)
            except ValueError:
                n = 0
        if n not in chans:
            raise CpsError(f"Kanal „{out['name']}“ ist kein {SERVICES[svc]['title']}-Kanal")
        out.update(channel=n, tx_freq=chans[n], rx_freq=chans[n], bandwidth=0, tx_power="low")
    if out.get("squelch") not in (None, ""):
        out["squelch"] = max(0, min(8, int(out["squelch"])))
    else:
        out.pop("squelch", None)
    for k in ("locator", "place", "note", "source"):
        if k in out:
            out[k] = str(out[k] or "").strip()[:80]
    if not out["name"]:
        out["name"] = (f"{SERVICES[svc]['title']} K{out['channel']}" if svc != "afu" else out["rx_freq"])
    return out


def channel_to_sa818(ch: dict) -> dict:
    """Kanal → Werte für die Einstellung ``sa818`` (Betriebsart, Frequenz, Töne, Leistung)."""
    svc = ch.get("service") or "afu"
    v = {"op": "afu" if svc == "afu" else "free"}
    for k in ("tx_tone_type", "tx_tone", "rx_tone_type", "rx_tone", "squelch"):
        if ch.get(k) not in (None, ""):
            v[k] = ch[k]
    if svc == "afu":
        v.update(tx_freq=ch["tx_freq"], rx_freq=ch["rx_freq"], bandwidth=int(ch.get("bandwidth") or 0),
                 tx_power=ch.get("tx_power") or "low")
    else:
        v.update(channel=int(ch["channel"]), tx_power="low", bandwidth=0)
    return v


def channel_from_sa818(c: dict, name: str = "") -> dict:
    e = sa818.effective(c)
    svc = service_of(e)
    ch = {"name": name, "service": svc, "tx_tone_type": e.get("tx_tone_type"), "tx_tone": e.get("tx_tone"),
          "rx_tone_type": e.get("rx_tone_type"), "rx_tone": e.get("rx_tone"), "squelch": e.get("squelch")}
    if svc == "afu":
        ch.update(tx_freq=e.get("tx_freq"), rx_freq=e.get("rx_freq"), bandwidth=e.get("bandwidth", 0), tx_power=e.get("tx_power"))
    else:
        ch["channel"] = e.get("channel")
    return ch


# ------------------------------------------------------------------ Import: Frequenzlisten und RepeaterMap
ALIASES = {
    "name": ("name", "callsign", "call", "rufzeichen", "relais", "repeater", "kennung", "bezeichnung", "title"),
    "out": ("frequency", "frequenz", "freq", "qrg", "ausgabe", "output", "out", "downlink", "tx", "rx_freq", "empfang",
            "ausgang", "ausgabefrequenz", "outputfrequency", "frequency_out", "qrg_out"),
    "in": ("input", "eingabe", "uplink", "rx", "tx_freq", "senden", "eingang", "eingabefrequenz", "inputfrequency",
           "frequency_in", "qrg_in"),
    "duplex": ("duplex",),
    "shift": ("offset", "shift", "ablage", "ablage_mhz", "abl"),
    "tone_mode": ("tone",),
    "ctcss": ("ctcss", "rtonefreq", "subton", "pl", "toneout", "ctcss_tx", "ton"),
    "ctcss_rx": ("ctonefreq", "ctcss_rx"),
    "dcs": ("dtcscode", "dcs"),
    "dcs_pol": ("dtcspolarity",),
    "mode": ("mode", "modes", "betriebsart", "modulation", "typ", "type"),
    "locator": ("locator", "loc", "qth_locator", "qthlocator", "maidenhead", "grid"),
    "place": ("ort", "city", "standort", "place", "qth", "location_name", "stadt", "site"),
    "lat": ("lat", "latitude", "breite"),
    "lon": ("lon", "lng", "long", "longitude", "laenge", "länge"),
    "note": ("comment", "kommentar", "bemerkung", "note", "notes", "info"),
    "channel": ("kanal", "channel", "ch"),
}
DIGITAL = re.compile(r"(?i)\b(dmr|d-?star|dstar|dv|c4fm|ysf|fusion|m17|tetra|p25|nxdn|dpmr|pocsag|aprs|packet)\b")
ANALOG = re.compile(r"(?i)\b(n?fm|analog|fm-?relais|fmn|fmw)\b")


def _norm(k: str) -> str:
    return re.sub(r"[^a-z0-9äöü_]", "", str(k).strip().lower().replace(" ", "_").replace("-", "_"))


def _pick(row: dict, key: str):  # noqa: ANN202
    for a in ALIASES[key]:
        if a in row and str(row[a]).strip() not in ("", "-", "None", "null"):
            return row[a]
    return None


def _rows_from_text(text: str) -> tuple[list[dict], str]:
    t = text.lstrip("﻿").strip()
    if not t:
        raise CpsError("Die Datei ist leer")
    if t[0] in "[{":
        try:
            data = json.loads(t)
        except json.JSONDecodeError as e:
            raise CpsError(f"JSON fehlerhaft: {e}") from None
        if isinstance(data, dict):
            for k in ("channels", "relais", "repeaters", "repeater", "items", "data", "results", "list", "stations"):
                if isinstance(data.get(k), list):
                    data = data[k]
                    break
        if not isinstance(data, list):
            raise CpsError("JSON: erwartet wird eine Liste von Einträgen")
        rows = [{_norm(k): v for k, v in r.items()} for r in data if isinstance(r, dict)]
        return rows, "json"
    first = t.splitlines()[0]
    delim = max((";", ",", "\t", "|"), key=first.count)
    rd = csv.DictReader(io.StringIO(t), delimiter=delim)
    rows = [{_norm(k): (v or "").strip() for k, v in r.items() if k is not None} for r in rd]
    kind = "chirp" if {"location", "frequency", "duplex", "offset"} <= set(_norm(h) for h in (rd.fieldnames or [])) else "csv"
    return rows, kind


def maidenhead(loc: str) -> tuple[float, float] | None:
    """Locator (JO42 oder JO42ab) → (Breite, Länge) der Feldmitte."""
    m = re.fullmatch(r"([A-R]{2})(\d{2})([A-X]{2})?", str(loc or "").strip().upper())
    if not m:
        return None
    a, d, s = m.group(1), m.group(2), m.group(3)
    lon = (ord(a[0]) - 65) * 20 - 180 + int(d[0]) * 2
    lat = (ord(a[1]) - 65) * 10 - 90 + int(d[1])
    if s:
        lon += (ord(s[0]) - 65) * (5 / 60) + 2.5 / 60
        lat += (ord(s[1]) - 65) * (2.5 / 60) + 1.25 / 60
    else:
        lon, lat = lon + 1, lat + 0.5
    return lat, lon


def distance_km(a: tuple[float, float] | None, b: tuple[float, float] | None) -> float | None:
    if not a or not b:
        return None
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dl, dp = math.radians(b[1] - a[1]), p2 - p1
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * 6371 * math.asin(math.sqrt(h)), 1)


def _tones(row: dict, kind: str) -> dict:
    out = {"tx_tone_type": "none", "tx_tone": "88.5", "rx_tone_type": "none", "rx_tone": "88.5"}
    tm = str(_pick(row, "tone_mode") or "").strip()
    if kind == "chirp":
        if tm == "Tone" and _pick(row, "ctcss"):
            out.update(tx_tone_type="ctcss", tx_tone=str(_pick(row, "ctcss")))
        elif tm == "TSQL" and _pick(row, "ctcss_rx"):
            out.update(tx_tone_type="ctcss", tx_tone=str(_pick(row, "ctcss_rx")), rx_tone_type="ctcss", rx_tone=str(_pick(row, "ctcss_rx")))
        elif tm == "DTCS" and _pick(row, "dcs"):
            pol = str(_pick(row, "dcs_pol") or "NN")
            code = f"{int(_f(_pick(row, 'dcs'))):03d}"
            out.update(tx_tone_type="dcs", tx_tone=code + ("I" if pol[:1] == "R" else "N"),
                       rx_tone_type="dcs", rx_tone=code + ("I" if pol[1:2] == "R" else "N"))
        return out
    v = _pick(row, "ctcss")
    if v is None and tm and re.search(r"\d", tm):
        v = tm
    if v is not None:
        s = str(v).strip().upper().replace(",", ".")
        m = re.search(r"D?(\d{3})([NI])\b", s)
        if m and "." not in s:
            out.update(tx_tone_type="dcs", tx_tone=m.group(1) + m.group(2))
        else:
            m = re.search(r"\d{2,3}(?:\.\d)?", s)
            if m and 60 <= float(m.group(0)) <= 260:
                out.update(tx_tone_type="ctcss", tx_tone=f"{float(m.group(0)):.1f}")
    v = _pick(row, "ctcss_rx")
    if v is not None:
        m = re.search(r"\d{2,3}(?:\.\d)?", str(v).replace(",", "."))
        if m and 60 <= float(m.group(0)) <= 260:
            out.update(rx_tone_type="ctcss", rx_tone=f"{float(m.group(0)):.1f}")
    return out


def import_channels(text: str, band: str, caps: dict | None = None, own_locator: str = "", source: str = "Import") -> dict:
    """Frequenzliste oder RepeaterMap-Export (CHIRP-CSV, CSV mit Kopfzeile, JSON) → Kanäle für dieses Modul.

    Relais: das Relais sendet auf der Ausgabe (= unser RX) und hört auf der Eingabe (= unser TX). Digitale Relais (DMR,
    D-STAR, C4FM …) und Frequenzen außerhalb des Bands des Moduls werden übersprungen – mit Grund."""
    if len(text) > MAX_IMPORT:
        raise CpsError("Datei zu groß (höchstens 1 MB)")
    rows, kind = _rows_from_text(text)
    own = maidenhead(own_locator)
    chans, skipped = [], []
    lo, hi = sa818.AFU_RANGES[band]
    free = dict(sa818.CHANNEL_LISTS[band]["channels"])
    for i, row in enumerate(rows, 1):
        label = str(_pick(row, "name") or f"Zeile {i}").strip()
        mode = str(_pick(row, "mode") or "")
        if mode and DIGITAL.search(mode) and not ANALOG.search(mode):
            skipped.append({"row": i, "name": label, "why": f"digital ({mode}) – das Modul kann nur analog FM"})
            continue
        if mode.strip().upper() in ("AM", "USB", "LSB", "CW", "WFM", "DIG"):
            skipped.append({"row": i, "name": label, "why": f"Betriebsart {mode} – das Modul kann nur FM"})
            continue
        try:
            out = _f(_pick(row, "out"))
        except (TypeError, ValueError):
            skipped.append({"row": i, "name": label, "why": "keine Frequenz"})
            continue
        try:
            inp = None
            if kind == "chirp":
                dup = str(row.get("duplex") or "").strip().lower()      # „-“ ist hier ein Wert, nicht leer
                off = _f(_pick(row, "shift") or 0)
                inp = out + off if dup == "+" else out - off if dup == "-" else off if dup == "split" else out
                if dup == "off":
                    skipped.append({"row": i, "name": label, "why": "nur Empfang (Duplex off)"})
                    continue
            elif _pick(row, "in") is not None:
                inp = _f(_pick(row, "in"))
            elif _pick(row, "shift") is not None:
                s = str(_pick(row, "shift")).strip().replace(",", ".")
                sh = float(re.sub(r"[^\d.+-]", "", s) or 0)
                if abs(sh) > 50:          # in kHz angegeben
                    sh /= 1000
                inp = out + sh
            else:
                inp = out
        except (TypeError, ValueError):
            skipped.append({"row": i, "name": label, "why": "Ablage/Eingabe unlesbar"})
            continue
        ch = {"name": label, "tx_freq": f"{inp:.4f}", "rx_freq": f"{out:.4f}", "source": source, **_tones(row, kind)}
        if kind == "chirp":
            ch["bandwidth"] = 1 if str(_pick(row, "mode") or "").strip().upper() == "FM" else 0
        fr = next((n for n, v in free.items() if abs(float(v) - out) < 0.0007 and abs(inp - out) < 0.0007), None)
        if fr is not None:
            ch.update(service="pmr446" if band == "70cm" else "freenet", channel=fr)
        elif lo <= out <= hi and lo <= inp <= hi:
            ch["service"] = "afu"
        else:
            skipped.append({"row": i, "name": label, "why": f"{out:.4f} MHz passt nicht zum Modul ({band})"})
            continue
        loc = str(_pick(row, "locator") or "").strip().upper()
        if loc:
            ch["locator"] = loc
        if _pick(row, "place") is not None:
            ch["place"] = str(_pick(row, "place"))
        if _pick(row, "note") is not None:
            ch["note"] = str(_pick(row, "note"))
        pos = maidenhead(loc)
        if pos is None and _pick(row, "lat") is not None and _pick(row, "lon") is not None:
            try:
                pos = (float(str(_pick(row, "lat")).replace(",", ".")), float(str(_pick(row, "lon")).replace(",", ".")))
            except ValueError:
                pos = None
        try:
            ch = channel_check(ch, band, caps)
        except (CpsError, sa818.Sa818Error) as e:
            skipped.append({"row": i, "name": label, "why": str(e)})
            continue
        d = distance_km(own, pos)
        if d is not None:
            ch["km"] = d
        if pos:
            ch["lat"], ch["lon"] = round(pos[0], 4), round(pos[1], 4)
        chans.append(ch)
    if any("km" in c for c in chans):
        chans.sort(key=lambda c: c.get("km", 1e9))
    return {"kind": kind, "rows": len(rows), "channels": chans[:MAX_CHANNELS], "skipped": skipped,
            "truncated": len(chans) > MAX_CHANNELS}


def export_chirp(chans: list[dict]) -> str:
    """Kanalspeicher als CHIRP-CSV (lässt sich in CHIRP und viele Handfunkgeräte-CPS übernehmen)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["Location", "Name", "Frequency", "Duplex", "Offset", "Tone", "rToneFreq", "cToneFreq", "DtcsCode",
                "DtcsPolarity", "RxDtcsCode", "CrossMode", "Mode", "TStep", "Skip", "Power", "Comment", "URCALL", "RPT1CALL",
                "RPT2CALL", "DVCODE"])
    for i, c in enumerate(chans):
        rx, tx = float(c["rx_freq"]), float(c["tx_freq"])
        d = tx - rx
        dup, off = ("", 0.0) if abs(d) < 0.0001 else ("+", d) if d > 0 else ("-", -d)
        tt, rt = c.get("tx_tone_type"), c.get("rx_tone_type")
        tone, rtf, ctf, dcs, pol = "", "88.5", "88.5", "023", "NN"
        if tt == "dcs" or rt == "dcs":
            tone = "DTCS"
            code = (c.get("tx_tone") if tt == "dcs" else c.get("rx_tone")) or "023N"
            dcs = code[:3]
            pol = ("R" if tt == "dcs" and code.endswith("I") else "N") + ("R" if rt == "dcs" and str(c.get("rx_tone")).endswith("I") else "N")
        elif tt == "ctcss" and rt == "ctcss" and c.get("tx_tone") == c.get("rx_tone"):
            tone, ctf, rtf = "TSQL", c["rx_tone"], c["tx_tone"]
        elif tt == "ctcss":
            tone, rtf = "Tone", c["tx_tone"]
        w.writerow([i, c.get("name", "")[:16], f"{rx:.6f}", dup, f"{off:.6f}", tone, rtf, ctf, dcs, pol, dcs, "Tone->Tone",
                    "FM" if int(c.get("bandwidth") or 0) else "NFM", "12.50", "", "Low" if c.get("tx_power", "low") == "low" else "High",
                    " ".join(x for x in (c.get("place") or "", c.get("locator") or "", c.get("note") or "") if x), "", "", "", ""])
    return buf.getvalue()


# ------------------------------------------------------------------ Bandpläne
# Vereinfacht nach dem IARU-Region-1-Bandplan (DARC). Maßgeblich ist immer der aktuelle Bandplan des DARC/der IARU –
# eigene Pläne lassen sich per CSV oder JSON importieren.
BANDPLAN_IARU = {
    "name": "IARU Region 1 (vereinfacht)",
    "source": "IARU-R1-Bandplan 2 m/70 cm, vereinfacht – maßgeblich ist der aktuelle DARC-Bandplan",
    "segments": [
        {"from": 144.000, "to": 144.025, "label": "Satelliten (Abwärts)", "fm": False},
        {"from": 144.025, "to": 144.150, "label": "CW, EME", "fm": False},
        {"from": 144.150, "to": 144.400, "label": "SSB/CW (Anruf 144,300)", "fm": False},
        {"from": 144.400, "to": 144.490, "label": "Baken", "fm": False},
        {"from": 144.490, "to": 144.794, "label": "Alle Betriebsarten, Digimodes", "fm": False},
        {"from": 144.794, "to": 144.990, "label": "Digitale Kommunikation (APRS 144,800)", "fm": False},
        {"from": 144.990, "to": 145.194, "label": "FM-Relais Eingaben (−600 kHz)", "fm": True},
        {"from": 145.194, "to": 145.594, "label": "FM/DV Simplex (Anruf 145,500)", "fm": True},
        {"from": 145.594, "to": 145.794, "label": "FM-Relais Ausgaben", "fm": True},
        {"from": 145.794, "to": 145.806, "label": "Raumstationen", "fm": True},
        {"from": 145.806, "to": 146.000, "label": "Satelliten", "fm": False},
        {"from": 430.000, "to": 432.000, "label": "Alle Betriebsarten, Relais (national, DL 7,6 MHz)", "fm": True},
        {"from": 432.000, "to": 432.150, "label": "CW, EME", "fm": False},
        {"from": 432.150, "to": 432.400, "label": "SSB/CW (Anruf 432,200)", "fm": False},
        {"from": 432.400, "to": 432.500, "label": "Baken", "fm": False},
        {"from": 432.500, "to": 433.000, "label": "Alle Betriebsarten, Linear-Transponder", "fm": False},
        {"from": 433.000, "to": 433.400, "label": "FM-Relais Eingaben (+1,6 MHz)", "fm": True},
        {"from": 433.400, "to": 433.600, "label": "FM Simplex (Anruf 433,500)", "fm": True},
        {"from": 433.600, "to": 434.000, "label": "Alle Betriebsarten, Digital", "fm": True},
        {"from": 434.000, "to": 434.594, "label": "Alle Betriebsarten, ATV", "fm": False},
        {"from": 434.594, "to": 435.000, "label": "FM-Relais Ausgaben", "fm": True},
        {"from": 435.000, "to": 438.000, "label": "Satelliten", "fm": False},
        {"from": 438.000, "to": 440.000, "label": "Alle Betriebsarten, Relais, Digital", "fm": True},
    ],
}
BANDPLAN_FREE = {
    "name": "Lizenzfrei",
    "segments": [
        {"from": 149.01875, "to": 149.11875, "label": "Freenet (6 Kanäle, 1 W ERP)", "fm": True},
        {"from": 446.0, "to": 446.2, "label": "PMR446 (16 Kanäle, 500 mW ERP)", "fm": True},
    ],
}


def bandplan_check(plan: dict) -> dict:
    if not isinstance(plan, dict) or not isinstance(plan.get("segments"), list):
        raise CpsError("Bandplan: erwartet {\"name\": …, \"segments\": [{\"from\", \"to\", \"label\"}]}")
    segs = []
    for s in plan["segments"][:400]:
        try:
            a, b = _f(s.get("from")), _f(s.get("to"))
        except (ValueError, AttributeError, TypeError):
            raise CpsError(f"Bandplan: Segment {s!r} ohne gültige Grenzen") from None
        if b <= a:
            raise CpsError(f"Bandplan: {a} ≥ {b}")
        fm = s.get("fm")
        if fm is None:
            fm = bool(re.search(r"(?i)\bfm\b|relais|repeater|simplex|alle", str(s.get("label") or s.get("mode") or "")))
        segs.append({"from": round(a, 5), "to": round(b, 5), "label": str(s.get("label") or s.get("mode") or "")[:80], "fm": bool(fm)})
    if not segs:
        raise CpsError("Bandplan ist leer")
    return {"name": str(plan.get("name") or "Eigener Bandplan")[:60], "source": str(plan.get("source") or "Import")[:120],
            "segments": sorted(segs, key=lambda s: s["from"])}


def import_bandplan(text: str, name: str = "") -> dict:
    """Bandplan aus JSON ({name, segments}) oder CSV (von;bis;nutzung[;fm])."""
    if len(text) > MAX_IMPORT:
        raise CpsError("Datei zu groß (höchstens 1 MB)")
    t = text.lstrip("﻿").strip()
    if t[:1] in "[{":
        try:
            d = json.loads(t)
        except json.JSONDecodeError as e:
            raise CpsError(f"JSON fehlerhaft: {e}") from None
        if isinstance(d, list):
            d = {"segments": d}
        if name:
            d["name"] = name
        return bandplan_check(d)
    rows, _ = _rows_from_text(t)
    segs = []
    for r in rows:
        a = next((r[k] for k in ("from", "von", "start", "anfang", "begin") if r.get(k)), None)
        b = next((r[k] for k in ("to", "bis", "end", "ende", "stop") if r.get(k)), None)
        lab = next((r[k] for k in ("label", "nutzung", "usage", "mode", "betriebsart", "bezeichnung", "name") if r.get(k)), "")
        fm = next((r[k] for k in ("fm",) if r.get(k) not in (None, "")), None)
        segs.append({"from": a, "to": b, "label": lab,
                     "fm": None if fm is None else str(fm).strip().lower() in ("1", "ja", "yes", "true", "x")})
    return bandplan_check({"name": name or "Eigener Bandplan", "segments": segs, "source": "CSV-Import"})


def segment_of(plans: list[dict], freq) -> dict | None:  # noqa: ANN001
    try:
        f = _f(freq)
    except ValueError:
        return None
    for p in plans:
        for s in p["segments"]:
            if s["from"] <= f < s["to"] or (f == s["to"] == p["segments"][-1]["to"]):
                return {**s, "plan": p["name"]}
    return None


# ------------------------------------------------------------------ Profile (Grundeinstellungen)
PROFILE_KEYS = ("band", "model", "op", "channel", "tx_freq", "rx_freq", "bandwidth", "tx_power", "tx_tone_type", "tx_tone",
                "rx_tone_type", "rx_tone", "squelch", "volume", "emphasis", "highpass", "lowpass", "close_tail",
                "program_on_start", "rssi_poll", "rssi_rx", "rssi_dbm_offset", "rssi_dbm_slope")
HW_KEYS = ("port", "baud")          # Schnittstelle: nur auf Wunsch mit übernehmen (anderes Gerät, andere UART)


def make_profile(c: dict, name: str, channels: list | None = None, with_hw: bool = True) -> dict:
    keys = PROFILE_KEYS + (HW_KEYS if with_hw else ())
    return {"format": FORMAT, "version": FORMAT_VERSION, "name": str(name or "Profil").strip()[:40] or "Profil",
            "created": time.strftime("%Y-%m-%d %H:%M"), "settings": {k: c[k] for k in keys if k in c},
            **({"channels": channels} if channels is not None else {})}


def check_profile(p: dict, defaults: dict, caps: dict | None = None, with_hw: bool = False) -> dict:
    """Profil (aus Datei oder Speicher) prüfen → Einstellungen für ``sa818``. Wirft CpsError mit Klartext."""
    if not isinstance(p, dict) or p.get("format") != FORMAT:
        raise CpsError("Das ist keine CPS-Datei des N8 Gateways (format „n8-gateway-cps“ fehlt)")
    if int(p.get("version") or 0) > FORMAT_VERSION:
        raise CpsError("Die Datei stammt aus einer neueren Version – bitte das Gateway aktualisieren")
    s = p.get("settings")
    if not isinstance(s, dict):
        raise CpsError("Profil ohne Einstellungen")
    keys = PROFILE_KEYS + (HW_KEYS if with_hw else ())
    out = {}
    for k in keys:
        if k not in s:
            continue
        d = defaults[k]
        v = s[k]
        try:
            out[k] = (bool(v) if isinstance(d, bool) else int(v) if isinstance(d, int) else float(v) if isinstance(d, float)
                      else str(v))
        except (TypeError, ValueError):
            raise CpsError(f"Profil: „{k}“ = {v!r} passt nicht") from None
    if out.get("band", "70cm") not in sa818.CHANNEL_LISTS:
        raise CpsError("Profil: Band 2m oder 70cm")
    if out.get("op", "free") not in ("free", "afu"):
        raise CpsError("Profil: Betriebsart free oder afu")
    if out.get("tx_power", "low") not in ("low", "high"):
        out["tx_power"] = "low"
    if "port" in out and not re.fullmatch(r"/dev/tty[A-Za-z0-9_]+", out["port"]):
        raise CpsError("Profil: Schnittstelle muss /dev/tty… sein")
    try:
        sa818.group_command({**defaults, **out}, caps)
    except sa818.Sa818Error as e:
        raise CpsError(f"Profil passt nicht zum Modul: {e}") from None
    if "squelch" in out and not 0 <= out["squelch"] <= 8:
        raise CpsError("Profil: Squelch 0–8")
    if "volume" in out:
        out["volume"] = max(1, min(8, out["volume"]))
    return out
