"""SA818 / SA868 / DRA818 – Funkmodul direkt über die serielle Schnittstelle (UART, 9600 Baud) einstellen.

Befehle (Datenblatt NiceRF SA818, wie im Python-Werkzeug „sa818“ von W6IPA, das N8 Gateway als Vorlage nutzt):

    AT+DMOCONNECT                                → +DMOCONNECT:0             Verbindung prüfen
    AT+DMOSETGROUP=BW,TXF,RXF,TXT,SQ,RXT         → +DMOSETGROUP:0            Kanal (BW 0 = 12,5 kHz, 1 = 25 kHz)
    AT+SETFILTER=PRE,HPF,LPF                     → +DMOSETFILTER:0           Filter (jede Stufe 0 = an, 1 = aus)
    AT+DMOSETVOLUME=1…8                          → +DMOSETVOLUME:0           Lautstärke am Audio-Ausgang
    AT+SETTAIL=0|1                               → +DMOSETTAIL:0             CTCSS-Schwanzton unterdrücken
    AT+RSSI?                                     → RSSI=nnn                  Empfangsfeldstärke
    AT+VERSION                                   → +VERSION:SA818_V4.2

SA868S (Firmware meldet z. B. „SA868S_V1.0“, Datenblatt NiceRF SA868S V1.7) – Unterschiede zum SA818:

    AT+DMOSETGROUP=PWR,TXF,RXF,TXT,SQ,RXT        erstes Feld = Sendeleistung (0 = hoch ≈ 2 W, 1 = niedrig), nur 12,5 kHz
    AT+SETFILTER=PRE,HPF,LPF                     jede Stufe 0 = an, 1 = aus
    S+455.2250                                   → S=0 (Signal da) / S=1 (frei)  Kanal abhören (nicht mit Squelch 0)
    AT+RSSI?                                     → RSSI:XXX
    AT+SETTAIL, AT+VERSION, AT+DMOREADGROUP stehen nicht im SA868S-Datenblatt – werden versucht, Fehler stören nicht.

Töne: „0000“ = keiner, CTCSS „0001“…„0038“ (Index in ``CTCSS``), DCS z. B. „023N“ (normal) oder „023I“ (invertiert).
PTT, Squelch (SQ), H/L und PD sind Pins am Modul – sie hängen am GPIO-Header oder an der CM108-Soundkarte
(``radio/control.py``), nicht an der seriellen Schnittstelle.
"""
from __future__ import annotations

import re
import threading
import time

CTCSS = ("", "67.0", "71.9", "74.4", "77.0", "79.7", "82.5", "85.4", "88.5", "91.5", "94.8", "97.4", "100.0", "103.5",
         "107.2", "110.9", "114.8", "118.8", "123.0", "127.3", "131.8", "136.5", "141.3", "146.2", "151.4", "156.7",
         "162.2", "167.9", "173.8", "179.9", "186.2", "192.8", "203.5", "210.7", "218.1", "225.7", "233.6", "241.8", "250.3")
DCS_CODES = ("023", "025", "026", "031", "032", "036", "043", "047", "051", "053", "054", "065", "071", "072", "073", "074",
             "114", "115", "116", "125", "131", "132", "134", "143", "152", "155", "156", "162", "165", "172", "174", "205",
             "223", "226", "243", "244", "245", "251", "261", "263", "265", "271", "306", "311", "315", "331", "343", "346",
             "351", "364", "365", "371", "411", "412", "413", "423", "431", "432", "445", "464", "465", "466", "503", "506",
             "516", "532", "546", "565", "606", "612", "624", "627", "631", "632", "654", "662", "664", "703", "712", "723",
             "731", "732", "734", "743", "754")
MODELS = {"SA818-V": (134.0, 174.0), "SA818-U": (400.0, 480.0), "SA868-V": (134.0, 174.0), "SA868-U": (400.0, 480.0)}
BAND_OF = {"SA818-V": "2m", "SA868-V": "2m", "SA818-U": "70cm", "SA868-U": "70cm"}

