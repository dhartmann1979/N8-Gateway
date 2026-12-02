"""PTT setzen und Squelch (COS) lesen – über COM-Port, CM108/CM119-Soundkarte oder GPIO am 40-Pin-Header.

* **COM-Port** (USB-Seriell-Adapter, Digirig): nur die Steuerleitungen, PTT über RTS/DTR, Squelch über CTS/DSR/DCD/RI –
  ``ioctl(TIOCMGET/TIOCMBIS/TIOCMBIC)`` wie im N8 Client (lib/gateway/serial_port.dart).
* **CM108/CM119** (URI, AIOC, Digirig Lite, RA-35, selbst gebaut): PTT über einen GPIO-Ausgang (meist GPIO 3), Squelch über
  einen Eingang (meist „Lautstärke leiser“). Bericht wie im Linux-Treiber cm109.c: ``[0, 0, Daten, Richtung, 0]`` an
  ``/dev/hidrawN``; Eingang Bit 0 lauter, Bit 1 leiser, Bit 2 Wiedergabe stumm, Bit 3 Aufnahme stumm.
* **GPIO** (Raspberry Pi, Orange Pi): GPIO-Zeichengerät ``/dev/gpiochipN`` über die Kernel-Schnittstelle v1
  (``GPIO_GET_LINEHANDLE_IOCTL``) – ohne Zusatzpaket, ohne sysfs. PTT als Ausgang, Squelch als Eingang mit Pull-up.

Alle Klassen haben dieselbe Form: ``set_ptt(bool)``, ``read_cos() -> bool | None`` (None = Lesefehler), ``close()``.
"""
from __future__ import annotations

import fcntl
import glob
import os
import re
import struct
import threading


class ControlError(Exception):
    """Meldung für den Admin."""


# ---------------------------------------------------------------- COM-Port
TIOCMGET, TIOCMBIS, TIOCMBIC = 0x5415, 0x5416, 0x5417
SER_BITS = {"dtr": 0x002, "rts": 0x004, "cts": 0x020, "dcd": 0x040, "ri": 0x080, "dsr": 0x100}


def list_serial() -> list[dict]:
    out = []
    for p in sorted(glob.glob("/dev/serial/by-id/*")):
        out.append({"path": p, "name": os.path.basename(p), "target": os.path.realpath(p)})
    seen = {o["target"] for o in out}
    for p in sorted(glob.glob("/dev/tty*")):
        n = os.path.basename(p)
        if not re.fullmatch(r"tty(USB|ACM|AMA|S|THS|XRUSB)\d+|ttyS[0-3]", n) or p in seen:
            continue
        if re.fullmatch(r"ttyS([4-9]|\d\d)", n):
            continue
        out.append({"path": p, "name": n, "target": p})
    for p in ("/dev/serial0", "/dev/serial1"):
        if os.path.exists(p):
            out.append({"path": p, "name": os.path.basename(p) + " (UART am Header)", "target": os.path.realpath(p)})
    return out


class SerialLines:
    kind = "serial"

    def __init__(self, path: str, ptt_line: str = "rts", ptt_invert: bool = False, cos_line: str = "cts",
                 cos_invert: bool = False) -> None:
        if not path:
            raise ControlError("Kein COM-Port gewählt")
        try:
            self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        except FileNotFoundError:
            raise ControlError(f"{path} nicht gefunden – USB-Seriell-Adapter eingesteckt?") from None
        except PermissionError:
            raise ControlError(f"Kein Zugriff auf {path} – Dienstbenutzer in die Gruppe „dialout“ (System → Berechtigungen)") from None
        self.path = path
        self.ptt_line, self.ptt_invert = ptt_line, ptt_invert
        self.cos_line, self.cos_invert = cos_line, cos_invert
        self.lock = threading.Lock()

    def set_ptt(self, on: bool) -> None:
        if self.ptt_line not in ("rts", "dtr"):
            return
        with self.lock:
            fcntl.ioctl(self.fd, TIOCMBIS if on != self.ptt_invert else TIOCMBIC, struct.pack("I", SER_BITS[self.ptt_line]))

    def read_cos(self) -> bool | None:
        if self.cos_line not in ("cts", "dsr", "dcd", "ri"):
            return False
        try:
            with self.lock:
                v = struct.unpack("I", fcntl.ioctl(self.fd, TIOCMGET, struct.pack("I", 0)))[0]
        except OSError:
            return None
        return bool(v & SER_BITS[self.cos_line]) != self.cos_invert

    def close(self) -> None:
        try:
            os.close(self.fd)
        except OSError:
            pass


