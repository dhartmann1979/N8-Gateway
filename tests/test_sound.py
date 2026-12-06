#!/usr/bin/env python3
"""🔊 Audio-Einstellungen im Webinterface: Mischpult lesen/stellen/speichern, Kartenart, Warnungen, Einpegeln, Aufnahme, Testton.

  python3 -m pytest tests/test_sound.py
"""
from __future__ import annotations

import io
import os
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from n8gateway.app import Gateway  # noqa: E402
from n8gateway.db import Database  # noqa: E402
from n8gateway.radio import audio_io, mixer  # noqa: E402
from n8gateway.radio.port import RadioPort  # noqa: E402
from n8gateway.web import sound_api  # noqa: E402
from n8gateway.web.server import create_app  # noqa: E402

CM108 = """Simple mixer control 'Speaker',0
  Capabilities: pvolume pswitch pswitch-joined
  Playback channels: Front Left - Front Right
  Limits: Playback 0 - 151
  Mono:
  Front Left: Playback 104 [69%] [-8.88dB] [on]
  Front Right: Playback 104 [69%] [-8.88dB] [on]
Simple mixer control 'Mic',0
  Capabilities: pvolume pvolume-joined cvolume cvolume-joined pswitch pswitch-joined cswitch cswitch-joined
  Playback channels: Mono
  Capture channels: Mono
  Limits: Playback 0 - 127 Capture 0 - 16
  Mono: Playback 87 [69%] [0.00dB] [on] Capture 8 [50%] [11.91dB] [on]
Simple mixer control 'Auto Gain Control',0
  Capabilities: pswitch pswitch-joined
  Playback channels: Mono
  Mono: Playback [on]
"""
CODEC = """Simple mixer control 'Line Out',0
  Capabilities: pvolume pvolume-joined pswitch pswitch-joined
  Playback channels: Mono
  Limits: Playback 0 - 31
  Mono: Playback 16 [52%] [-22.50dB] [off]
Simple mixer control 'Line Out Source',0
  Capabilities: enum
  Items: 'Stereo' 'Mono Differential'
  Item0: 'Stereo'
Simple mixer control 'Mic1',0
  Capabilities: pvolume pvolume-joined pswitch pswitch-joined cswitch cswitch-joined
  Playback channels: Mono
  Capture channels: Mono
  Limits: Playback 0 - 7
  Mono: Playback 3 [43%] [0.00dB] [on] Capture [off]
Simple mixer control 'Mic1 Boost',0
  Capabilities: volume volume-joined
  Playback channels: Mono
  Capture channels: Mono
  Limits: 0 - 7
  Mono: 4 [57%] [24.00dB]
Simple mixer control 'ADC Gain',0
  Capabilities: cvolume cvolume-joined
  Capture channels: Mono
  Limits: Capture 0 - 7
  Mono: Capture 3 [43%] [0.00dB]
Simple mixer control 'Mixer',0
  Capabilities: cswitch cswitch-joined
  Capture channels: Mono
  Mono: Capture [off]
"""


# ---------------------------------------------------------------- Mischpult lesen
def test_parse_cm108():
    c = {x["id"]: x for x in mixer.parse_scontents(CM108)}
    assert set(c) == {"Speaker,0", "Mic,0", "Auto Gain Control,0"}
    assert c["Speaker,0"]["pvol"]["value"] == 104 and c["Speaker,0"]["pvol"]["max"] == 151 and c["Speaker,0"]["pswitch"] is True
    mic = c["Mic,0"]
    assert mic["pvol"]["max"] == 127 and mic["cvol"]["max"] == 16 and mic["cvol"]["value"] == 8 and mic["cvol"]["db"] == 11.91
    assert mic["pswitch"] is True and mic["cswitch"] is True
    assert c["Auto Gain Control,0"]["pswitch"] is True and c["Auto Gain Control,0"]["pvol"] is None


def test_parse_codec():
    c = {x["id"]: x for x in mixer.parse_scontents(CODEC)}
    assert c["Line Out,0"]["pswitch"] is False and c["Line Out,0"]["pvol"]["max"] == 31
    assert c["Line Out Source,0"]["enum"] == {"items": ["Stereo", "Mono Differential"], "value": "Stereo"}
    assert c["Mic1,0"]["pswitch"] is True and c["Mic1,0"]["cswitch"] is False and c["Mic1,0"]["cvol"] is None
    assert c["Mic1 Boost,0"]["pvol"]["generic"] is True and c["Mic1 Boost,0"]["pvol"]["max"] == 7
    assert c["ADC Gain,0"]["cvol"]["value"] == 3 and c["ADC Gain,0"]["pvol"] is None
    assert c["Mixer,0"]["cswitch"] is False and c["Mixer,0"]["pswitch"] is None
    assert mixer.describe(c["Mic1,0"]) == {"pvol": 43, "pswitch": True, "cswitch": False}


