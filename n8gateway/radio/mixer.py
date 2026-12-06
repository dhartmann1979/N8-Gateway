"""🔊 Mischpult der Soundkarte (ALSA) – lesen, einzeln stellen, speichern und beim Start wieder anwenden.

Bewusst über ``amixer`` (alsa-utils), wie ``audio_io``: kein Python-Audiopaket, ein hängender Treiber hält nur einen
Kindprozess auf.

* :func:`parse_scontents` liest die Ausgabe von ``amixer -c KARTE scontents`` in eine Liste von Reglern;
* :class:`AlsaMixer` stellt einzelne Regler (Wiedergabe-/Aufnahme-Lautstärke, Schalter, Auswahl);
* :class:`SimMixer` bildet eine CM108- bzw. Orange-Pi-Codec-Karte im Speicher nach (Vorführmodus, Tests, Screenshots);
* :func:`card_kind` erkennt die Art der Karte (CM108 / analoger Codec des Orange Pi / Raspberry Pi / HDMI …);
* :data:`RECOMMENDED` enthält je Kartenart die empfohlene Grundeinstellung – wichtig: der **Mithör-Weg** (Mic → Lautsprecher)
  wird stummgeschaltet, sonst läuft der Empfang des Funkgeräts direkt wieder in den Sendeweg.

Gespeichert wird in ``radio.mixer_saved`` als ``{karte: {"Regler,0": {"pvol": %, "cvol": %, "pswitch": bool, "cswitch": bool,
"enum": "…"}}}``; :func:`apply_saved` stellt das beim Start wieder her.
"""
from __future__ import annotations

import copy
import re
import shutil
import subprocess

from .audio_io import c_env

FIELDS = ("pvol", "cvol", "pswitch", "cswitch", "enum")


class MixerError(Exception):
    """Meldung für den Admin."""


# ---------------------------------------------------------------- Kartenart
KINDS = {
    "cm108": {"title": "USB-Soundkarte CM108/CM119", "icon": "🎧",
              "hint": "Aufnahme über „Mic“, Wiedergabe über „Speaker“. Die automatische Verstärkung (AGC) der Karte gehört aus, "
                      "der Mithör-Weg „Mic“ (Wiedergabe) ebenfalls – sonst läuft der Empfang direkt wieder zum Funkgerät."},
    "h3codec": {"title": "Analoger Codec des Orange Pi (H2+/H3)", "icon": "🍊",
                "hint": "Aufnahme über MIC1 („Mic1“ aufnehmen, „Mic1 Boost“ und „ADC Gain“), Wiedergabe über LINEOUT („Line Out“ und "
                        "„DAC“). „Mic1“ als Wiedergabe muss aus sein, sonst hört das Funkgerät seinen eigenen Empfang."},
    "rpi": {"title": "Analoger Kopfhörerausgang des Raspberry Pi", "icon": "🍓",
            "hint": "Nur Wiedergabe (PCM). Für die Aufnahme braucht der Raspberry Pi eine USB-Soundkarte (CM108)."},
    "hdmi": {"title": "HDMI-Ausgang", "icon": "📺", "hint": "Für Funkbetrieb ungeeignet – bitte die USB-Soundkarte oder den Codec wählen."},
    "usb": {"title": "USB-Soundkarte", "icon": "🎧", "hint": "Pegel über die Regler unten stellen; Mithör-Wege (Mic als Wiedergabe) aus."},
    "other": {"title": "Soundkarte", "icon": "🔊", "hint": ""},
}


def card_kind(card_id: str, name: str = "") -> str:
    s = f"{card_id} {name}".lower()
    if "hdmi" in s:
        return "hdmi"
    if re.search(r"cm1(08|09|19)|c-media|usb pnp sound|usb audio device|^device\b", s):
        return "cm108"
    if re.search(r"\b(audio)?codec\b|h3 audio|sun\d+i|allwinner", s):
        return "h3codec"
    if re.search(r"bcm2835|headphones", s):
        return "rpi"
    if "usb" in s:
        return "usb"
    return "other"


