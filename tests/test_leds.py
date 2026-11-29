"""💡 Status-LEDs: Zustände je Funktion, Blinkmuster, Konflikte, Platinen-Vorbelegung (VoltNode), GPIO-Ansteuerung und API."""
import asyncio
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from n8gateway import leds  # noqa: E402
from n8gateway.db import DEFAULTS  # noqa: E402
from n8gateway.radio import control  # noqa: E402
from tests.test_web_security import login, make_client  # noqa: E402


def port(**kw):
    d = {"enabled": True, "online": True, "offline_since": None}
    d.update(kw)
    return SimpleNamespace(**d)


def fake_gw(radio_c=None, frn=None, radio=None, sa=None, leds_cfg=None, display_err=""):
    rc = {"ptt_mode": "serial", "cos_mode": "cm108", **(radio_c or {})}
    radio = radio or port(c=rc, ptt=False, cos=False, cos_raw=False, ctl=object(), ctl_error="", sa_state={"ok": True})
    radio.c = rc
    ports = {"frn": frn or port(), "radio": radio}
    cfg = {"sa818": {"enabled": True, "antenna_ack": True, **(sa or {})}, "leds": leds_cfg or {}, "radio": rc}
    disp = SimpleNamespace(info=lambda: {"enabled": bool(display_err), "error": display_err})
    return SimpleNamespace(router=SimpleNamespace(ports=ports), cfg=cfg, display=disp)


def test_states():
    gw = fake_gw()
    st = leds.compute(gw)
    assert st["power"] == "on" and st["tx"] == "off" and st["frn"] == "on" and st["error"] == "off" and st["antenna"] == "off"
    assert st["serial"] == "on" and st["cm108"] == "on" and st["gpio"] == "off"       # PTT seriell, Squelch über CM108
    gw.router.ports["radio"].ptt = True
    gw.router.ports["radio"].cos_raw = True
    st = leds.compute(gw)
    assert st["tx"] == "on" and st["serial"] == "fast" and st["cm108"] == "fast"      # Aktivität flackert
    gw.router.ports["radio"].ctl_error = "kein CM108"
    st = leds.compute(gw)
    assert st["serial"] == "blink" and st["error"] == "on"


def test_frn_connecting_and_error_after():
    now = time.time()
    gw = fake_gw(frn=port(online=False, offline_since=now - 5))
    st = leds.compute(gw, now)
    assert st["frn"] == "blink" and st["error"] == "off"                                # verbindet noch
    st = leds.compute(gw, now + 60)
    assert st["error"] == "on"                                                           # nach 30 s Ausfall: Fehler
    assert leds.compute(fake_gw(sa={"antenna_ack": False}))["antenna"] == "blink"
    assert leds.compute(fake_gw(display_err="I2C"))["error"] == "on"


def test_blink_patterns():
    assert leds.level("on", 0.3) and not leds.level("off", 0.3)
    assert leds.level("blink", 0.2) and not leds.level("blink", 0.7)
    assert leds.level("fast", 0.05) and not leds.level("fast", 0.2)
    assert leds.level("beat", 0.02) and not leds.level("beat", 0.5)


def test_conflicts():
    cfg = {"radio": {"board": "opi-zero", "ptt_mode": "gpio", "cos_mode": "gpio", "gpio_ptt_line": 7, "gpio_cos_line": 10},
           "leds": {"led1_func": "tx", "led1_line": 7, "led2_func": "frn", "led2_line": 12, "led3_func": "error", "led3_line": 19},
           "display": {}}
    out = leds.conflicts(cfg)
    assert any("LED 1" in x and "PTT" in x for x in out)                                 # LED auf der PTT-Leitung
    assert any("LED 2" in x and "I2C0 SDA" in x for x in out)                            # LED auf dem OLED-Bus
    assert not any("LED 3" in x for x in out)


def test_voltnode_preset_for_orange_pi_zero():
    p = control.board_preset("opi-zero")
    r = p["radio"]
    assert (r["ptt_mode"], r["gpio_ptt_line"], r["gpio_ptt_invert"]) == ("gpio", 7, False)       # Pin 12 = PA7
    assert (r["cos_mode"], r["gpio_cos_line"], r["gpio_cos_invert"]) == ("gpio", 10, False)      # Pin 26 = PA10
    assert p["sa818"]["port"] == "/dev/ttyS1"
    pins = {line: pin for pin, line, _ in control.BOARDS["opi-zero"]["pins"]}
    assert pins[7] == 12 and pins[10] == 26
    cfg = {"radio": r, "leds": p["leds"], "display": {}}
    assert leds.conflicts(cfg) == []                                                      # Vorbelegung ohne Konflikt
    assert leds.conflicts({"radio": control.board_preset("rpi")["radio"], "leds": control.board_preset("rpi")["leds"], "display": {}}) == []
    assert all(k in DEFAULTS[s] for s in ("radio", "sa818", "display", "leds") for k in p.get(s, {}))


def test_service_switches_gpio(monkeypatch):
    sets = {}

    class FakeLine:
        def __init__(self, chip, line, output, invert=False, label=""):
            self.line = line
            sets[line] = []

        def set(self, on):
            sets[self.line].append(on)

        def close(self):
            pass
    monkeypatch.setattr(control, "GpioLine", FakeLine)
    gw = fake_gw(leds_cfg={"enabled": True, "led1_func": "tx", "led1_line": 13, "led2_func": "error", "led2_line": 27,
                           "led3_func": "power", "led3_line": -1})
    gw.router.event = lambda *a: None
    svc = leds.LedService(gw)

    async def run():
        await svc.start()
        svc.tick(10.0)
        gw.router.ports["radio"].ptt = True
        svc.tick(10.1)
        svc.tick(10.2)                                                                    # unverändert → nichts schalten
        assert svc.test(2) is True
        svc.tick(10.3)
        await svc.stop()
    asyncio.run(run())
    assert sets[13][:2] == [False, True] and len(sets[13]) == 3                          # aus, an, beim Beenden aus
    assert sets[27][:2] == [False, True]                                                 # Test-Knopf
    assert -1 not in sets                                                                 # ohne Leitung nur in der Oberfläche


def test_api():
    c, gw = make_client()
    assert c.get("/api/admin/leds").status_code == 401
    login(c)
    d = c.get("/api/admin/leds").json()
    assert len(d["slots"]) == 8 and "serial" in d["funcs"] and "cm108" in d["funcs"] and "presets" in d
    r = c.post("/api/admin/config", json={"leds": {"led1_func": "cm108", "led1_line": 5}}).json()
    assert r["restart_required"] is False
    assert gw.db.load_config()["leds"]["led1_func"] == "cm108"
    assert c.post("/api/admin/leds/test", json={"slot": 9}).status_code == 400
    r = c.post("/api/admin/board-preset", json={"board": "opi-zero"}).json()
    assert r["radio"]["gpio_ptt_line"] == 7 and r["sa818"]["port"] == "/dev/ttyS1"
    cfg = gw.db.load_config()
    assert cfg["leds"]["enabled"] is True and cfg["leds"]["led4_func"] == "frn" and cfg["leds"]["led4_line"] == 19
    assert c.post("/api/admin/board-preset", json={"board": "other"}).status_code == 404
    assert "presets" in c.get("/api/admin/setup").json()
