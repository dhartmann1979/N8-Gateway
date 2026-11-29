"""Status-LEDs an GPIO-Pins – und dieselben Zustände als LED-Leiste im Webinterface.

Bis zu ``SLOTS`` LEDs, jede mit frei wählbarer Funktion, Leitung (GPIO-Nummer wie bei PTT/Squelch) und Logik
(aktiv high/low). Ohne Leitung (−1) bleibt eine LED virtuell: sie leuchtet nur in der Oberfläche.

Zustände einer Funktion: ``off``, ``on``, ``blink`` (1 Hz, z. B. „verbindet“ oder Fehler am Interface),
``fast`` (4 Hz, Aktivität) und ``beat`` (Herzschlag: zweimal kurz pro Sekunde).
"""
from __future__ import annotations

import asyncio
import logging
import time

from .radio import control

log = logging.getLogger("leds")

SLOTS = 8

# Funktion → Beschriftung (Reihenfolge = Reihenfolge in der Oberfläche)
FUNCS: dict[str, str] = {
    "off": "– aus –",
    "power": "Betrieb (dauernd an)",
    "heartbeat": "Betrieb (Herzschlag)",
    "tx": "Senden (PTT)",
    "rx": "Empfang (Squelch offen)",
    "frn": "FRN verbunden (blinkt beim Verbinden)",
    "radio": "Funkseite bereit",
    "sa818": "SA818 in Ordnung (blinkt bei Fehler)",
    "serial": "RS232-/Seriell-Interface (an = bereit, flackert bei PTT/Squelch)",
    "cm108": "CM108-Soundkarte (an = bereit, flackert bei PTT/Squelch)",
    "gpio": "GPIO-Interface (an = bereit, flackert bei PTT/Squelch)",
    "error": "Fehler (Verbindung weg, Interface/Display gestört)",
    "antenna": "Antenne nicht bestätigt (blinkt)",
}
# die Leiste im Webinterface zeigt alle Funktionen außer „aus“ und den Varianten von „Betrieb“
UI_FUNCS = ["power", "tx", "rx", "frn", "radio", "sa818", "serial", "cm108", "gpio", "error", "antenna"]


def _iface(radio, mode: str) -> str:  # noqa: ANN001
    """Zustand eines PTT-/Squelch-Interfaces (serial | cm108 | gpio)."""
    if radio is None or not radio.enabled:
        return "off"
    c = radio.c
    ptt_m, cos_m = c.get("ptt_mode", "cm108"), c.get("cos_mode", "cm108")
    if mode not in (ptt_m, cos_m):
        return "off"
    if radio.ctl_error or radio.ctl is None:
        return "blink"
    if (radio.ptt and ptt_m == mode) or (radio.cos_raw and cos_m == mode):
        return "fast"
    return "on"


def compute(gw, now: float | None = None) -> dict[str, str]:  # noqa: ANN001, C901
    """Zustand jeder Funktion aus Router, Ports, Display und Einstellungen (reine Funktion – leicht zu testen)."""
    now = time.time() if now is None else now
    r = gw.router
    cfg = gw.cfg
    frn, radio = r.ports.get("frn"), r.ports.get("radio")
    after = float((cfg.get("leds") or {}).get("error_after_s", 30))
    st: dict[str, str] = {"off": "off", "power": "on", "heartbeat": "beat"}
    st["tx"] = "on" if radio is not None and radio.ptt else "off"
    st["rx"] = "on" if radio is not None and radio.cos else "off"
    if frn is None or not frn.enabled:
        st["frn"] = "off"
    else:
        st["frn"] = "on" if frn.online else "blink"
    st["radio"] = "off" if radio is None or not radio.enabled else ("on" if radio.online else "blink")
    sa = (cfg.get("sa818") or {})
    if not sa.get("enabled") or radio is None:
        st["sa818"] = "off"
    else:
        ok = (radio.sa_state or {}).get("ok")
        st["sa818"] = "on" if ok else ("blink" if ok is False else "fast")
    for m in ("serial", "cm108", "gpio"):
        st[m] = _iface(radio, m)
    err = False
    for p in r.ports.values():
        if p.enabled and not p.online and p.offline_since and now - p.offline_since > after:
            err = True
    if radio is not None and radio.enabled and radio.ctl_error:
        err = True
    d = getattr(gw, "display", None)
    if d is not None:
        di = d.info()
        if di.get("enabled") and di.get("error"):
            err = True
    st["error"] = "on" if err else "off"
    st["antenna"] = "off" if sa.get("antenna_ack") else "blink"
    return st


def level(state: str, now: float) -> bool:
    """Ein/aus für einen Zustand zum Zeitpunkt ``now``."""
    if state == "on":
        return True
    if state == "blink":
        return (now % 1.0) < 0.5
    if state == "fast":
        return (now % 0.25) < 0.125
    if state == "beat":
        t = now % 1.0
        return t < 0.08 or 0.2 <= t < 0.28
    return False


def slots(o: dict) -> list[dict]:
    out = []
    for i in range(1, SLOTS + 1):
        f = o.get(f"led{i}_func", "off")
        out.append({"slot": i, "func": f if f in FUNCS else "off", "line": int(o.get(f"led{i}_line", -1)),
                    "invert": bool(o.get(f"led{i}_invert", False)), "name": str(o.get(f"led{i}_name", "") or "")})
    return out


