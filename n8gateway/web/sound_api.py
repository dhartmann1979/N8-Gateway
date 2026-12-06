"""🔊 Audio-Einstellungen im Webinterface: Soundkarte, Mischpult (ALSA), Pegel, Einpegeln, Aufnahme- und Ausgangstest, VOX.

Alles unter ``/api/admin/sound…`` braucht eine Anmeldung. Mischpult-Änderungen wirken sofort und werden in
``radio.mixer_saved`` gespeichert (beim Start wieder gesetzt). Pegel und VOX wirken sofort, ein Wechsel der Soundkarte
nach einem Neustart des Gateways. Testton **mit PTT** sendet und braucht die bestätigte Antennen-Warntafel.
"""
from __future__ import annotations

import asyncio
import io
import math
import time
import wave

from fastapi import Body, Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import Response

from ..radio import audio_io, mixer

# Diese Werte wirken sofort (die Funkseite liest sie bei jedem Rahmen), der Rest nach einem Neustart
LIVE_KEYS = {"rx_gain_db": float, "tx_gain_db": float, "vox": bool, "vox_db": float, "vox_attack_ms": int, "vox_hang_ms": int,
             "set_mixer": bool, "level_target_dbfs": float, "capture_channel": str, "rx_mute": bool, "tx_mute": bool}
RESTART_KEYS = {"audio_in": str, "audio_out": str, "audio_buffer_ms": int}
LIMITS = {"rx_gain_db": (-30, 30), "tx_gain_db": (-30, 30), "vox_db": (-60, -10), "vox_attack_ms": (0, 2000), "vox_hang_ms": (0, 10000),
          "audio_buffer_ms": (40, 1000), "level_target_dbfs": (-40, -6)}

SIM_CARDS = [{"id": "plughw:CARD=Codec,DEV=0", "name": "H3 Audio Codec – CDC PCM Codec-0 (Karte 0, simuliert)", "card": "Codec"},
             {"id": "plughw:CARD=Device,DEV=0", "name": "USB Audio Device – USB Audio (Karte 1, simuliert)", "card": "Device"}]


def list_cards(simulate: bool) -> dict:
    """Aufnahme-/Wiedergabegeräte plus eine Liste der Karten mit Art (CM108, Codec, Raspberry Pi, HDMI …)."""
    dev = audio_io.list_devices()
    if simulate:
        for k in ("capture", "playback"):
            dev[k] += [dict(d) for d in SIM_CARDS]
    cards: dict[str, dict] = {}
    for k in ("capture", "playback"):
        for d in dev[k]:
            cid = d.get("card")
            if not cid:
                continue
            nm = d["name"].split(" – ")[0]
            kind = mixer.card_kind(cid, nm)
            c = cards.setdefault(cid, {"card": cid, "name": nm, "kind": kind, **{f: mixer.KINDS[kind][f] for f in ("title", "icon", "hint")},
                                       "capture": False, "playback": False})
            c[k] = True
    return {"devices": dev, "cards": list(cards.values())}


RANK = {"cm108": 50, "h3codec": 40, "usb": 30, "other": 10, "rpi": 0, "hdmi": -50}


def autodetect(cards: list[dict], devices: dict) -> dict | None:
    """🔍 Beste Karte fürs Funkgerät: kann aufnehmen und wiedergeben, CM108 vor Orange-Pi-Codec vor anderen USB-Karten;
    HDMI und der Kopfhörerausgang des Raspberry Pi nie für die Aufnahme."""
    full = sorted((c for c in cards if c["capture"] and c["playback"] and RANK.get(c["kind"], 0) > 0),
                  key=lambda c: -RANK.get(c["kind"], 0))
    if not full:
        return None
    best = full[0]
    pick = lambda kind: next((d["id"] for d in devices[kind] if d.get("card") == best["card"]), "")  # noqa: E731
    why = f"{best['icon']} {best['name']} – {best['title']}, nimmt auf und gibt wieder"
    if len(full) > 1:
        why += f" (vor {', '.join(c['name'] for c in full[1:])})"
    return {"card": best["card"], "audio_in": pick("capture"), "audio_out": pick("playback"), "why": why}