# ---------------------------------------------------------------- Empfehlungen je Kartenart
# Reihenfolge = Reihenfolge beim Setzen; fehlende Regler werden übersprungen.
RECOMMENDED: dict[str, list[tuple[str, dict]]] = {
    "cm108": [("Speaker,0", {"pvol": 70, "pswitch": True}), ("PCM,0", {"pvol": 70, "pswitch": True}),
              ("Mic,0", {"cvol": 50, "cswitch": True, "pvol": 0, "pswitch": False}),
              ("Auto Gain Control,0", {"pswitch": False})],
    "usb": [("Speaker,0", {"pvol": 70, "pswitch": True}), ("PCM,0", {"pvol": 70, "pswitch": True}), ("Headphone,0", {"pvol": 70, "pswitch": True}),
            ("Mic,0", {"cvol": 50, "cswitch": True, "pvol": 0, "pswitch": False}), ("Capture,0", {"cvol": 50, "cswitch": True}),
            ("Auto Gain Control,0", {"pswitch": False})],
    "h3codec": [("Line Out,0", {"pvol": 80, "pswitch": True}), ("DAC,0", {"pvol": 100, "pswitch": True}),
                ("DAC Reversed,0", {"pswitch": False}), ("Line Out Source,0", {"enum": "Stereo"}),
                ("Mic1,0", {"cswitch": True, "pvol": 0, "pswitch": False}), ("Mic1 Boost,0", {"pvol": 15}),
                ("ADC Gain,0", {"cvol": 57}), ("Mic2,0", {"cswitch": False, "pswitch": False}),
                ("Line In,0", {"cswitch": False, "pswitch": False}), ("Mixer,0", {"cswitch": False}), ("Mixer Reversed,0", {"cswitch": False})],
    "rpi": [("PCM,0", {"pvol": 85, "pswitch": True}), ("Headphone,0", {"pvol": 85, "pswitch": True})],
    "hdmi": [], "other": [],
}

# Regler, die für den Funkbetrieb wichtig sind (oben in der Oberfläche, Rest unter „Alle Regler“)
MAIN = {"cm108": {"Speaker,0", "PCM,0", "Mic,0", "Auto Gain Control,0"},
        "usb": {"Speaker,0", "PCM,0", "Headphone,0", "Mic,0", "Capture,0", "Auto Gain Control,0"},
        "h3codec": {"Line Out,0", "DAC,0", "Mic1,0", "Mic1 Boost,0", "ADC Gain,0", "Line Out Source,0"},
        "rpi": {"PCM,0", "Headphone,0"}, "hdmi": set(), "other": set()}


# ---------------------------------------------------------------- amixer-Ausgabe lesen
_VOL = re.compile(r"(?:(Playback|Capture)\s+)?(-?\d+)\s+\[(\d+)%\](?:\s+\[(-?[\d.]+)dB\])?")
_SW = re.compile(r"(?:(Playback|Capture)\s+)?(?:-?\d+\s+\[\d+%\](?:\s+\[-?[\d.]+dB\])?\s+)?\[(on|off)\]")


