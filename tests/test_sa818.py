"""📻 SA818: Befehle, Kanallisten, AFU-Grenzen, Prüfung beim Start und Suche – gegen ein simuliertes Modul an der Schnittstelle."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from n8gateway.db import DEFAULTS  # noqa: E402
from n8gateway.radio import sa818 as S  # noqa: E402
from n8gateway.radio.port import band_string  # noqa: E402


class FakeModule:
    """Verhält sich wie ein SA818 an der UART: AT-Befehle rein, eine Antwortzeile raus. Frequenzen meldet es – wie echte
    Firmware – auf 4 Stellen gerundet zurück."""
    def __init__(self, version="SA818_V4.2", readgroup=True, group=None):
        self.version, self.readgroup = version, readgroup
        self.group = group or "0,446.0062,446.0062,0000,4,0000"
        self.writes = []
        self.out = b""

    def __call__(self, port, baud, timeout):          # serial_factory
        if baud != 9600:
            raise OSError("falsche Baudrate")
        return self

    def reset_input_buffer(self):
        self.out = b""

    def write(self, data):
        line = data.decode().strip()
        self.writes.append(line)
        if line == "AT+DMOCONNECT":
            a = "+DMOCONNECT:0"
        elif line == "AT+VERSION":
            a = f"+VERSION:{self.version}"
        elif line == "AT+DMOREADGROUP":
            a = f"+DMOREADGROUP:{self.group}" if self.readgroup else "ERROR"
        elif line.startswith("AT+DMOSETGROUP="):
            bw, tx, rx, txt, sq, rxt = line.split("=", 1)[1].split(",")
            self.group = f"{bw},{float(tx):.4f},{float(rx):.4f},{txt},{sq},{rxt}"
            a = "+DMOSETGROUP:0"
        elif line.startswith("AT+SETFILTER="):
            a = "+DMOSETFILTER:0"
        elif line.startswith("AT+DMOSETVOLUME="):
            a = "+DMOSETVOLUME:0"
        elif line.startswith("AT+SETTAIL="):
            a = "+DMOSETTAIL:0"
        elif line == "AT+RSSI?":
            a = "RSSI=034"
        else:
            a = "ERROR"
        self.out = (a + "\r\n").encode()

    def readline(self):
        o, self.out = self.out, b""
        return o

    def close(self):
        pass


def cfg(**kw):
    return {**DEFAULTS["sa818"], **kw}


def test_channel_lists():
    assert len(S.PMR446) == 16 and S.PMR446[0] == (1, "446.00625") and S.PMR446[-1] == (16, "446.19375")
    assert len(S.FREENET) == 6 and S.FREENET[0] == (1, "149.02500")
    e = S.effective(cfg(band="2m", op="free", channel=3))
    assert e["tx_freq"] == e["rx_freq"] == "149.05000" and e["bandwidth"] == 0 and e["model"] == "SA818-V"
    assert S.effective(cfg(band="70cm", channel=99))["channel"] == 1           # unbekannter Kanal → Kanal 1


def test_default_is_licence_free():
    assert DEFAULTS["sa818"]["op"] == "free"
    # im lizenzfreien Betrieb zählt die eingetragene Frequenz nicht – nur der Kanal
    c = S.group_command(cfg(band="70cm", op="free", channel=1, tx_freq="438.5000", squelch=4))
    assert c.startswith("AT+DMOSETGROUP=0,446.0062,446.0062,") or c.startswith("AT+DMOSETGROUP=0,446.0063,446.0063,")


def test_afu_mode_and_limits():
    c = S.group_command(cfg(band="70cm", op="afu", tx_freq="438.5000", rx_freq="438.5000", bandwidth=1,
                            tx_tone_type="ctcss", tx_tone="88.5", rx_tone_type="none"))
    assert c == "AT+DMOSETGROUP=1,438.5000,438.5000,0008,4,0000"
    with pytest.raises(S.Sa818Error):
        S.group_command(cfg(band="70cm", op="afu", tx_freq="446.0062", rx_freq="446.0062"))   # PMR ist kein AFU-Band
    with pytest.raises(S.Sa818Error):
        S.group_command(cfg(band="2m", op="afu", tx_freq="149.0250", rx_freq="149.0250"))
    with pytest.raises(S.Sa818Error):
        S.group_command(cfg(band="70cm", op="free", squelch=9))


def test_tones():
    assert S.tone_code("ctcss", "88.5") == "0008" and S.tone_code("none", "") == "0000"
    assert S.tone_code("dcs", "023N") == "023N" and S.tone_code("dcs", "023I") == "023I"
    assert S.tone_label("ctcss", "88.5") == "CTC88.5"


def test_same_group_tolerance():
    want = S.group_values(cfg(band="70cm", channel=1))
    assert S.same_group((0, "446.0063", "446.0063", "0000", 4, "0000"), want)
    assert S.same_group((0, "446.0062", "446.0062", "0000", 4, "0000"), want)
    assert not S.same_group((0, "446.0188", "446.0188", "0000", 4, "0000"), want)      # anderer Kanal
    assert not S.same_group((0, "446.0062", "446.0062", "0000", 5, "0000"), want)      # anderer Squelch
    assert not S.same_group(None, want)


def test_verify_on_start_keeps_correct_module():
    m = FakeModule(group="0,446.0063,446.0063,0000,4,0000")
    d = S.Sa818("/dev/ttyS1", serial_factory=m)
    r = d.verify(cfg(band="70cm", channel=1, squelch=4))
    assert r["ok"] and not r["changed"] and r["version"] == "SA818_V4.2"
    assert not any(w.startswith("AT+DMOSETGROUP") for w in m.writes)               # stimmt → nicht neu schreiben
    assert "AT+DMOSETVOLUME=6" in m.writes or any(w.startswith("AT+DMOSETVOLUME=") for w in m.writes)


def test_verify_on_start_fixes_wrong_module():
    m = FakeModule(group="1,438.5000,438.5000,0008,2,0008")
    d = S.Sa818("/dev/ttyS1", serial_factory=m)
    r = d.verify(cfg(band="70cm", channel=5, squelch=4, volume=7))
    assert r["ok"] and r["changed"] and "Abweichung korrigiert" in r["lines"][-1]
    assert any(w.startswith("AT+DMOSETGROUP=0,446.056") for w in m.writes) and "AT+DMOSETVOLUME=7" in m.writes
    assert S.same_group(d.read_group(), S.group_values(cfg(band="70cm", channel=5, squelch=4)))


def test_verify_without_readback_writes():
    m = FakeModule(version="SA818_V3.0", readgroup=False)
    r = S.Sa818("/dev/ttyS1", serial_factory=m).verify(cfg(band="2m", channel=2))
    assert r["changed"] and "nicht zurückmelden" in r["lines"][-1]
    assert any(w.startswith("AT+DMOSETGROUP=0,149.0375") for w in m.writes)


def test_scan_finds_module_and_firmware():
    m = FakeModule()

    def factory(port, baud, timeout):
        if port != "/dev/ttyS1":
            raise OSError("kein Gerät")
        return m(port, baud, timeout)
    res = S.scan(["/dev/ttyS0", "/dev/ttyS1", "/dev/ttyUSB0"], busy={"/dev/ttyUSB0"}, serial_factory=factory)
    hit = [r for r in res if r["found"]]
    assert len(hit) == 1 and hit[0]["port"] == "/dev/ttyS1" and hit[0]["baud"] == 9600 and hit[0]["version"] == "SA818_V4.2"
    assert next(r for r in res if r["port"] == "/dev/ttyUSB0")["note"].startswith("belegt")


def test_rssi_and_errors():
    d = S.Sa818("/dev/ttyS1", serial_factory=FakeModule())
    assert d.rssi() == 34
    with pytest.raises(S.Sa818Error):
        S.Sa818("/dev/nix", serial_factory=lambda *a: (_ for _ in ()).throw(OSError("weg"))).connect()


def test_frn_band_string():
    assert band_string({}, cfg(enabled=True, band="70cm", channel=1, tx_tone_type="ctcss", tx_tone="88.5")) == "446.00625FM CTC88.5"
    assert band_string({}, cfg(enabled=True, band="2m", channel=1, tx_tone_type="none")) == "149.025FM"


# ---------------------------------------------------------------- SA868S (Firmware „SA868S_V1.0“, Datenblatt V1.7)
class FakeSa868s(FakeModule):
    """Simuliert ein SA868S nach Datenblatt: erstes DMOSETGROUP-Feld = Leistung, „S+Frequenz“ → S=0/S=1, „RSSI:XXX“.
    SETTAIL und DMOREADGROUP stehen nicht im Datenblatt – hier mit ERROR beantwortet."""
    def __init__(self, busy=("446.0313",)):
        super().__init__(version="SA868S_V1.0", readgroup=False)
        self.busy = set(busy)

    def write(self, data):
        line = data.decode().strip()
        if line.startswith("S+"):
            self.writes.append(line)
            self.out = (f"S={0 if line[2:] in self.busy else 1}\r\n").encode()
        elif line == "AT+RSSI?":
            self.writes.append(line)
            self.out = b"RSSI:045\r\n"
        elif line.startswith("AT+SETTAIL="):
            self.writes.append(line)
            self.out = b"ERROR\r\n"
        else:
            super().write(data)


def test_family_and_caps():
    assert S.family("SA868S_V1.0") == "sa868s" and S.family("sa868s-v1.0") == "sa868s"
    assert S.family("SA818_V4.2") == "sa818" and S.family("SA868_V1.2") == "sa818" and S.family("") == "sa818"
    c = S.capabilities("SA868S_V1.0")
    assert c["power"] and c["scan"] and not c["bandwidth_25"] and c["filter_zero_on"]
    assert c["features"] and all(f["tested"] is False for f in c["features"])          # nichts ist an Hardware bestätigt
    assert all("Datenblatt" in f["source"] for f in c["features"] if f["id"] != "tail")
    assert S.capabilities("SA818_V4.2")["features"] == [] and not S.capabilities("SA818_V4.2")["scan"]


def test_sa868s_power_free_mode_always_low():
    caps = S.capabilities("SA868S_V1.0")
    # lizenzfrei: auch mit tx_power=high immer niedrig (Feld 1 = 1) – früher ging hier 0 = 2 W raus
    cmd = S.group_command(cfg(band="70cm", op="free", channel=1, tx_power="high"), caps)
    assert cmd.startswith("AT+DMOSETGROUP=1,446.006")
    cmd = S.group_command(cfg(band="2m", op="free", channel=1, firmware="SA868S_V1.0"))   # Fähigkeiten aus gespeicherter Firmware
    assert cmd.startswith("AT+DMOSETGROUP=1,149.0250")


def test_sa868s_power_afu_and_no_25khz():
    caps = S.capabilities("SA868S_V1.0")
    base = dict(band="70cm", op="afu", tx_freq="438.5000", rx_freq="438.5000", bandwidth=1)
    assert S.group_command(cfg(**base, tx_power="high"), caps).startswith("AT+DMOSETGROUP=0,438.5000")
    assert S.group_command(cfg(**base, tx_power="low"), caps).startswith("AT+DMOSETGROUP=1,438.5000")   # 25 kHz zählt nicht
    assert S.group_command(cfg(**base), caps).startswith("AT+DMOSETGROUP=1,")                         # Vorgabe: niedrig
    # SA818 bleibt wie bisher: erstes Feld = Kanalbreite
    assert S.group_command(cfg(**base, tx_power="high")).startswith("AT+DMOSETGROUP=1,438.5000")
    assert S.group_command(cfg(**{**base, "bandwidth": 0}, tx_power="high")).startswith("AT+DMOSETGROUP=0,438.5000")


def test_sa868s_filter_polarity():
    caps = S.capabilities("SA868S_V1.0")
    assert S.filter_command(cfg(emphasis=True, highpass=True, lowpass=True), caps) == "AT+SETFILTER=0,0,0"
    assert S.filter_command(cfg(emphasis=False, highpass=False, lowpass=False), caps) == "AT+SETFILTER=1,1,1"
    assert S.filter_command(cfg(emphasis=True, highpass=False, lowpass=True), caps) == "AT+SETFILTER=0,1,0"
    assert S.filter_command(cfg(emphasis=True, highpass=True, lowpass=True)) == "AT+SETFILTER=0,0,0"     # SA818: 0 = an (1.10.0)
    assert S.filter_command(cfg(emphasis=True, highpass=False, lowpass=True)) == "AT+SETFILTER=0,1,0"


def test_sa868s_program_and_verify():
    m = FakeSa868s()
    d = S.Sa818("/dev/ttyS1", serial_factory=m)
    lines = d.program(cfg(band="70cm", op="free", channel=1, tx_tone_type="ctcss", tx_tone="88.5"))
    assert d.version == "SA868S_V1.0"
    assert any(w.startswith("AT+DMOSETGROUP=1,446.006") for w in m.writes) and "AT+SETFILTER=0,0,0" in m.writes
    assert any("Leistung niedrig" in x for x in lines) and any("nicht gesetzt" in x for x in lines)    # SETTAIL stört nicht
    r = S.Sa818("/dev/ttyS1", serial_factory=m).verify(cfg(band="70cm", op="free", channel=1))
    assert r["ok"] and r["family"] == "sa868s"


def test_sa868s_listen_channels():
    m = FakeSa868s(busy=(f"{446.03125:.4f}",))
    d = S.Sa818("/dev/ttyS1", serial_factory=m)
    r = d.channel_scan(cfg(band="70cm", op="free", channel=1, squelch=4))
    assert r["ok"] and r["restored"] and len(r["results"]) == 16
    assert [x["channel"] for x in r["results"] if x["busy"]] == [3]
    assert "S+446.0063" in m.writes or "S+446.0062" in m.writes
    assert m.writes[-1].startswith("AT+DMOSETGROUP=1,446.006")              # eigene Einstellung zurückgeschrieben
    with pytest.raises(S.Sa818Error):
        S.Sa818("/dev/ttyS1", serial_factory=FakeSa868s()).channel_scan(cfg(squelch=0))
    with pytest.raises(S.Sa818Error):                                        # SA818: Abhören gibt es nicht
        S.Sa818("/dev/ttyS1", serial_factory=FakeModule()).channel_scan(cfg())
    assert S.Sa818("/dev/ttyS1", serial_factory=FakeSa868s()).rssi() == 45   # „RSSI:XXX“ laut Datenblatt


class FakeSa868sReadback(FakeSa868s):
    """Wie Daniels SA868S_V1.0 (05.12.2026): kennt DMOREADGROUP, meldet im ersten Feld aber immer „0“ und Frequenzen auf
    aufs 6,25-kHz-Raster gerastet und auf 4 Stellen abgeschnitten (gesendet 446.0688 → 446.06875 → 446.0687)."""
    def __init__(self):
        super().__init__()
        self.readgroup = True

    def write(self, data):
        line = data.decode().strip()
        if line.startswith("AT+DMOSETGROUP="):
            self.writes.append(line)
            _, tx, rx, txt, sq, rxt = line.split("=", 1)[1].split(",")
            cut = lambda f: f"{int(round(float(f) / 0.00625) * 62.5 + 1e-6) / 10000:.4f}"   # aufs Raster, dann abschneiden  # noqa: E731
            self.group = f"0,{cut(tx)},{cut(rx)},{txt},{sq},{rxt}"
            self.out = b"+DMOSETGROUP:0\r\n"
        else:
            super().write(data)


def test_sa868s_readback_power_not_compared():
    """Fehler aus 1.8.0: „Modul meldet nach dem Schreiben (0, '446.0687', …), erwartet (1, '446.0688', …)“."""
    m = FakeSa868sReadback()
    c = cfg(band="70cm", op="free", channel=6, squelch=1)
    r = S.Sa818("/dev/ttyS1", serial_factory=m).verify(c)               # erster Start: Abweichung → schreiben, kein Fehler
    assert r["ok"] and r["version"] == "SA868S_V1.0"
    assert any(w.startswith("AT+DMOSETGROUP=1,446.068") for w in m.writes)
    assert m.group.startswith("0,446.0687,446.0687")
    m.writes.clear()
    r = S.Sa818("/dev/ttyS1", serial_factory=m).verify(c)               # zweiter Start: stimmt, Leistung trotzdem gesetzt
    assert r["ok"] and not r["changed"] and "Leistung meldet das SA868S nicht zurück" in r["lines"][-1]
    assert [w for w in m.writes if w.startswith("AT+DMOSETGROUP=")] == [S.group_command(c, S.capabilities("SA868S_V1.0"))]
    # SA818 vergleicht das erste Feld weiter
    assert not S.same_group((0, "446.0687", "446.0687", "0000", 1, "0000"), (1, "446.0688", "446.0688", "0000", 1, "0000"))
    assert S.same_group((0, "446.0687", "446.0687", "0000", 1, "0000"), (1, "446.0688", "446.0688", "0000", 1, "0000"), True)


def test_s_meter_scale():
    """IARU: S9 = -93 dBm, 6 dB je Stufe. Vorgabe dBm = -200 + RSSI (ungeprüft): Ruhe RSSI 47 → S0."""
    assert S.s_meter(None) is None
    assert S.s_meter(47)["label"] == "S0" and S.s_meter(47)["dbm"] == -153.0
    assert S.s_meter(107)["label"] == "S9" and S.s_meter(107)["dbm"] == -93.0
    assert S.s_meter(127)["label"] == "S9+20" and S.s_meter(127)["over"] == 20
    assert S.s_meter(59)["label"] == "S1" and S.s_meter(83)["label"] == "S5"
    assert S.s_meter(250)["frac"] == 1.0 and S.s_meter(0)["frac"] == 0.0
    assert S.s_meter(60, offset=-160, slope=0.5)["dbm"] == -130.0                 # Kalibrierung greift
    off = S.zero_offset(52)                                                       # „Ruhe = S0“
    assert S.s_meter(52, offset=off)["label"] == "S0" and S.s_meter(52 + 12, offset=off)["s"] >= 1