@pytest.mark.parametrize("cid,name,kind", [("Device", "USB Audio Device", "cm108"), ("Set", "C-Media USB Headphone Set", "cm108"),
                                           ("Codec", "H3 Audio Codec", "h3codec"), ("audiocodec", "audiocodec", "h3codec"),
                                           ("Headphones", "bcm2835 Headphones", "rpi"), ("vc4hdmi0", "vc4-hdmi-0", "hdmi"),
                                           ("Audio", "Generic USB Audio", "usb"), ("Loopback", "Loopback", "other")])
def test_card_kind(cid, name, kind):
    assert mixer.card_kind(cid, name) == kind


def test_warnings_catch_monitor_loop():
    w = " ".join(mixer.warnings("cm108", mixer.parse_scontents(CM108)))
    assert "Mithören" in w and "AGC" in w
    w = " ".join(mixer.warnings("h3codec", mixer.parse_scontents(CODEC)))
    assert "Mic1“ als Wiedergabe" in w and "nimmt nicht auf" in w and "Line Out“ ist stumm" in w


def test_db_range():
    assert mixer.parse_db_range("  | dBminmax-min=0.00dB,max=23.81dB", {"min": 0, "max": 16}) == (0.0, 23.81)
    assert mixer.parse_db_range("  | dBscale-min=-4.50dB,step=1.50dB,mute=0", {"min": 0, "max": 7}) == (-4.5, 6.0)
    assert mixer.parse_db_range("nichts", {"min": 0, "max": 7}) is None


# ---------------------------------------------------------------- Mischpult stellen (amixer-Aufrufe)
def test_alsa_set_commands(monkeypatch):
    calls = []

    class R:
        def __init__(self, out=""):
            self.returncode, self.stdout, self.stderr = 0, out, ""

    def run(cmd, **kw):
        calls.append(cmd)
        return R(CM108 + CODEC if cmd[-1] == "scontents" else "")
    monkeypatch.setattr(mixer.shutil, "which", lambda n: "/usr/bin/" + n)
    monkeypatch.setattr(mixer.subprocess, "run", run)
    m = mixer.AlsaMixer("Device")
    m.set("Mic,0", {"cvol": 50, "pvol": 0, "pswitch": False, "cswitch": True})
    m.set("Mic1 Boost,0", {"pvol": 15})
    m.set("Line Out Source,0", {"enum": "Mono Differential"})
    assert all(c[:4] == ["amixer", "-c", "Device", "-q"] for c in calls if "sset" in c)
    sets = [c[4:] for c in calls if "sset" in c]
    assert ["sset", "Mic,0", "capture", "8"] in sets                              # 50 % von 0…16
    assert ["sset", "Mic,0", "playback", "0"] in sets and ["sset", "Mic,0", "playback", "mute"] in sets and ["sset", "Mic,0", "cap"] in sets
    assert ["sset", "Mic1 Boost,0", "1"] in sets                                  # Verstärkung ohne Richtung, rohe Stufe
    assert ["sset", "Line Out Source,0", "Mono Differential"] in sets
    with pytest.raises(mixer.MixerError):
        m.set("Line Out Source,0", {"enum": "Quadro"})
    with pytest.raises(mixer.MixerError):
        m.set("Gibtsnicht,0", {"pvol": 10})


def test_sim_recommended_then_saved_applied():
    mixer.sim_reset()
    m = mixer.SimMixer("Codec")
    assert mixer.warnings("h3codec", m.controls())                                  # Werkszustand: Mithören an, Line Out aus
    done = mixer.apply_values(m, mixer.recommended("h3codec"))
    assert any(d.startswith("Line Out ") for d in done)
    assert mixer.warnings("h3codec", m.controls()) == []
    saved = {"Codec": {"ADC Gain,0": {"cvol": 100}}}
    assert mixer.apply_saved("Codec", saved, simulate=True) == ["ADC Gain Aufnahme 100 %"]
    assert {c["id"]: c for c in m.controls()}["ADC Gain,0"]["cvol"]["value"] == 7


def test_port_applies_saved_mixer_on_start():
    """Beim Start: gespeichertes Mischpult statt der einfachen Prozent-Werte, jede Karte nur einmal."""
    mixer.sim_reset()
    events = []

    class Router:
        def event(self, lvl, txt):
            events.append(txt)
    p = RadioPort.__new__(RadioPort)
    p.section = {"simulate": True, "audio_in": "plughw:CARD=Codec,DEV=0", "audio_out": "plughw:CARD=Codec,DEV=0",
                 "mixer_saved": {"Codec": {"Line Out,0": {"pvol": 100, "pswitch": True}}}}
    p.router = Router()
    done = p.apply_mixer()
    assert done == ["Codec: Line Out 100 % · an"]
    c = {x["id"]: x for x in mixer.SimMixer("Codec").controls()}
    assert c["Line Out,0"]["pswitch"] is True and c["Line Out,0"]["pvol"]["value"] == 31