def parse_scontents(text: str) -> list[dict]:
    """``amixer scontents`` → [{id, name, index, caps, pvol, cvol, pswitch, cswitch, enum}].

    ``pvol``/``cvol`` = {min, max, value, pct, db} oder None; ``*switch`` = True/False/None; ``enum`` = {items, value} oder None.
    Ein Regler mit nur „volume“ (z. B. „Mic1 Boost“ beim Codec) zählt als ``pvol`` mit ``generic: True``.
    """
    out: list[dict] = []
    cur: dict | None = None
    limits: dict[str, tuple[int, int]] = {}
    for raw in text.splitlines():
        m = re.match(r"Simple mixer control '(.*)',(\d+)\s*$", raw)
        if m:
            cur = {"id": f"{m.group(1)},{m.group(2)}", "name": m.group(1), "index": int(m.group(2)), "caps": [],
                   "pvol": None, "cvol": None, "pswitch": None, "cswitch": None, "enum": None}
            out.append(cur)
            limits = {}
            continue
        if cur is None:
            continue
        line = raw.strip()
        if line.startswith("Capabilities:"):
            cur["caps"] = line.split(":", 1)[1].split()
            continue
        if line.startswith("Limits:"):
            rest = line.split(":", 1)[1]
            for d, lo, hi in re.findall(r"(?:(Playback|Capture)\s+)?(-?\d+)\s*-\s*(-?\d+)", rest):
                limits[d or "Generic"] = (int(lo), int(hi))
            continue
        if line.startswith("Items:"):
            cur["enum"] = {"items": re.findall(r"'([^']*)'", line), "value": ""}
            continue
        if line.startswith("Item0:"):
            v = re.findall(r"'([^']*)'", line)
            if cur["enum"] is not None and v:
                cur["enum"]["value"] = v[0]
            continue
        if ":" not in line or line.endswith("channels:") or re.match(r"(Playback|Capture) channels:", line):
            continue
        if line.startswith(("Playback channels", "Capture channels")):
            continue
        # Kanalzeile: „Mono: Playback 0 [0%] [-23.00dB] [off] Capture 16 [100%] [23.81dB] [on]“ / „Front Left: …“ / „Mono: 4 [57%] [24.00dB]“
        body = line.split(":", 1)[1]
        if not body.strip():
            continue
        caps = cur["caps"]
        for d, val, pct, db in _VOL.findall(body):
            key = {"Playback": "pvol", "Capture": "cvol"}.get(d, "pvol")
            if cur[key] is not None:
                continue
            lo, hi = limits.get(d or "Generic", limits.get("Generic", (0, 100)))
            cur[key] = {"min": lo, "max": hi, "value": int(val), "pct": int(pct), "db": float(db) if db else None,
                        "generic": not d}
        for d, sw in _SW.findall(body):
            if d == "Capture" or (not d and "cswitch" in caps and "pswitch" not in caps):
                key = "cswitch"
            else:
                key = "pswitch"
            if cur[key] is None:
                cur[key] = sw == "on"
    for c in out:   # Lautstärke nur, wenn die Fähigkeit dazu da ist (sonst verwechselt „Capture [on]“ nichts)
        caps = set(c["caps"])
        if c["pvol"] is not None and not caps & {"pvolume", "volume"}:
            c["pvol"] = None
        if c["cvol"] is not None and not caps & {"cvolume"}:
            c["cvol"] = None
        if c["pswitch"] is None and caps & {"pswitch", "switch"}:
            c["pswitch"] = False
        if c["cswitch"] is None and "cswitch" in caps:
            c["cswitch"] = False
    return out


def parse_db_range(txt: str, vol: dict) -> tuple[float, float] | None:
    """TLV aus ``amixer cget``: „dBminmax-min=0.00dB,max=23.81dB“ oder „dBscale-min=-4.50dB,step=1.50dB,mute=0“."""
    m = re.search(r"dB(?:minmax|range)-min=(-?[\d.]+)dB,max=(-?[\d.]+)dB", txt)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"dBscale-min=(-?[\d.]+)dB,step=(-?[\d.]+)dB", txt)
    if m:
        lo, st = float(m.group(1)), float(m.group(2))
        return lo, lo + st * (vol["max"] - vol["min"])
    return None


def _raw(vol: dict, pct: float) -> int:
    pct = max(0.0, min(100.0, float(pct)))
    return int(round(vol["min"] + (vol["max"] - vol["min"]) * pct / 100.0))


def pct_of(vol: dict, raw: int) -> int:
    span = vol["max"] - vol["min"]
    return int(round((raw - vol["min"]) * 100.0 / span)) if span else 0


