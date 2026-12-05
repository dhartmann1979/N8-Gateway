"""Ton von und zur Soundkarte – ALSA über ``arecord``/``aplay`` (alsa-utils), 8 kHz, 16 Bit, mono, 20-ms-Rahmen.

Bewusst ohne Python-Audiopaket: ``plughw:`` wandelt die Abtastrate der Karte (CM108: 48 kHz) selbst, die Programme sind
auf jedem DietPi vorhanden, und ein hängender Treiber hält nur einen Kindprozess auf – nie den Dienst.

* Aufnahme: ein Thread liest 320-Byte-Rahmen und reicht sie an die Event-Loop weiter.
* Wiedergabe: ein Thread schreibt laufend Rahmen – aus der Warteschlange oder Stille. ``aplay`` blockiert, wenn sein Puffer
  voll ist; dadurch läuft die Ausgabe im Takt der Karte, ohne eigene Uhr und ohne Knacken zwischen den Durchgängen.
"""
from __future__ import annotations

import asyncio
import collections
import logging
import os
import re
import shutil
import subprocess
import threading
import time

from ..audio.dsp import FRAME_BYTES, level_dbfs

log = logging.getLogger("audio")
SILENCE = b"\0" * FRAME_BYTES


class AudioError(Exception):
    """Meldung für den Admin."""


def c_env() -> dict:
    """Umgebung für ALSA-Werkzeuge, deren Ausgabe wir auswerten: immer englisch. Mit deutscher Systemsprache (DietPi
    AUTO_SETUP_LOCALE=de_DE) schreibt ``aplay -l`` „Karte 0: Codec …, Gerät 0“ statt „card 0 … device 0“ – dann wurde
    keine Karte erkannt, obwohl sie da war (1.6.3)."""
    return {**os.environ, "LC_ALL": "C", "LANG": "C", "LANGUAGE": "C"}


# „card 0: Codec [H3 Audio Codec], device 0: CDC PCM Codec-0 [CDC PCM Codec-0]“ – auch die deutsche Fassung
# („Karte 0: …, Gerät 0: …“) wird erkannt, falls die Umgebung doch einmal nicht greift.
_LIST_RE = re.compile(r"^(?:card|Karte) (\d+): (\S+) \[(.*?)\], (?:device|Gerät) (\d+): .*?\[(.*?)\]", re.M)


def list_devices() -> dict:
    """ALSA-Karten: {"capture": [...], "playback": [...]} mit {"id": "plughw:CARD=Device,DEV=0", "name": ...}."""
    out = {"capture": [{"id": "default", "name": "Standard (default)"}], "playback": [{"id": "default", "name": "Standard (default)"}]}
    for kind, tool in (("capture", "arecord"), ("playback", "aplay")):
        if not shutil.which(tool):
            continue
        try:
            txt = subprocess.run([tool, "-l"], capture_output=True, text=True, timeout=5, env=c_env()).stdout
        except (OSError, subprocess.TimeoutExpired):
            continue
        for m in _LIST_RE.finditer(txt):
            card, cid, cname, dev, dname = m.groups()
            out[kind].append({"id": f"plughw:CARD={cid},DEV={dev}", "name": f"{cname} – {dname} (Karte {card})", "card": cid})
    return out


def card_of(dev: str) -> str:
    m = re.search(r"CARD=([^,]+)", dev or "")
    return m.group(1) if m else ""


def set_mixer(dev: str, capture_pct: int | None, playback_pct: int | None) -> list[str]:
    """Pegel der Karte setzen (amixer). CM108: „Mic“ (Aufnahme) und „Speaker“/„PCM“ (Wiedergabe); AGC der Karte aus."""
    card = card_of(dev)
    if not card or not shutil.which("amixer"):
        return []
    done = []

    def sset(ctrl: str, *val: str) -> bool:
        try:
            r = subprocess.run(["amixer", "-q", "-c", card, "sset", ctrl, *val], capture_output=True, timeout=5, env=c_env())
            return r.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
    if capture_pct is not None:
        for ctrl in ("Mic", "Capture"):
            if sset(ctrl, f"{int(capture_pct)}%", "cap", "unmute"):
                done.append(f"{ctrl} {int(capture_pct)} %")
                break
        if sset("Auto Gain Control", "off"):
            done.append("AGC der Karte aus")
    if playback_pct is not None:
        for ctrl in ("Speaker", "PCM", "Headphone"):
            if sset(ctrl, f"{int(playback_pct)}%", "unmute"):
                done.append(f"{ctrl} {int(playback_pct)} %")
                break
    return done


