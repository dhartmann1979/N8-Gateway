"""Zeichen-LCDs mit HD44780 (16×2, 20×4 …) am I2C-Rucksack PCF8574 – Text statt Grafik.

* ``compose``  macht aus dem Gateway-Zustand die Zeilen (gleiche Inhalte wie beim Grafikdisplay, nur knapper).
* ``preview``  zeichnet daraus ein naturgetreues Bild des Moduls (Punktmatrix 5×8, Hintergrundlicht) für die Vorschau
               im Adminbereich, die Live-Ansicht und die Beispielbilder.
* ``CharLcd``  spricht das echte Modul an: 4-Bit-Betrieb über den PCF8574, nur geänderte Zeichen werden übertragen.
               Ohne zusätzliches Python-Paket – direkt über ``/dev/i2c-N``.

Belegung des PCF8574 (fast alle Rucksäcke „LCM1602 IIC“, Adresse 0x27 bzw. 0x3F bei PCF8574A):
    P0 = RS · P1 = RW · P2 = E · P3 = Hintergrundlicht · P4–P7 = D4–D7

Eigene Zeichen (CGRAM 0–7): 0–5 Pegelbalken (0 bis 5 Spalten), 6 = Senden (Pfeil hoch), 7 = Empfang (Pfeil runter).
"""
from __future__ import annotations

import os
import time

from PIL import Image, ImageDraw

from .hd44780_font import UNICODE, glyph

# Eigene Zeichen: je 8 Punktzeilen à 5 Bit
BAR = [[0b11111 >> (5 - n) << (5 - n) if n else 0 for _ in range(8)] for n in range(6)]
for _b in BAR:                     # oberste und unterste Zeile frei lassen – sieht aus wie ein Pegelbalken mit Rand
    _b[0] = _b[7] = 0
ARROW_UP = [0b00100, 0b01110, 0b10101, 0b00100, 0b00100, 0b00100, 0b00100, 0]
ARROW_DOWN = [0b00100, 0b00100, 0b00100, 0b00100, 0b10101, 0b01110, 0b00100, 0]
CGRAM = BAR + [ARROW_UP, ARROW_DOWN]
TX, RX = "\x06", "\x07"

# Hintergrundlicht-Farben für Vorschau: (Hintergrund, Punkt an, Punkt aus)
COLORS = {
    "n8": ("Die N8schicht (Nachtblau/Cyan)", "#0c1230", "#5ac8fa", "#16204a"),
    "blau": ("Blau mit weißer Schrift", "#1f4ed8", "#f2f6ff", "#2a5ce6"),
    "gruen": ("Gelbgrün mit dunkler Schrift", "#a8c93a", "#1d2a0a", "#9dbd34"),
    "schwarz": ("Schwarz mit weißer Schrift (negativ)", "#050505", "#f5f5f5", "#141414"),
    "bernstein": ("Bernstein mit dunkler Schrift", "#ffb000", "#2a1600", "#f0a400"),
    "rot": ("Rot mit schwarzer Schrift", "#e0322a", "#200402", "#d02c25"),
}

ROW_ADDR = {2: [0x00, 0x40], 1: [0x00], 4: [0x00, 0x40, 0x14, 0x54]}


def row_offsets(cols: int, rows: int) -> list[int]:
    if rows == 4 and cols == 16:
        return [0x00, 0x40, 0x10, 0x50]
    return ROW_ADDR.get(rows, [0x00, 0x40, 0x14, 0x54])[:rows]


def to_rom(text: str) -> list[int]:
    """Text → Zeichencodes des ROMs A00 (Umlaute, ° und Pfeile umgesetzt, Unbekanntes als „?“)."""
    out = []
    for ch in text:
        o = ord(ch)
        if o < 8:
            out.append(o)                                  # eigenes Zeichen
        elif 0x20 <= o < 0x7F and ch not in "\\~":
            out.append(o)
        else:
            out.append(UNICODE.get(ch, 0x3F))
    return out


def _fit(s: str, n: int) -> str:
    return s[:n].ljust(n)


def _lr(left: str, right: str, n: int) -> str:
    """Links- und rechtsbündig in eine Zeile – links wird gekürzt, wenn es nicht passt."""
    if not right:
        return _fit(left, n)
    room = n - len(right) - 1
    if room < 1:
        return _fit(right, n)
    return left[:room].ljust(room) + " " + right


def bar(level_db: float, n: int) -> str:
    """Pegelbalken aus eigenen Zeichen: n Zeichen breit, 5 Stufen je Zeichen (−60 … 0 dBFS)."""
    cols = max(0, min(n * 5, round((float(level_db) + 60) / 60 * n * 5)))
    full, part = divmod(cols, 5)
    s = chr(5) * full + (chr(part) if part and full < n else "")
    return s.ljust(n)