def test_codec_ohne_aufnahmequelle_wird_eingeschaltet(monkeypatch):
    """1.7.5: Orange-Pi-Codec – alle Aufnahme-Schalter aus (Werkszustand) → arecord: pcm_read Ein-/Ausgabefehler nach 2 s.
    Beim Start ohne gespeichertes Mischpult wird die Empfehlung gesetzt (Mic1 nimmt auf, Line Out an)."""
    mixer.sim_reset()
    monkeypatch.setattr(mixer, "open_mixer", lambda card, simulate=False: mixer.SimMixer(card))
    monkeypatch.setattr(audio_io, "set_mixer", lambda *a: pytest.fail("einfache %-Pegel passen nicht zum Codec"))

    class Router:
        def event(self, lvl, txt):
            pass
    p = RadioPort.__new__(RadioPort)
    p.section = {"simulate": False, "audio_in": "plughw:CARD=Codec,DEV=0", "audio_out": "plughw:CARD=Codec,DEV=0", "mixer_saved": {}}
    p.router = Router()
    assert not any(c["cswitch"] for c in mixer.SimMixer("Codec").controls())
    done = p.apply_mixer()
    c = {x["id"]: x for x in mixer.SimMixer("Codec").controls()}
    assert c["Mic1,0"]["cswitch"] is True and c["Mic1,0"]["pswitch"] is False and c["Line Out,0"]["pswitch"] is True
    assert any("Mic1" in d for d in done)


def test_gespeichertes_mischpult_ohne_aufnahme_wird_repariert(monkeypatch):
    """Gespeicherter Stand mit Mic1-Aufnahme aus → trotzdem eine Aufnahmequelle an, sonst läuft keine Aufnahme."""
    mixer.sim_reset()
    monkeypatch.setattr(mixer, "open_mixer", lambda card, simulate=False: mixer.SimMixer(card))

    class Router:
        def event(self, lvl, txt):
            pass
    p = RadioPort.__new__(RadioPort)
    p.section = {"simulate": False, "audio_in": "plughw:CARD=Codec,DEV=0", "audio_out": "plughw:CARD=Codec,DEV=0",
                 "mixer_saved": {"Codec": {"Mic1,0": {"cswitch": False}}}}
    p.router = Router()
    done = p.apply_mixer()
    assert {x["id"]: x for x in mixer.SimMixer("Codec").controls()}["Mic1,0"]["cswitch"] is True
    assert any("keine Aufnahmequelle" in d for d in done)
    # schon an → nichts ändern
    assert mixer.ensure_capture(mixer.SimMixer("Codec"), "h3codec") == []

# ---------------------------------------------------------------- Einpegeln (Auswertung)
def test_analyse():
    assert sound_api.analyse([-80.0] * 300, [-70.0] * 300, -20)["ok"] is False
    r = sound_api.analyse([-30.0] * 300, [-20.0] * 300, -20)
    assert r["ok"] and r["rms"] == -30.0 and r["delta_db"] == 10.0 and r["verdict"] == "zu leise"
    r = sound_api.analyse([-12.0] * 300, [0.0] * 300, -20)
    assert r["clips"] == 300 and r["delta_db"] <= -3 and r["verdict"] == "übersteuert"
    assert sound_api.analyse([-21.0] * 300, [-8.0] * 300, -20)["verdict"] == "passt"


# ---------------------------------------------------------------- Webinterface
def make(simulate=True):
    mixer.sim_reset()
    db = Database(os.path.join(tempfile.mkdtemp(), "t.db"))
    db.set_user("chef", "chef-passwort", "superadmin")
    db.save_section("frn", {"enabled": False})
    db.save_section("radio", {"simulate": simulate, "audio_in": "plughw:CARD=Codec,DEV=0", "audio_out": "plughw:CARD=Codec,DEV=0",
                              "ptt_mode": "none", "cos_mode": "none"})
    gw = Gateway(db)
    return TestClient(create_app(gw), headers={"X-N8": "1"}), gw


def login(c):
    assert c.post("/api/login", json={"username": "chef", "password": "chef-passwort"}).status_code == 200


def test_sound_needs_login():
    c, _ = make()
    for path in ("/api/admin/sound", "/api/admin/sound/level", "/api/admin/sound/mixer?card=Codec"):
        assert c.get(path).status_code == 401
    assert c.post("/api/admin/sound/mixer", json={"card": "Codec", "id": "Line Out,0", "pvol": 10}).status_code == 401


def test_sound_overview_and_mixer():
    c, gw = make()
    login(c)
    d = c.get("/api/admin/sound").json()
    kinds = {k["card"]: k["kind"] for k in d["cards"]}
    assert kinds["Codec"] == "h3codec" and kinds["Device"] == "cm108" and d["in_use"] == ["Codec"] and d["simulate"] is True
    m = c.get("/api/admin/sound/mixer", params={"card": "Codec"}).json()
    assert m["kind"] == "h3codec" and m["controls"][0]["main"] and m["warnings"] and m["capture_main"] == "ADC Gain,0"
    r = c.post("/api/admin/sound/mixer/recommended", json={"card": "Codec"}).json()
    assert r["ok"] and r["mixer"]["warnings"] == []
    saved = gw.db.load_config()["radio"]["mixer_saved"]["Codec"]
    assert saved["Line Out,0"] == {"pvol": 81, "pswitch": True} and saved["Mic1,0"]["pswitch"] is False
    r = c.post("/api/admin/sound/mixer", json={"card": "Codec", "id": "Mic1,0", "cswitch": False})
    assert r.status_code == 200 and r.json()["control"]["cswitch"] is False
    assert gw.db.load_config()["radio"]["mixer_saved"]["Codec"]["Mic1,0"]["cswitch"] is False
    assert any("nimmt nicht auf" in w for w in c.get("/api/admin/sound/mixer", params={"card": "Codec"}).json()["warnings"])
    assert c.post("/api/admin/sound/mixer", json={"card": "Codec", "id": "Gibtsnicht,0", "pvol": 1}).status_code == 400
    assert c.post("/api/admin/sound/mixer/save", json={"card": "Device"}).json()["saved"] == 3
    assert c.post("/api/admin/sound/mixer/forget", json={"card": "Codec"}).json()["ok"]
    assert set(gw.db.load_config()["radio"]["mixer_saved"]) == {"Device"}


