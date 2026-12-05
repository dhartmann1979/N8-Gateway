"""Webschnittstelle der Gateway-Teile: Funkgerät & Interface, SA818-Funkmodul, Display, DB-Crypt und Ersteinrichtung.

Alles unter /api/admin/… braucht eine Anmeldung. Senden (PTT-Test, Kennung, SA818 programmieren) geht nur mit
bestätigter Antennen-Warnung – „Nie ohne Antenne senden!“ (Endstufe des Moduls kann sonst sterben).
"""
from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path

from fastapi import Body, Depends, FastAPI, HTTPException, Request
from fastapi.responses import Response

from .. import n8_dbcrypt
from ..db import DB_NAME, DBCRYPT_APP, DEFAULTS
from ..display import charlcd, profiles, render
from ..display.fbdev import list_fbs
from ..display.service import detect_i2c
from ..radio import audio_io, control, sa818

ANTENNA_TEXT = ("Nie ohne Antenne senden! Ein SA818/SA868 oder Funkgerät ohne Antenne oder Dummy-Load "
                "kann beim Senden in Sekunden die Endstufe zerstören.")


def _antenna(data: dict, cfg: dict) -> None:
    """Sendevorgänge aus dem Webinterface nur, wenn die Warntafel bestätigt ist (einmalig gespeichert oder pro Klick)."""
    if data.get("antenna") is True or (cfg.get("sa818") or {}).get("antenna_ack"):
        return
    raise HTTPException(428, "⚠️ " + ANTENNA_TEXT + " Bitte zuerst bestätigen, dass eine Antenne angeschlossen ist.")


def sa818_meta() -> dict:
    return {"channel_lists": {b: {"id": v["id"], "title": v["title"], "model": v["model"], "channels": v["channels"]}
                              for b, v in sa818.CHANNEL_LISTS.items()},
            "afu_ranges": sa818.AFU_RANGES, "ctcss": [c for c in sa818.CTCSS if c], "dcs": list(sa818.DCS_CODES),
            "models": {k: list(v) for k, v in sa818.MODELS.items()}, "band_of": sa818.BAND_OF, "antenna_text": ANTENNA_TEXT}


def display_meta() -> dict:
    return {"drivers": {k: {"title": v["title"], "bus": list(v["bus"]), "mode": v["mode"], "sizes": [list(s) for s in v["sizes"]]}
                        for k, v in render.DRIVERS.items()},
            "styles": {k: v.get("title", k) for k, v in render.STYLES.items()}, "fonts": render.FONT_TITLES,
            "layouts": render.LAYOUTS, "idle": render.IDLE, "mono_colors": list(render.MONO_COLORS),
            "profiles": profiles.PROFILES, "profile_groups": profiles.GROUPS,
            "lcd_colors": {k: v[0] for k, v in charlcd.COLORS.items()}}


