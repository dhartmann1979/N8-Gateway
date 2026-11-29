"""Zeichnet das Gerätedisplay mit Pillow – für jede Größe von 128×32 bis 480×320, einfarbig (OLED) oder farbig (LCD).

Die gleiche Funktion liefert das Bild für das echte Display (``service.py``) und die Vorschau im Adminbereich, damit
man Stil und Optik ohne Hardware einstellen kann.

Aufbau (je nach Größe mehr oder weniger davon):
    Kopfzeile   „N8 GATEWAY“ · LEDs RX / TX / NET
    Hauptzeile  Sprecher (aus FRN oder vom Funk) bzw. „QRV“ und die Frequenz
    Unterzeile  Raum, Kanal, Ton
    Pegel       Balken, segmentiert, mit Spitzenwert
    Fußzeile    Uhrzeit, IP-Adresse (nur am Gerät, nie im Netz)
"""
from __future__ import annotations

import os
import time
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")

# Stile – gleiche Farbsprache wie die N8-Oberflächen: RX Magenta, TX Rot, OK Grün, Akzent Cyan
STYLES: dict[str, dict] = {
    "n8nacht": {"title": "N8 Nacht", "bg": "#070b17", "panel": "#0c1230", "fg": "#eaf2ff", "dim": "#7f8db3", "accent": "#5ac8fa",
                "rx": "#ff2dd1", "tx": "#ff453a", "ok": "#30d158", "warn": "#ffd60a", "line": "#1d2a5c"},
    "oled": {"title": "OLED Schwarz", "bg": "#000000", "panel": "#000000", "fg": "#ffffff", "dim": "#8a8a8a", "accent": "#00e5ff",
             "rx": "#ff40d0", "tx": "#ff3b30", "ok": "#32d74b", "warn": "#ffd60a", "line": "#2a2a2a"},
    "bernstein": {"title": "Bernstein-LCD", "bg": "#1a0f00", "panel": "#2a1800", "fg": "#ffb000", "dim": "#a06a00", "accent": "#ffcf4d",
                  "rx": "#ffd27a", "tx": "#ff6a00", "ok": "#ffcf4d", "warn": "#fff1c2", "line": "#4a2c00"},
    "gruen": {"title": "Grün-LCD", "bg": "#0a160a", "panel": "#102410", "fg": "#8cff7a", "dim": "#4f9a45", "accent": "#c8ffb8",
              "rx": "#e2ffd9", "tx": "#ffef5a", "ok": "#8cff7a", "warn": "#ffef5a", "line": "#1f3d1c"},
    "arktis": {"title": "Arktis Weiß", "bg": "#eef3f8", "panel": "#dfe8f2", "fg": "#0b1b2b", "dim": "#5a6b7e", "accent": "#0a84ff",
               "rx": "#c2189b", "tx": "#d70015", "ok": "#1f8a3a", "warn": "#a86b00", "line": "#c3d0de"},
    "kontrast": {"title": "Hoher Kontrast", "bg": "#000000", "panel": "#000000", "fg": "#ffff00", "dim": "#ffffff", "accent": "#00ffff",
                 "rx": "#ff00ff", "tx": "#ff0000", "ok": "#00ff00", "warn": "#ffffff", "line": "#ffffff"},
}
FONTS = {"rajdhani": ("Rajdhani-600.ttf", "Rajdhani-700.ttf"), "inter": ("Inter-400.ttf", "Inter-700.ttf"),
         "ibmplex": ("IBMPlexSans-400.ttf", "IBMPlexSans-700.ttf"), "exo2": ("Exo2-600.ttf", "Exo2-700.ttf"),
         "barlow": ("Barlow-600.ttf", "Barlow-700.ttf"), "jetbrains": ("JetBrainsMono-400.ttf", "JetBrainsMono-700.ttf")}
FONT_TITLES = {"rajdhani": "Rajdhani (N8)", "inter": "Inter", "ibmplex": "IBM Plex Sans", "exo2": "Exo 2", "barlow": "Barlow",
               "jetbrains": "JetBrains Mono"}
