#!/usr/bin/env python3
"""Zeichnet die Platinen-Bilder (assets/boards/*.svg) für den N8 Image-Builder im N8schicht-Stil.

Die Stiftleiste wird aus image/boards.json eingefärbt: UART (SA818) cyan, PTT orange, Squelch pink.
Aufruf im Ordner builder:  python3 tool/make_board_svgs.py
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "builder" / "assets" / "boards"
CAT = json.loads((ROOT / "image" / "boards.json").read_text(encoding="utf-8"))
COL = {"uart": "#5ac8fa", "ptt": "#ff9f0a", "sql": "#ff375f", "i2c": "#bf5af2", "spi": "#30d158", "dc": "#66d4cf", "rst": "#66d4cf",
       "audio": "#ffd60a"}

# Maße grob nach den echten Platinen (mm × 4 = Einheiten)
BOARDS = {
    "opi-zero": dict(w=48, h=46, pins=26, header="top", soc="H2+ / H3", eth=(34, 20, 14, 15, "right"),
                     usb=[(0, 30, 13, 6, "left")], micro=(4, 46, 8, 3), sd=(34, 46, 12, 3), ant=(3, 14), board="opi-zero"),
    "opi-zero3": dict(w=50, h=55, pins=26, header="top", soc="H616 / H618", eth=(0, 22, 16, 15, "left"),
                      usb=[(34, 55, 13, 6, "bottom")], micro=(20, 55, 8, 3), sd=(34, 0, 12, 3), hdmi=(4, 55, 12, 4), board="opi-zero3"),
    "nanopi-neo": dict(w=40, h=40, pins=24, header="top", soc="H3 / H5", eth=(24, 8, 16, 15, "right"),
                       usb=[(26, 40, 13, 6, "bottom")], micro=(4, 40, 8, 3), sd=(0, 16, 3, 12), board="nanopi-neo", audio=(3, 33, 4)),
    "rockpi-s": dict(w=38, h=38, pins=26, header="top", soc="RK3308", eth=(24, 14, 14, 13, "right"),
                     usb=[(24, 30, 13, 6, "right")], micro=(4, 38, 8, 3), sd=(0, 14, 3, 11), board="rockpi-s", pins2=26),
    "rpi": dict(w=85, h=56, pins=40, header="top", soc="BCM27xx", eth=(70, 38, 15, 16, "right"),
                usb=[(70, 3, 15, 14, "right"), (70, 20, 15, 14, "right")], micro=(8, 56, 8, 3), hdmi=(26, 56, 14, 4), sd=(0, 22, 3, 12),
                board="rpi"),
    "tinker": dict(w=85, h=56, pins=40, header="top", soc="RK3288", eth=(70, 38, 15, 16, "right"),
                   usb=[(70, 3, 15, 14, "right"), (70, 20, 15, 14, "right")], micro=(8, 56, 8, 3), hdmi=(30, 56, 14, 4), sd=(0, 22, 3, 12),
                   board="tinker"),
}


def svg(name, d):
    s = 4  # Einheiten je mm
    pad = 22
    W, H = d["w"] * s, d["h"] * s
    vb_w, vb_h = W + 2 * pad, H + 2 * pad + 18
    board = next(b for b in CAT["boards"] if b["id"] == d["board"])
    use = {p["pin"]: p.get("use") for p in board.get("pins", [])}
    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb_w} {vb_h}" width="{vb_w}" height="{vb_h}">')
    o.append('<defs><linearGradient id="pcb" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#16224f"/>'
             '<stop offset="1" stop-color="#0c1230"/></linearGradient>'
             '<linearGradient id="chip" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2a3358"/>'
             '<stop offset="1" stop-color="#151b36"/></linearGradient>'
             '<linearGradient id="metal" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#dfe6f3"/>'
             '<stop offset="1" stop-color="#9aa6bd"/></linearGradient></defs>')
    o.append(f'<g transform="translate({pad},{pad})">')
    o.append(f'<rect x="0" y="0" width="{W}" height="{H}" rx="14" fill="url(#pcb)" stroke="#5ac8fa" stroke-opacity=".55" stroke-width="2"/>')
    for (hx, hy) in [(14, 14), (W - 14, 14), (14, H - 14), (W - 14, H - 14)]:
        o.append(f'<circle cx="{hx}" cy="{hy}" r="7" fill="#070b17" stroke="#ffd60a" stroke-opacity=".8" stroke-width="2"/>')

    def box(x, y, w, h, side, fill="url(#metal)", label=None):
        X, Y, Ww, Hh = x * s, y * s, w * s, h * s
        if side == "right":
            X += 6
        elif side == "left":
            X -= 6
        elif side == "bottom":
            Y += 4
        elif side == "top":
            Y -= 6
        o.append(f'<rect x="{X}" y="{Y - (Hh if side == "bottom" else 0)}" width="{Ww}" height="{Hh}" rx="3" fill="{fill}" stroke="#070b17" stroke-width="1.5"/>')

    if "eth" in d:
        x, y, w, h, side = d["eth"]
        box(x, y, w, h, side)
    for (x, y, w, h, side) in d.get("usb", []):
        box(x, y, w, h, side)
    if "micro" in d:
        x, y, w, h = d["micro"]
        box(x, y, w, h, "bottom")
    if "hdmi" in d:
        x, y, w, h = d["hdmi"]
        box(x, y, w, h, "bottom")
    if "sd" in d:
        x, y, w, h = d["sd"]
        o.append(f'<rect x="{x * s - (4 if w < 5 else 0)}" y="{y * s - (4 if y else 0) if y else -4}" width="{w * s}" height="{h * s}" rx="2" fill="#ff9f0a" fill-opacity=".85"/>')
    if "ant" in d:
        x, y = d["ant"]
        o.append(f'<circle cx="{x * s + 10}" cy="{y * s + 34}" r="6" fill="url(#metal)"/>')
    # SoC
    cx, cy = W * 0.42, H * 0.55
    o.append(f'<rect x="{cx - 46}" y="{cy - 46}" width="92" height="92" rx="8" fill="url(#chip)" stroke="#9bd8ff" stroke-opacity=".35"/>')
    o.append(f'<text x="{cx}" y="{cy + 6}" text-anchor="middle" font-family="Inter, sans-serif" font-weight="700" font-size="15" fill="#b4e2ff">{d["soc"]}</text>')

    # Stiftleiste oben, Pin 1 links unten in der Reihe der ungeraden Pins
    n = d["pins"] // 2
    pitch = 2.54 * s
    hx0 = (W - (n - 1) * pitch) / 2 if name != "opi-zero" else W - 8 - (n - 1) * pitch
    if name in ("rpi", "tinker", "opi-zero", "nanopi-neo", "rockpi-s"):
        hx0 = 7 * s
    hy_odd, hy_even = 14 + pitch + 4, 14 + 4
    o.append(f'<rect x="{hx0 - pitch / 2 - 2}" y="{hy_even - pitch / 2 - 2}" width="{n * pitch + 4}" height="{2 * pitch + 4}" rx="4" fill="#070b17" fill-opacity=".85"/>')
    for i in range(n):
        for pin, py in ((2 * i + 1, hy_odd), (2 * i + 2, hy_even)):
            x = hx0 + i * pitch
            c = COL.get(use.get(pin) or "", None)
            if pin == 1:
                o.append(f'<rect x="{x - 4.6}" y="{py - 4.6}" width="9.2" height="9.2" fill="{c or "#ffd60a"}"/>')
            else:
                o.append(f'<circle cx="{x}" cy="{py}" r="{4.6 if c else 3.6}" fill="{c or "#c9d3e6"}"/>')
    o.append(f'<text x="{hx0 - pitch / 2 - 4}" y="{hy_odd + pitch + 8}" font-family="Inter, sans-serif" font-size="11" fill="#ffd60a">1</text>')
    if "pins2" in d:  # zweite Leiste unten (ROCK Pi S: Header 2, Pin 27–52)
        n2 = d["pins2"] // 2
        hy2_odd, hy2_even = H - 14 - pitch - 4, H - 14 - 4
        o.append(f'<rect x="{hx0 - pitch / 2 - 2}" y="{hy2_odd - pitch / 2 - 2}" width="{n2 * pitch + 4}" height="{2 * pitch + 4}" rx="4" fill="#070b17" fill-opacity=".85"/>')
        for i in range(n2):
            for pin, py in ((d["pins"] + 2 * i + 1, hy2_odd), (d["pins"] + 2 * i + 2, hy2_even)):
                x = hx0 + i * pitch
                c = COL.get(use.get(pin) or "", None)
                o.append(f'<circle cx="{x}" cy="{py}" r="{4.6 if c else 3.6}" fill="{c or "#c9d3e6"}"/>')
    if "audio" in d:  # kleine Audio-Leiste (NanoPi NEO)
        ax, ay, an = d["audio"]
        o.append(f'<rect x="{ax * s - 5}" y="{ay * s - 5}" width="{an * 2.0 * s + 2}" height="10" rx="3" fill="#070b17" fill-opacity=".85"/>')
        for i in range(an):
            o.append(f'<circle cx="{ax * s + i * 2.0 * s}" cy="{ay * s}" r="3" fill="{COL["audio"]}"/>')
    o.append('</g>')
    # Legende
    ly = vb_h - 10
    lx = pad
    for key, txt in (("uart", "SA818 UART"), ("ptt", "PTT"), ("sql", "Squelch")):
        if key in use.values():
            o.append(f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{COL[key]}"/>'
                     f'<text x="{lx + 14}" y="{ly}" font-family="Inter, sans-serif" font-size="11" fill="#f5f7fb">{txt}</text>')
            lx += 22 + len(txt) * 6.6
    o.append('</svg>')
    return "\n".join(o)


OUT.mkdir(parents=True, exist_ok=True)
for name, d in BOARDS.items():
    (OUT / f"{name}.svg").write_text(svg(name, d) + "\n", encoding="utf-8")
    print("assets/boards/%s.svg" % name)