def test_sound_settings_live_and_restart():
    c, gw = make()
    login(c)
    r = c.post("/api/admin/sound", json={"vox": True, "vox_db": -30, "rx_gain_db": 3.5}).json()
    assert r["restart_required"] is False
    assert gw.cfg["radio"]["vox_db"] == -30.0 and gw.cfg["radio"]["rx_gain_db"] == 3.5 and gw.cfg["radio"]["vox"] is True
    assert gw.db.load_config()["radio"]["vox_db"] == -30.0
    assert c.post("/api/admin/sound", json={"audio_in": "plughw:CARD=Device,DEV=0"}).json()["restart_required"] is True
    assert c.post("/api/admin/sound", json={"vox_db": -5}).status_code == 400
    assert c.post("/api/admin/sound", json={"rx_gain_db": "laut"}).status_code == 400


def test_calibrate_record_and_tone():
    """Mit laufender (simulierter) Funkseite: Pegel live, Einpegeln mit Vorschlag, Aufnahme als WAV, Testton ohne/mit PTT."""
    c, gw = make()
    with c:
        c.portal.call(gw.start)
        login(c)
        radio = gw.router.ports["radio"]
        assert c.get("/api/admin/sound/level").json()["running"] is True
        t = np.arange(8000 * 8) / 8000
        speech = (np.sin(2 * np.pi * 700 * t) * 32768 * 10 ** (-32 / 20) * np.sqrt(2)).astype("<i2").tobytes()   # −32 dBFS RMS
        # Kanal-Erkennung: im Vorführmodus hängt das Funkgerät links (wie am Orange-Pi-Codec), Mono-Mix kostet 6 dB
        assert radio.audio.channel == "mix"
        assert c.post("/api/admin/sound/channel-detect", json={"seconds": 1}).json()["ok"] is False     # Stille
        radio.audio.feed(speech)
        d = c.post("/api/admin/sound/channel-detect", json={"seconds": 2, "apply": True}).json()
        assert d["ok"] and d["channel"] == "left" and d["applied"] and d["left"] - d["right"] > 30
        assert radio.audio.channel == "left" and gw.db.load_config()["radio"]["capture_channel"] == "left"
        lv = c.get("/api/admin/sound/level").json()
        assert len(lv["spec"]) == 64 and len(lv["lr"]) == 2 and "cards_rev" in lv
        radio.audio.feed(speech)
        r = c.post("/api/admin/sound/calibrate", json={"seconds": 2}).json()
        assert r["ok"] and abs(r["rms"] + 32) < 1 and r["verdict"] == "zu leise"
        s = r["suggest"]
        assert s["id"] == "ADC Gain,0" and s["key"] == "cvol" and s["to"] > s["from"]
        radio.audio.feed(speech)
        w = c.post("/api/admin/sound/record", json={"seconds": 1})
        assert w.status_code == 200 and w.headers["content-type"] == "audio/wav"
        with wave.open(io.BytesIO(w.content)) as f:
            assert f.getframerate() == 8000 and f.getnchannels() == 1 and 6000 <= f.getnframes() <= 10000
        # Testton ohne PTT: Spektrum zeigt die Frequenz (Schleife Ausgang → Eingang im Vorführmodus nachgestellt)
        radio.audio.inq.clear()
        radio.audio.feed((np.sin(2 * np.pi * 1234 * t[:8000]) * 8000).astype("<i2").tobytes())
        import time as _t
        _t.sleep(0.5)
        hz = c.get("/api/admin/sound/level").json()["hz"]
        assert hz is not None and abs(hz - 1234) < 8
        assert c.post("/api/admin/sound/tone", json={"seconds": 1, "ptt": False}).json()["ok"]
        assert radio.ptt is False and radio.audio.pending_ms() > 0
        radio.audio.clear()
        gw.db.save_section("sa818", {"antenna_ack": False})
        gw.cfg["sa818"]["antenna_ack"] = False
        assert c.post("/api/admin/sound/tone", json={"seconds": 1, "ptt": True}).status_code == 428   # nie ohne Antenne
        assert c.post("/api/admin/sound/tone", json={"seconds": 1, "ptt": True, "antenna": True}).json()["ok"]
        assert radio.ptt is True
        c.portal.call(gw.stop)


