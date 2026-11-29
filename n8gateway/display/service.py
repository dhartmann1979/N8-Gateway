"""Gerätedisplay betreiben: Treiber öffnen (luma.oled / luma.lcd), Zustand sammeln, zeichnen, Bildschirmschoner.

* I2C-OLED (SSD1306, SH1106, SSD1309, SH1107, SSD1327): ``luma.core.interface.serial.i2c(port, address)``.
* SPI (OLED und TFT: SSD1322/1331/1351, ST7735, ST7789, ILI9341/9486/9488): ``spi(port, device, DC, RST)``. DC, RST und
  Hintergrundlicht schaltet N8 Gateway selbst über das GPIO-Zeichengerät (``GpioShim``) – damit läuft SPI auf dem
  Raspberry Pi **und** auf dem Orange Pi, ohne RPi.GPIO.
* Ohne Treiber/Hardware zeichnet der Dienst trotzdem: die Vorschau im Adminbereich zeigt dasselbe Bild.

OLED-Schutz: nach ``dim_after_s`` ohne Betrieb dunkler, nach ``off_after_s`` aus; ``pixel_shift`` verschiebt den Inhalt
jede Minute um ein Pixel (gegen Einbrennen).
"""
from __future__ import annotations

import asyncio
import collections
import logging
import socket
import time

from . import render
from ..radio import control

log = logging.getLogger("display")


class GpioShim:
    """Die Teile der RPi.GPIO-Schnittstelle, die luma für DC/RST/Hintergrundlicht braucht – über /dev/gpiochipN."""
    BCM = 11
    BOARD = 10
    OUT = 0
    IN = 1
    HIGH = 1
    LOW = 0
    PUD_OFF = 20

    def __init__(self, chip: str = "auto") -> None:
        self.chip = chip
        self.lines: dict[int, control.GpioLine] = {}

    def setmode(self, *_a) -> None:  # noqa: ANN002
        pass

    def setwarnings(self, *_a) -> None:  # noqa: ANN002
        pass

    def setup(self, pin, direction, *a, **k) -> None:  # noqa: ANN001, ANN002, ANN003
        for p in (pin if isinstance(pin, (list, tuple)) else [pin]):
            if p is None or int(p) < 0 or p in self.lines:
                continue
            self.lines[int(p)] = control.GpioLine(self.chip, int(p), output=True, label="n8gateway-display")

    def output(self, pin, value) -> None:  # noqa: ANN001
        for p in (pin if isinstance(pin, (list, tuple)) else [pin]):
            ln = self.lines.get(int(p))
            if ln:
                ln.set(bool(value))

    def cleanup(self, *_a) -> None:  # noqa: ANN002
        for ln in self.lines.values():
            ln.close()
        self.lines.clear()

    # luma prüft beim Hintergrundlicht manchmal auf PWM – ohne PWM nur an/aus
    def PWM(self, *_a, **_k):  # noqa: N802, ANN002, ANN003, ANN201
        raise RuntimeError("PWM nicht verfügbar")