def describe(c: dict) -> dict:
    """Aktuelle Werte eines Reglers als speicherbarer Zustand."""
    st: dict = {}
    if c.get("pvol"):
        st["pvol"] = pct_of(c["pvol"], c["pvol"]["value"])
    if c.get("cvol"):
        st["cvol"] = pct_of(c["cvol"], c["cvol"]["value"])
    for k in ("pswitch", "cswitch"):
        if c.get(k) is not None:
            st[k] = bool(c[k])
    if c.get("enum"):
        st["enum"] = c["enum"]["value"]
    return st


# ---------------------------------------------------------------- echtes Mischpult (amixer)
class AlsaMixer:
    def __init__(self, card: str) -> None:
        self.card = card

    @staticmethod
    def available() -> bool:
        return bool(shutil.which("amixer"))

    def _run(self, *args: str) -> str:
        if not self.available():
            raise MixerError("amixer fehlt – Paket alsa-utils installieren (System → Berechtigungen → Korrigieren)")
        try:
            r = subprocess.run(["amixer", "-c", self.card, *args], capture_output=True, text=True, timeout=5, env=c_env())
        except subprocess.TimeoutExpired:
            raise MixerError(f"Soundkarte {self.card} antwortet nicht (amixer hängt)") from None
        except OSError as e:
            raise MixerError(f"amixer: {e}") from None
        if r.returncode != 0:
            raise MixerError((r.stderr or r.stdout or "amixer-Fehler").strip().splitlines()[-1][:200])
        return r.stdout

    def controls(self) -> list[dict]:
        return parse_scontents(self._run("scontents"))

    def db_range(self, ctl: dict, key: str) -> tuple[float, float] | None:
        """dB-Bereich eines Reglers aus der TLV-Angabe (``amixer cget``) – für das Einpegeln."""
        suffix = {"cvol": "Capture Volume", "pvol": "Playback Volume"}[key]
        names = [f"{ctl['name']} {suffix}"] + ([f"{ctl['name']} Volume"] if (ctl.get(key) or {}).get("generic") else [])
        for n in names:
            try:
                txt = self._run("cget", f"name={n}")
            except MixerError:
                continue
            return parse_db_range(txt, ctl[key])
        return None

    def set(self, cid: str, values: dict, ctl: dict | None = None) -> dict:
        """Einen Regler stellen. ``values``: pvol/cvol in %, pswitch/cswitch bool, enum Text. Gibt den neuen Regler zurück."""
        ctl = ctl or next((c for c in self.controls() if c["id"] == cid), None)
        if ctl is None:
            raise MixerError(f"Regler „{cid}“ gibt es auf dieser Karte nicht")
        sc = cid
        if values.get("pvol") is not None and ctl.get("pvol"):
            v = str(_raw(ctl["pvol"], values["pvol"]))
            self._run("-q", "sset", sc, v) if ctl["pvol"].get("generic") else self._run("-q", "sset", sc, "playback", v)
        if values.get("cvol") is not None and ctl.get("cvol"):
            self._run("-q", "sset", sc, "capture", str(_raw(ctl["cvol"], values["cvol"])))
        if values.get("pswitch") is not None and ctl.get("pswitch") is not None:
            self._run("-q", "sset", sc, "playback", "unmute" if values["pswitch"] else "mute")
        if values.get("cswitch") is not None and ctl.get("cswitch") is not None:
            self._run("-q", "sset", sc, "cap" if values["cswitch"] else "nocap")
        if values.get("enum") not in (None, "") and ctl.get("enum"):
            if values["enum"] not in ctl["enum"]["items"]:
                raise MixerError(f"„{values['enum']}“ ist für „{ctl['name']}“ nicht möglich")
            self._run("-q", "sset", sc, values["enum"])
        return next((c for c in self.controls() if c["id"] == cid), ctl)


# ---------------------------------------------------------------- Vorführmodus: Karte im Speicher
def _v(lo: int, hi: int, val: int, db_lo: float | None = None, db_hi: float | None = None, generic: bool = False) -> dict:
    span = hi - lo
    pct = int(round((val - lo) * 100 / span)) if span else 0
    db = None if db_lo is None else round(db_lo + (db_hi - db_lo) * (val - lo) / (span or 1), 2)
    return {"min": lo, "max": hi, "value": val, "pct": pct, "db": db, "generic": generic, "_db": (db_lo, db_hi)}