def resolve_dev(dev: str, cards: list[dict]) -> tuple[str, str]:
    """Gewählte Karte fehlt? → passende vorhandene nehmen (gleiche Art, sonst die einzige brauchbare).

    Rückgabe (Gerät, Hinweis). Ohne /proc/asound (Tests, Simulation) oder ohne festen Kartennamen bleibt alles, wie es ist.
    Die Einstellung selbst wird nicht geändert – steckt die Karte wieder, wird sie beim nächsten Start wieder genommen."""
    want = card_of(dev)
    if not want or not cards or any(c["card"] == want for c in cards):
        return dev, ""
    from .mixer import card_kind
    kind = card_kind(want)
    usable = [c for c in cards if card_kind(c["card"], c.get("name", "")) != "hdmi"]
    same = [c for c in usable if card_kind(c["card"], c.get("name", "")) == kind]
    pick = same[0] if same else (usable[0] if len(usable) == 1 else None)
    if not pick:
        return dev, ""
    m = re.search(r"DEV=(\d+)", dev)
    new = f"plughw:CARD={pick['card']},DEV={m.group(1) if m else 0}"
    return new, f"Soundkarte „{want}“ nicht vorhanden – nehme „{pick['card']}“ ({pick.get('name', '')})"


def no_card_hint(cards: list[dict], board: str = "") -> str:
    """Hilfetext, wenn es gar keine Soundkarte gibt."""
    if cards:
        return ""
    if board in ("opi-zero", "nanopi-neo", "nanopi-neo2"):
        return ("Keine Soundkarte gefunden (aplay -l ist leer). Beim Orange Pi Zero / NanoPi NEO muss der analoge Codec per "
                "Overlay „analog-codec“ eingeschaltet sein: sudo /opt/n8gateway/install.sh --hw (oder Update einspielen), "
                "danach neu starten.")
    return "Keine Soundkarte gefunden (aplay -l ist leer) – USB-Soundkarte (CM108) einstecken bzw. den Codec einschalten."


CHANNELS = ("mix", "left", "right")       # Aufnahme-Kanal: Mono-Mix (beide gemittelt), nur links, nur rechts


def proc_cards(path: str = "/proc/asound/cards") -> list[dict]:
    """Eingesteckte Soundkarten aus /proc/asound/cards – billig genug für eine Prüfung alle paar Sekunden (Hotplug)."""
    try:
        txt = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    return [{"index": int(m.group(1)), "card": m.group(2), "driver": m.group(3).strip(), "name": m.group(4).strip()}
            for m in re.finditer(r"^\s*(\d+) \[(\S+)\s*\]: (.*?) - (.*)$", txt, re.M)]


def split_channels(raw: bytes, channel: str) -> tuple[bytes, float, float]:
    """Stereo-Rahmen (S16 LE, verschränkt) → Mono nach Wahl + Pegel links/rechts in dBFS."""
    import numpy as np
    a = np.frombuffer(raw, dtype="<i2").reshape(-1, 2).astype(np.float32)
    lv = []
    for k in (0, 1):
        rms = float(np.sqrt(np.mean(a[:, k] * a[:, k]))) if a.size else 0.0
        lv.append(-90.0 if rms < 1 else max(-90.0, 20 * np.log10(rms / 32768.0)))
    if channel == "left":
        m = a[:, 0]
    elif channel == "right":
        m = a[:, 1]
    else:
        m = (a[:, 0] + a[:, 1]) * 0.5
    return np.clip(m, -32768, 32767).astype("<i2").tobytes(), float(lv[0]), float(lv[1])