# Lizenzfreier Betrieb (Standard): feste Kanäle, 12,5 kHz, kleine Leistung – Frequenz ist nicht frei wählbar.
FREENET = [(i + 1, f) for i, f in enumerate(("149.02500", "149.03750", "149.05000", "149.08750", "149.10000", "149.11250"))]
PMR446 = [(i + 1, f"{446.00625 + i * 0.0125:.5f}") for i in range(16)]
CHANNEL_LISTS = {
    "2m": {"id": "freenet", "title": "Freenet 2 m (6 Kanäle)", "channels": FREENET, "model": "SA818-V"},
    "70cm": {"id": "pmr446", "title": "PMR446 70 cm (16 Kanäle)", "channels": PMR446, "model": "SA818-U"},
}
# Amateurfunk (AFU-Modus): Frequenz frei per Regler oder Eingabe – innerhalb der Bänder, Schritt 12,5 kHz
AFU_RANGES = {"2m": (144.0, 146.0), "70cm": (430.0, 440.0)}


class Sa818Error(Exception):
    """Meldung für den Admin."""


SA868S_DATASHEET = "Datenblatt NiceRF SA868S V1.7"
SA818_SOURCE = "Datenblatt NiceRF SA818"


def family(version: str) -> str:
    """Modulfamilie aus der Firmware-Kennung: „SA868S_V1.0“ → sa868s, sonst sa818 (SA818, SA818S, SA868, DRA818)."""
    v = str(version or "").strip().upper().replace("-", "").replace(" ", "")
    return "sa868s" if v.startswith("SA868S") else "sa818"


def capabilities(version: str) -> dict:
    """Was das Modul laut Datenblatt kann – abhängig von der ausgelesenen Firmware. ``features`` ist die Liste für die
    Oberfläche; ``tested`` = an echter Hardware bestätigt (bisher bei keiner SA868S-Zusatzfunktion)."""
    fam = family(version)
    if fam == "sa868s":
        return {
            "family": "sa868s", "label": "SA868S", "version": version or "",
            "power": True,            # erstes Feld von DMOSETGROUP = Sendeleistung
            "bandwidth_25": False,    # nur 12,5 kHz
            "filter_zero_on": True,   # SETFILTER: 0 = an
            "scan": True,             # S+Frequenz
            "settail": "unbekannt",   # nicht im Datenblatt
            "features": [
                {"id": "power", "title": "Sendeleistung hoch (≈ 2 W, 31–33 dBm) / niedrig (24–26 dBm) per AT-Befehl",
                 "source": SA868S_DATASHEET, "tested": False},
                {"id": "bandwidth", "title": "Kanalbreite fest 12,5 kHz (kein 25-kHz-Betrieb)", "source": SA868S_DATASHEET, "tested": False},
                {"id": "filter", "title": "Filter Pre-/De-Emphasis, Hochpass, Tiefpass (0 = an, 1 = aus)", "source": SA868S_DATASHEET, "tested": False},
                {"id": "scan", "title": "Kanal abhören (S+Frequenz → belegt/frei)", "source": SA868S_DATASHEET, "tested": False},
                {"id": "rssi", "title": "Signalstärke RSSI (AT+RSSI?)", "source": SA868S_DATASHEET, "tested": False},
                {"id": "volume", "title": "Lautstärke 1–8, Squelch 0–8, 38 CTCSS, DCS normal/invertiert", "source": SA868S_DATASHEET, "tested": False},
                {"id": "tail", "title": "Schwanzton (AT+SETTAIL) – nicht im Datenblatt, wird nur versucht", "source": "", "tested": False},
            ],
        }
    return {"family": "sa818", "label": "SA818", "version": version or "", "power": False, "bandwidth_25": True,
            "filter_zero_on": False, "scan": False, "settail": "ja", "features": []}


# S-Meter (IARU Region 1, über 30 MHz): S9 = −93 dBm an 50 Ω, 6 dB je S-Stufe → S1 = −141 dBm.
# Die Umrechnung RSSI → dBm steht in KEINEM Datenblatt (SA818/SA868S: nur „größer = stärker“). Darum frei einstellbar:
# dBm = Nullpunkt + RSSI × Steigung. Vorgabe: Steigung 1 dB je Schritt, Nullpunkt so, dass ein ruhiger Kanal
# (Daniels SA868S: RSSI ≈ 47) etwa S0 zeigt. Ungeprüft – mit Messsender oder bekanntem Signal kalibrieren.
S9_DBM = -93.0
S_STEP_DB = 6.0
S0_DBM = S9_DBM - 9 * S_STEP_DB - S_STEP_DB      # −153 dBm: unter S1
RSSI_DBM_OFFSET = -200.0
RSSI_DBM_SLOPE = 1.0