LAYOUTS = {"standard": "Standard – Sprecher, Frequenz, Pegel", "gross": "Groß – Rufzeichen so groß wie möglich",
           "pegel": "Pegel – große Pegelanzeige mit Verlauf", "minimal": "Minimal – nur das Nötigste"}
IDLE = {"status": "Status (Frequenz, Raum, zuletzt gehört)", "uhr": "Uhr", "logo": "N8-Logo"}
MONO_COLORS = {"weiss": ("#000000", "#ffffff"), "blau": ("#000814", "#59c7ff"), "gelbblau": ("#000814", "#59c7ff"),
               "gelb": ("#0a0800", "#ffd60a"), "gruen": ("#000a00", "#45ff7a")}

# Treiber: Größe, Farbe, Bus – für die Auswahl im Adminbereich und die Vorschau
DRIVERS: dict[str, dict] = {
    "ssd1306": {"title": "SSD1306 OLED (0,96″/0,91″)", "bus": ("i2c", "spi"), "mode": "1", "sizes": [(128, 64), (128, 32), (96, 16), (64, 48)]},
    "sh1106": {"title": "SH1106 OLED (1,3″)", "bus": ("i2c", "spi"), "mode": "1", "sizes": [(128, 64)]},
    "ssd1309": {"title": "SSD1309 OLED (2,42″)", "bus": ("i2c", "spi"), "mode": "1", "sizes": [(128, 64)]},
    "sh1107": {"title": "SH1107 OLED (1,5″ hochkant)", "bus": ("i2c", "spi"), "mode": "1", "sizes": [(128, 128), (64, 128)]},
    "ssd1327": {"title": "SSD1327 OLED Graustufen (1,5″)", "bus": ("i2c", "spi"), "mode": "L", "sizes": [(128, 128)]},
    "ssd1322": {"title": "SSD1322 OLED Graustufen (3,12″)", "bus": ("spi",), "mode": "L", "sizes": [(256, 64)]},
    "ssd1331": {"title": "SSD1331 OLED Farbe (0,95″)", "bus": ("spi",), "mode": "RGB", "sizes": [(96, 64)]},
    "ssd1351": {"title": "SSD1351 OLED Farbe (1,5″)", "bus": ("spi",), "mode": "RGB", "sizes": [(128, 128), (128, 96)]},
    "st7735": {"title": "ST7735 TFT (0,96″–1,8″)", "bus": ("spi",), "mode": "RGB", "sizes": [(160, 128), (160, 80), (128, 128)]},
    "st7789": {"title": "ST7789 TFT (1,3″–2,0″)", "bus": ("spi",), "mode": "RGB", "sizes": [(240, 240), (320, 240), (240, 135), (280, 240)]},
    "ili9341": {"title": "ILI9341 TFT (2,4″–2,8″)", "bus": ("spi",), "mode": "RGB", "sizes": [(320, 240)]},
    "ili9486": {"title": "ILI9486 TFT (3,5″)", "bus": ("spi",), "mode": "RGB", "sizes": [(480, 320)]},
    "ili9488": {"title": "ILI9488 TFT (3,5″)", "bus": ("spi",), "mode": "RGB", "sizes": [(480, 320)]},
}


def hexrgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


@lru_cache(maxsize=256)
def font(name: str, size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    if name == "dseg":
        f = "DSEG7Classic-Bold.ttf"
    else:
        f = FONTS.get(name, FONTS["rajdhani"])[1 if bold else 0]
    try:
        return ImageFont.truetype(os.path.join(FONT_DIR, f), max(6, int(size)))
    except OSError:
        return ImageFont.load_default()


def fit(draw: ImageDraw.ImageDraw, text: str, fname: str, max_w: int, max_h: int, bold: bool = True, min_size: int = 7):  # noqa: ANN201
    """Größte Schrift, mit der ``text`` in max_w × max_h passt."""
    size = max(min_size, int(max_h * 1.25))
    while size > min_size:
        f = font(fname, size, bold)
        l, t, r, b = draw.textbbox((0, 0), text, font=f)
        if r - l <= max_w and b - t <= max_h:
            return f
        size -= 1
    return font(fname, min_size, bold)


def ellipsize(draw: ImageDraw.ImageDraw, text: str, f, max_w: int) -> str:  # noqa: ANN001
    if draw.textlength(text, font=f) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=f) > max_w:
        text = text[:-1]
    return text + "…"


