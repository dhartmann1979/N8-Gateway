"""Große Displays über den Linux-Framebuffer (``/dev/fbN``): HDMI-, DSI- und SPI-Panels mit Kerneltreiber.

Damit laufen alle Displays, die der Kernel selbst kennt – vom 4″-SPI-Panel (ST7796/ILI9486 über fbtft oder
``panel-mipi-dbi``) bis zum 10,1″-HDMI-Monitor. N8 Gateway zeichnet das Bild und schreibt es direkt in den
Framebuffer: 16 Bit (RGB565), 24 Bit oder 32 Bit (BGRA), mit Zeilenlänge aus ``/sys/class/graphics``.

Helligkeit über ``/sys/class/backlight`` (wenn vorhanden), Ausschalten über ``blank``.
"""
from __future__ import annotations

import glob
import os

from PIL import Image

SYSFS = "/sys/class/graphics"
BACKLIGHT = "/sys/class/backlight"


def _read(path: str, default: str = "") -> str:
    try:
        with open(path, encoding="ascii") as f:
            return f.read().strip()
    except OSError:
        return default


def list_fbs() -> list[dict]:
    """Alle Framebuffer mit Name, Größe und Farbtiefe – für „Erkennen“ im Adminbereich."""
    out = []
    for p in sorted(glob.glob(f"{SYSFS}/fb[0-9]*")):
        n = os.path.basename(p)
        size = _read(p + "/virtual_size", "0,0").split(",")
        try:
            w, h = int(size[0]), int(size[1])
        except (ValueError, IndexError):
            w = h = 0
        out.append({"device": f"/dev/{n}", "name": _read(p + "/name"), "width": w, "height": h,
                    "bpp": int(_read(p + "/bits_per_pixel", "0") or 0)})
    return out


def pack(img: Image.Image, bpp: int) -> bytes:
    """Bild → Bytes im Pixelformat des Framebuffers."""
    img = img.convert("RGB")
    if bpp == 16:
        import numpy as np
        a = np.asarray(img, dtype=np.uint16)
        v = ((a[..., 0] >> 3) << 11) | ((a[..., 1] >> 2) << 5) | (a[..., 2] >> 3)
        return v.astype("<u2").tobytes()
    if bpp == 24:
        return img.tobytes("raw", "BGR")
    return img.convert("RGBA").tobytes("raw", "BGRA")


class FbDevice:
    mode = "RGB"

    def __init__(self, device: str = "/dev/fb0", rotate: int = 0) -> None:
        if device in ("", "auto"):
            fbs = list_fbs()
            device = (fbs[-1]["device"] if fbs else "/dev/fb0")          # SPI-Panel ist meist fb1, HDMI fb0
        self.device = device
        name = os.path.basename(device)
        sysfs = f"{SYSFS}/{name}"
        try:
            w, h = (int(x) for x in _read(sysfs + "/virtual_size").split(","))
        except ValueError:
            raise RuntimeError(f"{device}: kein Framebuffer gefunden – HDMI/DSI angeschlossen bzw. Kerneltreiber (Overlay) aktiv?") from None
        self.bpp = int(_read(sysfs + "/bits_per_pixel", "16") or 16)
        self.stride = int(_read(sysfs + "/stride", "0") or 0) or w * self.bpp // 8
        self.native = (w, h)
        self.rot = int(rotate) % 4
        self.size = (h, w) if self.rot in (1, 3) else (w, h)
        self.sysfs = sysfs
        try:
            self.fd = os.open(device, os.O_RDWR)
        except OSError as e:
            raise RuntimeError(f"{device}: {e.strerror} – Benutzer n8gateway in der Gruppe „video“?") from None
        bls = sorted(glob.glob(f"{BACKLIGHT}/*"))
        self.backlight = bls[0] if bls else ""
        self.max_bl = int(_read(self.backlight + "/max_brightness", "255") or 255) if self.backlight else 255

    def display(self, img: Image.Image) -> None:
        if img.size != self.size:
            img = img.resize(self.size)
        if self.rot:
            img = img.rotate(90 * self.rot, expand=True)               # gegen den Uhrzeigersinn zurück auf das Panel
        data = pack(img, self.bpp)
        row = self.native[0] * self.bpp // 8
        if row == self.stride:
            os.pwrite(self.fd, data, 0)
        else:
            for y in range(self.native[1]):
                os.pwrite(self.fd, data[y * row:(y + 1) * row], y * self.stride)

    def _sys(self, path: str, value: str) -> None:
        try:
            with open(path, "w", encoding="ascii") as f:
                f.write(value)
        except OSError:
            pass

    def contrast(self, v: int) -> None:
        if self.backlight:
            self._sys(self.backlight + "/brightness", str(max(1, round(v / 255 * self.max_bl))))

    def hide(self) -> None:
        self._sys(self.sysfs + "/blank", "1")

    def show(self) -> None:
        self._sys(self.sysfs + "/blank", "0")

    def clear(self) -> None:
        self.display(Image.new("RGB", self.size))

    def cleanup(self) -> None:
        try:
            os.close(self.fd)
        except OSError:
            pass