def register(app: FastAPI, gw, require_admin, require_human) -> None:  # noqa: ANN001, C901
    db = gw.db
    data_dir = Path(os.path.dirname(os.path.abspath(db.path)))

    def radio():  # noqa: ANN202
        p = gw.router.ports.get("radio")
        if p is None:
            raise HTTPException(503, "Funkseite ist nicht gestartet")
        return p

    def require_super(request: Request) -> str:
        u = require_admin(request)
        if db.user_role(u) != "superadmin":
            raise HTTPException(403, "Nur für Superadmins")
        return u

    def restart_soon(reason: str) -> None:
        async def _go() -> None:
            await asyncio.sleep(0.8)
            if await gw.system.sudo_ok():
                ok, _ = await gw.system.unit_action("n8gateway.service", "restart")
                if ok:
                    return
            from ..n8_crash import mark_planned
            mark_planned(str(data_dir), "n8gateway.service", reason)
            os._exit(3)
        asyncio.create_task(_go())

    # ------------------------------------------------------------ 📻 Funkgerät & Interface
    @app.get("/api/admin/radio/devices")
    async def radio_devices(_: str = Depends(require_admin)) -> dict:
        def collect() -> dict:
            return {"audio": audio_io.list_devices(), "serial": control.list_serial(), "cm108": control.list_cm108(),
                    "gpiochips": control.list_gpiochips(), **control.boards_info()}
        return await asyncio.to_thread(collect)

    @app.post("/api/admin/radio/ptt-test")
    async def radio_ptt_test(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        _antenna(data, gw.cfg)
        p = radio()
        secs = max(0.5, min(10.0, float(data.get("seconds", 2) or 2)))
        try:
            p.test_ptt(secs, float(data.get("hz", 1000) or 1000))
        except RuntimeError as e:
            raise HTTPException(409, str(e)) from None
        gw.router.event("info", f"Funk: PTT-Test {secs:.1f} s von {user}")
        return {"ok": True, "seconds": secs}

    @app.post("/api/admin/radio/ident")
    async def radio_ident(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        _antenna(data, gw.cfg)
        p = radio()
        if p.tx_state != "idle" or p.cos:
            raise HTTPException(409, "Gateway ist gerade belegt")
        p.send_ident()
        return {"ok": True}

    @app.post("/api/admin/radio/mute")
    async def radio_mute(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        p = radio()
        p.muted = bool(data.get("on"))
        if p.muted and p.ptt:
            p.set_ptt(False)
        gw.router.event("info", f"Funk: Senden {'gesperrt (nur hören)' if p.muted else 'wieder frei'} – {user}")
        gw.router.notify()
        return {"ok": True, "muted": p.muted}

    @app.post("/api/admin/radio/sim-cos")
    async def radio_sim_cos(data: dict = Body(...), _: str = Depends(require_admin)) -> dict:
        p = radio()
        if not isinstance(p.ctl, control.Simulated):
            raise HTTPException(400, "Nur im Vorführmodus (Funk → Simulieren)")
        p.sim_cos(bool(data.get("on")))
        return {"ok": True}

    # ------------------------------------------------------------ 📡 SA818-Funkmodul
    @app.get("/api/admin/sa818")
    async def sa818_get(_: str = Depends(require_admin)) -> dict:
        p = gw.router.ports.get("radio")
        c = db.load_config()["sa818"]
        st = getattr(p, "sa_state", None) or {}
        if st.get("version") and st["version"] != c.get("firmware"):       # beim Start gelesene Firmware merken
            db.save_section("sa818", {"firmware": st["version"]})
            c["firmware"] = gw.cfg["sa818"]["firmware"] = st["version"]
        caps = sa818.capabilities(st.get("version") or c.get("firmware") or "")
        try:
            cmd, err = sa818.group_command(c, caps), ""
        except sa818.Sa818Error as e:
            cmd, err = "", str(e)
        return {**sa818_meta(), "state": getattr(p, "sa_state", None), "effective": sa818.effective(c), "command": cmd,
                "caps": caps, "filter": sa818.filter_command(c, caps), "error": err, "band": sa818.band_of(c),
                "frn_band": __import__("n8gateway.radio.port", fromlist=["band_string"]).band_string(gw.cfg["radio"], c)}

    @app.post("/api/admin/sa818/check")
    async def sa818_check(data: dict = Body(...), _: str = Depends(require_admin)) -> dict:
        """Ungespeicherte Einstellungen prüfen (Frequenz im Band, Töne) – für die Live-Anzeige auf der Seite."""
        c = {**db.load_config()["sa818"], **{k: v for k, v in (data or {}).items() if k in DEFAULTS["sa818"]}}
        st = getattr(gw.router.ports.get("radio"), "sa_state", None) or {}
        caps = sa818.capabilities(st.get("version") or c.get("firmware") or "")
        try:
            return {"ok": True, "command": sa818.group_command(c, caps), "filter": sa818.filter_command(c, caps),
                    "effective": sa818.effective(c), "family": caps["family"]}
        except (sa818.Sa818Error, ValueError, KeyError) as e:
            return {"ok": False, "error": str(e)}

    @app.post("/api/admin/sa818/scan")
    async def sa818_scan(user: str = Depends(require_admin)) -> dict:
        """Alle seriellen Schnittstellen nach dem Modul absuchen und die Firmware lesen."""
        r = gw.cfg["radio"]
        busy = {r.get("serial_port")} if "serial" in (r.get("ptt_mode"), r.get("cos_mode")) else set()
        ports = [d["path"] for d in control.list_serial()]
        found = await asyncio.to_thread(sa818.scan, ports, busy)
        hit = next((f for f in found if f.get("found")), None)
        if hit:
            gw.router.event("info", f"SA818 gefunden an {hit['port']} ({hit['baud']} Baud), Firmware {hit.get('version') or '?'} – {user}")
            db.save_section("sa818", {"firmware": hit.get("version") or ""})
        return {"ok": bool(hit), "ports": found, "found": hit}

    @app.post("/api/admin/sa818/program")
    async def sa818_program(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        """Einstellungen ins Modul schreiben (force) oder nur prüfen – wie bei jedem Start."""
        p = radio()
        if not p.sa.get("enabled"):
            raise HTTPException(400, "SA818-Steuerung ist ausgeschaltet")
        if p.ptt or p.tx_state != "idle":
            raise HTTPException(409, "Gateway sendet gerade")
        p.sa.update(db.load_config()["sa818"])
        st = await p.program_sa818(force=bool(data.get("force")))
        if st.get("version"):
            db.save_section("sa818", {"firmware": st["version"]})
            p.sa["firmware"] = st["version"]
        gw.router.event("info", f"SA818 {'programmiert' if data.get('force') else 'geprüft'} von {user}")
        return st

    @app.post("/api/admin/sa818/listen")
    async def sa818_listen(user: str = Depends(require_admin)) -> dict:
        """SA868S: Kanäle der Liste (lizenzfrei) bzw. die AFU-Frequenz mit „S+“ abhören – belegt oder frei. Sendet nicht."""
        p = radio()
        if not p.sa.get("enabled"):
            raise HTTPException(400, "SA818-Steuerung ist ausgeschaltet")
        if p.ptt or p.tx_state != "idle":
            raise HTTPException(409, "Gateway sendet gerade")
        c = db.load_config()["sa818"]
        dev = sa818.Sa818(c.get("port", "/dev/ttyS1"), int(c.get("baud", 9600)))
        p.sa_busy = True
        try:
            r = await asyncio.wait_for(asyncio.to_thread(dev.channel_scan, c), 60)
        except (sa818.Sa818Error, asyncio.TimeoutError) as e:
            return {"ok": False, "error": str(e) or "keine Antwort (Zeitüberschreitung)", "log": dev.log}
        finally:
            p.sa_busy = False
            await asyncio.to_thread(dev.close)
        busy = [str(x["channel"]) for x in r["results"] if x["busy"]]
        gw.router.event("info", f"SA868S Kanäle abgehört von {user}: " + (("belegt " + ", ".join(busy)) if busy else "alles frei"))
        return {**r, "log": dev.log}

    @app.post("/api/admin/sa818/smeter-zero")
    async def sa818_smeter_zero(user: str = Depends(require_admin)) -> dict:
        """S-Meter-Nullpunkt: der jetzige RSSI-Wert (Kanal ohne Signal) wird zu S0."""
        p = radio()
        rssi = (getattr(p, "sa_state", None) or {}).get("rssi")
        if rssi is None:
            raise HTTPException(409, "Noch kein RSSI-Wert vom Modul – „Signalstärke (RSSI) anzeigen“ einschalten und kurz warten")
        if p.cos:
            raise HTTPException(409, "Squelch ist offen – den Nullpunkt nur ohne Signal setzen")
        slope = float(p.sa.get("rssi_dbm_slope", sa818.RSSI_DBM_SLOPE) or sa818.RSSI_DBM_SLOPE)
        off = sa818.zero_offset(int(rssi), slope)
        db.save_section("sa818", {"rssi_dbm_offset": off})
        p.sa["rssi_dbm_offset"] = gw.cfg["sa818"]["rssi_dbm_offset"] = off
        p.update_smeter()
        gw.router.event("info", f"S-Meter-Nullpunkt gesetzt (RSSI {rssi} = S0, Nullpunkt {off} dBm) von {user}")
        return {"ok": True, "rssi": rssi, "rssi_dbm_offset": off, "smeter": p.sa_state.get("smeter")}

    @app.post("/api/admin/sa818/antenna")
    async def sa818_antenna(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        on = bool(data.get("ack"))
        db.save_section("sa818", {"antenna_ack": on})
        gw.cfg["sa818"]["antenna_ack"] = on
        gw.router.event("info", f"Antennen-Warnung {'bestätigt' if on else 'zurückgesetzt'} von {user}")
        return {"ok": True, "antenna_ack": on}

    # ------------------------------------------------------------ 🖥️ Display
    @app.get("/api/admin/display")
    async def display_get(_: str = Depends(require_admin)) -> dict:
        return {**display_meta(), "info": gw.display.info(), "profile": profiles.find(gw.cfg["display"])}

    @app.post("/api/admin/display/preview")
    async def display_preview(data: dict = Body(...), _: str = Depends(require_admin)) -> Response:
        opt = {k: v for k, v in (data.get("options") or {}).items() if k in DEFAULTS["display"] or k == "_scene"}
        scale = max(1, min(4, int(data.get("scale", 2) or 2)))
        png = await asyncio.to_thread(gw.display.image, opt, scale)
        return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.get("/api/display.png")
    async def display_public(request: Request, scale: int = 2) -> Response:
        """Abbild des Gerätedisplays für die Live-Ansicht – ohne IP-Adresse für nicht angemeldete Besucher."""
        logged_in = bool(db.session_user(request.cookies.get("n8g_session")))
        opt = {} if logged_in else {"show_ip": False}
        png = await asyncio.to_thread(gw.display.image, opt, max(1, min(4, int(scale or 2))))
        return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.post("/api/admin/display/detect")
    async def display_detect(data: dict = Body(...), _: str = Depends(require_admin)) -> dict:
        port = int(data.get("i2c_port", gw.cfg["display"].get("i2c_port", 1)) or 1)
        found = await asyncio.to_thread(detect_i2c, port)
        spi = sorted(p.name for p in Path("/dev").glob("spidev*"))
        i2c = sorted(p.name for p in Path("/dev").glob("i2c-*"))
        kinds = {a: "OLED" if a in ("0x3c", "0x3d") else "Zeichen-LCD (PCF8574)" for a in found}
        return {"ok": bool(found), "i2c_port": port, "addresses": found, "kinds": kinds, "spi": spi, "i2c": i2c,
                "fb": await asyncio.to_thread(list_fbs)}

    @app.post("/api/admin/display/restart")
    async def display_restart(user: str = Depends(require_admin)) -> dict:
        gw.cfg["display"] = db.load_config()["display"]
        await gw.display.start()
        gw.router.event("info", f"Display neu gestartet von {user}")
        return {"ok": True, "info": gw.display.info()}

    # ------------------------------------------------------------ 💡 Status-LEDs & Platinen-Vorbelegung
    @app.get("/api/admin/leds")
    async def leds_info(_: str = Depends(require_admin)) -> dict:
        return {**gw.leds.info(), **control.boards_info()}

    @app.post("/api/admin/leds/test")
    async def leds_test(data: dict = Body(...), _: str = Depends(require_admin)) -> dict:
        slot = int(data.get("slot", 0) or 0)
        if not 1 <= slot <= 8:
            raise HTTPException(400, "LED 1–8")
        hw = gw.leds.test(slot, 3.0)
        return {"ok": True, "hw": hw}

    @app.post("/api/admin/board-preset")
    async def board_preset(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        board = str(data.get("board") or "auto")
        pre = control.board_preset(board)
        if not pre:
            raise HTTPException(404, "Für diese Platine gibt es keine Vorbelegung – Leitungen bitte von Hand eintragen")
        for section in ("radio", "sa818", "display", "leds"):
            if pre.get(section):
                db.save_section(section, pre[section])
        new = db.load_config()
        gw.cfg["leds"] = new["leds"]
        await gw.leds.start()
        gw.router.event("info", f"Belegung „{pre['title']}“ übernommen von {user}")
        return {"ok": True, "title": pre["title"], "restart_required": True,
                "radio": {k: new["radio"][k] for k in pre["radio"]}, "sa818": {k: new["sa818"][k] for k in pre.get("sa818", {})}}

    # ------------------------------------------------------------ 🔐 N8 DB-Crypt (wie adn-frn-server, SQLCipher)
    def _dbc_status() -> dict:
        st = n8_dbcrypt.status(data_dir, DB_NAME)
        try:
            until = float(db.meta_get("dbcrypt.banner_until") or 0)
        except ValueError:
            until = 0.0
        st["banner"] = bool(not st["encrypted"] and not st["pending"] and time.time() >= until)
        st["banner_until"] = until
        st["db_size"] = sum(p.stat().st_size for p in data_dir.glob(DB_NAME + "*") if p.exists())
        return st

    @app.get("/api/admin/dbcrypt")
    async def dbcrypt_status(_: str = Depends(require_admin)) -> dict:
        return await asyncio.to_thread(_dbc_status)

    @app.post("/api/admin/dbcrypt/salt")
    async def dbcrypt_salt(request: Request) -> dict:
        require_super(request)
        return {"salt": n8_dbcrypt.new_salt()}           # nur einmal im Assistenten gezeigt, nirgends gespeichert

    @app.post("/api/admin/dbcrypt/check")
    async def dbcrypt_check(request: Request, data: dict = Body(...)) -> dict:
        require_super(request)
        try:
            salt = n8_dbcrypt.check_salt(str(data.get("salt") or ""))
        except n8_dbcrypt.CryptError as e:
            raise HTTPException(400, str(e)) from None
        key = await asyncio.to_thread(n8_dbcrypt.derive, salt, DBCRYPT_APP)
        return {"ok": True, "kind": n8_dbcrypt.kind_of(salt), "salt": salt, "fingerprint": n8_dbcrypt.fingerprint(key)}

    @app.post("/api/admin/dbcrypt/start")
    async def dbcrypt_start(request: Request, data: dict = Body(...)) -> dict:
        u = require_super(request)
        salt, again = str(data.get("salt") or ""), str(data.get("confirm") or "")
        if n8_dbcrypt.normalize(salt) != n8_dbcrypt.normalize(again):
            raise HTTPException(400, "Das erneut eingegebene Salt stimmt nicht – bitte mit der Notiz vergleichen.")
        try:
            job = await asyncio.to_thread(n8_dbcrypt.prepare, data_dir, salt, DBCRYPT_APP, u)
        except n8_dbcrypt.CryptError as e:
            raise HTTPException(400, str(e)) from None
        gw.router.event("info", f"DB-Crypt: {'Verschlüsseln' if job['mode'] == 'encrypt' else 'Schlüsselwechsel'} gestartet von {u} "
                                f"(Fingerabdruck {job['fingerprint']}) – Dienst startet neu")
        restart_soon("Datenbank verschlüsseln" if job["mode"] == "encrypt" else "Datenbank-Schlüssel wechseln")
        return {"ok": True, **job}

    @app.post("/api/admin/dbcrypt/later")
    async def dbcrypt_later(user: str = Depends(require_admin)) -> dict:
        db.meta_set("dbcrypt.banner_until", str(time.time() + 7 * 86400))
        return {"ok": True}

    # ------------------------------------------------------------ 🧭 Ersteinrichtung (nach dem Shell-Installer)
    @app.get("/api/admin/setup")
    async def setup_get(_: str = Depends(require_admin)) -> dict:
        c = db.load_config()
        return {"setup_done": bool(c["general"].get("setup_done")), "sa818": c["sa818"], "radio": c["radio"],
                "frn": {k: c["frn"].get(k) for k in ("callsign", "op_name", "city", "country", "server", "port", "net", "email")},
                "display": {k: c["display"].get(k) for k in ("enabled", "driver", "bus", "width", "height")},
                **sa818_meta(), "board": control.detect_board(),
                "presets": {k: v["title"] for k, v in control.BOARD_PRESETS.items()}}

    @app.post("/api/admin/setup")
    async def setup_save(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        from .server import _coerce
        sa = data.get("sa818") or {}
        if sa.get("enabled") and not sa.get("antenna_ack"):
            raise HTTPException(428, "⚠️ " + ANTENNA_TEXT + " Bitte die Warntafel bestätigen.")
        if sa:
            band = sa.get("band") if sa.get("band") in sa818.CHANNEL_LISTS else "70cm"
            sa["band"] = band
            sa.setdefault("model", sa818.CHANNEL_LISTS[band]["model"])
            if sa.get("op") not in ("free", "afu"):
                sa["op"] = "free"
            try:
                sa818.group_command({**DEFAULTS["sa818"], **sa})
            except sa818.Sa818Error as e:
                raise HTTPException(400, str(e)) from None
        for sec in ("sa818", "radio", "frn", "display"):
            if isinstance(data.get(sec), dict):
                db.save_section(sec, _coerce(sec, data[sec]))
        db.save_section("general", {"setup_done": True})
        gw.router.event("info", f"Ersteinrichtung abgeschlossen von {user}")
        asyncio.create_task(gw.restart())
        return {"ok": True}