def test_admin_menu_has_audio_page():
    js = (ROOT / "n8gateway/web/static/gateway.js").read_text()
    assert "sound: { title: '🔊 Audio'" in js and "'sa818', 'cps', 'sound', 'vox'" in js
    assert "gateway-sound.js" in (ROOT / "n8gateway/web/templates/index.html").read_text()


def test_autodetect_ranking():
    dev = {"capture": [{"id": "plughw:CARD=Codec,DEV=0", "card": "Codec", "name": "H3 Audio Codec – x"},
                       {"id": "plughw:CARD=Device,DEV=0", "card": "Device", "name": "USB Audio Device – y"}],
           "playback": [{"id": "plughw:CARD=Codec,DEV=0", "card": "Codec", "name": "H3 Audio Codec – x"},
                        {"id": "plughw:CARD=Device,DEV=0", "card": "Device", "name": "USB Audio Device – y"},
                        {"id": "plughw:CARD=vc4hdmi,DEV=0", "card": "vc4hdmi", "name": "vc4-hdmi – z"}]}
    cards = [{"card": "Codec", "name": "H3 Audio Codec", "kind": "h3codec", "icon": "🍊", "title": "Codec", "capture": True, "playback": True},
             {"card": "Device", "name": "USB Audio Device", "kind": "cm108", "icon": "🎧", "title": "CM108", "capture": True, "playback": True},
             {"card": "vc4hdmi", "name": "vc4-hdmi", "kind": "hdmi", "icon": "📺", "title": "HDMI", "capture": False, "playback": True}]
    d = sound_api.autodetect(cards, dev)
    assert d["card"] == "Device" and d["audio_in"] == "plughw:CARD=Device,DEV=0" and "vor H3 Audio Codec" in d["why"]
    assert sound_api.autodetect(cards[2:], dev) is None                       # HDMI allein taugt nicht


def test_channel_verdict_and_split():
    from n8gateway.radio import audio_io
    assert sound_api.channel_verdict([-20.0] * 50, [-75.0] * 50)["channel"] == "left"
    assert sound_api.channel_verdict([-80.0] * 50, [-22.0] * 50)["channel"] == "right"
    assert sound_api.channel_verdict([-20.0] * 50, [-21.0] * 50)["channel"] == "mix"
    assert sound_api.channel_verdict([-80.0] * 50, [-80.0] * 50)["ok"] is False
    st = np.array([1000, -3000] * 160, dtype="<i2").tobytes()
    m, l, r = audio_io.split_channels(st, "right")
    assert np.frombuffer(m, "<i2")[0] == -3000 and l < r
    assert np.frombuffer(audio_io.split_channels(st, "mix")[0], "<i2")[0] == -1000


def test_proc_cards(tmp_path):
    from n8gateway.radio import audio_io
    f = tmp_path / "cards"
    f.write_text(" 0 [Codec          ]: H3_Audio_Codec - H3 Audio Codec\n                      H3 Audio Codec\n"
                 " 1 [Device         ]: USB-Audio - USB Audio Device\n                      C-Media USB Audio Device at usb-1, full speed\n")
    assert [c["card"] for c in audio_io.proc_cards(str(f))] == ["Codec", "Device"]
    assert audio_io.proc_cards(str(tmp_path / "fehlt")) == []


def test_hotplug_event_and_reopen():
    """Karte abgezogen/eingesteckt: Meldung; ist die gewählte Karte wieder da und die Aufnahme tot, wird neu geöffnet."""
    import asyncio
    from n8gateway.radio import audio_io
    events = []

    class Router:
        def event(self, lvl, txt):
            events.append(txt)

        def notify(self):
            pass
    p = RadioPort.__new__(RadioPort)
    p.section = {"simulate": False, "audio_in": "plughw:CARD=Device,DEV=0", "audio_out": "plughw:CARD=Device,DEV=0"}
    p.router, p.tx_state, p.cards_rev, p.reopen_at = Router(), "idle", 0, 0.0
    p.cards_seen = [{"card": "Codec", "name": "H3 Audio Codec"}]

    class Dead:
        alive = False

        def stop(self):
            pass
    p.audio = Dead()
    opened = []

    async def fake_open(loop, sim, quiet=False):
        opened.append(True)
        return True
    p._open_audio = fake_open
    p._update_state = lambda: None
    orig = audio_io.proc_cards
    audio_io.proc_cards = lambda: [{"card": "Codec", "name": "H3 Audio Codec"}, {"card": "Device", "name": "USB Audio Device"}]
    try:
        asyncio.run(p._watch_cards())
    finally:
        audio_io.proc_cards = orig
    assert any("eingesteckt: USB Audio Device" in e for e in events) and p.cards_rev == 1
    assert opened and any("wieder geöffnet" in e for e in events)