def short_freq(freq: str, n: int) -> str:
    """„PMR K1 · 446.00625 MHz“ so weit kürzen, bis es in n Zeichen passt."""
    cands = [freq, freq.replace(" MHz", ""), freq.replace(" MHz", "").replace("PMR ", "").replace("Freenet ", "").replace(" · ", " "),
             freq.split(" · ")[-1].replace(" MHz", "")]
    for c in cands:
        if len(c) <= n:
            return c
    return cands[-1][:n]


def _talk_time(since: float | None) -> str:
    if not since:
        return ""
    d = max(0, int(time.time() - since))
    return f"{d // 60:02d}:{d % 60:02d}"


def compose(st: dict, opt: dict, cols: int, rows: int) -> list[str]:  # noqa: C901
    """Zeilen für das Zeichen-LCD. ``st`` wie bei ``render.render``, ``opt`` die Einstellungen ``display``."""
    t = st.get("talker")
    tx = st.get("tx")
    clock = time.strftime("%H:%M") if opt.get("show_clock", True) else ""
    title = (opt.get("header_text") or "N8 GATEWAY").strip()
    call = st.get("callsign") or ""
    freq = short_freq(st.get("freq") or "", cols - (len(clock) + 1 if clock else 0)) if opt.get("show_freq", True) else ""
    room = st.get("room") if opt.get("show_room", True) else ""
    flags = ("R" if st.get("rx") else "-") + ("T" if tx else "-") + ("N" if st.get("net") else "-")
    phase = int(time.time() // 4) % 2                         # wechselnde Zeile in Ruhe: Frequenz ↔ Raum/zuletzt gehört
    lvl = float(st.get("level", -90) or -90)
    if st.get("off"):
        return [" " * cols for _ in range(rows)]
    if t:
        sym = RX if t.get("dir") == "rx" else TX
        head = _lr(sym + " " + (t.get("call") or "?"), _talk_time(t.get("since")) if cols >= 12 else "", cols)
        sub = t.get("name") or ""
        info = "Funk > FRN" if t.get("dir") == "rx" else "FRN > Funk"
    elif tx:
        head = _lr(TX + " SENDET", _talk_time(None) or clock, cols)
        sub, info = st.get("tx_name") or "", "FRN > Funk"
    else:
        state = "QRV" if st.get("net") else "OFFLINE"
        head = _lr(call or title, state, cols) if cols >= 12 else _fit(call or title, cols)
        sub, info = "", ""
    busy = bool(t or tx)
    if rows == 1:
        return [head]
    if rows == 2:
        if busy:
            if opt.get("show_level", True):
                return [head, bar(lvl, cols)]
            return [head, _fit(sub or info, cols)]
        if cols < 12:
            return [head, _fit(("QRV" if st.get("net") else "OFFLINE") if phase else (clock or freq), cols)]
        alt = room if phase and room else (f"zul. {st['last']}" if phase and st.get("last") else "")
        if alt:
            return [head, _lr(alt, clock if len(alt) + len(clock) < cols else "", cols)]
        return [head, _lr(freq or title, clock, cols)]
    # 4 Zeilen (oder mehr)
    lines = [_lr(title, flags if cols >= 16 else "", cols), head]
    if busy:
        lines.append(_fit(sub or info, cols))
        lines.append(bar(lvl, cols) if opt.get("show_level", True) else _lr(freq, clock, cols))
    else:
        lines.append(_lr(freq, clock, cols))
        last = f"zul. {st['last']}" if st.get("last") else ""
        lines.append(_fit(room if (phase or not last) else last, cols))
    while len(lines) < rows:
        lines.append(" " * cols)
    return lines[:rows]


def preview(lines: list[str], cols: int, rows: int, color: str = "n8", scale: int = 1, backlight: bool = True) -> Image.Image:
    """Naturgetreues Bild eines Zeichen-LCDs: 5×8-Punktmatrix je Zeichen, Rahmen im N8-Stil."""
    _, bg, on, off = COLORS.get(color, COLORS["n8"])
    if not backlight:
        bg, off = "#20242c", "#262b34"
        on = "#0b0d12" if color in ("gruen", "bernstein", "rot") else "#8a93a6"
    px = 3 * max(1, scale)                         # Kantenlänge eines Punkts
    gap = max(1, px // 3)
    cell_w, cell_h = 5 * px + 4 * gap, 8 * px + 7 * gap
    cg_x, cg_y = 2 * px, 3 * px                    # Abstand zwischen den Zeichen
    pad_x, pad_y = 4 * px, 4 * px
    bezel = 3 * px
    w = cols * cell_w + (cols - 1) * cg_x + 2 * pad_x + 2 * bezel
    h = rows * cell_h + (rows - 1) * cg_y + 2 * pad_y + 2 * bezel
    img = Image.new("RGB", (w, h), "#070b17")
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=bezel * 2, fill="#0c1230", outline="#5ac8fa", width=max(1, px // 2))
    d.rectangle([bezel, bezel, w - bezel - 1, h - bezel - 1], fill=bg)
    for r in range(rows):
        codes = to_rom(_fit(lines[r] if r < len(lines) else "", cols))
        for c, code in enumerate(codes):
            g = CGRAM[code] if code < 8 else glyph(code)
            x0 = bezel + pad_x + c * (cell_w + cg_x)
            y0 = bezel + pad_y + r * (cell_h + cg_y)
            for yy in range(8):
                bits = g[yy]
                for xx in range(5):
                    lit = bits & (0x10 >> xx)
                    x = x0 + xx * (px + gap)
                    y = y0 + yy * (px + gap)
                    d.rectangle([x, y, x + px - 1, y + px - 1], fill=on if lit else off)
    return img


# ---------------------------------------------------------------------------------------------- echtes Modul
I2C_SLAVE = 0x0703
RS, RW, EN, BL = 0x01, 0x02, 0x04, 0x08


class CharLcd:
    """HD44780 im 4-Bit-Betrieb hinter einem PCF8574 – nur ``os`` und ``fcntl``, kein Zusatzpaket."""

    mode = "char"

    def __init__(self, port: int, address: int, cols: int, rows: int, backlight_low: bool = False) -> None:
        import fcntl
        self.cols, self.rows = cols, rows
        self.size = (cols, rows)
        self.bl_low = backlight_low
        self.bl_on = True
        self.shadow: list[list[int]] = [[-1] * cols for _ in range(rows)]
        self.offsets = row_offsets(cols, rows)
        self.fd = os.open(f"/dev/i2c-{int(port)}", os.O_RDWR)
        try:
            fcntl.ioctl(self.fd, I2C_SLAVE, int(address))
            self._init()
        except OSError as e:
            os.close(self.fd)
            raise RuntimeError(f"Zeichen-LCD an I2C-Bus {port}, Adresse {hex(address)} antwortet nicht ({e.strerror or e})") from None

    # -- Bus
    def _bl(self) -> int:
        return BL if self.bl_on != self.bl_low else 0

    def _nibbles(self, value: int, rs: int) -> bytes:
        out = bytearray()
        for nib in (value & 0xF0, (value << 4) & 0xF0):
            b = nib | rs | self._bl()
            out += bytes((b | EN, b))                      # fallende Flanke an E übernimmt die 4 Bit
        return bytes(out)

    def _write(self, data: bytes) -> None:
        os.write(self.fd, data)

    def command(self, cmd: int, wait: float = 0.0) -> None:
        self._write(self._nibbles(cmd, 0))
        if wait:
            time.sleep(wait)

    def _init(self) -> None:
        self._write(bytes((self._bl(),)))
        time.sleep(0.05)
        for _ in range(3):                                 # sicher in den 8-Bit-Modus, egal in welchem Zustand das Modul war
            self._write(bytes((0x30 | self._bl() | EN, 0x30 | self._bl())))
            time.sleep(0.005)
        self._write(bytes((0x20 | self._bl() | EN, 0x20 | self._bl())))   # → 4-Bit
        time.sleep(0.001)
        self.command(0x28 if self.rows > 1 else 0x20)      # 4 Bit, 2 Zeilen (4-zeilige sind intern 2-zeilig), 5×8
        self.command(0x08)                                 # aus
        self.command(0x01, 0.003)                          # löschen
        self.command(0x06)                                 # Eingabe: nach rechts, nicht schieben
        self.command(0x40)                                 # eigene Zeichen laden
        self._write(b"".join(self._nibbles(v, RS) for g in CGRAM for v in g))
        self.command(0x0C)                                 # an, kein Cursor

    # -- luma-ähnliche Schnittstelle für den Dienst
    def show_lines(self, lines: list[str]) -> None:
        buf = bytearray()
        for r in range(self.rows):
            codes = to_rom(_fit(lines[r] if r < len(lines) else "", self.cols))
            c = 0
            while c < self.cols:
                if codes[c] == self.shadow[r][c]:
                    c += 1
                    continue
                buf += self._nibbles(0x80 | (self.offsets[r] + c), 0)
                while c < self.cols and codes[c] != self.shadow[r][c]:
                    buf += self._nibbles(codes[c], RS)
                    self.shadow[r][c] = codes[c]
                    c += 1
        if buf:
            for i in range(0, len(buf), 64):               # kleine Häppchen – manche I2C-Treiber mögen keine langen Blöcke
                self._write(bytes(buf[i:i + 64]))

    def backlight(self, on: bool) -> None:
        if on != self.bl_on:
            self.bl_on = on
            self._write(bytes((self._bl(),)))

    def contrast(self, v: int) -> None:                    # Kontrast stellt das Poti am Rucksack – hier nur Licht an/aus
        self.backlight(v > 40)

    def hide(self) -> None:
        self.command(0x08)
        self.backlight(False)

    def show(self) -> None:
        self.backlight(True)
        self.command(0x0C)

    def clear(self) -> None:
        self.command(0x01, 0.003)
        self.shadow = [[0x20] * self.cols for _ in range(self.rows)]

    def cleanup(self) -> None:
        try:
            os.close(self.fd)
        except OSError:
            pass
