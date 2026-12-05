"""🛰️ Gateway-Teil des Webinterfaces: Antennen-Warntafel, Ersteinrichtung, Display-Vorschau in allen Größen, FRN-Kennung."""
import io
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from n8gateway.db import DEFAULTS  # noqa: E402
from n8gateway.display import render  # noqa: E402
from n8gateway.frn import FrnPort  # noqa: E402
from tests.test_web_security import login, make_client  # noqa: E402


def test_antenna_warning_blocks_transmit():
    c, gw = make_client()
    assert c.post("/api/admin/radio/ptt-test", json={"seconds": 1}).status_code == 401
    login(c)
    r = c.post("/api/admin/radio/ptt-test", json={"seconds": 1})
    assert r.status_code == 428 and "Antenne" in r.json()["detail"]                  # nie ohne Bestätigung senden
    assert c.post("/api/admin/sa818/antenna", json={"ack": True}).json()["antenna_ack"] is True
    assert gw.db.load_config()["sa818"]["antenna_ack"] is True
    assert c.post("/api/admin/sa818/antenna", json={"ack": False}).json()["antenna_ack"] is False


def test_setup_wizard_validates():
    c, gw = make_client()
    login(c)
    d = c.get("/api/admin/setup").json()
    assert d["setup_done"] is False and "board" in d
    base = {"enabled": True, "band": "70cm", "op": "free", "channel": 1}
    assert c.post("/api/admin/setup", json={"sa818": base}).status_code == 428                 # Warntafel fehlt
    bad = {**base, "antenna_ack": True, "op": "afu", "tx_freq": "446.0062", "rx_freq": "446.0062"}
    assert c.post("/api/admin/setup", json={"sa818": bad}).status_code == 400                  # PMR ist kein AFU-Band


def test_setup_wizard_saves(monkeypatch):
    c, gw = make_client()

    async def no_restart():
        return None
    monkeypatch.setattr(gw, "restart", no_restart)
    login(c)
    r = c.post("/api/admin/setup", json={"sa818": {"enabled": True, "band": "2m", "op": "free", "channel": 2, "antenna_ack": True},
                                         "frn": {"callsign": "DL0GW", "op_name": "Gateway Test"},
                                         "display": {"enabled": True, "driver": "sh1106", "width": 128, "height": 64}})
    assert r.status_code == 200, r.text
    cfg = gw.db.load_config()
    assert cfg["general"]["setup_done"] is True and cfg["sa818"]["band"] == "2m" and cfg["sa818"]["model"] == "SA818-V"
    assert cfg["frn"]["callsign"] == "DL0GW" and cfg["display"]["driver"] == "sh1106"


@pytest.mark.parametrize("driver", sorted(render.DRIVERS))
def test_display_renders_every_size(driver):
    c, gw = make_client()
    login(c)
    char = render.DRIVERS[driver]["mode"] == "char"               # Zeichen-LCD: Bild des Moduls statt Pixelgröße (test_display.py)
    for w, h in render.DRIVERS[driver]["sizes"]:
        for layout in render.LAYOUTS:
            opt = {"driver": driver, "width": w, "height": h, "layout": layout, "style": "n8nacht"}
            r = c.post("/api/admin/display/preview", json={"options": opt, "scale": 1})
            assert r.status_code == 200, (driver, w, h, layout, r.text)
            img = Image.open(io.BytesIO(r.content))
            assert char or img.size == (w, h), (driver, img.size)
        r = c.post("/api/admin/display/preview", json={"options": {"driver": driver, "width": w, "height": h, "_scene": "idle"}, "scale": 2})
        assert r.status_code == 200 and (char or Image.open(io.BytesIO(r.content)).size == (2 * w, 2 * h))


def test_display_styles_and_public_image():
    c, gw = make_client()
    login(c)
    for style in render.STYLES:
        r = c.post("/api/admin/display/preview", json={"options": {"driver": "st7789", "width": 240, "height": 240, "style": style}})
        assert r.status_code == 200, style
    anon, _ = make_client()
    r = anon.get("/api/display.png?scale=1")                      # öffentliche Live-Ansicht (ohne IP-Adresse)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    # nur bekannte Optionen gehen an die Vorschau
    assert c.post("/api/admin/display/preview", json={"options": {"evil": "x", "width": 128, "height": 64}}).status_code == 200


def test_frn_login_identity():
    cfg = {k: dict(v) for k, v in DEFAULTS.items()}
    cfg["sa818"].update(enabled=True, band="70cm", channel=1, tx_tone_type="ctcss", tx_tone="88.5")
    p = FrnPort.__new__(FrnPort)
    p.cfg, p.section = cfg, cfg["frn"]
    assert p.login_identity() == (1, "446.00625FM CTC88.5")       # Gateway: Client-Typ 1 mit Frequenz und Ton
    cfg["general"]["op_mode"] = "crosslink"
    assert p.login_identity() == (0, "Crosslink")                 # Crosslink: Client-Typ 0


def test_gateway_never_offers_client_mode():
    assert DEFAULTS["general"]["op_mode"] == "gateway"
    from n8gateway.web.server import MODE_LABELS
    assert set(MODE_LABELS) == {"gateway", "crosslink"}            # keine Client-Funktion (PC Only)


def test_vox_default_off():
    assert DEFAULTS["radio"]["vox"] is False


def test_sa868s_caps_in_api():
    """Die SA818-Seite bekommt die Fähigkeiten nach der gespeicherten Firmware – SA868S: Leistung statt Kanalbreite."""
    c, gw = make_client()
    login(c)
    gw.db.save_section("sa818", {"firmware": "SA868S_V1.0", "band": "70cm", "op": "free", "channel": 1})
    m = c.get("/api/admin/sa818").json()
    assert m["caps"]["family"] == "sa868s" and m["caps"]["scan"] is True
    assert m["command"].startswith("AT+DMOSETGROUP=1,446.006") and m["filter"] == "AT+SETFILTER=0,0,0"
    r = c.post("/api/admin/sa818/check", json={"op": "afu", "tx_freq": "438.5", "rx_freq": "438.5", "tx_power": "high"}).json()
    assert r["ok"] and r["command"].startswith("AT+DMOSETGROUP=0,438.5000") and r["family"] == "sa868s"
    assert c.post("/api/admin/sa818/listen").status_code in (400, 503)   # ohne Funk-Port bzw. Steuerung aus → nichts abhören
    gw.db.save_section("sa818", {"firmware": "SA818_V4.2"})
    assert c.get("/api/admin/sa818").json()["caps"]["family"] == "sa818"


def test_sa818_firmware_from_start_is_saved():
    """Firmware, die beim Start gelesen wurde (auch wenn danach ein Fehler kam), wird gemerkt und angezeigt."""
    c, gw = make_client()
    login(c)
    p = gw.router.ports.get("radio")
    if p is None:
        pytest.skip("kein Funk-Port im Testaufbau")
    p.sa_state.update(ok=False, version="SA868S_V1.0", message="Fehler")
    assert c.get("/api/admin/sa818").json()["caps"]["family"] == "sa868s"
    assert gw.db.load_config()["sa818"]["firmware"] == "SA868S_V1.0"


def test_smeter_zero_needs_rssi():
    c, gw = make_client()
    login(c)
    assert c.post("/api/admin/sa818/smeter-zero").status_code in (409, 503)