# ---------------------------------------------------------------- CM108 / CM119
CM108_INPUTS = {"volup": 0x01, "voldn": 0x02, "play": 0x04, "rec": 0x08}


def _is_cm(vid: int, pid: int) -> bool:
    return vid == 0x0D8C or (vid == 0x1209 and pid == 0x7388)      # C-Media und AIOC


def list_cm108() -> list[dict]:
    out = []
    for d in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        try:
            ue = open(os.path.join(d, "device", "uevent"), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        m = re.search(r"HID_ID=\w+:0000([0-9A-Fa-f]{4}):0000([0-9A-Fa-f]{4})", ue)
        if not m:
            continue
        vid, pid = int(m.group(1), 16), int(m.group(2), 16)
        if not _is_cm(vid, pid):
            continue
        name = (re.search(r"HID_NAME=(.*)", ue) or [None, "USB-Soundkarte"])[1].strip()
        dev = "/dev/" + os.path.basename(d)
        out.append({"path": dev, "name": f"{name} ({dev})", "vid": f"{vid:04x}", "pid": f"{pid:04x}"})
    return out


class Cm108:
    kind = "cm108"

    def __init__(self, path: str = "", gpio: int = 3, ptt_invert: bool = False, cos: str = "voldn", cos_invert: bool = False) -> None:
        if not path:
            found = list_cm108()
            if not found:
                raise ControlError("Keine CM108/CM119-Soundkarte gefunden – eingesteckt?")
            path = found[0]["path"]
        try:
            self.fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
        except FileNotFoundError:
            raise ControlError(f"{path} nicht gefunden") from None
        except PermissionError:
            raise ControlError(f"Kein Zugriff auf {path} – udev-Regel für die Soundkarte fehlt (System → Berechtigungen → Korrigieren)") from None
        self.path = path
        self.gpio = max(1, min(8, int(gpio)))
        self.ptt_invert, self.cos, self.cos_invert = ptt_invert, cos, cos_invert
        self.last = -1
        self.lost = False

    def set_ptt(self, on: bool) -> None:
        m = 1 << (self.gpio - 1)
        try:
            os.write(self.fd, bytes([0, 0, m if on != self.ptt_invert else 0, m, 0]))
        except OSError as e:
            self.lost = True
            raise ControlError(f"CM108: {e}") from None

    def read_cos(self) -> bool | None:
        if self.cos not in CM108_INPUTS:
            return False
        try:
            while True:                                 # alle wartenden Berichte lesen, der letzte zählt
                d = os.read(self.fd, 64)
                if not d:
                    break
                self.last = d[0] if len(d) < 4 else d[-4]
        except BlockingIOError:
            pass
        except OSError:
            self.lost = True
            return None
        if self.last < 0:
            return False
        return bool(self.last & CM108_INPUTS[self.cos]) != self.cos_invert

    def close(self) -> None:
        try:
            os.close(self.fd)
        except OSError:
            pass


# ---------------------------------------------------------------- GPIO (Zeichengerät, Kernel-Schnittstelle v1)
_HANDLE_FMT = "64I I 64B 32s I i"                     # struct gpiohandle_request
_HANDLE_SIZE = struct.calcsize(_HANDLE_FMT)
_INFO_FMT = "I I 32s 32s"                              # struct gpioline_info
_CHIP_FMT = "32s 32s I"                                # struct gpiochip_info


def _iowr(nr: int, size: int) -> int:
    return (3 << 30) | (size << 16) | (0xB4 << 8) | nr


def _ior(nr: int, size: int) -> int:
    return (2 << 30) | (size << 16) | (0xB4 << 8) | nr


GPIO_GET_CHIPINFO = _ior(0x01, struct.calcsize(_CHIP_FMT))
GPIO_GET_LINEINFO = _iowr(0x02, struct.calcsize(_INFO_FMT))
GPIO_GET_LINEHANDLE = _iowr(0x03, _HANDLE_SIZE)
GPIOHANDLE_GET = _iowr(0x08, 64)
GPIOHANDLE_SET = _iowr(0x09, 64)
REQ_INPUT, REQ_OUTPUT, REQ_ACTIVE_LOW = 1 << 0, 1 << 1, 1 << 2
REQ_PULL_UP, REQ_PULL_DOWN, REQ_BIAS_OFF = 1 << 5, 1 << 6, 1 << 7

# Bekannte Pin-Steuerungen der Zielgeräte – „auto“ nimmt den Chip mit dem 40-/26-Pin-Header
HEADER_CHIPS = ("pinctrl-bcm2711", "pinctrl-bcm2835", "pinctrl-rp1", "pinctrl-bcm2712", "1c20800.pinctrl", "300b000.pinctrl",
                "pio", "sunxi-pinctrl")


def list_gpiochips() -> list[dict]:
    out = []
    for p in sorted(glob.glob("/dev/gpiochip*"), key=lambda x: int(re.sub(r"\D", "", x) or 0)):
        info = {"path": p, "name": os.path.basename(p), "label": "", "lines": 0}
        try:
            fd = os.open(p, os.O_RDONLY)
            try:
                buf = bytearray(struct.calcsize(_CHIP_FMT))
                fcntl.ioctl(fd, GPIO_GET_CHIPINFO, buf)
                name, label, lines = struct.unpack(_CHIP_FMT, bytes(buf))
                info.update(label=label.split(b"\0")[0].decode(errors="replace"), lines=lines)
            finally:
                os.close(fd)
        except OSError as e:
            info["error"] = str(e)
        out.append(info)
    return out


def auto_chip() -> str:
    chips = list_gpiochips()
    for want in HEADER_CHIPS:
        for c in chips:
            if c["label"] == want:
                return c["path"]
    big = [c for c in chips if c["lines"] >= 26]
    return (big or chips or [{"path": "/dev/gpiochip0"}])[0]["path"]


class GpioLine:
    """Eine Leitung, als Ausgang (PTT) oder Eingang (Squelch)."""

    def __init__(self, chip: str, line: int, output: bool, invert: bool = False, pull: str = "up", label: str = "n8gateway") -> None:
        if line is None or int(line) < 0:
            raise ControlError("Keine GPIO-Leitung gewählt")
        chip = auto_chip() if chip in ("", "auto", None) else (chip if chip.startswith("/dev/") else "/dev/" + chip)
        try:
            cfd = os.open(chip, os.O_RDWR)
        except FileNotFoundError:
            raise ControlError(f"{chip} nicht gefunden") from None
        except PermissionError:
            raise ControlError(f"Kein Zugriff auf {chip} – Dienstbenutzer in die Gruppe „gpio“ (System → Berechtigungen)") from None
        flags = (REQ_OUTPUT if output else REQ_INPUT) | (REQ_ACTIVE_LOW if invert else 0)
        if not output:
            flags |= {"up": REQ_PULL_UP, "down": REQ_PULL_DOWN, "none": REQ_BIAS_OFF}.get(pull, 0)
        offs = [int(line)] + [0] * 63
        req = bytearray(struct.pack(_HANDLE_FMT, *offs, flags, *([0] * 64), label.encode()[:31], 1, 0))
        try:
            try:
                fcntl.ioctl(cfd, GPIO_GET_LINEHANDLE, req)
            except OSError as e:
                if not output and e.errno == 22 and flags & (REQ_PULL_UP | REQ_PULL_DOWN | REQ_BIAS_OFF):
                    # ältere Kernel kennen keinen Pull-up über die Schnittstelle – ohne versuchen
                    req = bytearray(struct.pack(_HANDLE_FMT, *offs, flags & 0x1F, *([0] * 64), label.encode()[:31], 1, 0))
                    fcntl.ioctl(cfd, GPIO_GET_LINEHANDLE, req)
                else:
                    raise
        except OSError as e:
            os.close(cfd)
            raise ControlError(f"GPIO {line} an {chip} nicht verfügbar ({os.strerror(e.errno)}) – belegt von einem anderen "
                               "Dienst oder als SPI/I2C/UART eingeschaltet?") from None
        os.close(cfd)
        self.fd = struct.unpack(_HANDLE_FMT, bytes(req))[-1]
        self.chip, self.line, self.output = chip, int(line), output

    def set(self, on: bool) -> None:
        fcntl.ioctl(self.fd, GPIOHANDLE_SET, bytes([1 if on else 0] + [0] * 63))

    def get(self) -> bool:
        buf = bytearray(64)
        fcntl.ioctl(self.fd, GPIOHANDLE_GET, buf)
        return bool(buf[0])

    def close(self) -> None:
        try:
            os.close(self.fd)
        except OSError:
            pass


class Gpio:
    kind = "gpio"

    def __init__(self, chip: str, ptt_line: int, ptt_invert: bool, cos_line: int, cos_invert: bool, cos_pull: str = "up",
                 want_ptt: bool = True, want_cos: bool = True) -> None:
        self.ptt = GpioLine(chip, ptt_line, True, ptt_invert) if want_ptt else None
        try:
            self.cos = GpioLine(chip, cos_line, False, cos_invert, cos_pull) if want_cos else None
        except ControlError:
            if self.ptt:
                self.ptt.close()
            raise

    def set_ptt(self, on: bool) -> None:
        if self.ptt:
            self.ptt.set(on)

    def read_cos(self) -> bool | None:
        if not self.cos:
            return False
        try:
            return self.cos.get()
        except OSError:
            return None

    def close(self) -> None:
        for x in (self.ptt, self.cos):
            if x:
                x.close()


class Combined:
    """PTT über eine Schnittstelle, Squelch über eine andere (z. B. PTT an GPIO, Squelch an der CM108)."""
    kind = "combined"

    def __init__(self, ptt, cos) -> None:  # noqa: ANN001
        self.ptt_dev, self.cos_dev = ptt, cos

    def set_ptt(self, on: bool) -> None:
        if self.ptt_dev:
            self.ptt_dev.set_ptt(on)

    def read_cos(self) -> bool | None:
        return self.cos_dev.read_cos() if self.cos_dev else False

    def close(self) -> None:
        for d in {id(x): x for x in (self.ptt_dev, self.cos_dev) if x}.values():
            d.close()


class Simulated:
    """Für Vorführung und Tests: PTT merkt sich den Zustand, Squelch kommt von außen."""
    kind = "sim"

    def __init__(self) -> None:
        self.ptt = False
        self.cos = False

    def set_ptt(self, on: bool) -> None:
        self.ptt = on

    def read_cos(self) -> bool | None:
        return self.cos

    def close(self) -> None:
        pass


def open_control(c: dict):  # noqa: ANN201
    """Schnittstelle(n) nach den Einstellungen ``radio`` öffnen."""
    ptt_mode, cos_mode = c.get("ptt_mode", "cm108"), c.get("cos_mode", "cm108")
    if c.get("simulate"):
        return Simulated()
    devs: dict = {}

    def dev(mode: str):  # noqa: ANN202
        if mode in devs:
            return devs[mode]
        if mode == "serial":
            d = SerialLines(c.get("serial_port", ""), c.get("ptt_line", "rts") if ptt_mode == "serial" else "none",
                            bool(c.get("ptt_invert")), c.get("cos_line", "cts") if cos_mode == "serial" else "none",
                            bool(c.get("cos_invert")))
        elif mode == "cm108":
            d = Cm108(c.get("cm108_device", ""), int(c.get("cm108_gpio", 3)), bool(c.get("cm108_ptt_invert")),
                      c.get("cm108_cos", "voldn") if cos_mode == "cm108" else "none", bool(c.get("cm108_cos_invert")))
        elif mode == "gpio":
            d = Gpio(c.get("gpio_chip", "auto"), int(c.get("gpio_ptt_line", -1)), bool(c.get("gpio_ptt_invert")),
                     int(c.get("gpio_cos_line", -1)), bool(c.get("gpio_cos_invert", True)), c.get("gpio_cos_pull", "up"),
                     want_ptt=ptt_mode == "gpio", want_cos=cos_mode == "gpio")
        else:
            return None
        devs[mode] = d
        return d

    try:
        p = dev(ptt_mode) if ptt_mode in ("serial", "cm108", "gpio") else None
        q = dev(cos_mode) if cos_mode in ("serial", "cm108", "gpio") else None
    except ControlError:
        for d in devs.values():
            d.close()
        raise
    return Combined(p, q)


# ---------------------------------------------------------------- Header-Belegung der Zielgeräte (Hilfe in der Oberfläche)
def _rpi40() -> list[tuple[int, int, str]]:
    bcm = {3: 2, 5: 3, 7: 4, 8: 14, 10: 15, 11: 17, 12: 18, 13: 27, 15: 22, 16: 23, 18: 24, 19: 10, 21: 9, 22: 25, 23: 11,
           24: 8, 26: 7, 27: 0, 28: 1, 29: 5, 31: 6, 32: 12, 33: 13, 35: 19, 36: 16, 37: 26, 38: 20, 40: 21}
    note = {3: "I2C1 SDA", 5: "I2C1 SCL", 8: "UART TX", 10: "UART RX", 19: "SPI0 MOSI", 21: "SPI0 MISO", 23: "SPI0 SCLK",
            24: "SPI0 CE0", 26: "SPI0 CE1", 27: "ID_SD", 28: "ID_SC", 12: "PCM CLK", 35: "PCM FS", 38: "PCM DIN", 40: "PCM DOUT"}
    return [(p, b, f"GPIO{b}" + (f" · {note[p]}" if p in note else "")) for p, b in sorted(bcm.items())]


def _sunxi(pins: dict, notes: dict) -> list[tuple[int, int, str]]:
    out = []
    for p, name in sorted(pins.items()):
        bank, num = name[1], int(name[2:])
        out.append((p, (ord(bank) - ord("A")) * 32 + num, name + (f" · {notes[p]}" if p in notes else "")))
    return out


def _rockchip(pins: dict, notes: dict) -> list[tuple[int, int, str]]:
    """RK3288/RK3308: jede Bank ist ein eigener gpiochip; Leitung = Gruppe (A–D) × 8 + Nummer."""
    out = []
    for p, name in sorted(pins.items()):
        bank, grp, num = int(name[0]), name[1], int(name[2])
        line = "ABCD".index(grp) * 8 + num
        out.append((p, line, f"GPIO{bank}_{grp}{num} · gpiochip{bank}" + (f" · {notes[p]}" if p in notes else "")))
    return out


BOARDS = {
    "rpi": {"title": "Raspberry Pi (40-Pin-Header, alle Modelle ab B+)", "pins": _rpi40(),
            "i2c_port": 1, "spi_port": 0, "uart": "/dev/serial0",
            "hint": "Leitung = BCM-Nummer. UART für das SA818: raspi-config → Serielle Schnittstelle (ohne Konsole)."},
    "opi-zero": {"title": "Orange Pi Zero / Zero LTS (H2+/H3, 26-Pin-Header)",
                 "pins": _sunxi({3: "PA12", 5: "PA11", 7: "PA6", 8: "PG6", 10: "PG7", 11: "PA1", 12: "PA7", 13: "PA0", 15: "PA3",
                                 16: "PA19", 18: "PA18", 19: "PA15", 21: "PA16", 22: "PA2", 23: "PA14", 24: "PA13", 26: "PA10"},
                                {3: "I2C0 SDA", 5: "I2C0 SCL", 8: "UART1 TX · VoltNode SA818 RXD", 10: "UART1 RX · VoltNode SA818 TXD",
                                 11: "UART2 RX", 12: "VoltNode PTT (aktiv high)", 13: "UART2 TX",
                                 19: "SPI1 MOSI", 21: "SPI1 MISO", 23: "SPI1 CLK", 24: "SPI1 CS", 26: "VoltNode Squelch (aktiv high)"}),
                 "i2c_port": 0, "spi_port": 1, "uart": "/dev/ttyS1",
                 "hint": "Leitung = (Bank − A) × 32 + Nummer, z. B. PA7 = 7, PG6 = 198. UART1/I2C0/SPI1 mit dietpi-config bzw. armbian-config einschalten. "
                         "VoltNode-Aufsatz: PTT Leitung 7, Squelch Leitung 10, beide aktiv high, Ton über den analogen Codec."},
    "opi-zero3": {"title": "Orange Pi Zero 2 / Zero 3 (H616/H618, 26-Pin-Header) – bitte am Board prüfen",
                  "pins": _sunxi({3: "PH5", 5: "PH4", 7: "PC9", 8: "PH2", 10: "PH3", 11: "PC6", 12: "PC11", 13: "PC5", 15: "PC8",
                                  16: "PC15", 18: "PC14", 19: "PH7", 21: "PH8", 22: "PC7", 23: "PH6", 24: "PH9", 26: "PC10"},
                                 {3: "I2C3 SDA", 5: "I2C3 SCL", 8: "UART5 TX", 10: "UART5 RX", 19: "SPI1 MOSI", 21: "SPI1 MISO",
                                  23: "SPI1 CLK", 24: "SPI1 CS0"}),
                  "i2c_port": 3, "spi_port": 1, "uart": "/dev/ttyS5",
                  "hint": "Leitung = (Bank − A) × 32 + Nummer, z. B. PC9 = 73. Overlays (uart5, i2c3, spi1) in dietpi-config einschalten."},
    "tinker": {"title": "ASUS Tinker Board / Tinker Board S (RK3288, 40-Pin-Header) – bitte am Board prüfen",
               "pins": _rockchip({3: "8A4", 5: "8A5", 7: "0C1", 8: "5B1", 10: "5B0", 11: "5B4", 12: "6A0", 13: "5B6", 15: "5B7", 16: "5B2",
                                  18: "5B3", 19: "8B1", 21: "8B0", 22: "5C3", 23: "8A6", 24: "8A7", 26: "8A3", 27: "7C1", 28: "7C2",
                                  29: "5B5", 31: "5C0", 32: "7C7", 33: "7C6", 35: "6A1", 36: "7A7", 37: "7B0", 38: "6A3", 40: "6A4"},
                                 {3: "I2C1 SDA", 5: "I2C1 SCL", 8: "UART1 TX", 10: "UART1 RX", 19: "SPI2 MOSI", 21: "SPI2 MISO",
                                  23: "SPI2 CLK", 24: "SPI2 CS0", 26: "SPI2 CS1", 27: "I2C4 SDA", 28: "I2C4 SCL",
                                  32: "UART2 TX (Konsole)", 33: "UART2 RX (Konsole)"}),
               "i2c_port": 1, "spi_port": 2, "uart": "/dev/ttyS1",
               "hint": "Jede Bank ist ein eigener gpiochip – PTT und Squelch auf Pins derselben Bank legen und den Chip passend wählen. "
                       "UART1/I2C1/SPI2 schaltet der Installer bzw. das Image ein (Overlays uart1 i2c1 spi2 spidev2)."},
    "nanopi-neo": {"title": "NanoPi NEO (H3, 24-Pin-Header, Audio-Leiste) – bitte am Board prüfen",
                   "pins": _sunxi({3: "PA12", 5: "PA11", 7: "PG11", 8: "PG6", 10: "PG7", 11: "PA0", 12: "PA6", 13: "PA2", 15: "PA3", 16: "PG8", 18: "PG9", 19: "PC0", 21: "PC1", 22: "PA1", 23: "PC2", 24: "PC3"},
                                  {3: "I2C0 SDA", 5: "I2C0 SCL", 7: "Squelch (Vorgabe)", 8: "UART1 TX → SA818 RXD", 10: "UART1 RX ← SA818 TXD", 12: "PTT (Vorgabe)", 18: "Display RST", 19: "SPI0 MOSI", 21: "SPI0 MISO", 22: "Display DC", 23: "SPI0 CLK", 24: "SPI0 CS"}),
                   "i2c_port": 0, "spi_port": 0, "uart": "/dev/ttyS1",
                   "hint": "Leitung = (Bank − A) × 32 + Nummer, z. B. PA6 = 6, PG11 = 203. Ton über den Codec an der 4-poligen Audio-Leiste "
                           "(LINEOUT → SA818 MIC_IN, SA818 AF_OUT → MICIN1P)."},
    "nanopi-neo2": {"title": "NanoPi NEO2 / NEO2 Black (H5, 24-Pin-Header, Audio-Leiste) – bitte am Board prüfen",
                    "pins": _sunxi({3: "PA12", 5: "PA11", 7: "PG11", 8: "PG6", 10: "PG7", 11: "PA0", 12: "PA6", 13: "PA2", 15: "PA3", 16: "PG8", 18: "PG9", 19: "PC0", 21: "PC1", 22: "PA1", 23: "PC2", 24: "PC3"},
                                   {3: "I2C0 SDA", 5: "I2C0 SCL", 7: "Squelch (Vorgabe)", 8: "UART1 TX → SA818 RXD", 10: "UART1 RX ← SA818 TXD", 12: "PTT (Vorgabe)", 18: "Display RST", 19: "SPI0 MOSI", 21: "SPI0 MISO", 22: "Display DC", 23: "SPI0 CLK", 24: "SPI0 CS"}),
                    "i2c_port": 0, "spi_port": 0, "uart": "/dev/ttyS1",
                    "hint": "Leitung = (Bank − A) × 32 + Nummer, z. B. PA6 = 6, PG11 = 203. Audio-Leiste beim NEO2 anders belegt als beim NEO: "
                            "1 MIC-P, 2 MIC-N, 3 LINEOUT-R, 4 LINEOUT-L."},
    "rockpi-s": {"title": "Radxa ROCK Pi S (RK3308, 2 × 26-Pin-Header, Audio auf Header 2) – bitte am Board prüfen",
                 "pins": _rockchip({3: "0B3", 5: "0B4", 7: "2A4", 11: "0B7", 12: "2A5", 13: "0C0", 15: "0C1", 16: "2B2", 18: "2B1",
                                    19: "1C7", 21: "1C6", 22: "2A7", 23: "1D0", 24: "1D1", 39: "3B5", 40: "3B4"},
                                   {3: "I2C1 SDA", 5: "I2C1 SCL", 12: "PTT (Vorgabe)", 13: "Display RST", 15: "Display DC", 16: "Squelch (Vorgabe)",
                                    19: "SPI2 MOSI", 21: "SPI2 MISO", 23: "SPI2 CLK", 24: "SPI2 CS0", 39: "UART3 TX → SA818 RXD", 40: "UART3 RX ← SA818 TXD"}),
                 "i2c_port": 1, "spi_port": 2, "uart": "/dev/ttyS3",
                 "hint": "Jede Bank ist ein eigener gpiochip (PTT/Squelch: gpiochip2, Display DC/RST: gpiochip0). Konsole auf UART0 (Pin 8/10), "
                         "SA818 an UART3 (Header 2, Pin 39/40). Ton: LINEOUT_L (Pin 52) → MIC_IN, AF_OUT → MICP1 (Pin 50)."},
    "other": {"title": "Anderes Gerät (Leitungsnummer direkt)", "pins": [], "i2c_port": 1, "spi_port": 0, "uart": "/dev/ttyS0",
              "hint": "Leitungsnummer laut `gpioinfo` eintragen."},
}


# Vorbelegung je Platine (Knopf „Belegung übernehmen“, Installer bei Neuinstallation). Alles bleibt danach frei änderbar.
# Orange Pi Zero: Belegung der VoltNode-Platine (github.com/dhartmann1979/VoltNode, SVXLink-/ROLink-kompatibel):
#   PTT  = Pin 12 (PA7, Leitung 7) über NPN-Transistor → aktiv high, Hardware-LED „TX“ hängt mit dran
#   COS  = Pin 26 (PA10, Leitung 10) über PNP-Transistor, 10 kΩ nach GND → high bei offenem Squelch, Hardware-LED „RX“
#   SA818 an UART1 (Pin 8/10, /dev/ttyS1); Ton über den Codec des Orange Pi (LINEOUT → MIC_IN, AF_OUT → MIC1P)
#   Status-LEDs auf freien Pins: Pin 7 (PA6), Pin 16 (PA19), Pin 18 (PA18) – I2C0 (Pin 3/5) bleibt fürs OLED frei
BOARD_PRESETS: dict[str, dict] = {
    "opi-zero": {
        "title": "Orange Pi Zero mit VoltNode-Belegung",
        "radio": {"board": "opi-zero", "ptt_mode": "gpio", "cos_mode": "gpio", "gpio_chip": "auto",
                  "gpio_ptt_line": 7, "gpio_ptt_invert": False, "gpio_cos_line": 10, "gpio_cos_invert": False, "gpio_cos_pull": "none",
                  "audio_in": "plughw:CARD=Codec,DEV=0", "audio_out": "plughw:CARD=Codec,DEV=0"},
        "sa818": {"port": "/dev/ttyS1"},
        "display": {"i2c_port": 0},
        "leds": {"enabled": True, "gpio_chip": "auto",
                 "led1_func": "heartbeat", "led1_line": 6, "led1_name": "Pin 7 · PA6",
                 "led2_func": "tx", "led2_line": -1, "led2_name": "VoltNode: Hardware-LED an PTT",
                 "led3_func": "rx", "led3_line": -1, "led3_name": "VoltNode: Hardware-LED an COS",
                 "led4_func": "frn", "led4_line": 19, "led4_name": "Pin 16 · PA19",
                 "led5_func": "error", "led5_line": 18, "led5_name": "Pin 18 · PA18"},
    },
    "rpi": {
        "title": "Raspberry Pi (40 Pin) – SA818 direkt am Header",
        # SA818 direkt am Header: PTT und SQ sind LOW-aktiv → beide Leitungen invertiert
        "radio": {"board": "rpi", "ptt_mode": "gpio", "cos_mode": "gpio", "gpio_chip": "auto",
                  "gpio_ptt_line": 12, "gpio_ptt_invert": True, "gpio_cos_line": 16, "gpio_cos_invert": True, "gpio_cos_pull": "up"},
        "sa818": {"port": "/dev/serial0"},
        "display": {"i2c_port": 1},
        "leds": {"enabled": True, "gpio_chip": "auto",
                 "led1_func": "heartbeat", "led1_line": 5, "led1_name": "Pin 29 · GPIO5",
                 "led2_func": "tx", "led2_line": 13, "led2_name": "Pin 33 · GPIO13",
                 "led3_func": "rx", "led3_line": 26, "led3_name": "Pin 37 · GPIO26",
                 "led4_func": "frn", "led4_line": 6, "led4_name": "Pin 31 · GPIO6",
                 "led5_func": "error", "led5_line": 27, "led5_name": "Pin 13 · GPIO27"},
    },
    # NanoPi NEO / NEO2: SA818 direkt am Header (PTT/SQ low-aktiv → invertiert), Ton über den eingebauten Codec
    "nanopi-neo": {
        "title": "NanoPi NEO – SA818 direkt am Header",
        "radio": {"board": "nanopi-neo", "ptt_mode": "gpio", "cos_mode": "gpio", "gpio_chip": "auto",
                  "gpio_ptt_line": 6, "gpio_ptt_invert": True, "gpio_cos_line": 203, "gpio_cos_invert": True, "gpio_cos_pull": "up"},
        "sa818": {"port": "/dev/ttyS1"},
        "display": {"i2c_port": 0, "spi_port": 0, "gpio_dc": 1, "gpio_rst": 201},
    },
    "nanopi-neo2": {
        "title": "NanoPi NEO2 / NEO2 Black – SA818 direkt am Header",
        "radio": {"board": "nanopi-neo2", "ptt_mode": "gpio", "cos_mode": "gpio", "gpio_chip": "auto",
                  "gpio_ptt_line": 6, "gpio_ptt_invert": True, "gpio_cos_line": 203, "gpio_cos_invert": True, "gpio_cos_pull": "up"},
        "sa818": {"port": "/dev/ttyS1"},
        "display": {"i2c_port": 0, "spi_port": 0, "gpio_dc": 1, "gpio_rst": 201},
    },
    # ROCK Pi S: PTT Pin 12 (GPIO2_A5), Squelch Pin 16 (GPIO2_B2) – beide gpiochip2; Display DC/RST auf gpiochip0
    "rockpi-s": {
        "title": "ROCK Pi S – SA818 an UART3 (Header 2)",
        "radio": {"board": "rockpi-s", "ptt_mode": "gpio", "cos_mode": "gpio", "gpio_chip": "gpiochip2",
                  "gpio_ptt_line": 5, "gpio_ptt_invert": True, "gpio_cos_line": 10, "gpio_cos_invert": True, "gpio_cos_pull": "up"},
        "sa818": {"port": "/dev/ttyS3"},
        "display": {"i2c_port": 1, "spi_port": 2, "gpio_chip": "gpiochip0", "gpio_dc": 17, "gpio_rst": 16},
    },
}


def board_preset(board: str) -> dict:
    """Vorbelegung für eine Platine (``auto`` = erkannte); leeres dict, wenn es keine gibt."""
    if board in ("", "auto", None):
        board = detect_board()["board"]
    return BOARD_PRESETS.get(board, {})


def board_key(model: str) -> str:
    """Platinen-Schlüssel aus /proc/device-tree/model (gleiche Regeln wie detect_board() in install.sh)."""
    m = model.lower()
    if "raspberry" in m:
        return "rpi"
    if "tinker" in m or "rk3288" in m:
        return "tinker"
    if "rock pi s" in m or "rockpis" in m or "rock-pi-s" in m or "rk3308" in m:
        return "rockpi-s"
    if "nanopi neo2" in m or "nanopi-neo2" in m or "neo 2" in m or ("nanopi" in m and "h5" in m):
        return "nanopi-neo2"
    if "nanopi neo" in m or "nanopi-neo" in m:
        return "nanopi-neo"
    if "zero 3" in m or "zero3" in m or "zero 2" in m or "zero2" in m or "h616" in m or "h618" in m:
        return "opi-zero3"
    if "orange" in m or "xunlong" in m:
        return "opi-zero"
    return "other"


def detect_board() -> dict:
    model = ""
    for p in ("/proc/device-tree/model", "/sys/firmware/devicetree/base/model"):
        try:
            model = open(p, "rb").read().replace(b"\0", b"").decode(errors="replace").strip()
            break
        except OSError:
            continue
    m = model.lower()
    key = board_key(m)
    return {"model": model or os.uname().machine, "board": key}


def boards_info() -> dict:
    return {"detected": detect_board(), "boards": {k: {**v, "pins": [list(p) for p in v["pins"]]} for k, v in BOARDS.items()},
            "presets": {k: v["title"] for k, v in BOARD_PRESETS.items()}}

