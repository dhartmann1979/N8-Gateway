"""🖥️ Displays: Zeichen-LCD (HD44780 + PCF8574), Vorlagen 0,91″–10,1″, Framebuffer, Treiberöffnung, Beispielbilder."""
import io
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from n8gateway.db import DEFAULTS  # noqa: E402
from n8gateway.display import charlcd, fbdev, profiles, render, service  # noqa: E402
from tests.test_web_security import login, make_client  # noqa: E402


# ------------------------------------------------------------------------------------------------ Vorlagen
def test_profiles_cover_096_to_10_inch():
    inches = [p["inch"] for p in profiles.PROFILES]
    assert min(inches) <= 0.96 and max(inches) >= 10.0
    assert {p["group"] for p in profiles.PROFILES} == set(profiles.GROUPS)
    assert len({p["id"] for p in profiles.PROFILES}) == len(profiles.PROFILES)
    for p in profiles.PROFILES:
        s = p["set"]
        d = render.DRIVERS[s["driver"]]                                    # jeder Treiber existiert …
        assert s["bus"] in d["bus"], p["id"]                               # … mit passendem Anschluss
        assert (s["width"], s["height"]) in d["sizes"], p["id"]            # … und passender Größe
        assert set(s) <= set(DEFAULTS["display"]), p["id"]                 # nur bekannte Einstellungen
    assert any(p["set"]["driver"] == "hd44780" and (p["set"]["width"], p["set"]["height"]) == (16, 2) for p in profiles.PROFILES)


def test_profile_find():
    assert profiles.find({"driver": "hd44780", "bus": "i2c", "width": 20, "height": 4}) == "lcd2004"
    assert profiles.find({"profile": "tft28", "driver": "ili9341", "width": 320, "height": 240}) == "tft28"
    assert profiles.find({"driver": "ssd1306", "bus": "i2c", "width": 128, "height": 64}) == "oled096"
    assert profiles.find({"driver": "fbdev", "bus": "fb", "width": 1280, "height": 800}) == "fb101"
    assert profiles.find({"driver": "ssd1306", "bus": "i2c", "width": 1, "height": 1}) == ""


@pytest.mark.parametrize("pid", [p["id"] for p in profiles.PROFILES])
def test_every_profile_renders_example(pid):
    p = profiles.BY_ID[pid]
    opt = {**DEFAULTS["display"], **p["set"]}
    for scene in ("rx", "tx", "idle0", "idle"):
        png = render.preview_png(render.demo_state(scene), opt, 1)
        img = Image.open(io.BytesIO(png))
        if p["set"]["driver"] == "hd44780":
            assert img.size[0] > img.size[1] > 20                          # Bild des Moduls
        else:
            assert img.size == (p["set"]["width"], p["set"]["height"]), (pid, img.size)


@pytest.mark.parametrize("size", [(480, 320), (800, 480), (1024, 600), (1280, 800), (1920, 1080), (320, 480), (480, 800)])
def test_large_layout_all_styles(size):
    for style in render.STYLES:
        for layout in render.LAYOUTS:
            img = render.render(render.demo_state("rx"), {"style": style, "layout": layout, "show_ip": True}, size, "RGB")
            assert img.size == size
            assert len(set(img.getdata())) > 8                             # es ist wirklich etwas zu sehen


# ------------------------------------------------------------------------------------------------ Zeichen-LCD
@pytest.mark.parametrize("cols,rows", [(16, 2), (20, 4), (20, 2), (16, 4), (8, 2), (16, 1), (40, 2)])
def test_char_compose_fits(cols, rows):
    for scene in ("rx", "tx", "idle0", "idle"):
        lines = charlcd.compose(render.demo_state(scene), {}, cols, rows)
        assert len(lines) == rows and all(len(ln) == cols for ln in lines), (scene, lines)
    rx = charlcd.compose(render.demo_state("rx"), {}, cols, rows)
    assert any("DL1ABC" in ln for ln in rx) or cols < 10
    assert charlcd.RX in "".join(rx)                                       # Empfangssymbol