def rssi_dbm(rssi: int | None, offset: float = RSSI_DBM_OFFSET, slope: float = RSSI_DBM_SLOPE) -> float | None:
    if rssi is None:
        return None
    return round(float(offset) + float(rssi) * float(slope), 1)


def s_meter(rssi: int | None, offset: float = RSSI_DBM_OFFSET, slope: float = RSSI_DBM_SLOPE) -> dict | None:
    """RSSI des Moduls → {"dbm", "s" (0…9), "over" (dB über S9), "label" „S7“ / „S9+20“, "frac" 0…1 für Balken}."""
    dbm = rssi_dbm(rssi, offset, slope)
    if dbm is None:
        return None
    s = (dbm - S9_DBM) / S_STEP_DB + 9
    if dbm > S9_DBM:
        over = int(round(dbm - S9_DBM))
        label = f"S9+{over}" if over >= 1 else "S9"
        lvl = 9
    else:
        over = 0
        lvl = max(0, min(9, int(s + 0.5)))
        label = f"S{lvl}"
    frac = max(0.0, min(1.0, (dbm - (S9_DBM - 9 * S_STEP_DB)) / (9 * S_STEP_DB + 60)))   # S0 … S9+60
    return {"dbm": dbm, "s": lvl, "over": over, "label": label, "frac": round(frac, 3)}


def zero_offset(rssi: int, slope: float = RSSI_DBM_SLOPE) -> float:
    """Nullpunkt so wählen, dass der jetzige RSSI-Wert (Kanal ohne Signal) knapp unter S1 liegt (S0)."""
    return round(S0_DBM + S_STEP_DB / 2 - float(rssi) * float(slope), 1)


def caps_of(c: dict, caps: dict | None = None) -> dict:
    return caps if caps is not None else capabilities(c.get("firmware") or "")


def tx_power_high(c: dict) -> bool:
    """Hohe Leistung nur im AFU-Modus und nur, wenn ausdrücklich gewählt – lizenzfrei immer niedrig."""
    return (c.get("op") or "free") == "afu" and str(c.get("tx_power") or "low") == "high"


def first_field(c: dict, caps: dict) -> int:
    """Erstes Feld von AT+DMOSETGROUP: SA818 = Kanalbreite (0/1), SA868S = Sendeleistung (0 = hoch, 1 = niedrig)."""
    if caps.get("power"):
        return 0 if tx_power_high(c) else 1
    return 1 if int(c.get("bandwidth", 0)) else 0


def tone_code(kind: str, value: str) -> str:
    """('ctcss', '88.5') → '0008' · ('dcs', '023N') → '023N' · ('none', …) → '0000'."""
    kind = (kind or "none").lower()
    v = str(value or "").strip().upper().replace(",", ".")
    if kind == "ctcss":
        try:
            v = f"{float(v):.1f}"
        except ValueError:
            raise Sa818Error(f"CTCSS „{value}“ ist keine Zahl") from None
        if v not in CTCSS[1:]:
            raise Sa818Error(f"CTCSS {v} Hz gibt es beim SA818 nicht (67.0 … 250.3)")
        return f"{CTCSS.index(v):04d}"
    if kind == "dcs":
        m = re.fullmatch(r"D?(\d{3})([NI]?)", v)
        if not m or m.group(1) not in DCS_CODES:
            raise Sa818Error(f"DCS „{value}“ ist ungültig (z. B. 023N oder 023I)")
        return m.group(1) + (m.group(2) or "N")
    return "0000"


def tone_label(kind: str, value: str) -> str:
    """Für das FRN-Band (BC): „CTC88.5“, „DSC023“ (so schreibt FRN DCS) oder „“ (ohne Ton)."""
    kind = (kind or "none").lower()
    if kind == "ctcss":
        try:
            return f"CTC{float(str(value).replace(',', '.')):.1f}"
        except ValueError:
            return ""
    if kind == "dcs":
        m = re.search(r"\d{3}", str(value))
        return f"DSC{m.group(0)}" if m else ""
    return ""