def _c(name: str, caps: list[str], **kw) -> dict:  # noqa: ANN003
    d = {"id": f"{name},0", "name": name, "index": 0, "caps": caps, "pvol": None, "cvol": None, "pswitch": None, "cswitch": None, "enum": None}
    d.update(kw)
    return d


SIM_CARDS = {
    "cm108": lambda: [
        _c("Speaker", ["pvolume", "pswitch", "pswitch-joined"], pvol=_v(0, 151, 106, -28.37, 0.0), pswitch=True),
        _c("Mic", ["pvolume", "pvolume-joined", "cvolume", "cvolume-joined", "pswitch", "pswitch-joined", "cswitch", "cswitch-joined"],
           pvol=_v(0, 127, 87, -23.0, 8.0), cvol=_v(0, 16, 16, 0.0, 23.81), pswitch=True, cswitch=True),
        _c("Auto Gain Control", ["pswitch", "pswitch-joined"], pswitch=True)],
    "h3codec": lambda: [
        _c("ADC Gain", ["cvolume", "cvolume-joined"], cvol=_v(0, 7, 3, -4.5, 6.0)),
        _c("DAC", ["pvolume", "pvolume-joined", "pswitch", "pswitch-joined"], pvol=_v(0, 63, 63, -73.5, 0.0), pswitch=True),
        _c("DAC Reversed", ["pswitch", "pswitch-joined"], pswitch=False),
        _c("Line In", ["pvolume", "pvolume-joined", "pswitch", "pswitch-joined", "cswitch", "cswitch-joined"], pvol=_v(0, 7, 0, -4.5, 6.0), pswitch=False, cswitch=False),
        _c("Line Out", ["pvolume", "pvolume-joined", "pswitch", "pswitch-joined"], pvol=_v(0, 31, 16, -43.5, 0.0), pswitch=False),
        _c("Line Out Source", ["enum"], enum={"items": ["Stereo", "Mono Differential"], "value": "Stereo"}),
        _c("Mic1", ["pvolume", "pvolume-joined", "pswitch", "pswitch-joined", "cswitch", "cswitch-joined"], pvol=_v(0, 7, 3, -4.5, 6.0), pswitch=True, cswitch=False),
        _c("Mic1 Boost", ["volume", "volume-joined"], pvol=_v(0, 7, 4, 0.0, 42.0, True)),
        _c("Mic2", ["pvolume", "pvolume-joined", "pswitch", "pswitch-joined", "cswitch", "cswitch-joined"], pvol=_v(0, 7, 3, -4.5, 6.0), pswitch=False, cswitch=False),
        _c("Mic2 Boost", ["volume", "volume-joined"], pvol=_v(0, 7, 4, 0.0, 42.0, True)),
        _c("Mixer", ["cswitch", "cswitch-joined"], cswitch=False),
        _c("Mixer Reversed", ["cswitch", "cswitch-joined"], cswitch=False)],
}
_SIM_STATE: dict[str, list[dict]] = {}