class Resampler:
    """Ganzzahliger Faktor zwischen 8 kHz (Gateway) und der Hardware-Rate (z. B. 48 kHz) – FIR-Tiefpass mit Zustand über
    Rahmengrenzen hinweg, damit nichts knackt. ``down``: hohe Rate → 8 kHz, ``up``: 8 kHz → hohe Rate."""

    def __init__(self, factor: int, cutoff_hz: float = 3600.0, rate: int = 48000) -> None:
        import numpy as np
        self.f = int(factor)
        n = 16 * self.f + 1
        k = np.arange(n) - (n - 1) / 2
        fc = cutoff_hz / rate
        h = 2 * fc * np.sinc(2 * fc * k) * np.hamming(n)
        self.h = (h / h.sum()).astype(np.float32)
        self.state = np.zeros(n - 1, dtype=np.float32)

    def _filter(self, x):  # noqa: ANN001, ANN202
        import numpy as np
        buf = np.concatenate([self.state, x])
        self.state = buf[-(len(self.h) - 1):]
        return np.convolve(buf, self.h, mode="valid")

    def down(self, x):  # noqa: ANN001, ANN201
        return self._filter(x)[::self.f]

    def up(self, x):  # noqa: ANN001, ANN201
        import numpy as np
        z = np.zeros(len(x) * self.f, dtype=np.float32)
        z[::self.f] = x * self.f
        return self._filter(z)


def hw_rate_for(card_id: str, setting: object = "auto") -> int:
    """Rate, mit der die Karte geöffnet wird. Der analoge Codec des H2+/H3 (sun4i-codec) liefert bei 8 kHz und 20-ms-Perioden
    keine Daten – ``arecord: pcm_read: Eingabe-/Ausgabefehler`` nach 2 s (1.7.1). Dort 48 kHz, das Gateway rechnet um."""
    try:
        r = int(setting)  # type: ignore[arg-type]
        if r in (8000, 16000, 24000, 48000):
            return r
    except (TypeError, ValueError):
        pass
    from .mixer import card_kind
    return 48000 if card_kind(card_id) == "h3codec" else 8000