def _talk_time(since: float | None) -> str:
    if not since:
        return ""
    d = max(0, int(time.time() - since))
    return f"{d // 60:02d}:{d % 60:02d}"


def _ago(ts: float | None) -> str:
    if not ts:
        return ""
    s = time.time() - ts
    return "gerade" if s < 60 else f"{int(s // 60)} min" if s < 3600 else f"{int(s // 3600)} h" if s < 86400 else f"{int(s // 86400)} d"


class Ctx:
    def __init__(self, img: Image.Image, st: dict, opt: dict) -> None:
        self.img, self.d = img, ImageDraw.Draw(img)
        self.w, self.h = img.size
        self.st, self.o = st, opt
        self.p = {k: hexrgb(v) for k, v in STYLES.get(opt.get("style", "n8nacht"), STYLES["n8nacht"]).items() if k != "title"}
        self.f = opt.get("font", "rajdhani")
        self.mono = bool(opt.get("mono"))
        if self.mono:
            self.d.fontmode = "1"                      # einfarbig: ohne Kantenglättung, sonst zerfallen kleine Schriften

    def col(self, k: str) -> tuple:
        if self.mono:                                 # einfarbig: alles, was nicht Hintergrund ist, leuchtet
            return (0, 0, 0) if k in ("bg", "panel") else (255, 255, 255)
        return self.p[k]