class SimMixer:
    """Mischpult ohne Hardware – verhält sich wie :class:`AlsaMixer` (gleiche Regler wie die echte Karte)."""

    def __init__(self, card: str, kind: str | None = None) -> None:
        self.card = card
        self.kind = kind or card_kind(card)
        if card not in _SIM_STATE:
            _SIM_STATE[card] = SIM_CARDS.get(self.kind, SIM_CARDS["cm108"])()

    @staticmethod
    def available() -> bool:
        return True

    def controls(self) -> list[dict]:
        return [{k: (dict(v) if isinstance(v, dict) else v) for k, v in c.items()} for c in _clean(_SIM_STATE[self.card])]

    def db_range(self, ctl: dict, key: str) -> tuple[float, float] | None:
        c = next((x for x in _SIM_STATE[self.card] if x["id"] == ctl["id"]), None)
        lo, hi = ((c or {}).get(key) or {}).get("_db", (None, None))
        return None if lo is None else (lo, hi)

    def set(self, cid: str, values: dict, ctl: dict | None = None) -> dict:  # noqa: ARG002
        c = next((x for x in _SIM_STATE[self.card] if x["id"] == cid), None)
        if c is None:
            raise MixerError(f"Regler „{cid}“ gibt es auf dieser Karte nicht")
        for key in ("pvol", "cvol"):
            if values.get(key) is not None and c.get(key):
                v = c[key]
                v["value"] = _raw(v, values[key])
                v["pct"] = pct_of(v, v["value"])
                lo, hi = v.get("_db", (None, None))
                if lo is not None:
                    v["db"] = round(lo + (hi - lo) * (v["value"] - v["min"]) / ((v["max"] - v["min"]) or 1), 2)
        for key in ("pswitch", "cswitch"):
            if values.get(key) is not None and c.get(key) is not None:
                c[key] = bool(values[key])
        if values.get("enum") not in (None, "") and c.get("enum"):
            if values["enum"] not in c["enum"]["items"]:
                raise MixerError(f"„{values['enum']}“ ist für „{c['name']}“ nicht möglich")
            c["enum"]["value"] = values["enum"]
        return _clean([c])[0]


def _clean(ctls: list[dict]) -> list[dict]:
    out = copy.deepcopy(ctls)
    for c in out:
        for k in ("pvol", "cvol"):
            if c.get(k):
                c[k].pop("_db", None)
    return out


def sim_reset() -> None:
    _SIM_STATE.clear()


def open_mixer(card: str, simulate: bool = False):  # noqa: ANN201
    if not card:
        raise MixerError("Keine Soundkarte gewählt („default“ hat kein eigenes Mischpult) – bitte die Karte auswählen")
    return SimMixer(card) if simulate else AlsaMixer(card)


# ---------------------------------------------------------------- Anwenden (Start, Empfehlung)
def apply_values(mixer, wanted: list[tuple[str, dict]]) -> list[str]:  # noqa: ANN001
    """Liste (Regler, Werte) anwenden – fehlende Regler überspringen. Rückgabe: kurze Meldungen."""
    ctls = {c["id"]: c for c in mixer.controls()}
    done = []
    for cid, vals in wanted:
        c = ctls.get(cid)
        if c is None:
            continue
        try:
            mixer.set(cid, vals, c)
        except MixerError:
            continue
        parts = []
        if vals.get("pvol") is not None and c.get("pvol"):
            parts.append(f"{vals['pvol']} %")
        if vals.get("cvol") is not None and c.get("cvol"):
            parts.append(f"Aufnahme {vals['cvol']} %")
        if vals.get("pswitch") is not None and c.get("pswitch") is not None:
            parts.append("an" if vals["pswitch"] else "aus")
        if vals.get("cswitch") is not None and c.get("cswitch") is not None:
            parts.append("nimmt auf" if vals["cswitch"] else "nimmt nicht auf")
        if vals.get("enum") and c.get("enum"):
            parts.append(vals["enum"])
        done.append(f"{c['name']} {' · '.join(parts)}".strip())
    return done


def apply_saved(card: str, saved: dict, simulate: bool = False) -> list[str]:
    """Gespeicherte Regler einer Karte beim Start wieder setzen."""
    state = (saved or {}).get(card) or {}
    if not state:
        return []
    return apply_values(open_mixer(card, simulate), [(cid, {k: v for k, v in vals.items() if k in FIELDS}) for cid, vals in state.items()])