def check_freq(f: str, model: str) -> str:
    try:
        v = float(str(f).replace(",", "."))
    except ValueError:
        raise Sa818Error(f"Frequenz „{f}“ ist keine Zahl (MHz, z. B. 446.00625)") from None
    lo, hi = MODELS.get(model, (134.0, 480.0))
    if not lo <= v <= hi:
        raise Sa818Error(f"{v:.4f} MHz liegt außerhalb des Bereichs des {model} ({lo:.0f}–{hi:.0f} MHz)")
    return f"{v:.4f}"


def band_of(c: dict) -> str:
    return c.get("band") or BAND_OF.get(c.get("model", "SA818-U"), "70cm")


def effective(c: dict) -> dict:
    """Die Werte, die wirklich ins Modul gehen: im lizenzfreien Betrieb Frequenz aus der Kanalliste, 12,5 kHz, RX = TX."""
    out = dict(c)
    band = band_of(c)
    model = c.get("model") or CHANNEL_LISTS[band]["model"]
    if BAND_OF.get(model) != band:                 # Band gewählt, Modell passt nicht (z. B. Vorgabe SA818-U bei 2 m)
        model = model[:-1] + ("V" if band == "2m" else "U") if model[:-1] in ("SA818-", "SA868-") else CHANNEL_LISTS[band]["model"]
    out["model"] = model
    if (c.get("op") or "free") == "free":
        chans = dict(CHANNEL_LISTS[band]["channels"])
        ch = int(c.get("channel", 1) or 1)
        if ch not in chans:
            ch = 1
        out.update(channel=ch, tx_freq=chans[ch], rx_freq=chans[ch], bandwidth=0)
    return out


def check_afu(c: dict) -> None:
    if (c.get("op") or "free") != "afu":
        return
    lo, hi = AFU_RANGES[band_of(c)]
    for k in ("tx_freq", "rx_freq"):
        v = c.get(k) or c.get("tx_freq")
        try:
            f = float(str(v).replace(",", "."))
        except ValueError:
            raise Sa818Error(f"Frequenz „{v}“ ist keine Zahl") from None
        if not lo <= f <= hi:
            raise Sa818Error(f"{f:.4f} MHz liegt nicht im Amateurfunkband {band_of(c)} ({lo:.0f}–{hi:.0f} MHz)")


def group_values(c: dict, caps: dict | None = None) -> tuple:
    """(BW bzw. Leistung, TX, RX, TX-Ton, SQ, RX-Ton) – so, wie es das Modul zurückmeldet (zum Vergleich beim Start)."""
    caps = caps_of(c, caps)
    c = effective(c)
    model = c.get("model", "SA818-U")
    return (first_field(c, caps), check_freq(c.get("tx_freq", ""), model),
            check_freq(c.get("rx_freq", "") or c.get("tx_freq", ""), model), tone_code(c.get("tx_tone_type"), c.get("tx_tone")),
            int(c.get("squelch", 4)), tone_code(c.get("rx_tone_type"), c.get("rx_tone")))


def same_group(have: tuple | None, want: tuple, skip_first: bool = False) -> bool:
    """Rückmeldung des Moduls mit dem Soll vergleichen. Frequenzen mit Toleranz: das Modul rastet auf 6,25/12,5 kHz und
    meldet z. B. 446.00625 je nach Firmware als 446.0062 oder 446.0063 (446.06875 → 446.0687 oder 446.0688).
    ``skip_first``: SA868S – das erste Feld (Leistung) meldet das Modul nicht verlässlich zurück (AT+DMOREADGROUP steht
    nicht im Datenblatt; Daniels SA868S_V1.0 meldet nach dem Schreiben von „1“ = niedrig trotzdem „0“)."""
    if have is None or len(have) != len(want):
        return False
    for i, (a, b) in enumerate(zip(have, want)):
        if i == 0 and skip_first:
            continue
        if i in (1, 2):
            try:
                if abs(float(a) - float(b)) > 0.0007:
                    return False
            except (TypeError, ValueError):
                return False
        elif str(a) != str(b):
            return False
    return True


