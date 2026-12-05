"""1.7.0: 🔑 Passwortänderung beim ersten Login genau wie beim N8 Hotspot (Dialog „Mein Konto“, Prüfungen, Texte)."""
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from n8gateway.app import Gateway
from n8gateway.db import DEFAULT_PASSWORD, DEFAULT_USER, Database
from n8gateway.web.server import create_app

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "n8gateway" / "web" / "static" / "gateway.js").read_text()


@pytest.fixture()
def env():
    db = Database(os.path.join(tempfile.mkdtemp(), "t.db"))
    app = create_app(Gateway(db))
    return db, (lambda: TestClient(app, headers={"X-N8": "1"}))


def login(c, u=DEFAULT_USER, p=DEFAULT_PASSWORD):
    r = c.post("/api/login", json={"username": u, "password": p})
    assert r.status_code == 200, r.text
    return r.json()


def test_login_meldet_werks_login(env):
    db, mk = env
    assert login(mk())["default_login"] is True
    db.set_user("chef", "chef-passwort", "superadmin")
    assert login(mk(), "chef", "chef-passwort")["default_login"] is False


def test_pruefungen_wie_beim_hotspot(env):
    db, mk = env
    c = mk()
    login(c)
    post = lambda **b: c.post("/api/auth/password", json={"old": DEFAULT_PASSWORD, "new": "eigenes-pw-1", "username": DEFAULT_USER, **b})
    r = post(old="falsch")
    assert r.status_code == 403 and r.json()["detail"] == "Das aktuelle Passwort ist falsch."
    r = post(new=DEFAULT_PASSWORD)
    assert r.status_code == 400 and "Werkspasswort" in r.json()["detail"]
    r = post(new="kurz")
    assert r.status_code == 400 and r.json()["detail"] == "Das Passwort braucht mindestens 8 Zeichen."
    r = post(username="a b")
    assert r.status_code == 400 and r.json()["detail"].startswith("Benutzername: 3–32 Zeichen")
    db.set_user("belegt", "irgendwas-123", "admin")
    r = post(username="belegt")
    assert r.status_code == 400 and r.json()["detail"] == "Diesen Benutzernamen gibt es schon."
    assert db.check_login(DEFAULT_USER, DEFAULT_PASSWORD)           # nichts geändert


def test_eigener_name_und_passwort_dann_neu_anmelden(env):
    db, mk = env
    c, other = mk(), mk()
    login(c), login(other)
    r = c.post("/api/auth/password", json={"old": DEFAULT_PASSWORD, "new": "eigenes-pw-1", "username": "daniel"})
    assert r.status_code == 200 and r.json()["user"] == "daniel"
    assert db.user_role("daniel") == "superadmin" and not db.user_role(DEFAULT_USER)
    assert not db.default_password_active()
    assert c.get("/api/me").json()["user"] is None                  # wie beim Hotspot: alle Anmeldungen enden
    assert other.get("/api/me").json()["user"] is None
    assert c.post("/api/login", json={"username": DEFAULT_USER, "password": DEFAULT_PASSWORD}).status_code == 401
    assert login(mk(), "daniel", "eigenes-pw-1")["default_login"] is False


def test_nur_passwort_name_bleibt(env):
    db, mk = env
    c = mk()
    login(c)
    assert c.post("/api/auth/password", json={"old": DEFAULT_PASSWORD, "new": "eigenes-pw-1", "username": ""}).status_code == 200
    assert db.check_login(DEFAULT_USER, "eigenes-pw-1")


def test_ohne_anmeldung_401(env):
    _, mk = env
    assert mk().post("/api/auth/password", json={"old": "x", "new": "yyyyyyyy"}).status_code == 401


def test_admin_gesperrt_bis_eigenes_passwort(env):
    _, mk = env
    c = mk()
    login(c)
    r = c.post("/api/admin/users", json={"username": "neu", "password": "neu-passwort"})
    assert r.status_code == 403 and r.json()["detail"] == "Bitte zuerst ein eigenes Passwort setzen (👤 → Mein Konto)."


def test_dialog_wie_beim_hotspot():
    assert "if (r && r.default_login) openAccount(true)" in JS            # nach dem Werks-Login sofort „Mein Konto“
    for t in ("🔑 Mein Konto", "Du nutzt den Werks-Login. Wähle einen eigenen Benutzernamen und ein eigenes Passwort",
              "<label>Benutzername</label>", "<label>Aktuelles Passwort</label>", "<label>Neues Passwort (mind. 8)</label>",
              "<label>Wiederholen</label>", ">Später</button>", ">Speichern</button>", "Die neuen Passwörter sind verschieden.",
              "Gespeichert. Bitte neu anmelden.", "'/api/auth/password'", "label: 'Mein Konto'"):
        assert t in JS, t
    html = (ROOT / "n8gateway" / "web" / "templates" / "index.html").read_text()
    assert "Der Werks-Login n8schicht / n8schicht ist noch aktiv." in html and ">Jetzt ändern<" in html