def conflicts(cfg: dict) -> list[str]:
    """Doppelt belegte Leitungen (LED gegen LED, PTT/Squelch, Display-DC/RST/Licht) und Pins von UART/I2C/SPI."""
    o = cfg.get("leds") or {}
    rc = cfg.get("radio") or {}
    used: dict[int, str] = {}
    if rc.get("ptt_mode") == "gpio" and int(rc.get("gpio_ptt_line", -1)) >= 0:
        used[int(rc["gpio_ptt_line"])] = "PTT"
    if rc.get("cos_mode") == "gpio" and int(rc.get("gpio_cos_line", -1)) >= 0:
        used[int(rc["gpio_cos_line"])] = "Squelch"
    dc = cfg.get("display") or {}
    if dc.get("enabled") and dc.get("bus") == "spi":
        for k, n in (("gpio_dc", "Display DC"), ("gpio_rst", "Display RST"), ("gpio_backlight", "Display-Licht")):
            if int(dc.get(k, -1)) >= 0:
                used.setdefault(int(dc[k]), n)
    board = control.BOARDS.get(rc.get("board") if rc.get("board") not in (None, "", "auto") else control.detect_board()["board"], {})
    notes = {line: note for _pin, line, note in board.get("pins", [])}
    out = []
    for s in slots(o):
        if s["func"] == "off" or s["line"] < 0:
            continue
        who = f"LED {s['slot']} ({FUNCS[s['func']].split(' (')[0]})"
        if s["line"] in used:
            out.append(f"{who}: GPIO {s['line']} ist schon belegt durch {used[s['line']]}")
        else:
            used[s["line"]] = who
        n = notes.get(s["line"], "")
        if any(x in n for x in ("UART", "I2C", "SPI", "PCM", "ID_S")):
            out.append(f"{who}: GPIO {s['line']} ist {n.split(' · ', 1)[-1]} – nur nutzen, wenn diese Schnittstelle frei bleibt")
    return out


class LedService:
    """Schaltet die LEDs (10 Hz, nur bei Änderung) und liefert den Zustand für die Oberfläche."""

    def __init__(self, gw) -> None:  # noqa: ANN001
        self.gw = gw
        self.lines: dict[int, control.GpioLine] = {}
        self.out: dict[int, bool] = {}
        self.task: asyncio.Task | None = None
        self.errors: list[str] = []
        self.test_until: dict[int, float] = {}
        self.state: dict[str, str] = {}

    @property
    def o(self) -> dict:
        return self.gw.cfg.get("leds") or {}

    def _close(self) -> None:
        for slot, ln in self.lines.items():
            try:
                ln.set(False)
            except OSError:
                pass
            ln.close()
        self.lines.clear()
        self.out.clear()

    async def start(self) -> None:
        await self.stop()
        self.errors = []
        if self.o.get("enabled"):
            chip = self.o.get("gpio_chip", "auto")
            for s in slots(self.o):
                if s["func"] == "off" or s["line"] < 0:
                    continue
                try:
                    self.lines[s["slot"]] = control.GpioLine(chip, s["line"], output=True, invert=s["invert"],
                                                             label=f"n8gateway-led{s['slot']}")
                except control.ControlError as e:
                    self.errors.append(f"LED {s['slot']}: {e}")
            for e in self.errors:
                self.gw.router.event("warn", e)
        self.task = asyncio.create_task(self.loop(), name="LEDs")

    async def stop(self) -> None:
        if self.task is not None:
            self.task.cancel()
            try:
                await self.task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
            self.task = None
        self._close()

    def tick(self, now: float | None = None) -> None:
        now = time.time() if now is None else now
        self.state = compute(self.gw, now)
        for s in slots(self.o):
            ln = self.lines.get(s["slot"])
            if ln is None:
                continue
            on = level(self.state.get(s["func"], "off"), now) or self.test_until.get(s["slot"], 0) > now
            if self.out.get(s["slot"]) != on:
                try:
                    ln.set(on)
                    self.out[s["slot"]] = on
                except OSError as e:
                    log.warning("LED %s: %s", s["slot"], e)

    async def loop(self) -> None:
        while True:
            try:
                self.tick()
            except Exception as e:  # noqa: BLE001
                log.warning("LEDs: %s", e)
            await asyncio.sleep(0.1)

    def test(self, slot: int, seconds: float = 3.0) -> bool:
        self.test_until[int(slot)] = time.time() + seconds
        return int(slot) in self.lines

    def ui(self) -> dict:
        """Für die Live-Daten: Zustand aller Funktionen und welche als LED eingerichtet sind (ohne Pin-Nummern)."""
        st = compute(self.gw)
        return {"state": {k: st[k] for k in UI_FUNCS}, "enabled": bool(self.o.get("enabled")),
                "used": sorted({s["func"] for s in slots(self.o) if s["func"] != "off" and s["line"] >= 0})}

    def info(self) -> dict:
        st = self.state or compute(self.gw)
        return {"enabled": bool(self.o.get("enabled")), "state": st, "errors": self.errors, "conflicts": conflicts(self.gw.cfg),
                "slots": [{**s, "state": st.get(s["func"], "off"), "hw": s["slot"] in self.lines} for s in slots(self.o)],
                "funcs": FUNCS, "ui": UI_FUNCS}
