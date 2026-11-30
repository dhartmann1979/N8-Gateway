#!/usr/bin/env python3
"""N8 Image-Builder – App-Icon und Schriftzug erzeugen (SVG → PNG über Chromium, danach .ico/.icns-Größen).

Aufruf (im Ordner builder/):  python3 tool/make_branding.py
Braucht: node mit playwright (Chromium), Pillow.
"""
import json
import os
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"

FONT_CSS = f"""
@font-face {{ font-family: Exo2; font-weight: 700; src: url('file://{FONTS}/Exo2-700.ttf'); }}
@font-face {{ font-family: Exo2; font-weight: 600; src: url('file://{FONTS}/Exo2-600.ttf'); }}
@font-face {{ font-family: Inter; font-weight: 700; src: url('file://{FONTS}/Inter-700.ttf'); }}
"""

# Gemeinsame Definitionen: Nachthimmel, Mond, Pillen-Verlauf (N8schicht), SD-Karte in Blau
DEFS = """
<defs>
  <linearGradient id="sky" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#14204A"/><stop offset=".55" stop-color="#0C1230"/><stop offset="1" stop-color="#251055"/>
  </linearGradient>
  <radialGradient id="moon" cx=".35" cy=".3" r=".8">
    <stop offset="0" stop-color="#FFE45C"/><stop offset=".6" stop-color="#FFD60A"/><stop offset="1" stop-color="#FF9F0A"/>
  </radialGradient>
  <linearGradient id="card" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#5AC8FA"/><stop offset="1" stop-color="#2F6BFF"/>
  </linearGradient>
  <linearGradient id="pill" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#FF9F0A"/><stop offset="1" stop-color="#FF375F"/>
  </linearGradient>
  <linearGradient id="title" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#B4E2FF"/>
  </linearGradient>
  <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
    <feGaussianBlur stdDeviation="18" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%">
    <feDropShadow dx="0" dy="14" stdDeviation="16" flood-color="#000" flood-opacity=".45"/>
  </filter>
</defs>
"""


def icon_body() -> str:
    """Icon auf 1024×1024: Nachthimmel, Mond, SD-Karte mit „N8“, Pfeil aufs Image, Pille IMAGE-BUILDER."""
    stars = "".join(
        f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff" opacity="{o}"/>'
        for x, y, r, o in [(610, 150, 6, .9), (860, 420, 5, .7), (150, 520, 5, .6), (520, 260, 4, .6), (900, 230, 4, .5), (220, 760, 4, .5)]
    )
    sparkle = '<path d="M500 110 l14 40 40 14 -40 14 -14 40 -14 -40 -40 -14 40 -14z" fill="#fff"/>'
    # SD-Karte (abgeschrägte Ecke oben rechts), Kontakte oben
    card = """
    <g filter="url(#shadow)" transform="translate(300 250)">
      <path d="M40 0 H330 L440 110 V540 a40 40 0 0 1 -40 40 H40 a40 40 0 0 1 -40 -40 V40 a40 40 0 0 1 40 -40z" fill="url(#card)"/>
      <path d="M40 0 H330 L440 110 V540 a40 40 0 0 1 -40 40 H40 a40 40 0 0 1 -40 -40 V40 a40 40 0 0 1 40 -40z" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="10"/>
      <g fill="#0C1230" opacity=".55">
        <rect x="70" y="40" width="34" height="96" rx="8"/><rect x="128" y="40" width="34" height="96" rx="8"/>
        <rect x="186" y="40" width="34" height="96" rx="8"/><rect x="244" y="40" width="34" height="96" rx="8"/>
        <rect x="302" y="60" width="34" height="76" rx="8"/>
      </g>
      <text x="220" y="420" text-anchor="middle" font-family="Exo2" font-weight="700" font-size="250" fill="#fff" letter-spacing="-6">N8</text>
    </g>
    """
    # Pfeil nach unten (Image wird auf die Karte geschrieben), oranger Kreis unten rechts
    arrow = """
    <g transform="translate(760 640)" filter="url(#shadow)">
      <circle r="120" fill="url(#pill)"/>
      <circle r="120" fill="none" stroke="#fff" stroke-opacity=".7" stroke-width="10"/>
      <path d="M0 -62 V40 M-46 -4 L0 46 L46 -4" fill="none" stroke="#fff" stroke-width="26" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M-56 72 H56" stroke="#fff" stroke-width="22" stroke-linecap="round"/>
    </g>
    """
    pill = """
    <g transform="translate(512 905)">
      <rect x="-330" y="-62" width="660" height="124" rx="62" fill="url(#pill)"/>
      <text y="26" text-anchor="middle" font-family="Exo2" font-weight="700" font-size="68" fill="#fff" letter-spacing="6">IMAGE-BUILDER</text>
    </g>
    """
    return f"""
    <clipPath id="frame"><rect x="32" y="32" width="960" height="960" rx="210"/></clipPath>
    <rect x="32" y="32" width="960" height="960" rx="210" fill="url(#sky)"/>
    <ellipse cx="512" cy="1200" rx="760" ry="330" fill="#3A2A7A" opacity=".45" clip-path="url(#frame)"/>
    {stars}{sparkle}
    <circle cx="210" cy="230" r="120" fill="url(#moon)" filter="url(#glow)"/>
    {card}{arrow}{pill}
    """


