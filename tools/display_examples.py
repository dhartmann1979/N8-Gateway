#!/usr/bin/env python3
"""Beispielbilder aller Display-Vorlagen (0,91″ bis 10,1″) für Doku und Handbuch erzeugen.

    python3 tools/display_examples.py            → docs/screenshots/display/*.png + docs/screenshots/display-uebersicht.png

Je Vorlage zwei Bilder (Funk → FRN und Ruhe) mit Beispieldaten im Stil „N8 Nacht“, kleine Displays vergrößert
(Pixel bleiben scharf). Dazu eine Übersichtstafel im N8-Design mit allen Größen nebeneinander.
"""
from __future__ import annotations

import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from PIL import Image, ImageDraw  # noqa: E402

from n8gateway.db import DEFAULTS  # noqa: E402
from n8gateway.display import profiles, render  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "docs", "screenshots", "display")
SCENES = {"rx": "Funk → FRN", "idle0": "Ruhe"}


def scale_for(p: dict) -> int:
    s = p["set"]
    if s["driver"] == "hd44780":
        return 1
    w = s["width"]
    return 4 if w <= 96 else 3 if w <= 160 else 2 if w <= 320 else 1


def image(p: dict, scene: str) -> Image.Image:
    opt = {**DEFAULTS["display"], **p["set"]}
    if p["set"]["driver"] in ("ssd1306", "sh1106", "ssd1309", "sh1107") and p["id"] == "oled096":
        opt["oled_color"] = "gelbblau"                     # die typische zweifarbige 0,96″
    return Image.open(io.BytesIO(render.preview_png(render.demo_state(scene), opt, scale_for(p)))).convert("RGB")


def overview(imgs: dict) -> Image.Image:
    """Tafel mit allen Vorlagen, gruppiert, im N8-Design (Nachtblau, Cyan-Akzent)."""
    font = render.font
    W, pad, cell = 1600, 28, 240
    blocks = []
    for g, gl in profiles.GROUPS.items():
        items = [p for p in profiles.PROFILES if p["group"] == g]
        blocks.append((gl, items))
    # Höhe ausrechnen
    cols = (W - 2 * pad) // cell
    h = 150
    for _, items in blocks:
        big = [p for p in items if p["group"] == "big" or p["inch"] >= 3.5]
        rows = -(-len(items) // cols) if not big else -(-len(items) // max(1, cols // 2))
        h += 60 + rows * (cell + 50)
    img = Image.new("RGB", (W, h), "#070b17")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 110], fill="#0c1230")
    d.line([0, 110, W, 110], fill="#5ac8fa", width=3)
    d.rounded_rectangle([pad, 28, pad + 74, 82], radius=12, fill="#5ac8fa")
    d.text((pad + 37, 55), "N8", font=font("rajdhani", 44), fill="#070b17", anchor="mm")
    d.text((pad + 96, 36), "N8 GATEWAY · DISPLAYS VON 0,91 BIS 10,1 ZOLL", font=font("rajdhani", 40), fill="#eaf2ff")
    d.text((pad + 96, 80), "Zeichen-LCD · OLED · TFT · HDMI/DSI – Beispielbilder mit Beispieldaten, Stil „N8 Nacht“",
           font=font("inter", 18, False), fill="#7f8db3")
    y = 140
    for gl, items in blocks:
        d.text((pad, y), gl.split(" ", 1)[1].upper(), font=font("rajdhani", 26), fill="#5ac8fa")   # ohne Emoji
        y += 44
        wide = items[0]["group"] == "big" or any(p["inch"] >= 3.5 for p in items)
        x = pad
        row_h = 0
        for p in items:
            cw = cell * 2 if (p["group"] == "big" or p["inch"] >= 3.5) and p["set"]["driver"] != "hd44780" else cell
            if p["set"]["driver"] == "hd44780" and p["set"]["width"] >= 40:
                cw = cell * 2
            if x + cw > W - pad:
                x, y = pad, y + row_h + 50
                row_h = 0
            im = imgs[p["id"]]
            box_w, box_h = cw - 16, (cell if cw == cell else cell * 1.2) - 16
            f = min(box_w / im.width, box_h / im.height, 4.0)
            th = im.resize((max(1, int(im.width * f)), max(1, int(im.height * f))), Image.NEAREST if f >= 1 else Image.LANCZOS)
            d.rounded_rectangle([x, y, x + cw - 8, y + int(box_h) + 8], radius=10, fill="#0c1230", outline="#1d2a5c")
            img.paste(th, (x + (cw - 8 - th.width) // 2, y + (int(box_h) + 8 - th.height) // 2))
            ty = y + int(box_h) + 14
            inch = (f"{p['inch']:.2f}".rstrip("0").rstrip(".")).replace(".", ",") + "″"
            d.rounded_rectangle([x, ty, x + 58, ty + 22], radius=11, fill="#123a52")
            d.text((x + 29, ty + 11), inch, font=font("inter", 14), fill="#5ac8fa", anchor="mm")
            t = p["title"].split(" (")[0]
            d.text((x + 66, ty + 11), render.ellipsize(d, t, font("inter", 14, False), cw - 80), font=font("inter", 14, False),
                   fill="#eaf2ff", anchor="lm")
            row_h = max(row_h, int(box_h) + 40)
            x += cw
        y += row_h + 50
        _ = wide
    return img.crop((0, 0, W, y))


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    first = {}
    for p in profiles.PROFILES:
        for scene in SCENES:
            im = image(p, scene)
            im.save(os.path.join(OUT, f"{p['id']}-{scene.rstrip('0')}.png"), optimize=True)
            if scene == "rx":
                first[p["id"]] = im
        print(f"✓ {p['id']:<11} {p['title']}")
    overview(first).save(os.path.join(ROOT, "docs", "screenshots", "display-uebersicht.png"), optimize=True)
    print("✓ Übersicht docs/screenshots/display-uebersicht.png")


if __name__ == "__main__":
    main()