def open_device(o: dict):  # noqa: ANN201, C901
    """luma-Gerät nach den Einstellungen ``display`` öffnen (wirft eine Ausnahme mit Klartext)."""
    drv = o.get("driver", "ssd1306")
    info = render.DRIVERS.get(drv)
    if not info:
        raise RuntimeError(f"Unbekannter Treiber {drv}")
    try:
        from luma.core.interface.serial import i2c, spi
    except ImportError:
        raise RuntimeError("Python-Paket luma.oled/luma.lcd fehlt – System → Berechtigungen → Korrigieren installiert es") from None
    bus = o.get("bus", "i2c") if "i2c" in info["bus"] else "spi"
    shim = None
    if bus == "i2c":
        addr = o.get("i2c_address", "0x3C")
        try:
            addr = int(str(addr), 16) if isinstance(addr, str) else int(addr)
        except ValueError:
            raise RuntimeError(f"I2C-Adresse „{o.get('i2c_address')}“ ungültig (z. B. 0x3C)") from None
        try:
            serial = i2c(port=int(o.get("i2c_port", 1)), address=addr)
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"I2C-Bus {o.get('i2c_port', 1)} / Adresse {hex(addr)}: {e} – I2C eingeschaltet, Gruppe „i2c“?") from None
    else:
        shim = GpioShim(o.get("gpio_chip", "auto"))
        dc, rst = int(o.get("gpio_dc", 24)), int(o.get("gpio_rst", 25))
        try:
            serial = spi(port=int(o.get("spi_port", 0)), device=int(o.get("spi_device", 0)), gpio=shim,
                         gpio_DC=dc, gpio_RST=rst if rst >= 0 else None, bus_speed_hz=int(o.get("spi_speed_hz", 8000000)))
        except Exception as e:  # noqa: BLE001
            shim.cleanup()
            raise RuntimeError(f"SPI {o.get('spi_port', 0)}.{o.get('spi_device', 0)}: {e} – SPI eingeschaltet, Gruppe „spi“?") from None
    w, h, rot = int(o.get("width", 128)), int(o.get("height", 64)), int(o.get("rotate", 0)) % 4
    kw: dict = {"width": w, "height": h, "rotate": rot}
    try:
        if drv in ("ssd1306", "sh1106", "ssd1309", "sh1107", "ssd1327", "ssd1322", "ssd1331", "ssd1351"):
            import luma.oled.device as dev
            if drv == "ssd1351":
                kw["bgr"] = bool(o.get("bgr"))
            d = getattr(dev, drv)(serial, **kw)
        else:
            import luma.lcd.device as dev
            bl = int(o.get("gpio_backlight", -1))
            kw.update(h_offset=int(o.get("h_offset", 0)), v_offset=int(o.get("v_offset", 0)), bgr=bool(o.get("bgr")))
            if drv not in ("st7735",):
                kw.pop("h_offset"), kw.pop("v_offset")
            if bl >= 0:
                kw.update(gpio=shim, gpio_LIGHT=bl, active_low=o.get("backlight_active", "high") == "low")
            else:
                kw.update(gpio=shim, gpio_LIGHT=None)
            try:
                d = getattr(dev, drv)(serial, **kw)
            except TypeError:                               # ältere luma.lcd ohne einen der Parameter
                for k in ("bgr", "h_offset", "v_offset"):
                    kw.pop(k, None)
                d = getattr(dev, drv)(serial, **kw)
            if o.get("invert_lcd"):
                try:
                    d.command(0x21)
                except Exception:  # noqa: BLE001
                    pass
    except Exception as e:  # noqa: BLE001
        if shim:
            shim.cleanup()
        raise RuntimeError(f"{info['title']}: {e}") from None
    d._n8shim = shim  # noqa: SLF001
    return d


def local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))                     # kein Paket geht raus – nur die Route
            return s.getsockname()[0]
    except OSError:
        return ""