class AlsaAudio:
    def __init__(self, loop: asyncio.AbstractEventLoop, capture: str, playback: str, on_frame, buffer_ms: int = 80,  # noqa: ANN001
                 channel: str = "mix", rate: int = 8000) -> None:
        self.loop, self.cdev, self.pdev, self.on_frame = loop, capture or "default", playback or "default", on_frame
        self.rate = rate if rate in (8000, 16000, 24000, 48000) else 8000
        self.factor = self.rate // 8000
        self._down = Resampler(self.factor, rate=self.rate) if self.factor > 1 else None
        self._up = Resampler(self.factor, rate=self.rate) if self.factor > 1 else None
        self.channel = channel if channel in CHANNELS else "mix"     # live umschaltbar (Audio-Seite)
        self.ch_lv = (-90.0, -90.0)                                # Pegel links/rechts des letzten Rahmens
        self.buffer_ms = max(40, int(buffer_ms))
        self.rec: subprocess.Popen | None = None
        self.play: subprocess.Popen | None = None
        self.outq: collections.deque = collections.deque()
        self.running = False
        self.error = ""
        self.frames_in = self.frames_out = self.underruns = 0
        self.last_in = 0.0
        self.out_level = -90.0
        self._threads: list[threading.Thread] = []

    def start(self) -> None:
        if not shutil.which("arecord") or not shutil.which("aplay"):
            raise AudioError("arecord/aplay fehlen – Paket alsa-utils installieren (System → Berechtigungen → Korrigieren)")
        fmt = ["-q", "-f", "S16_LE", "-r", str(self.rate), "-c", "1", "-t", "raw", f"--buffer-time={self.buffer_ms * 1000}",
               f"--period-time={20000}"]
        # Aufnahme immer zweikanalig: plughw verdoppelt bei Mono-Karten (CM108) den Kanal, bei Stereo-Karten (Codec) lässt sich
        # so der Kanal mit dem Funkgerät wählen und erkennen
        rfmt = [x if x != "1" else "2" for x in fmt]
        self.running = True
        try:
            self.rec = subprocess.Popen(["arecord", "-D", self.cdev, *rfmt], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        bufsize=0)
            self.play = subprocess.Popen(["aplay", "-D", self.pdev, *fmt], stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                                         bufsize=0)
        except OSError as e:
            self.stop()
            raise AudioError(f"Soundkarte lässt sich nicht öffnen: {e}") from None
        for fn in (self._reader, self._writer):
            t = threading.Thread(target=fn, daemon=True, name=fn.__name__)
            t.start()
            self._threads.append(t)

    def _reader(self) -> None:
        r = self.rec
        buf = b""
        want = FRAME_BYTES * 2 * self.factor
        while self.running and r and r.stdout:
            try:
                d = r.stdout.read(want - len(buf))
            except (OSError, ValueError):
                d = b""
            if not d:
                if self.running:
                    err = (r.stderr.read(400) if r.stderr else b"").decode(errors="replace").strip()
                    self.error = f"Aufnahme beendet: {err or 'Soundkarte getrennt?'} ({self.cdev})"
                break
            buf += d
            if len(buf) < want:
                continue
            frame, left, right = split_channels(buf, self.channel)
            buf = b""
            if self._down:
                import numpy as np
                frame = np.clip(self._down.down(np.frombuffer(frame, dtype="<i2").astype(np.float32)), -32768, 32767).astype("<i2").tobytes()
            self.ch_lv = (left, right)
            self.frames_in += 1
            self.last_in = time.time()
            try:
                self.loop.call_soon_threadsafe(self.on_frame, frame)
            except RuntimeError:
                break

    def _writer(self) -> None:
        p = self.play
        while self.running and p and p.stdin:
            frame = self.outq.popleft() if self.outq else SILENCE
            self.out_level = level_dbfs(frame) if frame is not SILENCE else -90.0   # Pegel zum Funkgerät (Audio-Seite)
            if self._up:
                import numpy as np
                frame = np.clip(self._up.up(np.frombuffer(frame, dtype="<i2").astype(np.float32)), -32768, 32767).astype("<i2").tobytes()
            try:
                p.stdin.write(frame)
                self.frames_out += 1
            except (OSError, ValueError):
                if self.running:
                    err = (p.stderr.read(400) if p.stderr else b"").decode(errors="replace").strip()
                    self.error = f"Wiedergabe beendet: {err or 'Soundkarte getrennt?'} ({self.pdev})"
                break

    def write(self, pcm: bytes) -> None:
        for i in range(0, len(pcm), FRAME_BYTES):
            f = pcm[i:i + FRAME_BYTES]
            if len(f) < FRAME_BYTES:
                f += b"\0" * (FRAME_BYTES - len(f))
            if len(self.outq) < 1500:              # höchstens 30 s Rückstau
                self.outq.append(f)

    def pending_ms(self) -> int:
        return len(self.outq) * 20

    def clear(self) -> None:
        self.outq.clear()

    @property
    def alive(self) -> bool:
        return bool(self.running and self.rec and self.rec.poll() is None and self.play and self.play.poll() is None)

    def stop(self) -> None:
        self.running = False
        for p in (self.rec, self.play):
            if p and p.poll() is None:
                try:
                    p.terminate()
                    p.wait(2)
                except (OSError, subprocess.TimeoutExpired):
                    try:
                        p.kill()
                    except OSError:
                        pass
        self.rec = self.play = None


