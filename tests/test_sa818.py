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