def test_reopen_wenn_beim_start_keine_karte_da_war():
    """1.7.1: Dienst startete ohne Soundkarte (Overlay/Modul kam später) → self.audio war None, wurde nie neu geöffnet."""
    import asyncio
    from n8gateway.radio import audio_io

    class Router:
        def event(self, lvl, txt):
            pass

        def notify(self):
            pass
    p = RadioPort.__new__(RadioPort)
    p.section = {"simulate": False, "audio_in": "plughw:CARD=Codec,DEV=0", "audio_out": "plughw:CARD=Codec,DEV=0"}
    p.router, p.tx_state, p.cards_rev, p.reopen_at, p.cards_seen, p.audio = Router(), "idle", 0, 0.0, [], None
    opened = []

    async def fake_open(loop, sim, quiet=False):
        opened.append(True)
        return True
    p._open_audio = fake_open
    p._update_state = lambda: None
    orig = audio_io.proc_cards
    audio_io.proc_cards = lambda: [{"card": "Codec", "name": "H3 Audio Codec"}]
    try:
        asyncio.run(p._watch_cards())
    finally:
        audio_io.proc_cards = orig
    assert opened


# ---------------------------------------------------------------- 🎚️ Mischpult (Kanalzüge, REC/MUTE, VU-Meter über /ws/sound)
def test_capture_switch_is_rec_button():
    mixer.sim_reset()
    codec = mixer.SimMixer("Codec").controls()
    assert mixer.capture_switch(codec, "h3codec")["id"] == "Mic1,0"          # Codec: ADC Gain hat keinen Schalter, REC = Mic1
    cm = mixer.SimMixer("Device").controls()
    assert mixer.capture_switch(cm, "cm108")["id"] == "Mic,0"
    assert mixer.capture_switch([{"id": "X,0", "name": "X", "cvol": {"pct": 1}, "cswitch": True}], "other")["id"] == "X,0"
    assert mixer.capture_switch([{"id": "Y,0", "name": "Y", "pvol": {"pct": 1}}], "other") is None
    c, _ = make()
    login(c)
    assert c.get("/api/admin/sound/mixer", params={"card": "Codec"}).json()["capture_switch"] == "Mic1,0"


def test_mute_keys_and_quiet_save():
    c, gw = make()
    login(c)
    seen = []
    orig = gw.router.event
    gw.router.event = lambda lvl, txt, *a, **k: (seen.append(txt), orig(lvl, txt, *a, **k))
    r = c.post("/api/admin/sound", json={"rx_mute": True, "tx_gain_db": -4.5, "quiet": True}).json()
    assert r["ok"] and gw.cfg["radio"]["rx_mute"] is True and gw.cfg["radio"]["tx_gain_db"] == -4.5 and not seen
    assert gw.db.load_config()["radio"]["rx_mute"] is True
    c.post("/api/admin/sound", json={"tx_mute": "ja"})
    assert gw.cfg["radio"]["tx_mute"] is True and any("Audio-Einstellungen" in t for t in seen)
    d = c.get("/api/admin/sound").json()["config"]
    assert d["rx_mute"] is True and d["tx_mute"] is True


def test_port_mute_silences_audio_only():
    """Stumm: Squelch und PTT laufen weiter, nach FRN bzw. zur Karte geht Stille."""
    from n8gateway.audio.dsp import SpectrumMeter
    sent, written = [], []

    class Router:
        def rx_audio(self, port, frame):
            sent.append(frame)

    class Audio:
        ch_lv = (-20.0, -20.0)

        def write(self, b):
            written.append(b)
    p = RadioPort.__new__(RadioPort)
    p.section = {"rx_gain_db": 6.0, "rx_mute": True, "tx_mute": True, "tx_gain_db": 0}
    p.router, p.audio, p.spec, p.taps = Router(), Audio(), SpectrumMeter(), []
    p.level = p.level_hold = p.peak = -90.0
    p.peak_at, p.clips, p.rx_active, p.cos, p.tx_state, p.muted = 0.0, 0, True, True, "tx", False
    loud = (np.sin(np.arange(160) / 3) * 9000).astype("<i2").tobytes()
    p._on_frame(loud)
    assert sent and sent[-1] == b"\0" * len(loud) and p.level > -30           # Pegel wird weiter gemessen
    p.section["rx_mute"] = False
    p._on_frame(loud)
    assert sent[-1] != b"\0" * len(loud)
    p.tx_audio(loud)
    assert written[-1] == b"\0" * len(loud) and p.tx_level < -80
    p.section["tx_mute"] = False
    p.tx_audio(loud)
    assert written[-1] == loud


