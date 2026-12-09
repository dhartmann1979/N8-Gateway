"""Funkseite als Port des Routers: Funkgerät/SA818 an der Soundkarte.

Empfang aus FRN → Funkgerät tasten (PTT), Ton über die Soundkarte ausgeben, nach dem Ende ``tail_ms`` Nachlauf.
Squelch öffnet (COS) → Durchgang nach FRN; Ton von der Soundkarte. Ohne Squelch-Leitung nur mit eingeschalteter VOX
(Standard: aus) – sonst wird nie nach FRN gesendet. Logik wie im N8 Client (lib/gateway/gateway.dart):

* Squelch-Entprellung: offen erst nach ``attack`` (Leitung 30 ms, VOX ``vox_attack_ms``), zu nach ``sql_hang_ms`` bzw.
  ``vox_hang_ms``;
* eigene Aussendung: Squelch wird ignoriert, solange getastet ist und ``lockout_ms`` danach (das Funkgerät hört sich selbst);
* ``radio_timeout_s``: Schutz gegen Dauersenden;
* Interface abgezogen: Squelch zu, alle 5 s neuer Versuch.

Zusätzlich: SA818 beim Start programmieren, Kennung (CW) im Abstand ``ident_interval_min``, Quittungston nach FRN-Durchgängen.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time

from ..audio.dsp import gain, level_dbfs, peak_dbfs
from ..core import Port, Talker
from . import audio_io, control, mixer
from .sa818 import Sa818, Sa818Error, tone_label

log = logging.getLogger("radio")


def band_string(radio: dict, sa: dict) -> str:
    """Band-Angabe (BC) für den FRN-Server im Gateway-Betrieb: „446.00625FM CTC88.5“."""
    if sa.get("enabled"):
        from .sa818 import effective
        e = effective(sa)
        f, tt, tv = e.get("tx_freq", ""), e.get("tx_tone_type", "none"), e.get("tx_tone", "")
    else:
        f, tt, tv = radio.get("freq", ""), radio.get("tone_type", "none"), radio.get("tone", "")
    try:
        fs = f"{float(str(f).replace(',', '.')):.5f}".rstrip("0")
        fs = fs + "0" if fs.endswith(".") else fs
    except ValueError:
        return "Crosslink"
    t = tone_label(tt, tv)
    return f"{fs}{radio.get('modulation', 'FM')}" + (f" {t}" if t else "")


RSSI_RX_MODES = ("start", "off", "live")
RSSI_IDLE_S = 5.0          # S-Meter bei ruhigem Kanal (Squelch zu – kein Ton im Netz)
RSSI_BLANK_TAIL_S = 0.12   # nach der Antwort noch so lange stumm – der Ton kommt mit Puffer-Verzögerung (≈ 20–80 ms) an


class RadioPort(Port):
    key = "radio"
    label = "Funk"

    def __init__(self, router, cfg) -> None:  # noqa: ANN001
        super().__init__(router, cfg)
        self.sa = cfg.get("sa818", {})
        self.audio = None
        self.ctl = None
        self.ctl_error = ""
        self.audio_error = ""
        self.ready = False
        self.cos = self.cos_raw = False
        self.ptt = False
        self.level = -90.0
        self.peak, self.peak_at, self.clips, self.level_hold = -90.0, 0.0, 0, -90.0    # Spitzenwert (dBFS) und Übersteuerungen für die Audio-Seite
        self.taps: list = []
        self.cards_seen: list[dict] = []   # 🔌 Hotplug: zuletzt gesehene Soundkarten (/proc/asound/cards)
        self.cards_rev = 0
        self.reopen_at = 0.0
        self.ch_levels = (-90.0, -90.0)   # Pegel links/rechts der Aufnahme (Kanal-Erkennung)
        from ..audio.dsp import SpectrumMeter
        self.spec = SpectrumMeter(bands=64, size=512, nfft=1024)   # 🎛️ Live-Spektrum der Aufnahme (Audio-Seite)             # Abgriffe der Rohdaten (Einpegeln, Aufnahme-Test)
        self.raw_since = 0.0
        self.ptt_off_at = 0.0
        self.ptt_on_at = 0.0
        self.last_try = 0.0
        self.io_fails = 0
        self.tx_state = "idle"           # idle | tx | tail
        self.tx_until = 0.0
        self.tail_handle = None
        self.timeout_handle = None
        self.sa_state = {"enabled": bool(self.sa.get("enabled")), "ok": None, "version": "", "message": "", "log": [], "rssi": None}
        self.rssi_last = 0.0             # letzte RSSI-Abfrage (monotonic)
        self.rssi_opened = False         # beim jetzigen Öffnen des Squelch schon gefragt?
        self.rssi_blank = False          # RSSI-Abfrage läuft – Ton zum Netz stumm (gegen das Knacken)
        self.rssi_blank_until = 0.0
        self.last_activity = 0.0
        self.last_ident = 0.0
        self.ident_due = False
        self.muted = False               # nur hören: Funkgerät wird nicht getastet

    # ------------------------------------------------------------ Beschreibung
    @property
    def c(self) -> dict:
        return self.section

    @property
    def no_cos_line(self) -> bool:
        return self.c.get("cos_mode", "cm108") in ("none", "vox")

    @property
    def uses_vox(self) -> bool:
        return bool(self.c.get("vox", False)) and self.no_cos_line

    def ptt_desc(self) -> str:
        m = self.c.get("ptt_mode", "cm108")
        return {"serial": f"COM {self.c.get('ptt_line', 'rts').upper()}", "cm108": f"CM108 GPIO {self.c.get('cm108_gpio', 3)}",
                "gpio": f"GPIO {self.c.get('gpio_ptt_line', -1)}", "none": "aus (VOX am Funkgerät)"}.get(m, m)

    def cos_desc(self) -> str:
        if self.uses_vox:
            return f"VOX {float(self.c.get('vox_db', -38)):.0f} dBFS"
        if self.no_cos_line:
            return "aus (keine Leitung, VOX abgeschaltet)"
        m = self.c.get("cos_mode")
        return {"serial": f"COM {self.c.get('cos_line', 'cts').upper()}", "cm108": f"CM108 {self.c.get('cm108_cos', 'voldn')}",
                "gpio": f"GPIO {self.c.get('gpio_cos_line', -1)}"}.get(m, m)

    def freq_label(self) -> str:
        if self.sa.get("enabled"):
            from .sa818 import CHANNEL_LISTS, band_of, effective
            e = effective(self.sa)
            if (self.sa.get("op") or "free") == "free":
                lst = CHANNEL_LISTS[band_of(self.sa)]
                return f"{'PMR' if lst['id'] == 'pmr446' else 'Freenet'} K{e['channel']} · {e['tx_freq']} MHz"
            return f"{e['tx_freq']} MHz"
        f = self.c.get("freq")
        return f"{f} MHz" if f else "Funk"

    # ------------------------------------------------------------ Lebenszyklus
    async def start(self) -> None:
        if not self.enabled:
            self.set_state(False, "deaktiviert")
            return
        loop = asyncio.get_running_loop()
        self.set_state(False, "startet")
        if self.sa.get("enabled") and self.sa.get("program_on_start", True) and not self.c.get("simulate"):
            await self.program_sa818()
        sim = bool(self.c.get("simulate"))
        await self._open_audio(loop, sim)
        self.cards_seen = await asyncio.to_thread(audio_io.proc_cards)
        await self._open_ctl(log_it=True)
        self.last_ident = time.time()
        self.main_task = self.spawn(self._tick())
        if self.sa.get("enabled") and self.sa.get("rssi_poll", True) and not sim:
            self.spawn(self._rssi_loop())
        self._update_state()

    async def _open_audio(self, loop: asyncio.AbstractEventLoop, sim: bool, quiet: bool = False) -> bool:
        try:
            if sim:
                self.audio = audio_io.NullAudio(loop, self._on_frame)
            else:
                cards = await asyncio.to_thread(audio_io.proc_cards)
                if os.path.exists("/proc/asound") and not cards:
                    raise audio_io.AudioError(audio_io.no_card_hint(cards, self.c.get("board", "")))
                din, hin = audio_io.resolve_dev(self.c.get("audio_in", "default"), cards)
                dout, hout = audio_io.resolve_dev(self.c.get("audio_out", "default"), cards)
                for h in dict.fromkeys(x for x in (hin, hout) if x):
                    if not quiet:
                        self.router.event("warn", f"Funk: {h}")
                rate = audio_io.hw_rate_for(audio_io.card_of(din) or audio_io.card_of(dout), self.c.get("audio_rate", "auto"))
                self.audio = audio_io.AlsaAudio(loop, din, dout, self._on_frame, int(self.c.get("audio_buffer_ms", 80)), rate=rate)
            self.audio.channel = self.c.get("capture_channel", "mix") if self.c.get("capture_channel") in audio_io.CHANNELS else "mix"
            if self.c.get("set_mixer", True):
                done = await asyncio.to_thread(self.apply_mixer)
                if done:
                    self.router.event("info", "Soundkarte: " + ", ".join(done))
            self.audio.start()
            self.audio_error = ""
            return True
        except audio_io.AudioError as e:
            self.audio_error = str(e)
            if not quiet:
                self.router.event("warn", f"Funk: {e}")
            return False

    async def _watch_cards(self) -> None:
        """🔌 Hotplug: Soundkarten ein-/ausgesteckt? Meldung, und die gewählte Karte wird von selbst wieder geöffnet."""
        cards = await asyncio.to_thread(audio_io.proc_cards)
        old = {c["card"]: c for c in self.cards_seen}
        new = {c["card"]: c for c in cards}
        if set(old) != set(new):
            for k in set(new) - set(old):
                self.router.event("info", f"🔌 Soundkarte eingesteckt: {new[k]['name']} ({k})")
            for k in set(old) - set(new):
                self.router.event("warn", f"🔌 Soundkarte abgezogen: {old[k]['name']} ({k})")
            self.cards_seen = cards
            self.cards_rev += 1
            self.router.notify()
        if self.c.get("simulate") or self.tx_state != "idle":
            return
        want = {audio_io.card_of(self.c.get(k, "")) for k in ("audio_in", "audio_out")} - {""}
        present = want <= set(new) if new else True       # ohne /proc/asound (Tests) nichts erzwingen
        # auch ohne Audio-Objekt: startete der Dienst, bevor die Karte da war (Modul/Overlay später), war self.audio None
        dead = self.audio is None or not self.audio.alive
        if dead and present and new and time.time() - self.reopen_at > 10:
            self.reopen_at = time.time()
            if self.audio:
                self.audio.stop()
            if await self._open_audio(asyncio.get_running_loop(), False, quiet=True):
                self.router.event("info", "🔌 Soundkarte wieder geöffnet")
                self._update_state()

    def apply_mixer(self) -> list[str]:
        """🔊 Mischpult beim Start: gespeicherte Regler aus dem Webinterface (Audio-Seite) – sonst die einfachen Pegel in %."""
        sim = bool(self.c.get("simulate"))
        saved = self.c.get("mixer_saved") or {}
        done: list[str] = []
        seen: set[str] = set()
        for dev, cap, pb in ((self.c.get("audio_in", ""), self.c.get("mixer_capture_pct"), None),
                             (self.c.get("audio_out", ""), None, self.c.get("mixer_playback_pct"))):
            card = audio_io.card_of(dev)
            if not card:
                continue
            if saved.get(card):
                if card in seen:                 # Aufnahme und Wiedergabe auf derselben Karte: nur einmal
                    continue
                seen.add(card)
                try:
                    done += [f"{card}: {t}" for t in mixer.apply_saved(card, saved, sim)]
                except mixer.MixerError as e:
                    self.router.event("warn", f"Soundkarte {card}: Mischpult nicht gesetzt – {e}")
            elif not sim:
                kind = mixer.card_kind(card, self._card_name(card))
                if kind == "h3codec" and card not in seen:
                    # Der Codec hat keine Regler „Mic“/„Capture“ – die einfachen %-Pegel greifen dort nicht. Empfehlung setzen
                    # (Mic1 nimmt auf, LINEOUT an), sonst läuft keine Aufnahme (1.7.5).
                    seen.add(card)
                    try:
                        done += [f"{card}: {t}" for t in mixer.apply_values(mixer.open_mixer(card), mixer.recommended(kind))]
                    except mixer.MixerError as e:
                        self.router.event("warn", f"Soundkarte {card}: Mischpult nicht gesetzt – {e}")
                elif kind != "h3codec":
                    done += audio_io.set_mixer(dev, cap, pb)
        # Brummschutz (1.10.0): Mithör-Wege (Mic1/Mic2/Line In → LINEOUT, CM108 „Mic“ als Wiedergabe) und die AGC der Karte
        # sind immer aus – auch wenn gespeicherte Regler etwas anderes sagen. Sonst landen Masse-Brummen und der eigene
        # Empfang verstärkt am Mikrofon-Eingang des Funkmoduls.
        if not sim and self.c.get("mixer_hum_guard", True):
            for card in dict.fromkeys(audio_io.card_of(self.c.get(k, "")) for k in ("audio_in", "audio_out")):
                if not card:
                    continue
                try:
                    done += [f"{card}: {t}" for t in mixer.hum_guard(mixer.open_mixer(card), mixer.card_kind(card, self._card_name(card)))]
                except mixer.MixerError as e:
                    self.router.event("warn", f"Soundkarte {card}: Brummschutz nicht geprüft – {e}")
        # Ohne aktive Aufnahmequelle liefert der Codec keine Daten (arecord: pcm_read Ein-/Ausgabefehler) – auch wenn die
        # gespeicherte Einstellung alle Aufnahme-Schalter aus hat
        card = audio_io.card_of(self.c.get("audio_in", ""))
        if card and not sim:
            try:
                done += [f"{card}: {t}" for t in mixer.ensure_capture(mixer.open_mixer(card), mixer.card_kind(card, self._card_name(card)))]
            except mixer.MixerError as e:
                self.router.event("warn", f"Soundkarte {card}: Aufnahmequelle nicht geprüft – {e}")
        return done

    def _card_name(self, card: str) -> str:
        for c in getattr(self, "cards_seen", None) or []:
            if c.get("card") == card or c.get("id") == card:
                return str(c.get("name") or "")
        return ""

    async def stop(self) -> None:
        self._cancel_timers()
        if self.ptt:
            self._write_ptt(False)
        self.ptt = False
        if self.cos and self.rx_active:
            self.router.rx_end(self)
        self.cos = self.cos_raw = False
        await super().stop()
        if self.audio:
            self.audio.stop()
            self.audio = None
        self._close_ctl()

    def _cancel_timers(self) -> None:
        for h in (self.tail_handle, self.timeout_handle):
            if h:
                h.cancel()
        self.tail_handle = self.timeout_handle = None

    async def _open_ctl(self, log_it: bool = False) -> None:
        self.last_try = time.time()
        self.io_fails = 0
        self._close_ctl()
        try:
            self.ctl = await asyncio.to_thread(control.open_control, self.c)
            was = self.ready
            self.ready = True
            self.ctl_error = ""
            self._write_ptt(self.ptt)
            if log_it or not was:
                self.router.event("info", f"Funk: Interface bereit (PTT {self.ptt_desc()}, Squelch {self.cos_desc()})")
        except control.ControlError as e:
            was = self.ready or not self.ctl_error
            self.ready = False
            self.ctl_error = str(e)
            if log_it or was:
                self.router.event("warn", f"Funk: {e}")
        self._update_state()

    def _close_ctl(self) -> None:
        if self.ctl:
            try:
                self.ctl.close()
            except Exception:  # noqa: BLE001
                pass
        self.ctl = None

    def _lost(self, why: str) -> None:
        if not self.ready:
            return
        self.ready = False
        self.ctl_error = f"{why} – neuer Versuch alle 5 s"
        self.router.event("warn", f"Funk: {self.ctl_error}")
        self._close_ctl()
        if self.cos:
            self.cos = self.cos_raw = False
            self.router.rx_end(self)
        self._update_state()

    def _update_state(self) -> None:
        audio_ok = bool(self.audio and self.audio.alive)
        if not audio_ok:
            err = (self.audio.error if self.audio else "") or self.audio_error or "Soundkarte nicht bereit"
            self.set_state(False, "Soundkarte fehlt", err)
        elif not self.ready and self.c.get("ptt_mode") != "none":
            self.set_state(False, "Interface fehlt", self.ctl_error)
        else:
            self.set_state(True, "online", f"{self.freq_label()} · PTT {self.ptt_desc()} · Squelch {self.cos_desc()}")

    # ------------------------------------------------------------ SA818
    async def program_sa818(self, force: bool = False) -> dict:
        """Beim Start (und per Knopf): Modul suchen, Firmware lesen, Einstellung prüfen und nur bei Abweichung schreiben."""
        s = self.sa
        dev = Sa818(s.get("port", "/dev/ttyS1"), int(s.get("baud", 9600)))
        try:
            if force:
                lines = await asyncio.wait_for(asyncio.to_thread(dev.program, s), 20)
                changed = True
            else:
                r = await asyncio.wait_for(asyncio.to_thread(dev.verify, s), 25)
                lines, changed = r["lines"], r["changed"]
            self.sa_state.update(ok=True, version=dev.version, family=dev.caps(s)["family"], message="; ".join(lines),
                                 log=dev.log, changed=changed)
            self.router.event("info", ("SA818 programmiert – " if changed else "SA818 geprüft – ") + "; ".join(lines))
        except (Sa818Error, asyncio.TimeoutError) as e:
            msg = str(e) or "keine Antwort (Zeitüberschreitung)"
            self.sa_state.update(ok=False, message=msg, log=dev.log)
            if dev.version:                         # Firmware auch bei Fehlern anzeigen und merken
                self.sa_state.update(version=dev.version, family=dev.caps(s)["family"])
            self.router.event("warn", f"SA818: {msg}")
        finally:
            await asyncio.to_thread(dev.close)
        self.sa_state["at"] = time.time()
        self.router.notify()
        return dict(self.sa_state)

    def update_smeter(self) -> None:
        from .sa818 import RSSI_DBM_OFFSET, RSSI_DBM_SLOPE, s_meter
        try:
            off, sl = float(self.sa.get("rssi_dbm_offset", RSSI_DBM_OFFSET)), float(self.sa.get("rssi_dbm_slope", RSSI_DBM_SLOPE))
        except (TypeError, ValueError):
            off, sl = RSSI_DBM_OFFSET, RSSI_DBM_SLOPE
        sm = s_meter(self.sa_state.get("rssi"), off, sl)
        self.sa_state["smeter"] = sm
        if sm and self.cos:                      # Spitze des laufenden Empfangs für die Anzeige
            pk = self.sa_state.get("smeter_peak")
            if not pk or sm["dbm"] > pk["dbm"]:
                self.sa_state["smeter_peak"] = sm
        elif not self.cos:
            self.sa_state.pop("smeter_peak", None)

    def rssi_rx_mode(self) -> str:
        """RSSI-Abfrage bei offenem Squelch: ``start`` (Standard, einmal beim Öffnen, dabei kurz stumm), ``off`` oder ``live``
        (jede Sekunde wie bis 1.12 – jede AT-Abfrage hört man als Ticken im Ton, 1.13.0)."""
        m = str(self.sa.get("rssi_rx", "start"))
        return m if m in RSSI_RX_MODES else "start"

    def _rssi_due(self, now: float) -> str | None:
        """Darf und soll das S-Meter jetzt nachfragen? ``idle`` (Kanal ruhig, alle 5 s), ``start`` (einmal beim Öffnen des
        Squelch, Ton dabei kurz stumm), ``live`` (jede Sekunde) – sonst None. Nie beim Senden oder Abhören.

        Jeder Austausch über die UART des SA818 ist im NF-Weg als Knacken zu hören (Modul-MCU + UART-Pegel auf der gemeinsamen
        Masse). Bis 1.12 wurde bei offenem Squelch jede Sekunde gefragt – das war das Ticken im Sekundentakt (1.13.0)."""
        if self.ptt or self.tx_state != "idle" or getattr(self, "sa_busy", False):
            return None
        busy = self.cos or self.cos_raw
        if not busy:
            self.rssi_opened = False
            return "idle" if now - self.rssi_last >= RSSI_IDLE_S else None
        mode = self.rssi_rx_mode()
        if mode == "live":
            return "live" if now - self.rssi_last >= 1.0 else None
        if mode == "start" and not self.rssi_opened:
            self.rssi_opened = True
            return "start"
        return None

    def rssi_blanking(self) -> bool:
        """Läuft gerade eine RSSI-Abfrage beim Öffnen des Squelch? Dann geht Stille statt des Knackens ins Netz."""
        return bool(getattr(self, "rssi_blank", False)) or time.monotonic() < getattr(self, "rssi_blank_until", 0.0)

    async def _rssi_query(self, blank: bool) -> None:
        dev = Sa818(self.sa.get("port", "/dev/ttyS1"), int(self.sa.get("baud", 9600)), timeout=0.5)
        if blank:
            self.rssi_blank = True
        try:
            self.sa_state["rssi"] = await asyncio.to_thread(dev.rssi)
        finally:
            await asyncio.to_thread(dev.close)
            if blank:
                self.rssi_blank = False
                self.rssi_blank_until = time.monotonic() + RSSI_BLANK_TAIL_S
        self.update_smeter()
        self.router.notify()

    async def _rssi_loop(self) -> None:
        """RSSI fürs S-Meter: bei ruhigem Kanal alle 5 s, bei offenem Squelch nach ``rssi_rx`` (Standard einmal beim Öffnen)."""
        while True:
            await asyncio.sleep(0.05)
            due = self._rssi_due(time.monotonic())
            if due is None:
                continue
            self.rssi_last = time.monotonic()
            await self._rssi_query(blank=due == "start")

    # ------------------------------------------------------------ PTT (Ton aus FRN zum Funkgerät)
    def _write_ptt(self, on: bool) -> None:
        if not self.ctl:
            return
        try:
            self.ctl.set_ptt(on)
        except Exception as e:  # noqa: BLE001
            self.ctl_error = f"PTT: {e}"
            log.warning("PTT: %s", e)

    def set_ptt(self, on: bool) -> None:
        if on == self.ptt:
            return
        if on and self.muted:
            return
        self.ptt = on
        self._write_ptt(on)
        if self.timeout_handle:
            self.timeout_handle.cancel()
            self.timeout_handle = None
        now = time.time()
        if on:
            self.ptt_on_at = now
            t = int(self.c.get("radio_timeout_s", 300))
            if t > 0:
                self.timeout_handle = asyncio.get_running_loop().call_later(t, self._radio_timeout, t)
        else:
            self.ptt_off_at = now
            self.counters["tx_s"] += now - self.ptt_on_at if self.ptt_on_at else 0
        self.tx_active = on
        self.router.notify()

    def _radio_timeout(self, t: int) -> None:
        self.router.event("warn", f"Funk: Funkgerät {t} s getastet – zum Schutz abgeschaltet")
        if self.audio:
            self.audio.clear()
        self._release()

    def tx_begin(self, talker: Talker) -> None:
        if self.tail_handle:
            self.tail_handle.cancel()
            self.tail_handle = None
        self.tx_talker = talker
        self.tx_state = "tx"
        self.last_activity = time.time()
        was = self.ptt
        self.set_ptt(True)
        if not was and self.audio:
            ms = int(self.c.get("tx_delay_ms", 150))          # Funkgerät erst tasten, dann Ton (Einschwingen)
            if ms > 0:
                self.audio.write(b"\0" * (int(8 * ms) * 2))

    def tx_audio(self, pcm: bytes) -> None:
        if self.tx_state == "idle" or not self.audio:
            return
        g = float(self.c.get("tx_gain_db", 0))
        out = gain(pcm, g) if g else pcm
        if self.c.get("tx_mute"):
            out = b"\0" * len(out)                           # 🎚️ Mischpult „Stumm“: PTT bleibt, der Ton ist still
        self.tx_level = level_dbfs(out)
        if not self.muted:
            self.audio.write(out)

    def tx_end(self) -> None:
        if self.tx_state == "idle":
            return
        if self.c.get("courtesy_tone") and self.audio and not self.muted:
            self.audio.write(b"\0" * 1600 + audio_io.tone(float(self.c.get("courtesy_hz", 1000)), int(self.c.get("courtesy_ms", 120)),
                                                          float(self.c.get("courtesy_db", -14))))
        self.tx_state = "tail"
        self._schedule_release()

    def _schedule_release(self) -> None:
        """PTT erst lösen, wenn der Puffer ausgespielt ist, plus Nachlauf."""
        left = (self.audio.pending_ms() if self.audio else 0) + int(self.c.get("audio_buffer_ms", 80))
        delay = left / 1000 + int(self.c.get("tail_ms", 400)) / 1000
        if self.tail_handle:
            self.tail_handle.cancel()
        self.tail_handle = asyncio.get_running_loop().call_later(delay, self._release_if_drained)

    def _release_if_drained(self) -> None:
        self.tail_handle = None
        if self.tx_state == "tx":
            return
        if self.audio and self.audio.pending_ms() > 40:
            self._schedule_release()
            return
        self._release()

    def _release(self) -> None:
        self.tx_state = "idle"
        self.set_ptt(False)
        self.tx_level = -90.0
        if self.tx_talker is not None:
            self.router.finished_tx(self)
        self.tx_talker = None

    def test_ptt(self, seconds: float = 2.0, tone_hz: float = 1000.0) -> None:
        """PTT-Test aus dem Adminbereich: tasten und einen Ton ausgeben."""
        if self.tx_state != "idle" or self.rx_active:
            raise RuntimeError("Gateway ist gerade belegt")
        self.tx_state = "tail"
        self.set_ptt(True)
        if self.audio:
            self.audio.write(b"\0" * 2400 + audio_io.tone(tone_hz, int(seconds * 1000), -14))
        self._schedule_release()

    def test_tone(self, seconds: float = 2.0, hz: float = 1000.0, db: float = -14.0, ptt: bool = False) -> None:
        """🔊 Audio-Seite: Testton zur Soundkarte – mit PTT (sendet!) oder ohne (nur Pegel am Ausgang prüfen)."""
        if self.tx_state != "idle" or self.rx_active or self.cos:
            raise RuntimeError("Gateway ist gerade belegt")
        if not self.audio:
            raise RuntimeError("Soundkarte ist nicht geöffnet")
        pcm = audio_io.tone(hz, int(seconds * 1000), db)
        if ptt:
            self.tx_state = "tail"
            self.set_ptt(True)
            self.audio.write(b"\0" * 2400 + pcm)
            self._schedule_release()
        else:
            self.audio.write(pcm)

    def send_ident(self) -> None:
        txt = (self.c.get("ident_text") or self.cfg.get("frn", {}).get("callsign") or "").strip()
        if not txt or not self.audio:
            return
        self.tx_state = "tail"
        self.set_ptt(True)
        self.audio.write(b"\0" * 3200 + audio_io.morse(txt, int(self.c.get("ident_wpm", 20)), float(self.c.get("ident_hz", 800)),
                                                       float(self.c.get("ident_db", -16))))
        self.last_ident = time.time()
        self.ident_due = False
        self.router.event("info", f"Funk: Kennung „{txt}“ gesendet (CW)")
        self._schedule_release()

    # ------------------------------------------------------------ Squelch (Funkgerät empfängt → nach FRN)
    def _on_frame(self, frame: bytes) -> None:
        self.level = level_dbfs(frame)
        self.level_hold = max(self.level_hold, self.level)
        self.spec.push(frame)
        self.ch_levels = getattr(self.audio, "ch_lv", (self.level, self.level))     # höchster Pegel seit der letzten Abfrage (Audio-Seite)
        pk = peak_dbfs(frame)
        if pk >= self.peak or time.monotonic() - self.peak_at > 1.5:   # Spitze hält 1,5 s
            self.peak, self.peak_at = pk, time.monotonic()
        if pk > -0.3:
            self.clips += 1
        for tap in list(self.taps):
            tap(frame, self.level)
        if self.rx_active and self.cos:
            g = float(self.c.get("rx_gain_db", 0))
            if self.c.get("rx_mute") or self.rssi_blanking():
                frame = b"\0" * len(frame)                   # 🎚️ Mischpult „Stumm“: Durchgang bleibt, FRN hört Stille
            elif g:
                frame = gain(frame, g)
            self.router.rx_audio(self, frame)

    def _read_raw(self) -> bool:
        if self.no_cos_line:
            return self.uses_vox and self.level > float(self.c.get("vox_db", -38))
        if not self.ctl:
            return False
        v = self.ctl.read_cos()
        if v is None or getattr(getattr(self.ctl, "cos_dev", None), "lost", False):
            self.io_fails += 1
            if self.io_fails > 50:
                self._lost("Squelch-Leitung nicht mehr lesbar (Interface abgezogen?)")
            return False
        self.io_fails = 0
        return v

    def sim_cos(self, on: bool) -> None:
        """Vorführung/Tests: Squelch von außen setzen."""
        if self.ctl and isinstance(self.ctl, control.Simulated):
            self.ctl.cos = on

    async def _tick(self) -> None:
        last_state = 0.0
        while True:
            await asyncio.sleep(0.02)
            now = time.time()
            if not self.ready and self.c.get("ptt_mode") != "none" and now - self.last_try > 5:
                await self._open_ctl()
            raw = self._read_raw()
            if raw != self.cos_raw:
                self.cos_raw = raw
                self.raw_since = now
                self.router.notify()
            locked = self.ptt or now - self.ptt_off_at < int(self.c.get("lockout_ms", 600)) / 1000
            attack = (int(self.c.get("vox_attack_ms", 80)) if self.uses_vox else 30) / 1000
            hang = (int(self.c.get("vox_hang_ms", 1200)) if self.uses_vox else int(self.c.get("sql_hang_ms", 250))) / 1000
            want = (not locked) and (now - self.raw_since >= attack if self.cos_raw else (self.cos and now - self.raw_since < hang))
            if want != self.cos:
                self.cos = want
                if want:
                    self.last_activity = now
                    self.router.rx_begin(self, self._talker())
                else:
                    self.router.rx_end(self)
                self.router.notify()
            self._ident_check(now)
            if now - last_state > 2:
                last_state = now
                self._update_state()
                await self._watch_cards()

    def _ident_check(self, now: float) -> None:
        if not self.c.get("ident_enabled") or not self.online:
            return
        iv = max(1, int(self.c.get("ident_interval_min", 10))) * 60
        if now - self.last_ident < iv:
            return
        if self.c.get("ident_after_activity", True) and self.last_activity < self.last_ident:
            return
        if self.tx_state == "idle" and not self.cos and not self.rx_active and self.router.active is None:
            self.send_ident()

    def _talker(self) -> Talker:
        name = (self.c.get("rx_name") or "Funk").strip()
        return Talker(source="radio", name=name, callsign=name, detail=self.freq_label(),
                      extra={"via": self.cos_desc()})

    def can_tx(self) -> bool:
        return self.enabled and bool(self.audio and self.audio.alive) and (self.ready or self.c.get("ptt_mode") == "none")

    def extra_info(self) -> dict:
        a = self.audio
        return {"ptt": self.ptt, "cos": self.cos, "cos_raw": self.cos_raw, "level": round(self.level, 1), "ready": self.ready,
                "uses_vox": self.uses_vox, "vox": bool(self.c.get("vox")), "ptt_desc": self.ptt_desc(), "cos_desc": self.cos_desc(),
                "error": self.ctl_error, "audio_error": (a.error if a else "") or self.audio_error, "muted": self.muted,
                "tx_state": self.tx_state, "freq": self.freq_label(),
                "audio": {"in": getattr(a, "cdev", ""), "out": getattr(a, "pdev", ""), "frames_in": getattr(a, "frames_in", 0),
                          "frames_out": getattr(a, "frames_out", 0), "pending_ms": a.pending_ms() if a else 0} if a else None,
                "sa818": self.sa_state if self.sa.get("enabled") else None, "antenna_ack": bool(self.sa.get("antenna_ack")),
                "ident": {"enabled": bool(self.c.get("ident_enabled")), "last": self.last_ident}}