class NullAudio:
    """Ohne Soundkarte (Vorführung, Tests): Aufnahme liefert Stille im 20-ms-Takt oder eingespielten Ton, Wiedergabe
    wird gezählt und kann abgegriffen werden (``played``)."""

    def __init__(self, loop: asyncio.AbstractEventLoop, on_frame) -> None:  # noqa: ANN001
        self.loop, self.on_frame = loop, on_frame
        self.outq: collections.deque = collections.deque()
        self.inq: collections.deque = collections.deque()
        self.played: list[bytes] = []
        self.running = False
        self.error = ""
        self.frames_in = self.frames_out = self.underruns = 0
        self.last_in = 0.0
        self.task: asyncio.Task | None = None
        self.out_level = -90.0
        self.channel = "mix"
        self.ch_lv = (-90.0, -90.0)
        self.cdev = self.pdev = "simuliert"

    def start(self) -> None:
        self.running = True
        self.task = self.loop.create_task(self._clock())

    async def _clock(self) -> None:
        nxt = time.monotonic()
        while self.running:
            nxt += 0.02
            await asyncio.sleep(max(0.0, nxt - time.monotonic()))
            f = self.inq.popleft() if self.inq else SILENCE
            f = self._stereo(f)
            self.frames_in += 1
            self.last_in = time.time()
            self.on_frame(f)
            self.out_level = -90.0
            if self.outq:
                self.out_level = level_dbfs(self.outq[0])
                self.played.append(self.outq.popleft())
                self.played = self.played[-1500:]
                self.frames_out += 1

    def _stereo(self, f: bytes) -> bytes:
        """Vorführung wie am Orange-Pi-Codec: Funkgerät am linken Kanal, rechts nur leises Rauschen."""
        import numpy as np
        a = np.frombuffer(f, dtype="<i2").astype(np.float32)
        r = np.random.default_rng().normal(0, 6.0, a.size).astype(np.float32)    # ≈ −75 dBFS Rauschen
        st = np.empty(a.size * 2, dtype=np.float32)
        st[0::2], st[1::2] = a, r
        mono, left, right = split_channels(np.clip(st, -32768, 32767).astype("<i2").tobytes(), self.channel)
        self.ch_lv = (left, right)
        return mono

    def feed(self, pcm: bytes) -> None:
        for i in range(0, len(pcm), FRAME_BYTES):
            self.inq.append(pcm[i:i + FRAME_BYTES].ljust(FRAME_BYTES, b"\0"))

    def write(self, pcm: bytes) -> None:
        for i in range(0, len(pcm), FRAME_BYTES):
            self.outq.append(pcm[i:i + FRAME_BYTES].ljust(FRAME_BYTES, b"\0"))

    def pending_ms(self) -> int:
        return len(self.outq) * 20

    def clear(self) -> None:
        self.outq.clear()

    @property
    def alive(self) -> bool:
        return self.running

    def stop(self) -> None:
        self.running = False
        if self.task:
            self.task.cancel()


def tone(hz: float, ms: int, level_db: float = -12.0) -> bytes:
    import numpy as np
    n = int(8000 * ms / 1000)
    t = np.arange(n) / 8000.0
    a = 32767 * 10 ** (level_db / 20)
    x = a * np.sin(2 * np.pi * hz * t)
    ramp = min(n // 4, 40)                         # 5 ms weich ein und aus
    if ramp:
        w = np.linspace(0, 1, ramp)
        x[:ramp] *= w
        x[-ramp:] *= w[::-1]
    return x.astype("<i2").tobytes()


MORSE = {"A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....", "I": "..", "J": ".---",
         "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.", "S": "...", "T": "-",
         "U": "..-", "V": "...-", "W": ".--", "X": "-..-", "Y": "-.--", "Z": "--..", "0": "-----", "1": ".----", "2": "..---",
         "3": "...--", "4": "....-", "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.", "/": "-..-.",
         "-": "-....-", ".": ".-.-.-", "?": "..--.."}


def morse(text: str, wpm: int = 20, hz: float = 800.0, level_db: float = -14.0) -> bytes:
    """Kennung in Morsezeichen (PARIS-Takt): Punkt = 1200/wpm ms."""
    dot = max(30, int(1200 / max(5, min(40, int(wpm)))))
    gap = lambda n: b"\0" * (int(8000 * dot * n / 1000) * 2)  # noqa: E731
    out = b""
    for wi, word in enumerate(str(text).upper().split()):
        if wi:
            out += gap(7)
        for ci, ch in enumerate(word):
            code = MORSE.get(ch)
            if not code:
                continue
            if ci:
                out += gap(3)
            for si, sym in enumerate(code):
                if si:
                    out += gap(1)
                out += tone(hz, dot * (3 if sym == "-" else 1), level_db)
    return out

