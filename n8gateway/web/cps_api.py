"""🗂️ CPS im Webinterface: Umschaltung Freifunk ⇄ AFU (auch aus dem Admin-Menü), Leistungsstufen, Kanalspeicher,
Import von Frequenzlisten/RepeaterMap und Bandplänen, Profile (Grundeinstellungen) sichern, voreinstellen, exportieren.

Nur was das Funkmodul wirklich kann: analoges FM, Leistung niedrig/hoch (SA868S per AT, SA818 per H/L-Pin).
Neue Einstellungen gehen sofort ins Gateway: speichern und Funkseite neu starten – das Modul wird dabei geprüft und
bei Abweichung neu geschrieben, FRN meldet das neue Band (Frequenz + Ton).
"""
from __future__ import annotations

import asyncio
import json
import re

from fastapi import Body, Depends, FastAPI, HTTPException
from fastapi.responses import Response

from ..db import DEFAULTS
from ..radio import cps, sa818

AFU_TEXT = "Amateurfunk-Betrieb nur mit gültiger Zulassung und eigenem Rufzeichen."


def register(app: FastAPI, gw, require_admin) -> None:  # noqa: ANN001, C901
    db = gw.db

    def caps_now(c: dict) -> dict:
        st = getattr(gw.router.ports.get("radio"), "sa_state", None) or {}
        return sa818.capabilities(st.get("version") or c.get("firmware") or "")

    def own_locator(cfg: dict) -> str:
        loc = (cfg["cps"].get("locator") or "").strip()
        if loc:
            return loc
        m = re.search(r"\b([A-R]{2}\d{2}(?:[A-X]{2})?)\b", str(cfg["frn"].get("city") or "").upper())
        return m.group(1) if m else ""

    def plans(cfg: dict) -> list[dict]:
        return [cps.BANDPLAN_IARU, cps.BANDPLAN_FREE] + [p for p in (cfg["cps"].get("bandplans") or []) if isinstance(p, dict)]

    async def apply_sa(values: dict, user: str, what: str, afu_ok: bool = False) -> dict:
        """Neue Funkmodul-Werte prüfen, speichern und sofort wirksam machen (Gateway neu starten)."""
        cur = db.load_config()["sa818"]
        new = {**cur, **values}
        if new.get("op") == "afu" and cur.get("op") != "afu" and not afu_ok:
            raise HTTPException(428, "🎓 " + AFU_TEXT + " Bitte bestätigen.")
        caps = caps_now(new)
        try:
            sa818.group_command(new, caps)
        except sa818.Sa818Error as e:
            raise HTTPException(400, str(e)) from None
        p = gw.router.ports.get("radio")
        if p is not None and (p.ptt or p.tx_state != "idle"):
            raise HTTPException(409, "Gateway sendet gerade – gleich noch einmal versuchen")
        db.save_section("sa818", {k: v for k, v in values.items() if k in DEFAULTS["sa818"]})
        gw.router.event("info", f"CPS: {what} von {user}")
        asyncio.create_task(gw.restart())
        e = sa818.effective(new)
        return {"ok": True, "op": e.get("op"), "service": cps.service_of(e), "tx_freq": e.get("tx_freq"),
                "rx_freq": e.get("rx_freq"), "channel": e.get("channel"), "applied": bool(new.get("enabled"))}

    def summary(c: dict) -> dict:
        e = sa818.effective(c)
        return {"op": e.get("op"), "band": sa818.band_of(e), "service": cps.service_of(e), "tx_freq": e.get("tx_freq"),
                "rx_freq": e.get("rx_freq"), "channel": e.get("channel"), "tx_power": e.get("tx_power")}

    @app.get("/api/admin/cps")
    async def cps_get(_: str = Depends(require_admin)) -> dict:
        cfg = db.load_config()
        c, cp = cfg["sa818"], cfg["cps"]
        caps = caps_now(c)
        e = sa818.effective(c)
        pl = plans(cfg)
        return {"services": cps.SERVICES, "power": cps.power_info(e, caps), "current": summary(c), "caps": caps,
                "enabled": bool(c.get("enabled")), "channels": cp.get("channels") or [], "afu_text": AFU_TEXT,
                "profiles": [{"name": n, "created": p.get("created", ""), "op": (p.get("settings") or {}).get("op"),
                              "band": (p.get("settings") or {}).get("band"), "channels": len(p.get("channels") or [])}
                             for n, p in (cp.get("profiles") or {}).items()],
                "default_profile": cp.get("default_profile") or "", "bandplans": pl,
                "segment": cps.segment_of(pl, e.get("tx_freq")), "locator": cp.get("locator") or "",
                "own_locator": own_locator(cfg), "afu_ranges": sa818.AFU_RANGES, "afu_start": cps.AFU_START,
                "free_lists": {b: {"title": v["title"], "channels": v["channels"]} for b, v in sa818.CHANNEL_LISTS.items()},
                "limits": {"channels": cps.MAX_CHANNELS, "profiles": cps.MAX_PROFILES, "import_bytes": cps.MAX_IMPORT}}

    # ---------------------------------------------------------------- Betriebsart (auch aus dem Admin-Menü)
    @app.post("/api/admin/sa818/op")
    async def sa818_op(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        op = str(data.get("op") or "")
        cur = db.load_config()["sa818"]
        try:
            vals = cps.switch_op(cur, op)
        except cps.CpsError as e:
            raise HTTPException(400, str(e)) from None
        if (cur.get("op") or "free") == op:
            return {"ok": True, "unchanged": True, **summary(cur)}
        return await apply_sa(vals, user, "Betriebsart " + ("AFU" if op == "afu" else "Freifunk " + cps.SERVICES[cps.service_of({**cur, **vals})]["title"]),
                              afu_ok=bool(data.get("confirm")))

    @app.post("/api/admin/cps/power")
    async def cps_power(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        lvl = str(data.get("level") or "")
        c = db.load_config()["sa818"]
        info = cps.power_info(sa818.effective(c), caps_now(c))
        if info["switch"] != "at":
            raise HTTPException(400, "Das SA818 schaltet die Leistung nur über den H/L-Pin – nicht per Software")
        lv = next((x for x in info["levels"] if x["id"] == lvl), None)
        if lv is None:
            raise HTTPException(400, "Stufe low oder high")
        if not lv["allowed"]:
            raise HTTPException(400, f"Stufe „{lv['title']}“ ({lv['range']}): {lv['why']}")
        return await apply_sa({"tx_power": lvl}, user, f"Sendeleistung {lv['title']} ({lv['range']})")

    # ---------------------------------------------------------------- Kanalspeicher
    def clean_channels(chans, c: dict) -> list:  # noqa: ANN001
        if not isinstance(chans, list):
            raise HTTPException(400, "Kanalliste erwartet")
        if len(chans) > cps.MAX_CHANNELS:
            raise HTTPException(400, f"Höchstens {cps.MAX_CHANNELS} Kanäle")
        out = []
        for i, ch in enumerate(chans, 1):
            if not isinstance(ch, dict):
                raise HTTPException(400, f"Kanal {i}: kein Eintrag")
            try:
                x = cps.channel_check(ch, sa818.band_of(c), caps_now(c))
            except (cps.CpsError, sa818.Sa818Error, ValueError) as e:
                raise HTTPException(400, f"Kanal {i}: {e}") from None
            for k in ("km", "lat", "lon"):
                if isinstance(ch.get(k), (int, float)):
                    x[k] = ch[k]
            out.append(x)
        return out

    @app.post("/api/admin/cps/channels")
    async def cps_channels(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        c = db.load_config()["sa818"]
        chans = clean_channels(data.get("channels"), c)
        db.save_section("cps", {"channels": chans})
        gw.router.event("info", f"CPS: Kanalspeicher gespeichert ({len(chans)} Kanäle) von {user}")
        return {"ok": True, "channels": chans}

    @app.post("/api/admin/cps/channel/current")
    async def cps_channel_current(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        cfg = db.load_config()
        chans = list(cfg["cps"].get("channels") or [])
        if len(chans) >= cps.MAX_CHANNELS:
            raise HTTPException(400, f"Kanalspeicher voll ({cps.MAX_CHANNELS})")
        ch = cps.channel_check(cps.channel_from_sa818(cfg["sa818"], str(data.get("name") or "")), sa818.band_of(cfg["sa818"]),
                               caps_now(cfg["sa818"]))
        chans.append(ch)
        db.save_section("cps", {"channels": chans})
        return {"ok": True, "channels": chans}

    @app.post("/api/admin/cps/channel/apply")
    async def cps_channel_apply(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        cfg = db.load_config()
        chans = cfg["cps"].get("channels") or []
        try:
            ch = chans[int(data.get("index"))]
        except (TypeError, ValueError, IndexError):
            raise HTTPException(404, "Kanal nicht gefunden") from None
        try:
            ch = cps.channel_check(ch, sa818.band_of(cfg["sa818"]), caps_now(cfg["sa818"]))
        except (cps.CpsError, sa818.Sa818Error) as e:
            raise HTTPException(400, str(e)) from None
        vals = cps.channel_to_sa818(ch)
        if vals["op"] == "free":
            vals["tx_power"] = "low"
        elif (cfg["sa818"].get("op") or "free") == "free":
            vals["afu_last"] = {}
        return {**await apply_sa(vals, user, f"Kanal „{ch['name']}“ eingestellt", afu_ok=bool(data.get("confirm"))), "name": ch["name"]}

    # ---------------------------------------------------------------- Import / Export
    @app.post("/api/admin/cps/import")
    async def cps_import(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        cfg = db.load_config()
        c = cfg["sa818"]
        text = str(data.get("text") or "")
        what = str(data.get("what") or "channels")
        try:
            if what == "bandplan":
                plan = cps.import_bandplan(text, str(data.get("name") or "").strip())
                if data.get("preview"):
                    return {"ok": True, "bandplan": plan}
                bps = [p for p in (cfg["cps"].get("bandplans") or []) if p.get("name") != plan["name"]][:9] + [plan]
                db.save_section("cps", {"bandplans": bps})
                gw.router.event("info", f"CPS: Bandplan „{plan['name']}“ importiert ({len(plan['segments'])} Segmente) von {user}")
                return {"ok": True, "bandplan": plan}
            if what == "profile":
                try:
                    p = json.loads(text)
                except json.JSONDecodeError as e:
                    raise cps.CpsError(f"JSON fehlerhaft: {e}") from None
                settings = cps.check_profile(p, DEFAULTS["sa818"], caps_now(c), with_hw=bool(data.get("with_hw")))
                chans = clean_channels(p.get("channels") or [], {**c, **settings}) if p.get("channels") else None
                if data.get("preview"):
                    return {"ok": True, "profile": {"name": p.get("name"), "created": p.get("created"), "settings": settings,
                                                    "channels": len(chans or [])}}
                name = (str(data.get("name") or p.get("name") or "Import").strip()[:40]) or "Import"
                profs = dict(cfg["cps"].get("profiles") or {})
                if name not in profs and len(profs) >= cps.MAX_PROFILES:
                    raise cps.CpsError(f"Höchstens {cps.MAX_PROFILES} Profile – erst eines löschen")
                profs[name] = {**cps.make_profile({**DEFAULTS["sa818"], **settings}, name, chans,
                                                  with_hw=bool(data.get("with_hw"))), "created": p.get("created") or ""}
                db.save_section("cps", {"profiles": profs})
                gw.router.event("info", f"CPS: Profil „{name}“ importiert von {user}")
                return {"ok": True, "name": name}
            r = cps.import_channels(text, sa818.band_of(c), caps_now(c), own_locator(cfg), str(data.get("source") or "Import")[:40])
        except cps.CpsError as e:
            raise HTTPException(400, str(e)) from None
        if data.get("preview"):
            return {"ok": True, **r}
        old = [] if data.get("mode") == "replace" else list(cfg["cps"].get("channels") or [])
        chans = (old + r["channels"])[:cps.MAX_CHANNELS]
        db.save_section("cps", {"channels": chans})
        gw.router.event("info", f"CPS: {len(r['channels'])} Kanäle importiert ({r['kind']}, {len(r['skipped'])} übersprungen) von {user}")
        return {"ok": True, **r, "total": len(chans)}

    @app.get("/api/admin/cps/export")
    async def cps_export(what: str = "profile", _: str = Depends(require_admin)) -> Response:
        cfg = db.load_config()
        chans = cfg["cps"].get("channels") or []
        if what == "chirp":
            return Response(cps.export_chirp(chans), media_type="text/csv; charset=utf-8",
                            headers={"Content-Disposition": "attachment; filename=n8gateway-kanaele-chirp.csv"})
        if what == "bandplan":
            body = json.dumps([p for p in cfg["cps"].get("bandplans") or []] or [cps.BANDPLAN_IARU], indent=2, ensure_ascii=False)
            return Response(body, media_type="application/json",
                            headers={"Content-Disposition": "attachment; filename=n8gateway-bandplan.json"})
        name = (cfg["frn"].get("callsign") or "gateway").strip().lower() or "gateway"
        prof = cps.make_profile(cfg["sa818"], f"Grundeinstellung {cfg['frn'].get('callsign') or ''}".strip(), chans)
        return Response(json.dumps(prof, indent=2, ensure_ascii=False), media_type="application/json",
                        headers={"Content-Disposition": f"attachment; filename=n8gateway-cps-{re.sub(r'[^a-z0-9]+', '-', name)}.json"})

    @app.post("/api/admin/cps/locator")
    async def cps_locator(data: dict = Body(...), _: str = Depends(require_admin)) -> dict:
        loc = str(data.get("locator") or "").strip().upper()
        if loc and not cps.maidenhead(loc):
            raise HTTPException(400, "Locator wie JO42 oder JO42AB")
        db.save_section("cps", {"locator": loc})
        return {"ok": True, "locator": loc}

    @app.post("/api/admin/cps/bandplan/delete")
    async def cps_bandplan_delete(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        name = str(data.get("name") or "")
        bps = [p for p in db.load_config()["cps"].get("bandplans") or [] if p.get("name") != name]
        db.save_section("cps", {"bandplans": bps})
        return {"ok": True}

    # ---------------------------------------------------------------- Profile (Grundeinstellungen)
    @app.post("/api/admin/cps/profile/save")
    async def cps_profile_save(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        cfg = db.load_config()
        name = str(data.get("name") or "").strip()[:40]
        if not name:
            raise HTTPException(400, "Name fehlt")
        profs = dict(cfg["cps"].get("profiles") or {})
        if name not in profs and len(profs) >= cps.MAX_PROFILES:
            raise HTTPException(400, f"Höchstens {cps.MAX_PROFILES} Profile – erst eines löschen")
        profs[name] = cps.make_profile(cfg["sa818"], name, (cfg["cps"].get("channels") or []) if data.get("channels", True) else None)
        upd = {"profiles": profs}
        if data.get("default") or not cfg["cps"].get("default_profile"):
            upd["default_profile"] = name
        db.save_section("cps", upd)
        gw.router.event("info", f"CPS: Grundeinstellung als Profil „{name}“ gesichert von {user}")
        return {"ok": True, "name": name, "default_profile": upd.get("default_profile", cfg["cps"].get("default_profile"))}

    async def load_profile(name: str, user: str, afu_ok: bool, with_hw: bool, what: str) -> dict:
        cfg = db.load_config()
        p = (cfg["cps"].get("profiles") or {}).get(name)
        if not p:
            raise HTTPException(404, f"Profil „{name}“ gibt es nicht")
        try:
            settings = cps.check_profile(p, DEFAULTS["sa818"], caps_now(cfg["sa818"]), with_hw=with_hw)
        except cps.CpsError as e:
            raise HTTPException(400, str(e)) from None
        if p.get("channels") is not None:
            db.save_section("cps", {"channels": clean_channels(p["channels"], {**cfg["sa818"], **settings})})
        return {**await apply_sa(settings, user, f"{what} „{name}“", afu_ok=afu_ok), "name": name}

    @app.post("/api/admin/cps/profile/apply")
    async def cps_profile_apply(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        return await load_profile(str(data.get("name") or ""), user, bool(data.get("confirm")), bool(data.get("with_hw")), "Profil geladen")

    @app.post("/api/admin/cps/profile/reset")
    async def cps_profile_reset(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        name = db.load_config()["cps"].get("default_profile") or ""
        if not name:
            raise HTTPException(404, "Keine Voreinstellung festgelegt – erst ein Profil sichern und als Voreinstellung markieren")
        return await load_profile(name, user, bool(data.get("confirm")), False, "Auf Voreinstellung zurückgesetzt")

    @app.post("/api/admin/cps/profile/default")
    async def cps_profile_default(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        name = str(data.get("name") or "")
        if name and name not in (db.load_config()["cps"].get("profiles") or {}):
            raise HTTPException(404, "Profil gibt es nicht")
        db.save_section("cps", {"default_profile": name})
        return {"ok": True, "default_profile": name}

    @app.post("/api/admin/cps/profile/delete")
    async def cps_profile_delete(data: dict = Body(...), user: str = Depends(require_admin)) -> dict:
        cfg = db.load_config()
        name = str(data.get("name") or "")
        profs = dict(cfg["cps"].get("profiles") or {})
        profs.pop(name, None)
        upd = {"profiles": profs}
        if cfg["cps"].get("default_profile") == name:
            upd["default_profile"] = ""
        db.save_section("cps", upd)
        return {"ok": True}

    @app.get("/api/admin/cps/profile/export")
    async def cps_profile_export(name: str, _: str = Depends(require_admin)) -> Response:
        p = (db.load_config()["cps"].get("profiles") or {}).get(name)
        if not p:
            raise HTTPException(404, "Profil gibt es nicht")
        fn = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "profil"
        return Response(json.dumps(p, indent=2, ensure_ascii=False), media_type="application/json",
                        headers={"Content-Disposition": f"attachment; filename=n8gateway-profil-{fn}.json"})