def dominant_hz(spec) -> float | None:  # noqa: ANN001
    """Stärkste Frequenz (60 Hz … 3,9 kHz) mit Parabel-Interpolation – bei einem Testton genau auf ein paar Hz."""
    import numpy as np
    x = np.fft.rfft(spec.buf * spec.win, spec.nfft)
    pw = x.real * x.real + x.imag * x.imag
    f = np.fft.rfftfreq(spec.nfft, 1.0 / spec.rate)
    lo, hi = int(np.searchsorted(f, 60)), int(np.searchsorted(f, 3900))
    if hi <= lo + 2:
        return None
    i = lo + int(np.argmax(pw[lo:hi]))
    a, b, c = (math.log(max(float(pw[j]), 1e-12)) for j in (i - 1, i, i + 1))
    d = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else 0.0
    return round(float(f[i] + d * (f[1] - f[0])), 1)


def channel_verdict(left: list[float], right: list[float], gate: float = -55.0) -> dict:
    """🔍 Kanal-Erkennung: Leistungsmittel je Seite; 10 dB Unterschied = das Funkgerät hängt an einem Kanal."""
    def avg(v: list[float]) -> float:
        return 10 * math.log10(sum(10 ** (x / 10) for x in v) / len(v)) if v else -90.0
    lv, rv = avg(left), avg(right)
    if max(lv, rv) < gate:
        return {"ok": False, "left": round(lv, 1), "right": round(rv, 1),
                "message": "Kein Ton auf beiden Kanälen – Squelch offen? Während der Erkennung bitte sprechen oder Testsignal geben."}
    diff = lv - rv
    ch = "left" if diff > 10 else ("right" if diff < -10 else "mix")
    txt = {"left": "Das Funkgerät hängt am linken Kanal – rechts ist nur Rauschen.",
           "right": "Das Funkgerät hängt am rechten Kanal – links ist nur Rauschen.",
           "mix": "Beide Kanäle tragen den Ton (Mono-Karte oder beide belegt) – Mono-Mix ist richtig."}[ch]
    return {"ok": True, "left": round(lv, 1), "right": round(rv, 1), "diff": round(diff, 1), "channel": ch, "message": txt}