def icon_svg() -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">{DEFS}{icon_body()}</svg>'


def wordmark_svg() -> str:
    """Schriftzug 1200×360 (Seitenleiste, README): Icon links, „N8 Gateway“ klein, „Image-Builder“ groß."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="360" viewBox="0 0 1200 360">{DEFS}
    <rect width="1200" height="360" rx="48" fill="url(#sky)"/>
    <g transform="translate(24 24) scale(.3047)">{icon_body()}</g>
    <text x="370" y="140" font-family="Exo2" font-weight="600" font-size="62" fill="#9BD8FF" letter-spacing="2">N8 Gateway</text>
    <text x="364" y="250" font-family="Exo2" font-weight="700" font-size="116" fill="url(#title)">Image-Builder</text>
    <rect x="370" y="282" width="420" height="10" rx="5" fill="url(#pill)"/>
    <text x="808" y="294" font-family="Inter" font-weight="700" font-size="30" fill="#AEB9D6">SD-Karte · DietPi</text>
    </svg>"""


def render(svg: str, out: Path, w: int, h: int) -> None:
    with tempfile.TemporaryDirectory() as d:
        html = Path(d) / "x.html"
        html.write_text(
            f"<!doctype html><html><head><meta charset='utf-8'><style>{FONT_CSS} html,body{{margin:0;background:transparent}}</style></head>"
            f"<body>{svg}</body></html>",
            encoding="utf-8",
        )
        js = f"""
        const {{ chromium }} = require('playwright');
        (async () => {{
          const b = await chromium.launch();
          const p = await b.newPage({{ viewport: {{ width: {w}, height: {h} }}, deviceScaleFactor: 1 }});
          await p.goto('file://{html}');
          await p.evaluate(() => document.fonts.ready);
          await p.waitForTimeout(200);
          await p.screenshot({{ path: {json.dumps(str(out))}, omitBackground: true, clip: {{ x: 0, y: 0, width: {w}, height: {h} }} }});
          await b.close();
        }})();
        """
        subprocess.run(["node", "-e", js], check=True, cwd=d)


def main() -> None:
    logos = ROOT / "assets" / "logos"
    big = logos / "image-builder-icon-1024.png"
    render(icon_svg(), big, 1024, 1024)
    render(wordmark_svg(), logos / "image-builder-logo.png", 1200, 360)
    im = Image.open(big).convert("RGBA")
    im.resize((512, 512), Image.LANCZOS).save(logos / "app-icon.png")
    # macOS
    mac = ROOT / "macos" / "Runner" / "Assets.xcassets" / "AppIcon.appiconset"
    for s in (16, 32, 64, 128, 256, 512, 1024):
        im.resize((s, s), Image.LANCZOS).save(mac / f"app_icon_{s}.png")
    # Windows
    im.save(ROOT / "windows" / "runner" / "resources" / "app_icon.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    big.unlink()
    print("fertig:", ", ".join(p.name for p in logos.iterdir()))


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
