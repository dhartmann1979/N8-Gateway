"""⏱️ 1.13.0: Ticken im Sekundentakt – keine SA818-Abfrage während des Empfangs, kein unverändertes Bild auf den Display-Bus."""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image  # noqa: E402

from n8gateway.db import DEFAULTS  # noqa: E402
from n8gateway.display import render, service  # noqa: E402
from n8gateway.radio import port as P  # noqa: E402
from n8gateway.radio.port import RadioPort  # noqa: E402


class Router:
    def __init__(self):
        self.audio = []
        self.notified = 0

    def rx_audio(self, port, frame):
        self.audio.append(frame)

    def notify(self):
        self.notified += 1

    def event(self, *a):
        pass


def radio(**sa):
    p = RadioPort.__new__(RadioPort)
    p.router = Router()
    p.section = {}
    p.sa = {**DEFAULTS["sa818"], **sa}
    p.ptt, p.tx_state, p.cos, p.cos_raw, p.rx_active = False, "idle", False, False, False
    p.rssi_last, p.rssi_opened, p.rssi_blank, p.rssi_blank_until = 0.0, False, False, 0.0
    p.sa_state = {"rssi": None}
    return p


def test_default_ist_einmal_beim_oeffnen():
    assert DEFAULTS["sa818"]["rssi_rx"] == "start"
    assert radio(rssi_rx="quatsch").rssi_rx_mode() == "start"


def test_kein_sekundentakt_bei_offenem_squelch():
    p = radio()
    p.rssi_last = 100.0
    assert p._rssi_due(101.0) is None            # Kanal ruhig: erst nach 5 s
    assert p._rssi_due(105.0) == "idle"
    p.rssi_last = 105.0
    p.cos_raw = p.cos = True                     # Squelch geht auf
    assert p._rssi_due(105.1) == "start"         # genau einmal
    p.rssi_last = 105.1
    for t in range(1, 60):                       # eine Minute Empfang: keine weitere Abfrage
        assert p._rssi_due(105.1 + t) is None
    p.cos_raw = p.cos = False                    # Squelch zu → wieder Ruhe-Takt, beim nächsten Öffnen wieder einmal
    assert p._rssi_due(200.0) == "idle"
    p.cos_raw = True
    assert p._rssi_due(200.1) == "start"


def test_modus_aus_und_live():
    p = radio(rssi_rx="off")
    p.cos = p.cos_raw = True
    assert all(p._rssi_due(float(t)) is None for t in range(10, 30))
    q = radio(rssi_rx="live")
    q.cos = True
    assert q._rssi_due(10.0) == "live"
    q.rssi_last = 10.0
    assert q._rssi_due(10.5) is None and q._rssi_due(11.0) == "live"


def test_nie_beim_senden_oder_abhoeren():
    p = radio()
    p.ptt = True
    assert p._rssi_due(1000.0) is None
    p.ptt, p.tx_state = False, "tail"
    assert p._rssi_due(1000.0) is None
    p.tx_state, p.sa_busy = "idle", True
    assert p._rssi_due(1000.0) is None


def test_abfrage_beim_oeffnen_ist_stumm(monkeypatch):
    """Während der Abfrage (und kurz danach) geht Stille ins Netz statt des Knackens – sonst der Ton."""
    seen = []

    class FakeSa:
        def __init__(self, *a, **k):
            pass

        def rssi(self):
            seen.append(p.rssi_blanking())
            return 42

        def close(self):
            pass
    monkeypatch.setattr(P, "Sa818", FakeSa)
    p = radio()
    p.audio = None
    asyncio.run(p._rssi_query(blank=True))
    assert seen == [True] and p.sa_state["rssi"] == 42
    assert p.rssi_blanking()                     # Nachlauf (Puffer-Verzögerung)
    p.rx_active = p.cos = True
    p.level_hold, p.peak, p.peak_at, p.clips, p.taps = -90.0, -90.0, 0.0, 0, []
    p.spec = type("S", (), {"push": lambda s, f: None})()
    loud = (b"\x00\x40" * 160)
    p._on_frame(loud)
    assert p.router.audio[-1] == b"\0" * len(loud)
    p.rssi_blank_until = time.monotonic() - 1
    p._on_frame(loud)
    assert p.router.audio[-1] == loud
    # Ruhe-Abfrage (Squelch zu) schaltet nichts stumm
    seen.clear()
    asyncio.run(p._rssi_query(blank=False))
    assert seen == [False] and not p.rssi_blanking()


def test_display_schickt_gleiches_bild_nicht_nochmal(monkeypatch):
    sent = []

    class Dev:
        mode, size = "1", (128, 64)

        def display(self, img):
            sent.append(img.tobytes())

        def contrast(self, v):
            pass

    frame = {"n": 0}

    def fake_render(st, o, size, mode):
        return Image.new("1", size, 1 if frame["n"] else 0)
    monkeypatch.setattr(render, "render", fake_render)
    r = Router()
    r.cfg = {"display": {**DEFAULTS["display"], "enabled": True, "fps": 20}}
    d = service.DisplayService(r)
    d.dev = Dev()
    d.state_for = lambda: {"level": -90, "talker": None, "tx": False, "rx": True, "idle_s": 0}

    async def run():
        t = asyncio.create_task(d.loop())
        await asyncio.sleep(0.4)                 # ≈ 8 Durchläufe, immer dasselbe Bild
        frame["n"] = 1
        await asyncio.sleep(0.3)
        t.cancel()
    asyncio.run(run())
    assert len(sent) == 2 and d.frames == 2