def group_command(c: dict, caps: dict | None = None) -> str:
    """AT+DMOSETGROUP aus den Einstellungen (``sa818``) – erstes Feld je nach Firmware (siehe ``first_field``)."""
    caps = caps_of(c, caps)
    c = effective(c)
    check_afu(c)
    model = c.get("model", "SA818-U")
    tx = check_freq(c.get("tx_freq", ""), model)
    rx = check_freq(c.get("rx_freq", "") or c.get("tx_freq", ""), model)
    sq = int(c.get("squelch", 4))
    if not 0 <= sq <= 8:
        raise Sa818Error("Squelch muss zwischen 0 (offen) und 8 liegen")
    bw = first_field(c, caps)
    return (f"AT+DMOSETGROUP={bw},{tx},{rx},{tone_code(c.get('tx_tone_type'), c.get('tx_tone'))},{sq},"
            f"{tone_code(c.get('rx_tone_type'), c.get('rx_tone'))}")


def filter_command(c: dict, caps: dict | None = None) -> str:
    """Filter-Befehl. SA818 wie SA868S: jede Stufe 0 = an, 1 = aus (Datenblatt NiceRF; Werkzeug „sa818“ von W6IPA:
    ``_rx = {0: 'enabled', 1: 'disabled'}``). Bis 1.9.1 schickte das Gateway beim SA818 Hoch-/Tiefpass verkehrt herum
    (1 = an) – der Hochpass war damit AUS: CTCSS und Brummen unter 300 Hz liefen ungefiltert durch (1.10.0)."""
    caps_of(c, caps)
    return "AT+SETFILTER=" + ",".join(str(int(not c.get(k, True))) for k in ("emphasis", "highpass", "lowpass"))


def describe_first(c: dict, caps: dict) -> str:
    e = effective(c)
    if caps.get("power"):
        hi = tx_power_high(e)
        return "Leistung " + ("hoch (≈ 2 W)" if hi else "niedrig") + ("" if (e.get("op") or "free") == "afu" else " (lizenzfrei fest)")
    return ("25" if int(e.get("bandwidth", 0)) else "12,5") + " kHz"