def ensure_capture(mixer, kind: str) -> list[str]:  # noqa: ANN001
    """Mindestens eine Aufnahmequelle muss an sein. Beim Codec des H2+/H3 (sun4i-codec) bricht ``arecord`` sonst nach 2 s mit
    „pcm_read: Eingabe-/Ausgabefehler“ ab – ohne aktive Quelle läuft der ADC nicht (1.7.5, Orange Pi Zero). Ist keine an,
    wird der Aufnahme-Schalter für das Funkgerät eingeschaltet (Codec: Mic1, CM108: Mic)."""
    ctls = mixer.controls()
    if any(c.get("cswitch") for c in ctls):
        return []
    sw = capture_switch(ctls, kind)
    if sw is None:
        return []
    mixer.set(sw["id"], {"cswitch": True}, sw)
    return [f"{sw['name']} nimmt auf (keine Aufnahmequelle war an)"]


# Brummschutz (1.10.0): Wege, die beim Senden Brummen bzw. den eigenen Empfang auf den Sender legen. Beim Codec des
# Orange Pi gehen Mic1/Mic2/Line In sonst – mit „Mic1 Boost“ bis +42 dB verstärkt – direkt auf LINEOUT und damit an den
# Mikrofon-Eingang des SA818: das Brummen der Masse und der NF-Ausgang des Moduls werden mitgesendet. Bei der CM108 ist
# es „Mic“ als Wiedergabe (Mithören), dazu ihre AGC. Gilt bei JEDEM Öffnen der Karte, auch über gespeicherte Regler.
HUM_GUARD: dict[str, list[tuple[str, dict]]] = {
    "h3codec": [("Mic1,0", {"pswitch": False, "pvol": 0}), ("Mic2,0", {"pswitch": False, "pvol": 0, "cswitch": False}),
                ("Line In,0", {"pswitch": False, "pvol": 0}), ("Mixer,0", {"cswitch": False}),
                ("Mixer Reversed,0", {"cswitch": False}), ("DAC Reversed,0", {"pswitch": False})],
    "cm108": [("Mic,0", {"pswitch": False, "pvol": 0}), ("Auto Gain Control,0", {"pswitch": False})],
    "usb": [("Mic,0", {"pswitch": False, "pvol": 0}), ("Auto Gain Control,0", {"pswitch": False})],
}


def hum_guard(mixer, kind: str) -> list[str]:  # noqa: ANN001
    """Brummschutz anwenden: nur Regler, die wirklich falsch stehen, werden umgestellt. Rückgabe: Meldungen."""
    ctls = {c["id"]: c for c in mixer.controls()}
    done = []
    for cid, vals in HUM_GUARD.get(kind, []):
        c = ctls.get(cid)
        if c is None:
            continue
        need = {}
        for k, v in vals.items():
            if k in ("pswitch", "cswitch") and c.get(k) is not None and bool(c[k]) != v:
                need[k] = v
            elif k == "pvol" and c.get("pvol") and not c["pvol"].get("generic") and c["pvol"].get("value", 0) > c["pvol"].get("min", 0):
                need[k] = v
        if not need:
            continue
        try:
            mixer.set(cid, need, c)
        except MixerError:
            continue
        what = "Aufnahme aus" if set(need) == {"cswitch"} else "Mithören aus"
        if cid.startswith("Auto Gain"):
            what = "aus"
        done.append(f"{c['name']} {what} (Brummschutz)")
    return done


def recommended(kind: str) -> list[tuple[str, dict]]:
    return [(cid, dict(v)) for cid, v in RECOMMENDED.get(kind, [])]


def capture_main(ctls: list[dict], kind: str) -> dict | None:
    """Der Regler, mit dem man die Aufnahme einpegelt (CM108: Mic, Codec: ADC Gain, sonst der erste mit Aufnahme-Lautstärke)."""
    pref = {"cm108": ["Mic,0", "Capture,0"], "usb": ["Mic,0", "Capture,0"], "h3codec": ["ADC Gain,0", "Mic1 Boost,0"]}.get(kind, [])
    by = {c["id"]: c for c in ctls}
    for cid in pref:
        c = by.get(cid)
        if c and (c.get("cvol") or c.get("pvol")):
            return c
    return next((c for c in ctls if c.get("cvol")), None)