def test_char_bar_and_rom():
    assert charlcd.bar(-90, 16) == " " * 16
    assert charlcd.bar(0, 16) == chr(5) * 16
    half = charlcd.bar(-30, 16)
    assert half.count(chr(5)) == 8 and len(half) == 16
    assert charlcd.to_rom("äöüß°") == [0xE1, 0xEF, 0xF5, 0xE2, 0xDF]
    assert charlcd.to_rom("A\x05€") == [0x41, 5, 0x3F]
    assert charlcd.short_freq("PMR K1 · 446.00625 MHz", 10) == "446.00625"
    assert charlcd.short_freq("PMR K1 · 446.00625 MHz", 30) == "PMR K1 · 446.00625 MHz"
    assert charlcd.row_offsets(20, 4) == [0x00, 0x40, 0x14, 0x54]
    assert charlcd.row_offsets(16, 4) == [0x00, 0x40, 0x10, 0x50]


def test_char_preview_colors():
    for color in charlcd.COLORS:
        img = charlcd.preview(["N8 GATEWAY", charlcd.bar(-20, 16)], 16, 2, color, 1)
        assert img.size[0] > 3 * img.size[1]
    lit = charlcd.preview(["X" * 16, ""], 16, 2, "n8", 1, backlight=True)
    dark = charlcd.preview(["X" * 16, ""], 16, 2, "n8", 1, backlight=False)
    assert lit.tobytes() != dark.tobytes()


class FakeBus:
    """/dev/i2c-N zum Mitschreiben: fängt os.open/os.write/ioctl ab und setzt die Nibbles wieder zusammen."""

    def __init__(self, monkeypatch):
        self.raw = bytearray()
        self.addr = None
        monkeypatch.setattr(charlcd.os, "open", lambda path, flags: 99)
        monkeypatch.setattr(charlcd.os, "write", self.write)
        monkeypatch.setattr(charlcd.os, "close", lambda fd: None)
        monkeypatch.setattr(charlcd.time, "sleep", lambda s: None)
        import fcntl
        monkeypatch.setattr(fcntl, "ioctl", lambda fd, req, arg: setattr(self, "addr", arg))

    def write(self, fd, data):
        self.raw += data
        return len(data)

    def decode(self, start=0):
        """Bytes → [(rs, byte)] aus den fallenden Flanken an E (nur 4-Bit-Phase)."""
        nibs, prev = [], None
        for b in self.raw[start:]:
            if prev is not None and prev & charlcd.EN and not b & charlcd.EN:
                nibs.append((b & charlcd.RS, b >> 4, b & charlcd.BL))
            prev = b
        return nibs


def test_char_driver_init_and_diff(monkeypatch):
    bus = FakeBus(monkeypatch)
    lcd = charlcd.CharLcd(1, 0x27, 16, 2)
    assert bus.addr == 0x27 and lcd.size == (16, 2) and lcd.mode == "char"
    nibs = bus.decode()
    assert [n[1] for n in nibs[:4]] == [3, 3, 3, 2]                        # Reset-Folge → 4-Bit-Betrieb
    pairs = [(nibs[i][0], nibs[i][1] << 4 | nibs[i + 1][1]) for i in range(4, len(nibs) - 1, 2)]
    cmds = [v for rs, v in pairs if not rs]
    assert cmds[:5] == [0x28, 0x08, 0x01, 0x06, 0x40] and cmds[-1] == 0x0C
    assert len([1 for rs, _ in pairs if rs]) == 64                          # 8 eigene Zeichen à 8 Zeilen
    assert all(n[2] for n in nibs)                                          # Hintergrundlicht an

    def sent():
        start = len(bus.raw)
        return lambda: [(rs, nb[i][1] << 4 | nb[i + 1][1]) for nb in [bus.decode(start)] for i in range(0, len(nb) - 1, 2)
                        for rs in [nb[i][0]]]
    got = sent()
    lcd.show_lines(["N8 GATEWAY", "ä"])
    out = got()
    assert out[0] == (0, 0x80) and bytes(v for rs, v in out if rs).startswith(b"N8 GATEWAY")
    assert (0, 0xC0) in out and (charlcd.RS, 0xE1) in out                   # zweite Zeile, ä aus dem ROM
    got = sent()
    lcd.show_lines(["N8 GATEWAX", "ä"])                                     # nur das geänderte Zeichen
    assert got() == [(0, 0x80 + 9), (charlcd.RS, ord("X"))]
    got = sent()
    lcd.show_lines(["N8 GATEWAX", "ä"])
    assert got() == []
    lcd.hide()
    assert not lcd.bl_on and not bus.raw[-1] & charlcd.BL
    lcd.show()
    assert lcd.bl_on
    lcd.cleanup()