class Sa818:
    """Eine Verbindung zum Modul. Alle Aufrufe blockieren kurz (Thread) – vom Gateway über ``asyncio.to_thread``."""

    def __init__(self, port: str, baud: int = 9600, timeout: float = 1.5, serial_factory=None) -> None:  # noqa: ANN001
        self.port, self.baud, self.timeout = port, int(baud or 9600), timeout
        self.lock = threading.Lock()
        self._factory = serial_factory
        self.ser = None
        self.version = ""
        self.log: list[str] = []

    def caps(self, c: dict | None = None) -> dict:
        """Fähigkeiten nach der gerade gelesenen Firmware, sonst nach der zuletzt gespeicherten."""
        return capabilities(self.version or (c or {}).get("firmware") or "")

    def open(self) -> None:
        if self.ser is not None:
            return
        try:
            if self._factory is not None:
                self.ser = self._factory(self.port, self.baud, self.timeout)
            else:
                import serial  # pyserial
                self.ser = serial.Serial(self.port, self.baud, timeout=self.timeout, write_timeout=self.timeout)
        except Exception as e:  # noqa: BLE001
            raise Sa818Error(f"{self.port} lässt sich nicht öffnen: {e} – UART freigeschaltet und Benutzer in der Gruppe "
                             "„dialout“? (System → Berechtigungen)") from None

    def close(self) -> None:
        if self.ser is not None:
            try:
                self.ser.close()
            except Exception:  # noqa: BLE001
                pass
        self.ser = None

    def cmd(self, line: str, expect: str | None = None) -> str:
        """Befehl senden, eine Antwortzeile lesen. ``expect`` = Anfang der Antwort, sonst Fehler."""
        with self.lock:
            self.open()
            try:
                self.ser.reset_input_buffer()
                self.ser.write((line + "\r\n").encode("ascii"))
                ans = b""
                end = time.time() + self.timeout
                while time.time() < end:
                    ans += self.ser.readline()
                    if ans.strip():
                        break
            except Exception as e:  # noqa: BLE001
                self.close()
                raise Sa818Error(f"{self.port}: {e}") from None
        txt = ans.decode("ascii", errors="replace").strip()
        self.log = (self.log + [f"> {line}", f"< {txt or '(keine Antwort)'}"])[-40:]
        if expect is not None and not txt.startswith(expect):
            raise Sa818Error(f"SA818 antwortet auf „{line.split('=')[0]}“ mit „{txt or 'nichts'}“ – Baudrate, Verkabelung "
                             "(TX↔RX gekreuzt) und Stromversorgung prüfen")
        return txt

    def connect(self) -> str:
        for _ in range(3):                         # nach dem Einschalten braucht das Modul einen Moment
            try:
                self.cmd("AT+DMOCONNECT", "+DMOCONNECT:0")
                break
            except Sa818Error:
                time.sleep(0.4)
        else:
            self.cmd("AT+DMOCONNECT", "+DMOCONNECT:0")
        try:
            v = self.cmd("AT+VERSION")
            self.version = v.split(":", 1)[-1].strip() if v else ""
        except Sa818Error:
            self.version = ""
        return self.version

    def read_group(self) -> tuple | None:
        """AT+DMOREADGROUP (Firmware ab V4) → dieselbe Form wie ``group_values`` oder None, wenn das Modul es nicht kann."""
        try:
            t = self.cmd("AT+DMOREADGROUP")
        except Sa818Error:
            return None
        m = re.match(r"\+DMOREADGROUP:(\d),([\d.]+),([\d.]+),(\w{4}),(\d),(\w{4})", t)
        if not m:
            return None
        bw, tx, rx, txt, sq, rxt = m.groups()
        return (int(bw), f"{float(tx):.4f}", f"{float(rx):.4f}", txt.upper(), int(sq), rxt.upper())

    def verify(self, c: dict) -> dict:
        """Beim Start: Modul fragen, ob es richtig eingestellt ist – nur bei Abweichung (oder ohne Rücklesen) neu schreiben."""
        ver = self.connect()
        caps = self.caps(c)
        want = group_values(c, caps)
        have = self.read_group()
        skip = bool(caps.get("power"))
        if same_group(have, want, skip):
            lines = [f"Modul: {ver or 'SA818'}",
                     f"Konfiguration geprüft – stimmt (TX {want[1]} / RX {want[2]} MHz, Squelch {want[4]}, {describe_first(c, caps)})"]
            if skip:                                # Leistung nicht rücklesbar → Gruppe mit der richtigen Leistung setzen
                self.cmd(group_command(c, caps), "+DMOSETGROUP:0")
                lines.append("Leistung meldet das SA868S nicht zurück – Kanal mit " + describe_first(c, caps) + " neu gesetzt")
            vol = max(1, min(8, int(c.get("volume", 6))))
            self.cmd(f"AT+DMOSETVOLUME={vol}", "+DMOSETVOLUME:0")          # Lautstärke/Filter kann man nicht zurücklesen
            self.cmd(filter_command(c, caps), "+DMOSETFILTER:0")
            return {"ok": True, "changed": False, "version": ver, "family": caps["family"], "lines": lines}
        lines = self.program(c, connected=True)
        after = self.read_group()
        if have is None:
            lines.append("Das Modul kann seine Einstellung nicht zurückmelden – neu geschrieben")
        elif after is not None and not same_group(after, want, skip):
            raise Sa818Error(f"Modul meldet nach dem Schreiben {after}, erwartet {want}")
        else:
            lines.append(f"Abweichung korrigiert (vorher TX {have[1]} / RX {have[2]} MHz, Squelch {have[4]})")
        return {"ok": True, "changed": True, "version": ver, "family": caps["family"], "lines": lines}

    def program(self, c: dict, connected: bool = False) -> list[str]:
        """Kanal, Filter, Lautstärke und Schwanzton schreiben. Rückgabe: Protokollzeilen."""
        c = effective(c)
        out = [f"Modul: {self.version if connected else self.connect() or 'SA818'}"]
        caps = self.caps(c)
        self.cmd(group_command(c, caps), "+DMOSETGROUP:0")
        out.append(f"Kanal: TX {check_freq(c['tx_freq'], c.get('model', 'SA818-U'))} / RX "
                   f"{check_freq(c.get('rx_freq') or c['tx_freq'], c.get('model', 'SA818-U'))} MHz, "
                   f"{describe_first(c, caps)}{', 12,5 kHz' if caps.get('power') else ''}, Squelch {c.get('squelch', 4)}")
        self.cmd(filter_command(c, caps), "+DMOSETFILTER:0")
        out.append("Filter: " + ", ".join(n for n, k in (("Emphasis", "emphasis"), ("Hochpass", "highpass"), ("Tiefpass", "lowpass"))
                                          if c.get(k, True)) or "Filter: alle aus")
        vol = max(1, min(8, int(c.get("volume", 6))))
        self.cmd(f"AT+DMOSETVOLUME={vol}", "+DMOSETVOLUME:0")
        out.append(f"Lautstärke: {vol}/8")
        if (c.get("tx_tone_type") or "none") != "none" or (c.get("rx_tone_type") or "none") != "none":
            try:
                self.cmd(f"AT+SETTAIL={1 if c.get('close_tail', True) else 0}", "+DMOSETTAIL:0")
                out.append("Schwanzton: " + ("unterdrückt" if c.get("close_tail", True) else "an"))
            except Sa818Error as e:            # ältere Firmware (und laut Datenblatt auch SA868S) kennt SETTAIL nicht
                out.append(f"Schwanzton: nicht gesetzt ({e})")
        return out

    def listen(self, freq: str) -> bool | None:
        """SA868S: „S+Frequenz“ – True = Signal auf dem Kanal, False = frei, None = keine verwertbare Antwort."""
        try:
            t = self.cmd(f"S+{float(str(freq).replace(',', '.')):.4f}")
        except (Sa818Error, ValueError):
            return None
        m = re.search(r"S\s*=\s*([01])", t)
        return None if not m else m.group(1) == "0"

    def channel_scan(self, c: dict, freqs: list[tuple] | None = None) -> dict:
        """Kanäle nacheinander abhören (SA868S, S+). Danach die eigene Einstellung wieder schreiben – das Datenblatt sagt
        nicht, ob S+ die eingestellte Frequenz verändert. Squelch 0 geht laut Datenblatt nicht."""
        self.connect()
        caps = self.caps(c)
        if not caps.get("scan"):
            raise Sa818Error(f"Kanal abhören gibt es laut Datenblatt nur beim SA868S (Firmware: {self.version or '?'})")
        if int(c.get("squelch", 4)) == 0:
            raise Sa818Error("Mit Squelch 0 (offen) kann das Modul nicht abhören – Squelch 1–8 einstellen")
        if freqs is None:
            e = effective(c)
            freqs = list(CHANNEL_LISTS[band_of(e)]["channels"]) if (e.get("op") or "free") == "free" else [("TX", e["tx_freq"])]
        res = []
        for ch, f in freqs:
            busy = self.listen(f)
            res.append({"channel": ch, "freq": f, "busy": busy})
        restored = True
        try:
            self.cmd(group_command(c, caps), "+DMOSETGROUP:0")
        except Sa818Error:
            restored = False
        return {"ok": True, "version": self.version, "results": res, "restored": restored}

    def rssi(self) -> int | None:
        try:
            m = re.search(r"(\d+)", self.cmd("AT+RSSI?"))
            return int(m.group(1)) if m else None
        except Sa818Error:
            return None


