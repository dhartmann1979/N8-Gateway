#!/usr/bin/env python3
"""Linux-Icon-Set (freedesktop „hicolor“) für GNOME, KDE Plasma, XFCE & Co. aus einem großen PNG erzeugen.

  python3 tool/linux_icons.py <quelle.png> <app-id> <ziel-ordner> [skalierbar.svg]

Ergebnis: <ziel>/<größe>x<größe>/apps/<app-id>.png in 16–512 px, HiDPI-Varianten (@2) und – falls angegeben – das SVG
unter scalable/apps. Die Pakete (DEB/RPM/Arch) legen den Ordner nach /usr/share/icons/hicolor, das tar.gz bringt ihn mit.
"""
import shutil
import sys
from pathlib import Path

from PIL import Image

SIZES = [16, 22, 24, 32, 48, 64, 96, 128, 192, 256, 512]
HIDPI = [16, 22, 24, 32, 48, 64, 128, 256]


def main() -> None:
    src, app_id, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    svg = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    img = Image.open(src).convert("RGBA")
    if out.exists():
        shutil.rmtree(out)
    n = 0
    for s in SIZES + [x * 2 for x in HIDPI]:
        if s > max(img.size):
            continue
        for folder in ([f"{s}x{s}"] if s in SIZES else []) + [f"{s // 2}x{s // 2}@2" for _ in [0] if s % 2 == 0 and s // 2 in HIDPI]:
            d = out / folder / "apps"
            d.mkdir(parents=True, exist_ok=True)
            img.resize((s, s), Image.LANCZOS).save(d / f"{app_id}.png", optimize=True)
            n += 1
    if svg:
        d = out / "scalable" / "apps"
        d.mkdir(parents=True, exist_ok=True)
        shutil.copy(svg, d / f"{app_id}.svg")
        n += 1
    print(f"Linux-Icons erzeugt: {n} Dateien in {out}")


if __name__ == "__main__":
    main()
