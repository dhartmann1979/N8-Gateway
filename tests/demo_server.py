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



class DemoWifi:
    """📶 WLAN-Verwaltung für die Demo: Orange Pi Zero mit XR819, verbunden, zwei gespeicherte Netze."""
    def __init__(self) -> None:
        self.cur = "N8schicht-Funk"
        self.saved = [{"ssid": "N8schicht-Funk", "security": "wpa"}, {"ssid": "Werkstatt", "security": "wpa"},
                      {"ssid": "Handy-Hotspot", "security": "sae", "auto": False}]
        self.apply = None
        self.last = None
        self.ip = {"mode": "dhcp"}

    def status(self) -> dict:
        now = time.time()
        if self.apply and now - self.apply["t0"] > 6:
            ok = self.apply.get("password") != "falsch123"
            if ok and self.apply["kind"] == "connect":
                self.cur = self.apply["target"]
            self.last = {"ok": ok, "rolled_back": not ok, "time": now, "desc": self.apply["desc"], "kind": self.apply["kind"],
                         "target": self.apply["target"], "reason_code": None if ok else "other", "back": not ok, "ssid": self.cur,
                         "ipv4": ["192.168.178.57/24"],
                         "message": f"{self.apply['desc']}: verbunden – IP 192.168.178.57" if ok else
                         f"{self.apply['desc']}: keine Verbindung (kein Netz verbunden) – alte Einstellung wiederhergestellt, wieder verbunden mit „{self.cur}“"}
            self.apply = None
        ap = None
        if self.apply:
            el = now - self.apply["t0"]
            ap = {"phase": "schreibe" if el < 1 else "verbinde" if el < 3 else "prüfe", "desc": self.apply["desc"],
                  "kind": self.apply["kind"], "target": self.apply["target"]}
        return {"ok": True, "backend": "ifupdown", "iface": "wlan0", "present": True, "ifaces": ["wlan0"], "rfkill": False,
                "lan": [{"iface": "eth0", "up": True, "ipv4": ["192.168.178.40/24"]}], "uplink": "wlan0", "router": "192.168.178.1",
                "dietpi_disabled": False, "apply": ap, "last": self.last, "wpa_state": "COMPLETED", "wpa_running": True,
                "networks": [{"ssid": n["ssid"], "priority": len(self.saved) - i, "security": n["security"], "hidden": False,
                              "current": n["ssid"] == self.cur, "disabled": not n.get("auto", True)} for i, n in enumerate(self.saved)],
                "country": "DE", "ip": {**self.ip, "configured": True}, "ssid": self.cur, "config_file": "/etc/wpa_supplicant/wpa_supplicant.conf",
                "connected": True, "ipv4": ["192.168.178.57/24"], "bssid": "c8:0e:14:5a:21:7f", "freq": 2437, "channel": 6, "band": "2,4 GHz",
                "dbm": -54, "pct": 92, "rate": "65.0 MBit/s", "mac": "12:42:7a:9b:0c:11", "state": "connected",
                "xr819": {"chip": "xr819", "driver_loaded": True, "driver_origin": "dkms", "driver_version": "2026.11.n8.3", "n8_package": "2026.11.n8.3",
                          "dkms": "n8-xradio/2026.11.n8.3, 7.1.4-current-sunxi, armv7l: installed", "firmware_missing": "", "interface": "wlan0",
                          "mac": "12:42:7a:9b:0c:11", "power_save": "0", "uplink": True, "watch": True, "fatal_errors": 0,
                          "last_reload": "2026-12-04 21:14:03 Treiber neu geladen, wlan0 ist wieder da",
                          "log": ["2026-12-04 21:13:58 Treiber xradio_wlan wird neu geladen (Router 192.168.178.1 antwortet seit 3 Runden nicht über wlan0)",
                                  "2026-12-04 21:14:03 Treiber neu geladen, wlan0 ist wieder da"]}}

    async def call(self, cmd: str, data: dict | None = None, timeout: float = 90) -> dict:
        data = data or {}
        if cmd == "status":
            return self.status()
        if cmd == "scan":
            await asyncio.sleep(1.2)
            from n8gateway.wifi import merge_scan
            bss = [("N8schicht-Funk", -54, 2437, "wpa2"), ("N8schicht-Funk", -71, 5180, "wpa2"), ("Werkstatt", -67, 2462, "wpa2/wpa3"),
                   ("FRITZ!Box 7590 XY", -73, 2412, "wpa2"), ("Nachbar 5G", -81, 5500, "wpa3"), ("Café Gast", -84, 2437, "open"),
                   ("Firma-802.1X", -77, 2412, "enterprise"), ("", -88, 2412, "wpa2")]
            nets, hidden = merge_scan([{"ssid": s, "dbm": d, "freq": f, "security": c, "bssid": f"aa:bb:cc:00:00:{i:02x}"} for i, (s, d, f, c) in enumerate(bss)],
                                      [n["ssid"] for n in self.saved], self.cur)
            return {"ok": True, "iface": "wlan0", "networks": nets, "hidden": hidden, "time": time.time()}
        if self.apply:
            return {"ok": False, "message": "Es läuft schon eine WLAN-Änderung – bitte kurz warten"}
        if cmd == "connect":
            if not any(n["ssid"] == data["ssid"] for n in self.saved):
                self.saved.insert(0, {"ssid": data["ssid"], "security": data.get("security", "wpa")})
            self.apply = {"t0": time.time(), "kind": "connect", "target": data["ssid"], "desc": f"Verbinden mit „{data['ssid']}“", "password": data.get("password")}
        elif cmd == "save":
            old = next((n for n in self.saved if n["ssid"] == data.get("old_ssid", data["ssid"])), None)
            if old:
                old.update({"ssid": data["ssid"], "security": data.get("security", "wpa"), "auto": data.get("auto", True)})
            else:
                self.saved.append({"ssid": data["ssid"], "security": data.get("security", "wpa"), "auto": data.get("auto", True)})
            return {"ok": True, "message": f"Profil „{data['ssid']}“ gespeichert: übernommen"}
        elif cmd == "forget":
            self.saved = [n for n in self.saved if n["ssid"] != data["ssid"]]
            return {"ok": True, "message": f"„{data['ssid']}“ löschen: übernommen"}
        elif cmd == "priority":
            by = {n["ssid"]: n for n in self.saved}
            self.saved = [by[s] for s in data["order"] if s in by]
            return {"ok": True, "message": "Reihenfolge der Netze: übernommen"}
        elif cmd == "ip":
            self.ip = data
            self.apply = {"t0": time.time(), "kind": "ip", "target": self.cur, "desc": "IP-Adresse"}
        elif cmd == "country":
            return {"ok": True, "message": f"Ländercode {data['country']}: übernommen"}
        return {"ok": True, "started": True, "message": "Wird angewandt – Verbindung wird geprüft, bei Fehler geht es automatisch zurück"}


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
        "fix_perms": True, "certs": True, "wifi": True, "check_perms": True, "units": [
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
    gw.system.wifi = DemoWifi().call      # 📶 WLAN ohne Hardware (Screenshots, Oberflächentests)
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