def warnings(kind: str, ctls: list[dict]) -> list[str]:
    """Typische Fehleinstellungen, die im Funkbetrieb Ärger machen."""
    by = {c["id"]: c for c in ctls}
    w = []

    def on(cid: str, key: str) -> bool | None:
        c = by.get(cid)
        return None if c is None else c.get(key)
    if kind in ("cm108", "usb"):
        mic = by.get("Mic,0")
        if mic and mic.get("pswitch") and (mic.get("pvol") or {}).get("value", 0) > (mic.get("pvol") or {}).get("min", 0):
            w.append("„Mic“ als Wiedergabe (Mithören) ist an – der Empfang läuft direkt wieder zum Funkgerät. Ausschalten oder auf 0 stellen.")
        if on("Mic,0", "cswitch") is False:
            w.append("„Mic“ nimmt nicht auf – es kommt kein Ton vom Funkgerät.")
        if on("Auto Gain Control,0", "pswitch"):
            w.append("Die automatische Verstärkung (AGC) der Karte ist an – sie pumpt bei Rauschen. Besser aus, das Gateway regelt selbst.")
        if on("Speaker,0", "pswitch") is False:
            w.append("„Speaker“ ist stumm – es kommt kein Ton zum Funkgerät.")
    if kind == "h3codec":
        if on("Mic1,0", "pswitch"):
            w.append("„Mic1“ als Wiedergabe ist an – der Empfang läuft direkt auf LINEOUT zurück zum Funkgerät. Ausschalten.")
        for cid in ("Mic2,0", "Line In,0"):
            if on(cid, "pswitch"):
                w.append(f"„{cid[:-2]}“ als Wiedergabe ist an – der unbeschaltete Eingang legt Brummen auf LINEOUT und damit auf den Sender. Ausschalten.")
        if on("Mic1,0", "cswitch") is False:
            w.append("„Mic1“ nimmt nicht auf – es kommt kein Ton vom Funkgerät (MIC1).")
        if on("Line Out,0", "pswitch") is False:
            w.append("„Line Out“ ist stumm – es kommt kein Ton zum Funkgerät (LINEOUT).")
        if on("DAC,0", "pswitch") is False:
            w.append("„DAC“ ist stumm – es kommt kein Ton zum Funkgerät.")
    return w


def capture_switch(ctls: list[dict], kind: str) -> dict | None:
    """Der Aufnahme-Schalter für den Ton vom Funkgerät – im Mischpult der REC-Knopf unter dem Eingangs-Fader
    (CM108: Mic, Codec: Mic1, sonst der Aufnahme-Regler selbst oder der erste mit Aufnahme-Schalter)."""
    pref = {"cm108": ["Mic,0", "Capture,0"], "usb": ["Mic,0", "Capture,0"], "h3codec": ["Mic1,0", "Line In,0"]}.get(kind, [])
    by = {c["id"]: c for c in ctls}
    for cid in pref:
        c = by.get(cid)
        if c and c.get("cswitch") is not None:
            return c
    cap = capture_main(ctls, kind)
    if cap and cap.get("cswitch") is not None:
        return cap
    return next((c for c in ctls if c.get("cswitch") is not None and (c.get("cvol") or c.get("pvol"))), None)


def playback_main(ctls: list[dict], kind: str) -> dict | None:
    """Der Regler für die Lautstärke zum Funkgerät (CM108: Speaker, Codec: Line Out, Raspberry Pi: PCM)."""
    pref = {"cm108": ["Speaker,0", "PCM,0"], "usb": ["Speaker,0", "PCM,0", "Headphone,0"], "h3codec": ["Line Out,0", "DAC,0"],
            "rpi": ["PCM,0", "Headphone,0"]}.get(kind, ["Master,0", "PCM,0", "Speaker,0"])
    by = {c["id"]: c for c in ctls}
    for cid in pref:
        c = by.get(cid)
        if c and c.get("pvol") and not c["pvol"].get("generic"):
            return c
    return next((c for c in ctls if c.get("pvol") and not c["pvol"].get("generic") and not c.get("cvol")), None)