def probe(port: str, bauds=(9600,), serial_factory=None) -> dict | None:  # noqa: ANN001
    """Antwortet an ``port`` ein SA818? Rückgabe {"port", "baud", "version", "group"} oder None."""
    for b in bauds:
        d = Sa818(port, b, timeout=0.6, serial_factory=serial_factory)
        try:
            d.cmd("AT+DMOCONNECT", "+DMOCONNECT:0")
            try:
                v = d.cmd("AT+VERSION")
                ver = v.split(":", 1)[-1].strip()
            except Sa818Error:
                ver = ""
            return {"port": port, "baud": b, "version": ver, "family": family(ver), "group": d.read_group()}
        except Sa818Error:
            continue
        finally:
            d.close()
    return None


def scan(ports: list[str], busy: set | None = None, serial_factory=None) -> list[dict]:  # noqa: ANN001
    """Alle Schnittstellen nach einem SA818 absuchen (9600 Baud, dann die anderen üblichen Raten)."""
    out = []
    for p in ports:
        if busy and p in busy:
            out.append({"port": p, "found": False, "note": "belegt (Interface des Gateways)"})
            continue
        r = probe(p, (9600, 19200, 4800, 38400), serial_factory)
        out.append({"port": p, "found": bool(r), **(r or {})})
    return out