def test_ws_sound_streams_vu():
    from starlette.websockets import WebSocketDisconnect
    c, gw = make()
    with c:
        c.portal.call(gw.start)
        with pytest.raises(WebSocketDisconnect):                              # ohne Anmeldung: nichts
            with c.websocket_connect("/ws/sound") as ws:
                ws.receive_json()
        login(c)
        radio = gw.router.ports["radio"]
        t = np.arange(8000) / 8000
        radio.audio.feed((np.sin(2 * np.pi * 700 * t) * 9000).astype("<i2").tobytes())
        with pytest.raises(WebSocketDisconnect):                              # fremde Seite (Origin passt nicht): nichts
            with c.websocket_connect("/ws/sound", headers={"origin": "http://boese.example"}) as ws:
                ws.receive_json()
        with c.websocket_connect("/ws/sound", headers={"origin": "http://testserver"}) as ws:
            msgs = [ws.receive_json() for _ in range(8)]
        assert all(m["t"] == "vu" and {"i", "ip", "l", "r", "o", "frn", "tx"} <= set(m) for m in msgs)
        assert len(msgs[0]["spec"]) == 64 and "rx_mute" in msgs[0] and "spec" not in msgs[1] and "spec" in msgs[3]
        assert max(m["i"] for m in msgs) > -40 and max(m["l"] for m in msgs) > max(m["r"] for m in msgs)   # Funk hängt links
        assert not radio.taps                                                  # Abgriff nach dem Schließen wieder weg
        c.portal.call(gw.stop)


def test_desk_frontend():
    js = (ROOT / "n8gateway/web/static/gateway-sound.js").read_text()
    css = (ROOT / "n8gateway/web/static/gateway.css").read_text()
    for needle in ("/ws/sound", "requestAnimationFrame(vuFrame)", "data-hw=\"cswitch\"", "data-dmute", "class=\"fd-in\"", "capture_switch", "id=\"desk\""):
        assert needle in js, needle
    assert js.count('id="sndHz"') == 0 and 'id="sndToneHz"' in js and 'id="sndPkHz"' in js   # früher doppelte ID
    for needle in (".strip {", ".fd-in::-webkit-slider-thumb", ".st-b.rec.on", ".st-b.mute.on", ".desk-bridge", ".clip-led.on"):
        assert needle in css, needle


def test_fehlende_karte_wird_ersetzt_oder_erklaert():
    # 1.6.1: Vorgabe plughw:CARD=Codec, aber der Codec fehlt bzw. die Karte heißt anders
    cards = [{"index": 0, "card": "audiocodec", "driver": "audiocodec", "name": "audiocodec"},
             {"index": 1, "card": "allwinnerhdmi", "driver": "allwinner-hdmi", "name": "allwinner,hdmi"}]
    dev, hint = audio_io.resolve_dev("plughw:CARD=Codec,DEV=0", cards)
    assert dev == "plughw:CARD=audiocodec,DEV=0" and "Codec" in hint and "audiocodec" in hint
    # vorhandene Karte bleibt
    cm = [{"index": 0, "card": "Device", "driver": "USB-Audio", "name": "USB PnP Sound Device"}]
    assert audio_io.resolve_dev("plughw:CARD=Device,DEV=0", cm) == ("plughw:CARD=Device,DEV=0", "")
    # einzige brauchbare Karte (CM108 statt Codec) wird genommen, HDMI nie
    assert audio_io.resolve_dev("plughw:CARD=Codec,DEV=0", cm)[0] == "plughw:CARD=Device,DEV=0"
    hd = [{"index": 0, "card": "vc4hdmi", "driver": "vc4-hdmi", "name": "vc4-hdmi"}]
    assert audio_io.resolve_dev("plughw:CARD=Codec,DEV=0", hd) == ("plughw:CARD=Codec,DEV=0", "")
    # gar keine Karte: klarer Hinweis auf das Overlay
    assert "analog-codec" in audio_io.no_card_hint([], "opi-zero")
    assert audio_io.no_card_hint(cm, "opi-zero") == ""


def test_aplay_l_deutsch_und_englisch(monkeypatch):
    # 1.6.3: DietPi mit deutscher Systemsprache – „aplay -l“ schrieb „Karte 0: Codec …, Gerät 0“, das Webinterface fand
    # keine Karte, obwohl sie im Terminal da war. Jetzt läuft aplay mit LC_ALL=C, und beide Fassungen werden gelesen.
    de = ("**** Liste der Hardware-Geräte (PLAYBACK) ****\n"
          "Karte 0: Codec [H3 Audio Codec], Gerät 0: CDC PCM Codec-0 [CDC PCM Codec-0]\n"
          "  Sub-Geräte: 1/1\n")
    en = "card 1: Device [USB PnP Sound Device], device 0: USB Audio [USB Audio]\n"
    seen_env = []

    class R:
        def __init__(self, out): self.stdout = out

    def fake_run(cmd, **kw):
        seen_env.append(kw.get("env") or {})
        return R(de + en)
    monkeypatch.setattr(audio_io.shutil, "which", lambda t: "/usr/bin/" + t)
    monkeypatch.setattr(audio_io.subprocess, "run", fake_run)
    d = audio_io.list_devices()
    ids = [x["id"] for x in d["playback"]]
    assert "plughw:CARD=Codec,DEV=0" in ids and "plughw:CARD=Device,DEV=0" in ids
    assert all(e.get("LC_ALL") == "C" for e in seen_env)


