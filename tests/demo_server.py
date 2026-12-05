#!/usr/bin/env python3
"""Demo: Fake-FRN-Server, simuliertes Funkgerät mit SA818 und Display + echtes Dashboard (Screenshots, Oberflächentests).

  python3 tests/demo_server.py [--port 8098]

Superadmin der Demo: demo / demo12345
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import sim_e2e as sim  # noqa: E402
import uvicorn  # noqa: E402

from n8gateway.app import SERVICES, Gateway  # noqa: E402
from n8gateway.db import Database  # noqa: E402
from n8gateway.web.server import create_app  # noqa: E402

FRN_ROOM = [
    "<S>0</S><M>0</M><NN>Germany</NN><CT>Minden - JO42</CT><BC>PC Only</BC><CL>2</CL><ON>DL1ABC, Hans</ON><ID>11</ID><DS></DS>",
    "<S>0</S><M>0</M><NN>Germany</NN><CT>Bielefeld - JO42</CT><BC>446.03125FM CTC88.5</BC><CL>1</CL><ON>DO7MKS, Markus</ON><ID>14</ID><DS></DS>",
    "<S>0</S><M>0</M><NN>Germany</NN><CT>Hannover - JO42</CT><BC>PC Only</BC><CL>2</CL><ON>DB4NN, Nina</ON><ID>15</ID><DS></DS>",
    "<S>0</S><M>1</M><NN>Austria</NN><CT>Wien - JN88</CT><BC>PC Only</BC><CL>2</CL><ON>OE3XYZ, Franz</ON><ID>16</ID><DS></DS>",
    "<S>0</S><M>0</M><NN>Germany</NN><CT>Minden - JO42</CT><BC>446.00625FM CTC88.5</BC><CL>1</CL><ON>N8GATE, N8 Gateway</ON><ID>12</ID><DS></DS>",
]


async def main(port: int) -> None:
    from aiohttp import web
    sim.load_speech(os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio"))
    frn = sim.FakeFRN()
    frn.CLIENTS = FRN_ROOM
    sm = sim.FakeSysman()
    await asyncio.start_server(sm.handle, "127.0.0.1", 20025)
    await asyncio.start_server(frn.handle, "127.0.0.1", sim.FRN_PORT)
    app = web.Application()
    sim.add_fake_web(app)
    r = web.AppRunner(app)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", sim.WEB_PORT).start()

    ddir = os.environ.get("N8G_DEMO_DIR") or tempfile.mkdtemp()
    db = Database(os.path.join(ddir, "gateway.db"))
    db.save_section("general", {"title": "N8 Gateway", "server_name": "gateway.die-n8schicht.de", "hang_time_ms": 400,
                                "setup_done": os.environ.get("N8G_DEMO_SETUP") != "1"})
    db.save_section("frn", {"server": "127.0.0.1", "port": sim.FRN_PORT, "email": "n8gate@die-n8schicht.de", "password": "x",
                            "callsign": "N8GATE", "op_name": "N8 Gateway Minden", "net": "Krabbelgruppe",
                            "sysman_server": "127.0.0.1", "sysman_port": 20025})
    from n8gateway.radio import control
    class DemoLine:                                              # Status-LEDs ohne echte GPIO-Hardware
        def __init__(self, *a, **k): pass
        def set(self, on): pass
        def close(self): pass
    control.GpioLine = DemoLine
    pre = control.board_preset("opi-zero")                       # VoltNode-Belegung inkl. Status-LEDs
    db.save_section("radio", {**pre["radio"], "simulate": True, "rx_name": "Funk"})
    db.save_section("leds", pre["leds"])
    FW = "SA868S_V1.0" if os.environ.get("N8G_DEMO_SA868S") == "1" else "SA818_V4.2"
    db.save_section("sa818", {"enabled": True, "band": "70cm", "model": "SA818-U", "op": "free", "channel": 1, "port": "/dev/ttyS1",
                              "tx_tone_type": "ctcss", "tx_tone": "88.5", "rx_tone_type": "ctcss", "rx_tone": "88.5",
                              "firmware": FW, "antenna_ack": os.environ.get("N8G_DEMO_ANT") != "1"})
    db.save_section("display", {"enabled": True, "driver": "ssd1306", "bus": "i2c", "width": 128, "height": 64})
    db.set_user("demo", "demo12345", "superadmin")
    gw = Gateway(db)
    await gw.start()
    radio = gw.router.ports["radio"]
    # SA818 ohne Hardware: so, als hätte der Start das Modul gefunden und geprüft
    radio.sa_state.update(ok=True, version=FW, family=("sa868s" if FW.startswith("SA868S") else "sa818"),
                          message="Gruppe stimmt (446.00625 MHz, CTCSS 88.5), Lautstärke 6, Filter"
                          + (", Leistung niedrig (lizenzfrei fest)" if FW.startswith("SA868S") else ""),
                          changed=False, at=time.time(), rssi=34,
                          log=["» AT+DMOCONNECT", "« +DMOCONNECT:0", "» AT+VERSION", f"« +VERSION:{FW}",
                               "» AT+DMOREADGROUP", "« +DMOREADGROUP:0,446.0062,446.0062,0008,4,0008", "» AT+DMOSETVOLUME=6", "« +DMOSETVOLUME:0"])
    radio.update_smeter()                                        # S-Meter aus RSSI 34 (Vorgabe-Umrechnung)
    if os.environ.get("N8G_DEMO_SMETER"):                        # Screenshot S-Meter: Empfang mit S7-Signal
        radio.sa_state["rssi"] = int(os.environ["N8G_DEMO_SMETER"])
        radio.update_smeter()
    # Display ohne Hardware: Vorschau läuft, Status wie mit angeschlossenem OLED
    gw.display.state, gw.display.frames = "läuft", 4711
    sim.FakeWeb.version = "0.2.0"
    gw.updater.raw_url = lambda path: f"http://127.0.0.1:{sim.WEB_PORT}/raw/{path}"
    await gw.updater.check()
    open(os.path.join(ddir, "system.json"), "w").write(json.dumps({"sudo": True, "systemctl": "/usr/bin/systemctl", "reboot": True,
        "fix_perms": True, "certs": True, "check_perms": True, "units": [
            {"unit": "n8gateway.service", "label": "N8 Gateway", "actions": ["start", "stop", "restart", "enable", "disable"]},
            {"unit": "n8gateway-update.path", "label": "Update-Auslöser („Update jetzt“)", "actions": ["start", "stop", "restart", "enable", "disable"]},
            {"unit": "n8gateway-update.service", "label": "Update-Dienst", "actions": ["start"], "hidden": True}]}))
    _units = {"n8gateway.service": ["active", "enabled"], "n8gateway-update.path": ["active", "enabled"], "n8gateway-update.service": ["inactive", "static"]}

    async def _fake_run(*cmd, timeout=60):  # noqa: ANN002, ANN003, ANN202
        if len(cmd) >= 3 and cmd[-2] in ("is-active", "is-enabled"):
            st = _units.get(cmd[-1], ["inactive", "disabled"])
            return 0, st[0] if cmd[-2] == "is-active" else st[1]
        if cmd and cmd[0] == "sudo":
            act, unit = cmd[-2], cmd[-1]
            if unit in _units:
                _units[unit][0] = {"start": "active", "restart": "active", "stop": "inactive"}.get(act, _units[unit][0])
                _units[unit][1] = {"enable": "enabled", "disable": "disabled"}.get(act, _units[unit][1])
            return 0, ""
        return 1, ""
    gw.system._run = _fake_run
    from n8gateway.n8_crash import CrashWatch
    gw.crash = CrashWatch(ddir, app="N8 Gateway", unit="n8gateway.service", services=SERVICES)
    gw.crash.install()
    open(os.path.join(ddir, "crashwatch.json"), "w").write(json.dumps({"version": 1, "time": time.time(), "units": [
        {"unit": "n8gateway.service", "label": "N8 Gateway", "restart": "always"}]}))
    server = uvicorn.Server(uvicorn.Config(create_app(gw), host="127.0.0.1", port=port, log_level="warning"))

    def speech(sec: float) -> bytes:
        if sim.SPEECH is not None:
            i = random.randint(0, max(0, sim.SPEECH.size - int(8000 * sec)))
            return sim.SPEECH[i:i + int(8000 * sec)].tobytes()
        t = np.arange(int(8000 * sec)) / 8000
        return (np.sin(2 * np.pi * 600 * t) * 7000 * (0.6 + 0.4 * np.sin(2 * np.pi * 3 * t))).astype("<i2").tobytes()

    async def radio_talk(sec: float) -> None:
        radio.audio.feed(speech(sec + 0.3))
        radio.sim_cos(True)
        await asyncio.sleep(sec)
        radio.sim_cos(False)

    async def scenario() -> None:
        await asyncio.sleep(3)
        while True:
            await frn.talk(1, 3.0); await asyncio.sleep(2.5)
            await radio_talk(2.6); await asyncio.sleep(2.5)
            await frn.talk(3, 2.2); await asyncio.sleep(2.5)
            await radio_talk(2.0); await asyncio.sleep(random.uniform(2, 4))
    asyncio.create_task(scenario())
    await server.serve()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8098)
    asyncio.run(main(ap.parse_args().port))