class DisplayService:
    def __init__(self, router) -> None:  # noqa: ANN001
        self.router = router
        self.dev = None
        self.error = ""
        self.state = "aus"
        self.frames = 0
        self.history: collections.deque = collections.deque(maxlen=480)
        self.peak = -90.0
        self.peak_t = 0.0
        self.last_busy = time.time()
        self.contrast = None
        self.hidden = False
        self.ip = ""
        self.ip_t = 0.0
        self.task: asyncio.Task | None = None

    @property
    def o(self) -> dict:
        return self.router.cfg.get("display", {})

    def state_for(self) -> dict:
        """Zustand für ``render.render`` aus dem Router."""
        r = self.router
        ports = r.ports
        frn, radio = ports.get("frn"), ports.get("radio")
        a = r.active
        now = time.time()
        talker = None
        lvl = -90.0
        if a:
            t = a.talker
            call = t.callsign or t.name
            name = t.name[len(call):].strip() if t.name.upper().startswith(call.upper()) else (t.name if t.name != call else "")
            talker = {"call": call, "name": name or t.city or t.detail, "dir": "rx" if a.source.key == "radio" else "tx",
                      "since": a.started}
            lvl = a.source.rx_level
        elif radio is not None and radio.tx_active:
            lvl = radio.tx_level
        if radio is not None and radio.cos and not a:
            lvl = radio.level
        if lvl >= self.peak or now - self.peak_t > 1.2:
            self.peak, self.peak_t = lvl, now
        busy = bool(a) or bool(radio and (radio.ptt or radio.cos))
        if busy:
            self.last_busy = now
        if now - self.ip_t > 30:
            self.ip, self.ip_t = local_ip(), now
        lh = None
        try:
            rows = r.db.lh_recent(1)
            lh = rows[0] if rows else None
        except Exception:  # noqa: BLE001
            pass
        rs = (radio.sa_state or {}).get("rssi") if radio is not None and radio.sa.get("enabled") else None
        return {"rx": bool(radio and radio.cos), "tx": bool(radio and radio.ptt), "net": bool(frn and frn.online),
                "talker": talker, "level": lvl, "peak": self.peak, "history": list(self.history),
                "freq": radio.freq_label() if radio is not None else "", "room": f"Raum {frn.section.get('net')}" if frn else "",
                "callsign": (r.cfg.get("frn", {}).get("callsign") or "").upper(), "ip": self.ip,
                "rssi_txt": f"RSSI {rs}" if rs is not None else "",
                "last": (lh or {}).get("callsign") or (lh or {}).get("name") or "", "last_ts": (lh or {}).get("ts_end") or (lh or {}).get("ts_start"),
                "idle_s": now - self.last_busy, "tx_name": radio.tx_talker.short() if radio is not None and radio.tx_talker else ""}

    def image(self, opt: dict | None = None, scale: int = 1) -> bytes:
        o = dict(self.o, **(opt or {}))
        st = self.state_for()
        if o.pop("_scene", "") == "idle":         # Vorschau „Ruhe“ im Stil-Editor
            st.update(talker=None, rx=False, tx=False, level=-90.0, peak=-90.0, history=[], idle_s=max(st["idle_s"], 600.0))
        o["_shift"] = int(time.time() // 60) % 4 if o.get("pixel_shift", True) else 0
        return render.preview_png(st, o, scale)

    async def start(self) -> None:
        await self.stop()
        if not self.o.get("enabled"):
            self.state, self.error = "aus", ""
            return
        try:
            self.dev = await asyncio.to_thread(open_device, self.o)
            self.state, self.error = "läuft", ""
            self.router.event("info", f"Display: {render.DRIVERS[self.o.get('driver')]['title']} {self.o.get('width')}×{self.o.get('height')} bereit")
            self._apply_contrast(int(self.o.get("contrast", 200)))
        except Exception as e:  # noqa: BLE001
            self.dev = None
            self.state, self.error = "Fehler", str(e)
            self.router.event("warn", f"Display: {e}")
        self.task = asyncio.create_task(self.loop())

    async def stop(self) -> None:
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except BaseException:  # noqa: BLE001
                pass
            self.task = None
        if self.dev is not None:
            d = self.dev
            self.dev = None
            try:
                await asyncio.to_thread(d.clear) if not self.o.get("keep_on_stop") else None
                await asyncio.to_thread(d.cleanup)
            except Exception:  # noqa: BLE001
                pass
            shim = getattr(d, "_n8shim", None)
            if shim:
                shim.cleanup()

    def _apply_contrast(self, v: int) -> None:
        if self.dev is None or v == self.contrast:
            return
        try:
            self.dev.contrast(max(0, min(255, v)))
            self.contrast = v
        except Exception:  # noqa: BLE001
            self.contrast = v

    async def loop(self) -> None:
        last_err = 0.0
        while True:
            o = self.o
            st = self.state_for()
            self.history.append(st["level"] if (st["talker"] or st["tx"] or st["rx"]) else -90)
            idle = st["idle_s"]
            off_after, dim_after = int(o.get("off_after_s", 0)), int(o.get("dim_after_s", 120))
            if off_after and idle > off_after:
                st["off"] = True
            if self.dev is not None:
                try:
                    if st.get("off"):
                        if not self.hidden:
                            await asyncio.to_thread(self.dev.hide)
                            self.hidden = True
                    else:
                        if self.hidden:
                            await asyncio.to_thread(self.dev.show)
                            self.hidden = False
                        self._apply_contrast(int(o.get("dim_contrast", 20)) if dim_after and idle > dim_after else int(o.get("contrast", 200)))
                        oo = dict(o, _shift=int(time.time() // 60) % 4 if o.get("pixel_shift", True) else 0)
                        img = render.render(st, oo, self.dev.size, self.dev.mode)
                        await asyncio.to_thread(self.dev.display, img)
                        self.frames += 1
                except Exception as e:  # noqa: BLE001
                    if time.time() - last_err > 60:
                        last_err = time.time()
                        self.error = f"Zeichnen: {e}"
                        self.router.event("warn", f"Display: {e}")
            busy = st["talker"] or st["tx"] or st["rx"]
            await asyncio.sleep(1 / max(1, min(20, int(o.get("fps", 8)))) if busy else 0.5)

    def info(self) -> dict:
        o = self.o
        return {"enabled": bool(o.get("enabled")), "state": self.state, "error": self.error, "frames": self.frames,
                "driver": o.get("driver"), "size": f"{o.get('width')}×{o.get('height')}", "hidden": self.hidden}


def detect_i2c(port: int) -> list[str]:
    """Adressen am I2C-Bus (wie i2cdetect) – nur die üblichen Display-Adressen 0x3C/0x3D, mit SMBus-Quick-Read."""
    found = []
    try:
        import fcntl
        import os
        fd = os.open(f"/dev/i2c-{int(port)}", os.O_RDWR)
    except OSError:
        return found
    try:
        for addr in (0x3C, 0x3D):
            try:
                fcntl.ioctl(fd, 0x0703, addr)                 # I2C_SLAVE
                os.read(fd, 1)
                found.append(hex(addr))
            except OSError:
                pass
    finally:
        os.close(fd)
    return found