def wav_bytes(pcm: bytes, rate: int = 8000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def analyse(levels: list[float], peaks: list[float], target: float, gate: float = -50.0) -> dict:
    """Einpegeln: aus den 20-ms-Pegeln den Sprachpegel (Leistungsmittel der Rahmen über dem Tor), Spitze und Vorschlag."""
    act = [lv for lv in levels if lv > gate]
    if len(act) < 10:                       # unter 0,2 s Ton – da war nichts
        return {"ok": False, "frames": len(levels), "active": len(act),
                "message": "Kein Ton vom Funkgerät erkannt – Squelch offen? Während der Messung bitte sprechen (oder Träger mit Modulation)."}
    rms = 10 * math.log10(sum(10 ** (lv / 10) for lv in act) / len(act))
    pk = max(peaks) if peaks else rms
    clips = sum(1 for p in peaks if p > -0.3)
    delta = round(target - rms, 1)
    if clips:
        delta = min(delta, -3.0)            # Übersteuert: auf jeden Fall leiser
    verdict = "übersteuert" if clips else ("zu leise" if delta > 3 else ("zu laut" if delta < -3 else "passt"))
    return {"ok": True, "frames": len(levels), "active": len(act), "rms": round(rms, 1), "peak": round(pk, 1), "clips": clips,
            "target": target, "delta_db": delta, "verdict": verdict}


def register(app: FastAPI, gw, require_admin, same_origin=None) -> None:  # noqa: ANN001, C901
    db = gw.db

    def rc() -> dict:
        return gw.cfg.setdefault("radio", {})

    def sim() -> bool:
        return bool(rc().get("simulate"))

    def port():  # noqa: ANN202
        p = gw.router.ports.get("radio")
        if p is None:
            raise HTTPException(503, "Funkseite ist nicht gestartet")
        return p

    def mx(card: str):  # noqa: ANN202
        try:
            return mixer.open_mixer(card, sim())
        except mixer.MixerError as e:
            raise HTTPException(400, str(e)) from None

    def kind_of(card: str) -> str:
        for c in list_cards(sim())["cards"]:
            if c["card"] == card:
                return c["kind"]
        return mixer.card_kind(card)

    def mixer_view(card: str) -> dict:
        m = mx(card)
        kind = kind_of(card)
        try:
            ctls = m.controls()
        except mixer.MixerError as e:
            return {"card": card, "kind": kind, "error": str(e), "controls": [], "warnings": [], "saved": 0}
        saved = (rc().get("mixer_saved") or {}).get(card) or {}
        main = mixer.MAIN.get(kind, set())
        for c in ctls:
            c["main"] = c["id"] in main
            c["saved"] = c["id"] in saved
        ctls.sort(key=lambda c: (not c["main"], c["name"].lower()))
        cap = mixer.capture_main(ctls, kind)
        pb = mixer.playback_main(ctls, kind)
        sw = mixer.capture_switch(ctls, kind)
        return {"playback_main": pb["id"] if pb else None, "card": card, "kind": kind, **{f: mixer.KINDS[kind][f] for f in ("title", "icon", "hint")}, "controls": ctls,
                "warnings": mixer.warnings(kind, ctls), "saved": len(saved), "capture_main": cap["id"] if cap else None, "capture_switch": sw["id"] if sw else None,
                "recommended": [cid for cid, _ in mixer.recommended(kind)]}

    def store(card: str, states: dict[str, dict], replace: bool = False) -> None:
        saved = dict(rc().get("mixer_saved") or {})
        cur = {} if replace else dict(saved.get(card) or {})
        cur.update(states)
        if cur:
            saved[card] = cur
        else:
            saved.pop(card, None)
        rc()["mixer_saved"] = saved
        db.save_section("radio", {"mixer_saved": saved})

    def cards_in_use() -> list[str]:
        out = []
        for k in ("audio_in", "audio_out"):
            c = audio_io.card_of(rc().get(k, ""))
            if c and c not in out:
                out.append(c)
        return out

    # ------------------------------------------------------------ Übersicht
    @app.get("/api/admin/sound")
    async def sound_get(_: str = Depends(require_admin)) -> dict:
        info = await asyncio.to_thread(list_cards, sim())
        c = rc()
        info["detected"] = autodetect(info["cards"], info["devices"])
        p = gw.router.ports.get("radio")
        info["cards_rev"] = getattr(p, "cards_rev", 0)
        info["spec_edges"] = p.spec.edges if p is not None else []
        keys = {**LIVE_KEYS, **RESTART_KEYS}
        return {**info, "config": {k: c.get(k) for k in keys}, "in_use": cards_in_use(), "simulate": sim(),
                "amixer": mixer.AlsaMixer.available() or sim(), "saved_cards": sorted((c.get("mixer_saved") or {}).keys()),
                "uses_vox": bool(c.get("vox")) and c.get("cos_mode") == "none", "cos_mode": c.get("cos_mode")}

    @app.post("/api/admin/sound")
    async def sound_save(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        vals: dict = {}
        for k, typ in {**LIVE_KEYS, **RESTART_KEYS}.items():
            if k not in data:
                continue
            v = data[k]
            try:
                if typ is bool:
                    v = v if isinstance(v, bool) else str(v).lower() in ("1", "true", "on", "ja", "yes")
                elif typ in (int, float):
                    v = typ(float(v))
                    lo, hi = LIMITS.get(k, (None, None))
                    if lo is not None and not lo <= v <= hi:
                        raise HTTPException(400, f"{k}: erlaubt {lo} … {hi}")
                elif k == "capture_channel":
                    v = str(v or "mix")
                    if v not in audio_io.CHANNELS:
                        raise HTTPException(400, "capture_channel: mix, left oder right")
                else:
                    v = str(v or "").strip() or "default"
            except (TypeError, ValueError):
                raise HTTPException(400, f"{k}: ungültiger Wert") from None
            vals[k] = v
        restart = any(k in vals and vals[k] != rc().get(k) for k in RESTART_KEYS)
        db.save_section("radio", vals)
        rc().update(vals)                    # Pegel und VOX sofort – die Funkseite liest dasselbe Wörterbuch
        p = gw.router.ports.get("radio")
        if "capture_channel" in vals and p is not None and p.audio is not None:
            p.audio.channel = vals["capture_channel"]
        if not data.get("quiet") or restart:            # Mischpult-Fader speichern bei jedem Schritt – ohne Eintrag im Ereignisprotokoll
            gw.router.event("info", f"Audio-Einstellungen gespeichert von {user}" + (" – Soundkarte nach Neustart" if restart else ""))
        gw.router.notify()
        return {"ok": True, "restart_required": restart}

    # ------------------------------------------------------------ Mischpult
    @app.get("/api/admin/sound/mixer")
    async def sound_mixer(card: str, _: str = Depends(require_admin)) -> dict:
        return await asyncio.to_thread(mixer_view, card)

    @app.post("/api/admin/sound/mixer")
    async def sound_mixer_set(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        card, cid = str(data.get("card") or ""), str(data.get("id") or "")
        vals = {k: data[k] for k in mixer.FIELDS if data.get(k) is not None}
        if not vals:
            raise HTTPException(400, "Nichts zu stellen")
        m = mx(card)
        try:
            c = await asyncio.to_thread(m.set, cid, vals)
        except mixer.MixerError as e:
            raise HTTPException(400, str(e)) from None
        if data.get("save", True):
            store(card, {cid: mixer.describe(c)})
        return {"ok": True, "control": c}

    @app.post("/api/admin/sound/mixer/recommended")
    async def sound_mixer_recommended(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        card = str(data.get("card") or "")
        m, kind = mx(card), kind_of(card)

        def go() -> list[str]:
            done = mixer.apply_values(m, mixer.recommended(kind))
            ids = {cid for cid, _ in mixer.recommended(kind)}
            store(card, {c["id"]: mixer.describe(c) for c in m.controls() if c["id"] in ids})
            return done
        try:
            done = await asyncio.to_thread(go)
        except mixer.MixerError as e:
            raise HTTPException(400, str(e)) from None
        gw.router.event("info", f"Soundkarte {card}: Empfehlung für {mixer.KINDS[kind]['title']} gesetzt von {user}")
        return {"ok": True, "done": done, "mixer": await asyncio.to_thread(mixer_view, card)}

    @app.post("/api/admin/sound/mixer/save")
    async def sound_mixer_save(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        """Alle Regler der Karte so speichern, wie sie gerade stehen (auch was am Gerät mit alsamixer gestellt wurde)."""
        card = str(data.get("card") or "")
        try:
            ctls = await asyncio.to_thread(mx(card).controls)
        except mixer.MixerError as e:
            raise HTTPException(400, str(e)) from None
        store(card, {c["id"]: mixer.describe(c) for c in ctls}, replace=True)
        gw.router.event("info", f"Soundkarte {card}: Mischpult gespeichert ({len(ctls)} Regler) von {user}")
        return {"ok": True, "saved": len(ctls)}

    @app.post("/api/admin/sound/mixer/forget")
    async def sound_mixer_forget(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        card = str(data.get("card") or "")
        store(card, {}, replace=True)
        gw.router.event("info", f"Soundkarte {card}: gespeichertes Mischpult verworfen von {user}")
        return {"ok": True}

    # ------------------------------------------------------------ Pegel live, Einpegeln, Aufnahme, Testton
    @app.get("/api/admin/sound/level")
    async def sound_level(_: str = Depends(require_admin)) -> dict:
        p = gw.router.ports.get("radio")
        if p is None:
            return {"running": False}
        a = p.audio
        lv, p.level_hold = max(p.level_hold, p.level), -90.0
        return {"running": bool(a and a.alive), "in": round(lv, 1), "peak": round(p.peak, 1), "clips": p.clips,
                "out": round(getattr(a, "out_level", -90.0) if a else -90.0, 1), "cos": p.cos, "cos_raw": p.cos_raw, "ptt": p.ptt,
                "uses_vox": p.uses_vox, "vox_db": float(rc().get("vox_db", -38)), "tx_state": p.tx_state,
                "error": (a.error if a else "") or p.audio_error, "pending_ms": a.pending_ms() if a else 0,
                "lr": [round(x, 1) for x in p.ch_levels], "channel": getattr(a, "channel", "mix") if a else "mix",
                "spec": p.spec.bands(), "hz": dominant_hz(p.spec) if p.level > -60 else None, "cards_rev": p.cards_rev}

    @app.websocket("/ws/sound")
    async def sound_ws(sock: WebSocket) -> None:
        """🎚️ Mischpult: VU-Meter flüssig – 25× je Sekunde Pegel (RMS und Spitze) für Ein- und Ausgang, links/rechts und
        nach den digitalen Reglern; jedes dritte Mal dazu Spektrum, Squelch/PTT und Hotplug. Nur für Angemeldete."""
        foreign = same_origin is not None and not same_origin(sock)
        if not db.session_user(sock.cookies.get("n8g_session")) or foreign:   # nur die eigene Seite
            # 1.11: fremde Webseite → 4403 (wie N8-HotSpot), nicht angemeldet → 4401
            await sock.close(code=4403 if foreign and sock.headers.get("origin") is not None else 4401)
            return
        await sock.accept()
        acc = {"i": -90.0, "ip": -90.0, "l": -90.0, "r": -90.0, "n": 0}
        from ..audio.dsp import peak_dbfs

        def tap(frame: bytes, level: float) -> None:
            p = gw.router.ports.get("radio")
            acc["i"] = max(acc["i"], level)
            acc["ip"] = max(acc["ip"], peak_dbfs(frame))
            if p is not None:
                acc["l"], acc["r"] = max(acc["l"], p.ch_levels[0]), max(acc["r"], p.ch_levels[1])
            acc["n"] += 1
        tapped = None
        tick = 0
        try:
            while True:
                p = gw.router.ports.get("radio")
                if p is not None and tapped is not p:
                    if tapped is not None and tap in tapped.taps:
                        tapped.taps.remove(tap)
                    p.taps.append(tap)
                    tapped = p
                a = p.audio if p is not None else None
                c = rc()
                out = float(getattr(a, "out_level", -90.0)) if a else -90.0
                rxg, txg = float(c.get("rx_gain_db", 0) or 0), float(c.get("tx_gain_db", 0) or 0)
                fresh = acc["n"] > 0
                if not fresh and p is not None and a is not None and a.alive:     # kein neuer Rahmen in 40 ms: letzten Stand halten
                    acc.update({"i": p.level, "ip": p.peak if time.monotonic() - p.peak_at < 0.1 else p.level, "l": p.ch_levels[0], "r": p.ch_levels[1]})
                    fresh = True
                m = {"t": "vu", "i": round(acc["i"], 1), "ip": round(acc["ip"], 1), "l": round(acc["l"], 1), "r": round(acc["r"], 1),
                     "o": round(out, 1), "run": bool(a and a.alive),
                     # nach den digitalen Reglern: was nach FRN geht bzw. was das Gateway zur Karte schickt
                     "frn": -90.0 if c.get("rx_mute") or not fresh else round(min(0.0, acc["i"] + rxg), 1),
                     "tx": round(float(getattr(p, "tx_level", -90.0)) if p is not None and p.tx_state != "idle" else -90.0, 1)}
                if tick % 3 == 0 and p is not None:
                    m.update({"spec": p.spec.bands(), "hz": dominant_hz(p.spec) if p.level > -60 else None, "cos": p.cos, "cos_raw": p.cos_raw,
                              "ptt": p.ptt, "clips": p.clips, "channel": getattr(a, "channel", "mix") if a else "mix", "cards_rev": p.cards_rev,
                              "uses_vox": p.uses_vox, "error": (a.error if a else "") or p.audio_error,
                              "rx_mute": bool(c.get("rx_mute")), "tx_mute": bool(c.get("tx_mute"))})
                acc.update({"i": -90.0, "ip": -90.0, "l": -90.0, "r": -90.0, "n": 0})
                await asyncio.wait_for(sock.send_json(m), 5)     # 1.11: wer 5 s nicht abnimmt, wird getrennt
                tick += 1
                await asyncio.sleep(0.04)
        except (WebSocketDisconnect, RuntimeError, asyncio.TimeoutError):
            pass
        finally:
            if tapped is not None and tap in tapped.taps:
                tapped.taps.remove(tap)

    async def capture(seconds: float, want_pcm: bool, each=None) -> tuple[list[float], list[float], bytes]:  # noqa: ANN001
        p = port()
        if not p.audio or not p.audio.alive:
            raise HTTPException(409, "Soundkarte ist nicht geöffnet – " + (p.audio_error or "Funkseite prüfen"))
        from ..audio.dsp import peak_dbfs
        levels: list[float] = []
        peaks: list[float] = []
        chunks: list[bytes] = []

        def tap(frame: bytes, level: float) -> None:
            levels.append(level)
            peaks.append(peak_dbfs(frame))
            if want_pcm:
                chunks.append(frame)
            if each is not None:
                each()
        p.taps.append(tap)
        try:
            await asyncio.sleep(seconds)
        finally:
            if tap in p.taps:
                p.taps.remove(tap)
        return levels, peaks, b"".join(chunks)

    @app.post("/api/admin/sound/calibrate")
    async def sound_calibrate(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        secs = max(2.0, min(15.0, float(data.get("seconds", 6) or 6)))
        levels, peaks, _ = await capture(secs, False)
        res = analyse(levels, peaks, float(rc().get("level_target_dbfs", -20)))
        if not res["ok"]:
            return res
        # Vorschlag: Aufnahme-Regler der Karte (CM108: Mic, Codec: ADC Gain) – Rest digital (Pegel Funk → FRN)
        card = audio_io.card_of(rc().get("audio_in", ""))
        sug = None
        if card and abs(res["delta_db"]) > 1:
            try:
                m = mixer.open_mixer(card, sim())
                ctls = await asyncio.to_thread(m.controls)
                c = mixer.capture_main(ctls, kind_of(card))
                if c:
                    key = "cvol" if c.get("cvol") else "pvol"
                    vol = c[key]
                    rng = await asyncio.to_thread(m.db_range, c, key)
                    per_pct = ((rng[1] - rng[0]) / 100.0) if rng and rng[1] > rng[0] else 0.3
                    cur = mixer.pct_of(vol, vol["value"])
                    new = int(max(0, min(100, round(cur + res["delta_db"] / per_pct))))
                    steps = max(1, vol["max"] - vol["min"])
                    new = mixer.pct_of(vol, mixer._raw(vol, new))          # auf echte Stufen runden
                    got = (new - cur) * per_pct
                    rest = round(res["delta_db"] - got, 1)
                    sug = {"card": card, "id": c["id"], "name": c["name"], "key": key, "from": cur, "to": new, "db": round(got, 1),
                           "steps": steps, "rx_gain_db": round(max(-30, min(30, float(rc().get("rx_gain_db", 0)) + rest)), 1) if abs(rest) > 1.5 else None}
            except mixer.MixerError:
                sug = None
        if sug is None and abs(res["delta_db"]) > 1:
            sug = {"rx_gain_db": round(max(-30, min(30, float(rc().get("rx_gain_db", 0)) + res["delta_db"])), 1)}
        res["suggest"] = sug
        gw.router.event("info", f"Audio: eingepegelt von {user} – Sprache {res['rms']} dBFS, Spitze {res['peak']} dBFS ({res['verdict']})")
        return res

    @app.post("/api/admin/sound/channel-detect")
    async def sound_channel_detect(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        secs = max(1.0, min(10.0, float(data.get("seconds", 3) or 3)))
        p = port()
        left: list[float] = []
        right: list[float] = []
        await capture(secs, False, lambda: (left.append(p.ch_levels[0]), right.append(p.ch_levels[1])))
        res = channel_verdict(left, right)
        res["current"] = rc().get("capture_channel", "mix")
        if res["ok"] and data.get("apply") and res["channel"] != res["current"]:
            db.save_section("radio", {"capture_channel": res["channel"]})
            rc()["capture_channel"] = res["channel"]
            if p.audio is not None:
                p.audio.channel = res["channel"]
            res["applied"] = True
            gw.router.event("info", f"Audio: Aufnahme-Kanal automatisch auf {res['channel']} gestellt von {user}")
        return res

    @app.post("/api/admin/sound/autodetect")
    async def sound_autodetect(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        info = await asyncio.to_thread(list_cards, sim())
        det = autodetect(info["cards"], info["devices"])
        if det is None:
            raise HTTPException(404, "Keine Soundkarte gefunden, die aufnehmen und wiedergeben kann – USB-Soundkarte (CM108) anstecken "
                                     "oder beim Orange Pi den analogen Codec einschalten")
        if data.get("apply"):
            vals = {"audio_in": det["audio_in"], "audio_out": det["audio_out"]}
            restart = any(vals[k] != rc().get(k) for k in vals)
            db.save_section("radio", vals)
            rc().update(vals)
            gw.router.event("info", f"Audio: Soundkarte automatisch gewählt ({det['card']}) von {user}")
            det["restart_required"] = restart
        return det

    @app.post("/api/admin/sound/record")
    async def sound_record(data: dict = Body(...), _: str = Depends(require_admin)) -> Response:
        secs = max(1.0, min(10.0, float(data.get("seconds", 5) or 5)))
        _l, _p, pcm = await capture(secs, True)
        return Response(wav_bytes(pcm), media_type="audio/wav", headers={"Cache-Control": "no-store"})

    @app.post("/api/admin/sound/tone")
    async def sound_tone(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        ptt = bool(data.get("ptt"))
        if ptt:
            from .gateway_api import _antenna
            _antenna(data, gw.cfg)
        p = port()
        secs = max(0.5, min(10.0, float(data.get("seconds", 3) or 3)))
        hz = max(100.0, min(3400.0, float(data.get("hz", 1000) or 1000)))
        lv = max(-40.0, min(-3.0, float(data.get("db", -14) or -14)))
        try:
            p.test_tone(secs, hz, lv, ptt)
        except RuntimeError as e:
            raise HTTPException(409, str(e)) from None
        gw.router.event("info", f"Audio: Testton {hz:.0f} Hz, {lv:.0f} dBFS, {secs:.1f} s {'mit PTT' if ptt else 'ohne PTT'} von {user}")
        return {"ok": True, "seconds": secs, "until": time.time() + secs}