def test_codec_mit_48k_und_umrechnung():
    # 1.7.1: sun4i-codec (Orange Pi Zero) liefert bei 8 kHz keine Daten → „pcm_read: Eingabe-/Ausgabefehler“
    assert audio_io.hw_rate_for("Codec") == 48000 and audio_io.hw_rate_for("audiocodec") == 48000
    assert audio_io.hw_rate_for("Device") == 8000          # CM108 bleibt bei 8 kHz
    assert audio_io.hw_rate_for("Codec", "16000") == 16000 and audio_io.hw_rate_for("Codec", 8000) == 8000
    t48 = np.arange(48000 * 2) / 48000
    t8 = np.arange(8000 * 2) / 8000

    def rms(x):
        return float(np.sqrt(np.mean(x[len(x) // 2:] ** 2)))
    # 1 kHz geht durch, 6 kHz (über 4 kHz Nyquist) wird unterdrückt – rahmenweise wie im Betrieb (960 → 160)
    for hz, keep in ((1000, True), (6000, False)):
        r = audio_io.Resampler(6)
        x = (10000 * np.sin(2 * np.pi * hz * t48)).astype(np.float32)
        y = np.concatenate([r.down(x[i:i + 960]) for i in range(0, len(x), 960)])
        assert len(y) == 16000
        assert (rms(y) > 6000) if keep else (rms(y) < 300)
    r = audio_io.Resampler(6)
    x = (10000 * np.sin(2 * np.pi * 1000 * t8)).astype(np.float32)
    y = np.concatenate([r.up(x[i:i + 160]) for i in range(0, len(x), 160)])
    assert len(y) == 96000 and 6000 < rms(y) < 8000      # Amplitude bleibt (≈ 7071)


def test_alsa_audio_48k_liefert_8k_rahmen(tmp_path, monkeypatch):
    import asyncio
    import time as _t
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "arecord").write_text('#!/bin/sh\necho "$@" > "$(dirname "$0")/rec.args"\nhead -c 192000 /dev/zero\nsleep 5\n')
    (bin_ / "aplay").write_text('#!/bin/sh\necho "$@" > "$(dirname "$0")/play.args"\ncat > "$(dirname "$0")/play.raw"\n')
    for f in ("arecord", "aplay"):
        (bin_ / f).chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_}:{os.environ['PATH']}")
    frames = []

    async def run():
        loop = asyncio.get_running_loop()
        a = audio_io.AlsaAudio(loop, "plughw:CARD=Codec,DEV=0", "plughw:CARD=Codec,DEV=0", frames.append, rate=48000)
        a.start()
        a.write(b"\x10\x00" * 160)
        t0 = _t.time()
        while len(frames) < 10 and _t.time() - t0 < 5:
            await asyncio.sleep(0.05)
        a.stop()
    asyncio.run(run())
    assert len(frames) >= 10 and all(len(f) == 320 for f in frames)      # 192000 B = 0,5 s → 25 Rahmen à 20 ms / 8 kHz
    assert "-r 48000" in (bin_ / "rec.args").read_text() and "-c 2" in (bin_ / "rec.args").read_text()
    assert "-r 48000" in (bin_ / "play.args").read_text()


def test_brummschutz_mithoeren_immer_aus(monkeypatch):
    """1.10.0: Gespeichertes Mischpult mit Mic1/Line In als Wiedergabe (Mithören) → beim Öffnen wieder aus, sonst gehen
    Masse-Brummen und Empfang verstärkt auf LINEOUT und damit an den Mikrofon-Eingang des SA818."""
    mixer.sim_reset()
    monkeypatch.setattr(mixer, "open_mixer", lambda card, simulate=False: mixer.SimMixer(card))

    class Router:
        def event(self, lvl, txt):
            pass
    p = RadioPort.__new__(RadioPort)
    p.section = {"simulate": False, "audio_in": "plughw:CARD=Codec,DEV=0", "audio_out": "plughw:CARD=Codec,DEV=0",
                 "mixer_saved": {"Codec": {"Mic1,0": {"pswitch": True, "pvol": 60, "cswitch": True},
                                           "Line In,0": {"pswitch": True}}}}
    p.router = Router()
    done = p.apply_mixer()
    c = {x["id"]: x for x in mixer.SimMixer("Codec").controls()}
    assert c["Mic1,0"]["pswitch"] is False and c["Mic1,0"]["pvol"]["value"] == c["Mic1,0"]["pvol"]["min"]
    assert c["Mic1,0"]["cswitch"] is True                       # Aufnahme bleibt
    assert any("Brummschutz" in d for d in done)
    assert mixer.hum_guard(mixer.SimMixer("Codec"), "h3codec") == []     # steht schon richtig → nichts
    # abschaltbar
    mixer.sim_reset()
    p.section["mixer_hum_guard"] = False
    p.apply_mixer()
    assert {x["id"]: x for x in mixer.SimMixer("Codec").controls()}["Mic1,0"]["pswitch"] is True


def test_brummschutz_cm108():
    mixer.sim_reset()
    m = mixer.SimMixer("Device", "cm108")
    m.set("Mic,0", {"pswitch": True, "pvol": 50})
    m.set("Auto Gain Control,0", {"pswitch": True})
    done = mixer.hum_guard(m, "cm108")
    c = {x["id"]: x for x in m.controls()}
    assert c["Mic,0"]["pswitch"] is False and c["Auto Gain Control,0"]["pswitch"] is False and len(done) == 2
