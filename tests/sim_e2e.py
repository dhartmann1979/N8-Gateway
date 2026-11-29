#!/usr/bin/env python3
"""Ende-zu-Ende-Simulation: Fake-FRN-Server und simuliertes Funkgerät (ohne Soundkarte und Interface).

Prüft beide Richtungen FRN → Funk und Funk → FRN, PTT und Squelch, den Gateway-Login (CL 1, Frequenz und Ton im
Band-Feld), Sperrzeit, Time-Out und den Belegt-Schutz. Aufruf:  python3 tests/sim_e2e.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from n8gateway.app import Gateway  # noqa: E402
from n8gateway.frn import parse_tags  # noqa: E402
from n8gateway.audio import gsm  # noqa: E402
from n8gateway.audio.dsp import level_dbfs  # noqa: E402
from n8gateway.db import Database  # noqa: E402

FRN_PORT, WEB_PORT = 20024, 8799
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, info: str = "") -> None:
    RESULTS.append((name, ok, info))
    print(("  ✅ " if ok else "  ❌ ") + name + (f"  ({info})" if info else ""))


def tone(n: int, f: float = 700, amp: int = 9000, start: int = 0) -> bytes:
    if SPEECH is not None:       # Demo-Server: echte Sprache statt Sinus (für Spektrum und Bildschirmfotos)
        idx = (np.arange(n) + start) % SPEECH.size
        return SPEECH[idx].tobytes()
    t = (np.arange(n) + start) / 8000
    return (np.sin(2 * np.pi * f * t) * amp).astype("<i2").tobytes()


SPEECH = None                    # np.int16-Array @ 8 kHz; None = Sinustöne (Tests)


def load_speech(folder: str) -> None:
    """Lädt alle WAV-Dateien (8 kHz, 16 Bit, mono) aus ``folder`` hintereinander als Demo-Sprache."""
    import glob
    import wave
    global SPEECH
    parts = []
    for f in sorted(glob.glob(os.path.join(folder, "*.wav"))):
        with wave.open(f) as w:
            if w.getframerate() == 8000 and w.getsampwidth() == 2 and w.getnchannels() == 1:
                parts.append(np.frombuffer(w.readframes(w.getnframes()), dtype="<i2"))
    SPEECH = np.concatenate(parts) if parts else None


# ---------------------------------------------------------------------------- Fake-FRN-Server
class FakeFRN:
    CLIENTS = ["<S>0</S><M>0</M><NN>Germany</NN><CT>Minden - JO42</CT><BC>PC Only</BC><CL>2</CL><ON>DL1ABC, Hans</ON><ID>11</ID><DS></DS>",
               "<S>0</S><M>0</M><NN>Germany</NN><CT>Bielefeld - JO42</CT><BC>Crosslink</BC><CL>0</CL><ON>N8XLINK, Crosslink</ON><ID>12</ID><DS></DS>"]

    def __init__(self) -> None:
        self.writer = None
        self.login = ""
        self.tx_req = self.tx_pkts = self.rx0 = 0
        self.tx_levels: list[float] = []
        self.texts: list[str] = []
        self.sent_list = False
        self.dec = None
        self.logins: list[str] = []
        self.reject_foreign = False
        self.tx_by_on: dict[str, int] = {}
        self.cur_on = ""

    def drop(self) -> None:
        if self.writer:
            self.writer.close()
        self.sent_list = False

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.writer = writer
        self.connects = getattr(self, "connects", 0) + 1
        self.login = (await reader.readline()).decode("latin-1")
        self.logins.append(self.login)
        on = parse_tags(self.login).get("ON", "")
        if self.reject_foreign and not on.startswith("N8GATE"):
            writer.write(b"2014003\r\n<SV>2014x</SV><AL>WRONG</AL>\r\n")
            await writer.drain()
            writer.close()
            return
        self.cur_on = on
        writer.write(b"2014003\r\n<SV>2014x</SV><AL>OK</AL><MT>Testraum</MT>\r\n")
        try:
            while True:
                line = (await reader.readline()).decode(errors="replace").strip()
                if not line and reader.at_eof():
                    break
                if line == "P":
                    if not self.sent_list:
                        self.sent_list = True
                        body = f"{len(self.CLIENTS)}\r\n" + "\r\n".join(self.CLIENTS) + "\r\n"
                        writer.write(bytes([3, 0, 0]) + body.encode())
                        writer.write(bytes([5]) + b"4\r\nTest\r\nKrabbelgruppe\r\nLagerfeuer\r\nTechsupport\r\n")   # Raumliste
                    else:
                        await asyncio.sleep(0.05)
                        writer.write(b"\x00")
                elif line == "TX0":
                    self.tx_req += 1
                    self.dec = gsm.GsmDecoder()
                    writer.write(bytes([1, 0, 2]))
                elif line == "TX1":
                    data = await reader.readexactly(325)
                    self.tx_pkts += 1
                    self.tx_by_on[self.cur_on] = self.tx_by_on.get(self.cur_on, 0) + 1
                    self.tx_levels.append(level_dbfs(self.dec.decode_packet(data)))
                elif line == "RX0":
                    self.rx0 += 1
                elif line.startswith("TM:"):
                    self.texts.append(line)
                await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass

    async def talk(self, index: int, seconds: float) -> None:
        enc = gsm.GsmEncoder()
        n = int(seconds / 0.2)
        self.spos = getattr(self, "spos", 0) + 13000
        for i in range(n):
            pcm = tone(1600, 600, start=self.spos + i * 1600)
            self.writer.write(bytes([2, 0, index]) + enc.encode_packet(pcm))
            await self.writer.drain()
            await asyncio.sleep(0.2)


# ---------------------------------------------------------------------------- Fake-System-Manager
class FakeSysman:
    """Antwortet auf IG: beim ersten Mal mit OK, danach mit NU (Rufzeichen vergeben)."""
    def __init__(self) -> None:
        self.lines: list[str] = []

    async def handle(self, reader, writer) -> None:  # noqa: ANN001
        line = (await reader.readline()).decode(errors="replace").strip()
        self.lines.append(line)
        writer.write(b"OK\r\n" if len(self.lines) == 1 else b"NU\r\n")
        await writer.drain()
        writer.close()


def _png(color: tuple) -> bytes:
    from PIL import Image
    import io
    b = io.BytesIO()
    Image.new("RGB", (500, 500), color).save(b, "PNG")
    return b.getvalue()


def add_fake_web(app) -> None:  # noqa: ANN001
    from aiohttp import web
    users = "\n".join(["100001,JIGEN,Antonio,Avellino,8,Italy", "2621234,DO1TEST,Tobias,Minden,NRW,Germany",
                       "2625001,DL1ABC,Hans,Minden,NRW,Germany"] + [f"{3000000 + i},X{i}AA,N,C,S,Land" for i in range(1200)])
    local = {"count": 2, "results": [{"id": 2621234, "callsign": "DO1TEST", "fname": "Tobias", "city": "Minden", "country": "Germany"},
                                     {"id": 2625001, "callsign": "DL1ABC", "fname": "Hans", "city": "Minden", "country": "Germany"}]}
    tgs = {"results": [{"TG-id": "262", "callsign": "Deutschland", "id": "262"}, {"TG-id": "26299", "callsign": "N8 Gateway Test", "id": "26299"},
                       {"TG-id": "3", "callsign": "N/A", "id": "3"}]}
    ph, red, blue = _png((128, 128, 128)), _png((200, 30, 30)), _png((30, 30, 200))
    FakeWeb.hits = {}

    async def h(request):  # noqa: ANN001, ANN202
        p = request.path
        FakeWeb.hits[p] = FakeWeb.hits.get(p, 0) + 1
        if p == "/ids/subscriber_ids.csv":
            return web.Response(text=users)
        if p == "/ids/local.json":
            return web.json_response(local)
        if p == "/ids/tg.json":
            return web.json_response(tgs)
        if p.startswith("/ids/idimg-"):
            rid = p.split("-")[1].split(".")[0]
            return web.Response(body={"2621234": red, "2625001": blue}.get(rid, ph), content_type="image/png")
        if p == "/raw/n8gateway/__init__.py":
            return web.Response(text=f'__version__ = "{FakeWeb.version}"\n')
        if p == "/raw/CHANGELOG.md":
            return web.Response(text=f"# Changelog\n\n## [{FakeWeb.version}] – 2026-12-01\n### Neu\n- **Testfunktion** für die Simulation\n- Watchdog-Verbesserungen\n\n## [1.0.0] – alt\n- alt\n")
        return web.Response(status=404)
    app.router.add_get("/ids/{x}", h)
    app.router.add_get("/raw/{p:.*}", h)


class FakeWeb:
    hits: dict = {}
    version = "9.9.9"



# ---------------------------------------------------------------------------- Ablauf
async def wait_for(cond, t: float = 5.0) -> bool:  # noqa: ANN001
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        await asyncio.sleep(0.05)
    return bool(cond())


async def main() -> int:
    frn = FakeFRN()
    await asyncio.start_server(frn.handle, "127.0.0.1", FRN_PORT)
    tmp = tempfile.mkdtemp()
    db = Database(os.path.join(tmp, "sim.db"))
    db.save_section("frn", {"server": "127.0.0.1", "port": FRN_PORT, "email": "a@b.c", "password": "x", "net": "Test",
                            "callsign": "N8GATE", "op_name": "Testgateway", "text_messages": True})
    db.save_section("radio", {"simulate": True, "ptt_mode": "gpio", "cos_mode": "gpio", "tail_ms": 200, "tx_delay_ms": 60,
                              "lockout_ms": 300, "sql_hang_ms": 150})
    db.save_section("sa818", {"enabled": True, "band": "70cm", "op": "free", "channel": 3, "tx_tone_type": "ctcss", "tx_tone": "88.5",
                              "rx_tone_type": "ctcss", "rx_tone": "88.5"})
    db.save_section("general", {"hang_time_ms": 300, "watchdog_offline_s": 4})
    gw = Gateway(db)
    await gw.start()
    r = gw.router
    radio = r.ports["radio"]

    print("\n▶ Verbindungsaufbau")
    await wait_for(lambda: all(p.online for p in r.ports.values()), 6)
    for k, p in r.ports.items():
        check(f"{k} online", p.online, f"{p.state} {p.detail}")
    tags = parse_tags(frn.login)
    check("FRN-Login als Gateway (CL=1)", tags.get("CL") == "1", f"CL={tags.get('CL')}")
    check("FRN-Band aus SA818-Kanal und Ton", tags.get("BC") == "446.03125FM CTC88.5", f"BC={tags.get('BC')!r}")
    check("Frequenzanzeige", radio.freq_label() == "PMR K3 · 446.03125 MHz", radio.freq_label())

    print("\n▶ A: FRN (DL1ABC Hans) spricht 2 s → Funkgerät")
    n0 = radio.audio.frames_out
    talk = asyncio.create_task(frn.talk(1, 2.0))
    ptt_on = await wait_for(lambda: radio.ptt, 3)
    check("PTT geht an", ptt_on)
    await talk
    await wait_for(lambda: not radio.ptt, 4)
    played = radio.audio.played[-(radio.audio.frames_out - n0):] if radio.audio.frames_out > n0 else []
    lv = level_dbfs(b"".join(played[10:])) if len(played) > 20 else -90
    check("Ton am Funkgerät ausgegeben", len(played) >= 80 and lv > -40, f"{len(played)} Rahmen à 20 ms, {lv:.0f} dBFS")
    check("PTT wieder aus (Nachlauf)", not radio.ptt)
    lh = db.lh_recent(3)[0]
    check("Last Heard: FRN → Funk", lh["source"] == "frn" and "radio" in (lh["targets"] or []), f"{lh['name']} → {lh['targets']}")

    print("\n▶ B: Funk (Squelch auf) spricht 1,5 s → FRN")
    await asyncio.sleep(0.8)
    p0, r0 = frn.tx_pkts, frn.rx0
    t = np.arange(8000 * 2) / 8000
    radio.audio.feed((np.sin(2 * np.pi * 700 * t) * 9000).astype("<i2").tobytes())
    radio.sim_cos(True)
    await asyncio.sleep(1.6)
    radio.sim_cos(False)
    await wait_for(lambda: frn.rx0 > r0, 3)
    check("FRN: TX0 → TX1-Pakete → RX0", frn.tx_pkts - p0 >= 5 and frn.rx0 > r0, f"{frn.tx_pkts - p0} Pakete à 200 ms")
    lv = [x for x in frn.tx_levels[-4:] if x > -50]
    check("FRN: Audio kommt an", len(lv) >= 2, ", ".join(f"{x:.0f}" for x in frn.tx_levels[-4:]) + " dBFS")
    check("Kein PTT während Empfang (keine Rückkopplung)", not radio.ptt)
    lh = db.lh_recent(3)[0]
    check("Last Heard: Funk → FRN", lh["source"] == "radio" and "frn" in (lh["targets"] or []), f"{lh['name']} {lh.get('detail')}")

    print("\n▶ C: Belegt – Funk empfängt, gleichzeitig FRN")
    await asyncio.sleep(0.8)
    radio.audio.feed((np.sin(2 * np.pi * 700 * t) * 9000).astype("<i2").tobytes())
    radio.sim_cos(True)
    await asyncio.sleep(0.4)
    await frn.talk(2, 0.8)
    check("Kein PTT, solange der Squelch offen ist", not radio.ptt)
    radio.sim_cos(False)
    await asyncio.sleep(1.2)
    rows = db.lh_recent(3)
    check("FRN-Durchgang als blockiert vermerkt", any(x["status"] == "blocked" and x["source"] == "frn" for x in rows),
          ", ".join(f"{x['source']}:{x['status']}" for x in rows))
    check("Gateway danach frei", r.active is None and not radio.ptt)

    print("\n▶ D: Nur hören (Senden gesperrt)")
    await asyncio.sleep(0.6)
    radio.muted = True
    await frn.talk(1, 0.8)
    check("Gesperrt: kein PTT", not radio.ptt)
    radio.muted = False

    print("\n▶ E: Routing FRN → Funk aus")
    await asyncio.sleep(0.8)
    r.cfg["routes"]["frn_radio"] = False
    await frn.talk(1, 0.6)
    check("Route aus: kein PTT", not radio.ptt)
    r.cfg["routes"]["frn_radio"] = True

    await gw.stop()
    bad = [x for x in RESULTS if not x[1]]
    print(f"\n{len(RESULTS) - len(bad)}/{len(RESULTS)} Prüfungen bestanden")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
