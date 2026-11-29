"""Kommandozeile für Installer und Wartung.

  n8gateway set SECTION KEY WERT
  n8gateway admin BENUTZER            (Passwort über stdin)
  n8gateway show [SECTION]
  n8gateway users
  n8gateway sa818-scan                (alle seriellen Schnittstellen nach dem SA818 absuchen, Firmware lesen)
  n8gateway sa818-program [--verify]  (Einstellung ins Modul schreiben bzw. nur prüfen)
  n8gateway board                     (Platine und GPIO-Chips erkennen)
  n8gateway db-status | db-salt | db-encrypt | db-key-recover   (N8 DB-Crypt, Dienst vorher stoppen)
  n8gateway backup [--out DIR] | restore DATEI
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys

from pathlib import Path

from .db import DB_NAME, DBCRYPT_APP, DEFAULTS, Database
from .web.server import _coerce


def dbcrypt_cli(cmd: str, db_path: str) -> int:
    """N8 DB-Crypt auf der Konsole – wie beim adn-frn-server (Installer, Schlüssel verloren)."""
    from . import n8_dbcrypt as dc
    data = Path(db_path).parent
    if cmd == "db-status":
        print(json.dumps(dc.status(data, DB_NAME), indent=2, ensure_ascii=False, default=str))
        return 0
    if cmd == "db-salt":
        print(dc.new_salt())
        return 0
    salt = os.environ.get("N8G_DBSALT") or getpass.getpass("Salt: ")
    try:
        if cmd == "db-key-recover":
            fp = dc.recover(data, DB_NAME, salt, DBCRYPT_APP)
            print(f"✓ Schlüsseldatei {data / dc.KEYFILE} neu angelegt – Fingerabdruck {fp}. Dienst starten: systemctl start n8gateway")
            return 0
        if not dc.available():
            print("✗ SQLCipher (Python-Paket sqlcipher3) fehlt.", file=sys.stderr)
            return 3
        data.mkdir(parents=True, exist_ok=True)
        dc.prepare(data, salt, DBCRYPT_APP, os.environ.get("SUDO_USER") or "console")
        res = dc.apply_pending(data, DB_NAME) or {}
        if not res.get("ok"):
            print(f"✗ {res.get('error')}", file=sys.stderr)
            return 2
        print(f"✓ Datenbank verschlüsselt – Fingerabdruck {res.get('fingerprint')}")
        return 0
    except dc.CryptError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2


def main() -> int:
    ap = argparse.ArgumentParser(prog="n8gateway")
    ap.add_argument("--db", default=os.environ.get("N8G_DB", "/opt/n8gateway/data/gateway.db"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set")
    s.add_argument("section")
    s.add_argument("key")
    s.add_argument("value")
    a = sub.add_parser("admin")
    a.add_argument("username")
    sh = sub.add_parser("show")
    sh.add_argument("section", nargs="?")
    sub.add_parser("users")
    sub.add_parser("sa818-scan")
    sp = sub.add_parser("sa818-program")
    sp.add_argument("--verify", action="store_true", help="nur prüfen, bei Abweichung schreiben")
    sub.add_parser("board")
    bp = sub.add_parser("board-preset", help="Vorbelegung (PTT, Squelch, SA818-UART, LEDs) für die Platine übernehmen")
    bp.add_argument("board", nargs="?", default="auto")
    for c in ("db-status", "db-salt", "db-encrypt", "db-key-recover"):
        sub.add_parser(c)
    b = sub.add_parser("backup")
    b.add_argument("--out", default=".")
    r = sub.add_parser("restore")
    r.add_argument("file")
    args = ap.parse_args()
    if args.cmd.startswith("db-"):
        return dbcrypt_cli(args.cmd, args.db)
    if args.cmd == "board":
        from .radio import control
        print(json.dumps({"board": control.detect_board(), "gpiochips": control.list_gpiochips(), "serial": control.list_serial()},
                         indent=2, ensure_ascii=False))
        return 0
    from . import n8_dbcrypt
    db = Database(args.db, n8_dbcrypt.load_key(Path(args.db).parent))

    if args.cmd == "board-preset":
        from .radio import control
        pre = control.board_preset(args.board)
        if not pre:
            print(f"Keine Vorbelegung für {args.board} – Leitungen im Webinterface eintragen", file=sys.stderr)
            return 1
        for section in ("radio", "sa818", "display", "leds"):
            if pre.get(section):
                db.save_section(section, pre[section])
        print(f"Übernommen: {pre['title']}")
        return 0
    if args.cmd == "set":
        if args.section not in DEFAULTS or args.key not in DEFAULTS[args.section]:
            print(f"Unbekannt: {args.section}.{args.key}", file=sys.stderr)
            return 2
        vals = _coerce(args.section, {args.key: args.value})
        db.save_section(args.section, vals)
        return 0
    if args.cmd == "admin":
        pw = sys.stdin.readline().rstrip("\n") if not sys.stdin.isatty() else getpass.getpass("Passwort: ")
        if len(pw) < 8:
            print("Passwort muss mindestens 8 Zeichen haben", file=sys.stderr)
            return 2
        db.set_user(args.username, pw, "superadmin")
        print(f"Superadmin „{args.username}“ gespeichert")
        return 0
    if args.cmd == "show":
        cfg = Database.public_config(db.load_config())
        print(json.dumps(cfg[args.section] if args.section else cfg, indent=2, ensure_ascii=False))
        return 0
    if args.cmd in ("sa818-scan", "sa818-program"):
        from .radio import control, sa818
        c = db.load_config()["sa818"]
        if args.cmd == "sa818-scan":
            found = sa818.scan([d["path"] for d in control.list_serial()])
            for f in found:
                print(f"{'✅' if f.get('found') else '–'} {f['port']}" + (f"  {f['baud']} Baud, Firmware {f.get('version') or '?'}" if f.get("found") else f"  {f.get('note', '')}"))
            hit = next((f for f in found if f.get("found")), None)
            if hit:
                db.save_section("sa818", {"port": hit["port"], "baud": hit["baud"], "firmware": hit.get("version") or ""})
                print(f"Gespeichert: sa818.port = {hit['port']}")
            return 0 if hit else 1
        dev = sa818.Sa818(c.get("port"), int(c.get("baud", 9600)))
        try:
            if args.verify:
                r = dev.verify(c)
                print(("Neu geschrieben: " if r["changed"] else "Stimmt: ") + "; ".join(r["lines"]))
            else:
                print("; ".join(dev.program(c)))
            if dev.version:
                db.save_section("sa818", {"firmware": dev.version})
            return 0
        except sa818.Sa818Error as e:
            print(f"SA818: {e}", file=sys.stderr)
            return 2
        finally:
            dev.close()
    if args.cmd in ("backup", "restore"):
        from . import backup as bk
        pw = sys.stdin.readline().rstrip("\n") if not sys.stdin.isatty() else getpass.getpass("Superadmin-Passwort: ")
        if args.cmd == "backup":
            supers = [u["username"] for u in db.list_users() if u["role"] == "superadmin"]
            user = next((u for u in supers if db.check_login(u, pw)), None)
            if not user:
                print("Passwort passt zu keinem Superadmin", file=sys.stderr)
                return 2
            name, blob = bk.create(db, os.path.dirname(os.path.abspath(args.db)), pw, user)
            path = os.path.join(args.out, name)
            with open(path, "wb") as f:
                f.write(blob)
            print(f"Backup verschlüsselt gespeichert: {path}")
            return 0
        try:
            with open(args.file, "rb") as f:
                manifest, dbbytes = bk.inspect(f.read(), pw)
            bk.restore_into(db, dbbytes)
        except (OSError, bk.BackupError) as e:
            print(f"Wiederherstellung fehlgeschlagen: {e}", file=sys.stderr)
            return 2
        print(f"Backup vom {manifest.get('created')} (Version {manifest.get('version')}) eingespielt")
        return 0
    if args.cmd == "users":
        for u in db.list_users():
            print(f"{u['username']}\t{u['role']}")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