def test_char_driver_backlight_low_and_error(monkeypatch):
    bus = FakeBus(monkeypatch)
    charlcd.CharLcd(1, 0x3F, 20, 4, backlight_low=True)
    assert not any(b & charlcd.BL for b in bus.raw)                         # umgekehrt: P3 bleibt aus, Licht ist trotzdem an

    def boom(fd, data):
        raise OSError(121, "Remote I/O error")
    monkeypatch.setattr(charlcd.os, "write", boom)
    with pytest.raises(RuntimeError, match="antwortet nicht"):
        charlcd.CharLcd(1, 0x27, 16, 2)


def test_open_device_char_lcd(monkeypatch):
    FakeBus(monkeypatch)
    d = service.open_device({**DEFAULTS["display"], "driver": "hd44780", "width": 20, "height": 4, "i2c_address": "0x27"})
    assert isinstance(d, charlcd.CharLcd) and d.size == (20, 4)


# ------------------------------------------------------------------------------------------------ Framebuffer
def _fake_fb(tmp_path, monkeypatch, w, h, bpp, stride=None):
    sysfs = tmp_path / "graphics" / "fb1"
    sysfs.mkdir(parents=True)
    (sysfs / "virtual_size").write_text(f"{w},{h}\n")
    (sysfs / "bits_per_pixel").write_text(f"{bpp}\n")
    (sysfs / "stride").write_text(f"{stride or w * bpp // 8}\n")
    (sysfs / "name").write_text("fb_st7796s\n")
    (sysfs / "blank").write_text("0")
    bl = tmp_path / "backlight" / "panel"
    bl.mkdir(parents=True)
    (bl / "max_brightness").write_text("100")
    (bl / "brightness").write_text("100")
    dev = tmp_path / "fb1"
    dev.write_bytes(b"\0" * (stride or w * bpp // 8) * h)
    monkeypatch.setattr(fbdev, "SYSFS", str(tmp_path / "graphics"))
    monkeypatch.setattr(fbdev, "BACKLIGHT", str(tmp_path / "backlight"))
    return dev, sysfs, bl


def test_fb_list_and_rgb565(tmp_path, monkeypatch):
    dev, sysfs, bl = _fake_fb(tmp_path, monkeypatch, 4, 2, 16)
    assert fbdev.list_fbs() == [{"device": "/dev/fb1", "name": "fb_st7796s", "width": 4, "height": 2, "bpp": 16}]
    fb = fbdev.FbDevice(str(dev))
    assert fb.size == (4, 2) and fb.mode == "RGB"
    img = Image.new("RGB", (4, 2), (255, 0, 0))
    img.putpixel((1, 0), (0, 0, 255))
    fb.display(img)
    data = dev.read_bytes()
    assert data[0:2] == bytes.fromhex("00f8") and data[2:4] == bytes.fromhex("1f00")   # RGB565 little-endian
    fb.contrast(128)
    assert (bl / "brightness").read_text() == "50"
    fb.hide()
    assert (sysfs / "blank").read_text() == "1"
    fb.show()
    assert (sysfs / "blank").read_text() == "0"
    fb.cleanup()


def test_fb_32bit_stride_and_rotation(tmp_path, monkeypatch):
    dev, _, _ = _fake_fb(tmp_path, monkeypatch, 3, 2, 32, stride=16)
    fb = fbdev.FbDevice(str(dev), rotate=1)
    assert fb.size == (2, 3)                                               # hochkant
    img = Image.new("RGB", (2, 3), (1, 2, 3))
    fb.display(img)
    data = dev.read_bytes()
    assert data[0:4] == bytes((3, 2, 1, 255)) and data[12:16] == b"\0\0\0\0"   # BGRA, Rest der Zeile unberührt
    assert data[16:20] == bytes((3, 2, 1, 255))


def test_fb_missing():
    with pytest.raises(RuntimeError, match="kein Framebuffer"):
        fbdev.FbDevice("/dev/fb97")


# ------------------------------------------------------------------------------------------------ luma-Treiber
@pytest.fixture
def fake_spi(monkeypatch):
    from luma.core.interface import serial as ser
    monkeypatch.setattr(ser, "spi", lambda **k: ser.noop())
    monkeypatch.setattr(ser, "i2c", lambda **k: ser.noop())
    monkeypatch.setattr(service.control, "GpioLine", lambda *a, **k: type("L", (), {"set": lambda s, v: None, "close": lambda s: None})())


@pytest.mark.parametrize("pid", [p["id"] for p in profiles.PROFILES if p["set"]["driver"] not in ("hd44780", "fbdev")])
def test_open_every_luma_profile(fake_spi, pid):
    p = profiles.BY_ID[pid]
    d = service.open_device({**DEFAULTS["display"], **p["set"]})
    assert d.size == (p["set"]["width"], p["set"]["height"]), pid            # auch ILI9486 quer (luma kann nur hochkant)
    d.display(render.render(render.demo_state("rx"), {}, d.size, d.mode))


def test_st7789_offset(fake_spi):
    d = service.open_device({**DEFAULTS["display"], **profiles.BY_ID["tft114"]["set"]})
    calls = []
    d.command = lambda cmd, *a: calls.append((cmd, a))
    d.data = lambda x: None
    d.display(Image.new("RGB", d.size))
    caset = next(a for c, a in calls if c == 0x2A)
    raset = next(a for c, a in calls if c == 0x2B)
    assert caset[1] == 40 and raset[1] == 53                                # Fenster um den Versatz verschoben


# ------------------------------------------------------------------------------------------------ Webschnittstelle
def test_display_api_meta_and_demo_preview():
    c, gw = make_client()
    login(c)
    m = c.get("/api/admin/display").json()
    assert "hd44780" in m["drivers"] and "fbdev" in m["drivers"] and m["profiles"] and m["lcd_colors"]
    assert m["profile"] == "oled096"
    r = c.post("/api/admin/display/preview", json={"options": {"driver": "hd44780", "width": 16, "height": 2, "lcd_color": "blau",
                                                              "_scene": "demo_rx"}, "scale": 2})
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    r = c.post("/api/admin/display/preview", json={"options": {"driver": "fbdev", "width": 1280, "height": 800, "_scene": "demo_tx"}, "scale": 1})
    assert Image.open(io.BytesIO(r.content)).size == (1280, 800)
    d = c.post("/api/admin/display/detect", json={"i2c_port": 77}).json()
    assert d["addresses"] == [] and isinstance(d["fb"], list)


def test_display_hw_change_restarts(monkeypatch):
    c, gw = make_client()
    login(c)
    started = []

    async def fake_start():
        started.append(1)
    monkeypatch.setattr(gw.display, "start", fake_start)
    r = c.post("/api/admin/config", json={"display": {"lcd_color": "gruen"}})            # nur Stil → kein Neustart
    assert r.status_code == 200 and not started
    r = c.post("/api/admin/config", json={"display": {"gpio_backlight": 18}})            # Hardware → Display neu
    assert r.status_code == 200 and started
    assert gw.db.load_config()["display"]["gpio_backlight"] == 18