def _leds_width(c: Ctx, h: int) -> int:
    f = font(c.f, max(7, int(h * 0.9)), True)
    return sum(int(c.d.textlength(t, font=f)) + 4 + max(2, h // 3) for t in ("RX", "TX", "NET")) - max(2, h // 3)


def _leds(c: Ctx, x: int, y: int, h: int) -> int:
    """RX/TX/NET als kleine Kästchen; gibt die Breite zurück."""
    st = c.st
    items = [("RX", "rx", st.get("rx")), ("TX", "tx", st.get("tx")), ("NET", "ok", st.get("net"))]
    f = font(c.f, max(7, int(h * 0.9)), True)
    cx = x
    for lbl, colk, on in items:
        tw = int(c.d.textlength(lbl, font=f)) + 4
        if on:
            c.d.rectangle([cx, y, cx + tw, y + h], fill=c.col(colk))
            c.d.text((cx + 2, y + h / 2), lbl, font=f, fill=c.col("bg"), anchor="lm")
        else:
            c.d.rectangle([cx, y, cx + tw, y + h], outline=c.col("dim"))
            c.d.text((cx + 2, y + h / 2), lbl, font=f, fill=c.col("dim"), anchor="lm")
        cx += tw + max(2, h // 3)
    return cx - x


def _header(c: Ctx, h: int) -> None:
    c.d.rectangle([0, 0, c.w, h - 1], fill=c.col("panel"))
    if not c.mono:
        c.d.line([0, h - 1, c.w, h - 1], fill=c.col("line"))
    pad = max(2, h // 6)
    lh = h - 2 * pad
    led_h = max(7, int(lh * (0.8 if c.w >= 160 else 1)))
    led_w = _leds_width(c, led_h)
    title = c.o.get("header_text") or "N8 GATEWAY"
    pill = c.d.textlength("N8", font=font(c.f, max(7, int(lh * 0.95)), True)) + 6
    if c.w >= 160:
        c.d.rounded_rectangle([pad, pad, pad + pill, pad + lh], radius=max(1, lh // 4), fill=c.col("accent"))
        c.d.text((pad + pill / 2, pad + lh / 2), "N8", font=font(c.f, max(7, int(lh * 0.95)), True), fill=c.col("bg"), anchor="mm")
        tx = pad + pill + pad * 2
        title = title.replace("N8 ", "", 1) if title.upper().startswith("N8 ") else title
    else:
        tx = pad
    tf = fit(c.d, title, c.f, int(c.w - led_w - tx - pad * 3), lh)
    c.d.text((tx, h / 2), ellipsize(c.d, title, tf, c.w - led_w - tx - pad * 3), font=tf, fill=c.col("fg"), anchor="lm")
    _leds(c, c.w - led_w - pad, pad + (lh - led_h) // 2, led_h)


def _level(c: Ctx, x: int, y: int, w: int, h: int) -> None:
    lvl = float(c.st.get("level", -90) or -90)
    pk = float(c.st.get("peak", lvl) or lvl)
    n = max(8, min(40, w // max(3, h // 2 + 2)))
    gap = 1 if w / n < 6 else 2
    sw = (w - gap * (n - 1)) / n
    lit = max(0, min(n, round((lvl + 60) / 60 * n)))
    pki = max(0, min(n, round((pk + 60) / 60 * n))) - 1
    for i in range(n):
        db = -60 + (i + 1) * 60 / n
        colk = "tx" if db > -6 else "warn" if db > -18 else "ok"
        x0 = x + i * (sw + gap)
        if i < lit or i == pki:
            c.d.rectangle([x0, y, x0 + sw - 1, y + h - 1], fill=c.col(colk))
        elif not c.mono:
            c.d.rectangle([x0, y, x0 + sw - 1, y + h - 1], fill=c.col("line"))
        elif i % 4 == 0:
            c.d.point((x0 + sw / 2, y + h / 2), fill=c.col("dim"))


def _wave(c: Ctx, x: int, y: int, w: int, h: int) -> None:
    hist = list(c.st.get("history") or [])[-w:]
    c.d.rectangle([x, y, x + w - 1, y + h - 1], outline=c.col("line") if not c.mono else c.col("dim"))
    mid = y + h / 2
    colk = "tx" if c.st.get("tx") else "rx"
    for i, v in enumerate(hist):
        a = max(0.0, min(1.0, (float(v) + 60) / 60)) * (h / 2 - 1)
        if a >= 1:
            c.d.line([x + w - len(hist) + i, mid - a, x + w - len(hist) + i, mid + a], fill=c.col(colk))


def render(st: dict, opt: dict, size: tuple[int, int], mode: str = "RGB") -> Image.Image:
    """Ein Bild des Displays. ``st``: Zustand (siehe ``service.state_for``), ``opt``: Einstellungen ``display``."""
    w, h = size
    mono = mode == "1"
    o = dict(opt, mono=mono or opt.get("mono"))
    img = Image.new("RGB", (w, h), (0, 0, 0))
    c = Ctx(img, st, o)
    c.d.rectangle([0, 0, w, h], fill=c.col("bg"))
    shift = int(opt.get("_shift", 0))
    if st.get("off"):
        return _finish(img, mode, o)
    active = st.get("talker")
    idle_mode = opt.get("idle_screen", "status")
    if not active and not st.get("tx") and idle_mode in ("uhr", "logo") and st.get("idle_s", 0) > 20:
        (_clock_screen if idle_mode == "uhr" else _logo_screen)(c, shift)
        return _finish(img, mode, o)
    if h <= 40:
        _tiny(c, shift)
    else:
        _main(c, shift)
    return _finish(img, mode, o)


def _finish(img: Image.Image, mode: str, o: dict) -> Image.Image:
    if mode == "1":
        g = img.convert("L")
        out = g.point(lambda v: 255 if v > 60 else 0).convert("1")
        if o.get("invert"):
            from PIL import ImageOps
            out = ImageOps.invert(out.convert("L")).convert("1")
        return out
    if mode == "L":
        return img.convert("L")
    return img


def _tiny(c: Ctx, shift: int) -> None:
    """128×32 und kleiner: zwei Zeilen."""
    st, w, h = c.st, c.w, c.h
    top = h // 2 - 1
    lw = _leds_width(c, max(7, top - 3))
    _leds(c, w - lw - 1, 1, max(7, top - 3))
    t = st.get("talker")
    l1 = (t or {}).get("call") or ("TX " + (st.get("tx_name") or "") if st.get("tx") else "QRV")
    f1 = fit(c.d, l1, c.f, w - lw - 4, top - 1)
    c.d.text((1 + shift % 2, top / 2 + 1), ellipsize(c.d, l1, f1, w - lw - 4), font=f1, fill=c.col("fg"), anchor="lm")
    l2 = st.get("freq") or ""
    if c.o.get("show_clock", True) and not t:
        l2 = f"{l2}  {time.strftime('%H:%M')}".strip()
    f2 = fit(c.d, l2 or " ", c.f, w - 2, h - top - 2, bold=False)
    if t and c.o.get("show_level", True):
        _level(c, 1, top + 3, w - 2, h - top - 5)
    else:
        c.d.text((1, top + (h - top) / 2), ellipsize(c.d, l2, f2, w - 2), font=f2, fill=c.col("dim"), anchor="lm")


def _main(c: Ctx, shift: int) -> None:
    st, w, h, o = c.st, c.w, c.h, c.o
    big = w >= 200
    hh = max(11, min(30, h // (6 if big else 5)))
    _header(c, hh)
    pad = max(2, w // 64) + (shift % 2)
    y = hh + max(2, h // 32)
    foot_h = max(9, min(22, h // 8)) if (o.get("show_clock", True) or o.get("show_ip")) and h >= 64 else 0
    lvl_h = max(4, min(16, h // 12)) if o.get("show_level", True) else 0
    layout = o.get("layout", "standard")
    if layout == "pegel" and h >= 64:
        lvl_h = max(lvl_h, h // 6)
    bottom = h - foot_h - (2 if foot_h else 0)
    t = st.get("talker")
    tx = st.get("tx")
    # Zustand: wer spricht
    if t:
        colk = "rx" if t.get("dir") == "rx" else "tx"
        kicker = ("FUNK » FRN" if t.get("dir") == "rx" else "FRN » FUNK") + (f"  {_talk_time(t.get('since'))}" if t.get("since") else "")
        name, sub = t.get("call") or "?", t.get("name") or ""
    elif tx:
        colk, kicker, name, sub = "tx", "SENDET", st.get("tx_name") or "TX", ""
    else:
        colk, kicker, name, sub = "accent", "QRV · BEREIT" if st.get("net") else "OFFLINE", st.get("callsign") or "N8 GATEWAY", ""
    kh = max(7, int((h - hh) * (0.10 if big else 0.13)))
    if h >= 64 and layout != "minimal" and (kh >= 9 or not c.mono):
        kf = font(c.f, kh, True)
        c.d.text((pad, y), ellipsize(c.d, kicker, kf, w - 2 * pad), font=kf, fill=c.col(colk), anchor="lt")
        y += kh + max(1, h // 40)
    avail = bottom - y - lvl_h - (max(2, h // 32) if lvl_h else 0)
    want_sub = (sub or st.get("freq") or st.get("room")) and layout != "gross" and avail > 26
    name_h = int(avail * (0.58 if want_sub else 0.92)) if layout != "gross" else int(avail * 0.95)
    if layout == "pegel":
        name_h = int(avail * 0.5)
    nf = fit(c.d, name, c.f, w - 2 * pad, name_h, min_size=8)
    c.d.text((pad, y), ellipsize(c.d, name, nf, w - 2 * pad), font=nf, fill=c.col("fg"), anchor="lt")
    y += c.d.textbbox((0, 0), "Ag", font=nf)[3] + max(1, h // 48)
    if want_sub:
        parts = []
        if sub:
            parts.append(sub)
        if o.get("show_freq", True) and st.get("freq"):
            parts.append(st["freq"])
        if o.get("show_room", True) and st.get("room") and (not t or t.get("dir") != "rx"):
            parts.append(st["room"])
        if not t and st.get("last"):
            parts.append(f"zuletzt {st['last']} · {_ago(st.get('last_ts'))}")
        line = "  ·  ".join(parts)
        rest = bottom - y - lvl_h - 2
        sf = font(c.f, max(7, min(int(rest * 0.8), int((h - hh) * 0.11))), False)
        lines = [line]
        if big and rest > 2.6 * sf.size and len(parts) > 1:
            lines = parts[:max(1, int(rest // (sf.size * 1.25)))]
        for ln in lines:
            c.d.text((pad, y), ellipsize(c.d, ln, sf, w - 2 * pad), font=sf, fill=c.col("dim"), anchor="lt")
            y += int(sf.size * 1.2)
    if lvl_h:
        ly = bottom - lvl_h
        if layout == "pegel" and h >= 96:
            _wave(c, pad, ly, w - 2 * pad, lvl_h)
        else:
            _level(c, pad, ly, w - 2 * pad, lvl_h)
    if foot_h:
        fy = h - foot_h
        c.d.line([0, fy - 1, w, fy - 1], fill=c.col("line") if not c.mono else c.col("dim"))
        ff = font("jetbrains", max(7, int(foot_h * 0.8)), False)
        left = st.get("ip", "") if o.get("show_ip") else (st.get("rssi_txt") or "")
        if left:
            c.d.text((pad, fy + foot_h / 2), left, font=ff, fill=c.col("dim"), anchor="lm")
        if o.get("show_clock", True):
            c.d.text((w - pad, fy + foot_h / 2), time.strftime("%H:%M:%S" if big else "%H:%M"), font=ff, fill=c.col("dim"), anchor="rm")


def _clock_screen(c: Ctx, shift: int) -> None:
    w, h = c.w, c.h
    txt = time.strftime("%H:%M")
    f = fit(c.d, txt, "dseg", int(w * 0.9), int(h * 0.55))
    x = w / 2 + (shift % 5) - 2
    c.d.text((x, h * 0.42), txt, font=f, fill=c.col("accent"), anchor="mm")
    sub = f"{time.strftime('%d.%m.%Y')}  {c.st.get('freq') or ''}".strip()
    sf = fit(c.d, sub, c.f, int(w * 0.95), max(7, int(h * 0.16)), bold=False)
    c.d.text((x, h * 0.82), sub, font=sf, fill=c.col("dim"), anchor="mm")


def _logo_screen(c: Ctx, shift: int) -> None:
    w, h = c.w, c.h
    s = int(min(w, h) * 0.5)
    x0, y0 = (w - s) / 2 + (shift % 5) - 2, h * 0.08
    c.d.rounded_rectangle([x0, y0, x0 + s, y0 + s], radius=s // 5, fill=c.col("accent") if not c.mono else None,
                          outline=c.col("accent"), width=max(1, s // 24))
    f = fit(c.d, "N8", c.f, int(s * 0.8), int(s * 0.6))
    c.d.text((x0 + s / 2, y0 + s / 2), "N8", font=f, fill=c.col("bg") if not c.mono else c.col("fg"), anchor="mm")
    tf = fit(c.d, "GATEWAY", c.f, int(w * 0.9), max(7, int(h * 0.18)))
    c.d.text((w / 2, y0 + s + (h - y0 - s) / 2), "GATEWAY", font=tf, fill=c.col("fg"), anchor="mm")


def preview_png(st: dict, opt: dict, scale: int = 1) -> bytes:
    """PNG für die Vorschau im Browser – einfarbige OLEDs in der Leuchtfarbe des gewählten Panels."""
    import io
    drv = DRIVERS.get(opt.get("driver", "ssd1306"), DRIVERS["ssd1306"])
    w, h = int(opt.get("width", 128)), int(opt.get("height", 64))
    rot = int(opt.get("rotate", 0)) % 4
    if rot in (1, 3):
        w, h = h, w
    img = render(st, opt, (w, h), drv["mode"])
    if drv["mode"] == "1":
        bg, fg = MONO_COLORS.get(opt.get("oled_color", "weiss"), MONO_COLORS["weiss"])
        rgb = Image.new("RGB", img.size, hexrgb(bg))
        rgb.paste(Image.new("RGB", img.size, hexrgb(fg)), mask=img.convert("L"))
        if opt.get("oled_color") == "gelbblau" and img.size[1] >= 64:          # zweifarbige 0,96″: obere 16 Zeilen gelb
            top = Image.new("RGB", (img.size[0], 16), hexrgb("#ffd60a"))
            rgb.paste(top, (0, 0), mask=img.convert("L").crop((0, 0, img.size[0], 16)))
        img = rgb
    elif drv["mode"] == "L":
        img = img.convert("RGB")
    if scale > 1:
        img = img.resize((img.size[0] * scale, img.size[1] * scale), Image.NEAREST)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()
