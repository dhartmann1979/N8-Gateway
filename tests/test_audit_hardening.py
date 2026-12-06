#!/usr/bin/env python3
"""Sicherheits-Prüfung 0.10.1: Standard-Login, Sitzungen nach Passwortwechsel, WebSocket-Origin, geprüfte Einstellungen,
verschlüsselte Verbindungen zu anderen N8-Systemen (Portal, Ticker, Logos, Push).

  python3 tests/test_audit_hardening.py      (oder pytest)
"""
from __future__ import annotations

import os
import urllib.error
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from n8gateway import n8feed, neticons  # noqa: E402
from n8gateway.app import Gateway as Bridge  # noqa: E402
from n8gateway.db import DEFAULT_PASSWORD, DEFAULT_USER, Database  # noqa: E402
from n8gateway.web import n8_ticker  # noqa: E402
from n8gateway.web.server import _coerce, create_app  # noqa: E402


def make(default_only: bool = False):
    db = Database(os.path.join(tempfile.mkdtemp(), "t.db"))
    if not default_only:
        db.set_user("chef", "chef-passwort", "superadmin")
        db.set_user("zweiter", "zweites-passwort", "admin")
    bridge = Bridge(db)
    app = create_app(bridge)
    return (lambda: TestClient(app, headers={"X-N8": "1"})), bridge


def login(c, u, p):
    r = c.post("/api/login", json={"username": u, "password": p})
    assert r.status_code == 200, r.text


def test_default_login_may_only_change_itself():
    mk, bridge = make(default_only=True)
    bridge.db.set_user("echt", "echtes-passwort", "superadmin")
    c = mk()
    login(c, DEFAULT_USER, DEFAULT_PASSWORD)
    # fremdes Konto übernehmen oder löschen: gesperrt, solange das Standard-Passwort gilt
    assert c.patch("/api/admin/users/echt", json={"password": "uebernommen1"}).status_code == 403
    assert c.delete("/api/admin/users/echt").status_code == 403
    assert bridge.db.check_login("echt", "echtes-passwort")
    # das eigene Passwort ändern geht
    r = c.patch(f"/api/admin/users/{DEFAULT_USER}", json={"password": "neues-passwort", "current_password": DEFAULT_PASSWORD})
    assert r.status_code == 200, r.text
    assert c.delete("/api/admin/users/echt").status_code == 200        # danach normal


def test_foreign_password_change_ends_sessions():
    mk, bridge = make()
    a, b = mk(), mk()
    login(a, "chef", "chef-passwort")
    login(b, "zweiter", "zweites-passwort")
    assert b.get("/api/admin/users").status_code == 200
    assert a.patch("/api/admin/users/zweiter", json={"password": "neu-gesetzt-1"}).status_code == 200
    assert b.get("/api/admin/users").status_code == 401                # alte Anmeldung gilt nicht mehr
    assert a.get("/api/admin/users").status_code == 200                # eigene bleibt


def test_websocket_origin():
    from n8gateway.web import public
    orig = public.scrub
    public.scrub = lambda m: {**orig(m), "oeffentlich": True} if isinstance(m, dict) else orig(m)   # Kennzeichen: öffentliche Sicht
    try:
        mk, bridge = make()
        c = mk()
        login(c, "chef", "chef-passwort")
        with c.websocket_connect("/ws", headers={"origin": "http://testserver"}) as w:
            assert "oeffentlich" not in w.receive_text()                # eigene Seite, angemeldet: volle Sicht
        try:                                                            # fremde Seite: abgewiesen (1.11, Close 4403)
            with c.websocket_connect("/ws", headers={"origin": "http://boese.example"}) as w:
                w.receive_text()
            raise AssertionError("fremde Seite darf keine Live-Daten bekommen")
        except WebSocketDisconnect as e:
            assert e.code == 4403
        with c.websocket_connect("/ws") as w:
            assert "oeffentlich" in w.receive_text()                    # ohne Origin (kein Browser): öffentlich
    finally:
        public.scrub = orig
    try:
        with c.websocket_connect("/ws/audio", headers={"origin": "http://boese.example"}) as w:
            w.receive_text()
        raise AssertionError("Mithören von fremder Seite darf nicht gehen")
    except Exception as e:  # noqa: BLE001
        assert "AssertionError" not in type(e).__name__


def test_config_values_are_checked():
    g = _coerce("general", {"web_host": "evil; rm -rf /", "web_port": 99999, "update_repo": "a/b;c", "update_branch": "../x",
                            "links": [{"name": "ok", "url": "https://x.example"}, {"name": "js", "url": "javascript:alert(1)"}]})
    assert "web_host" not in g and "web_port" not in g and "update_repo" not in g and "update_branch" not in g
    assert g["links"] == [{"name": "ok", "url": "https://x.example"}]
    assert _coerce("general", {"web_host": "::", "web_port": "8080"}) == {"web_host": "::", "web_port": 8080}
    assert _coerce("audio", {"in_target_dbfs": "nan", "limiter_dbfs": "inf"}) == {}
    assert _coerce("radio", {"rx_gain_db": "1e400", "audio_buffer_ms": "1e400"}) == {}
    mk, bridge = make()
    c = mk()
    login(c, "chef", "chef-passwort")
    assert c.post("/api/admin/config", json={"general": {"web_host": "kaputt"}}).status_code == 200
    assert bridge.db.load_config()["general"]["web_host"] != "kaputt"


def test_encrypted_links_between_n8_systems():
    # Ticker: Portal nur über https (http nur lokal)
    t = n8_ticker.N8Ticker(lambda: "http://portal.example")
    assert t.source().startswith("https://")
    assert n8_ticker.N8Ticker(lambda: "https://portal.example").source() == "https://portal.example" + n8_ticker.PATH
    # Push ans Portal: ins Internet nur https, http nur im LAN
    tgt = {"id": 3, "min": 1, "beat": 300}
    assert n8feed.push_target_from({"push": {**tgt, "url": "http://portal.example/api/n8/feed/push"}}) is None
    assert n8feed.push_target_from({"push": {**tgt, "url": "https://portal.example/api/n8/feed/push"}})
    assert n8feed.push_target_from({"push": {**tgt, "url": "http://192.168.1.10/api/n8/feed/push"}})
    # Logos: kein http-Rückfall, keine Umleitung von https auf http
    import urllib.request
    h = neticons._NoDowngrade()
    req = urllib.request.Request("https://frn.example/")
    try:
        h.redirect_request(req, None, 302, "Found", {}, "http://frn.example/")
        raise AssertionError("Umleitung auf http hätte abgelehnt werden müssen")
    except urllib.error.HTTPError:
        pass
    assert "for scheme in (\"https\",)" in (ROOT / "n8gateway" / "neticons.py").read_text()


if __name__ == "__main__":
    import urllib.error  # noqa: F401
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("✓", name)
            except Exception as e:  # noqa: BLE001
                fails += 1
                print("✗", name, repr(e))
    sys.exit(1 if fails else 0)
