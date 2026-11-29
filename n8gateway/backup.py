"""Verschlüsseltes Backup und Wiederherstellung.

Inhalt (vor der Verschlüsselung ein tar.gz):
  gateway.db     – vollständige, konsistente Kopie der SQLite-Datenbank (Einstellungen inkl. Passwörter,
                   Benutzer, Last Heard, Statistik, Ereignisse) – im Backup unverschlüsselt, damit sie auf jedem
                   Gerät wiederhergestellt werden kann; geschützt ist sie durch die Verschlüsselung der ganzen Datei.
                   Beim Einspielen auf ein Gerät mit N8 DB-Crypt wird sie wieder mit dessen Schlüssel verschlüsselt.
  system.json    – freigegebene Dienste (nur zur Information, wird nicht zurückgespielt)
  manifest.json  – Version, Zeitpunkt, Rechnername, Inhalt

Die GESAMTE Datei ist verschlüsselt – auch das Manifest; es gibt keinen Klartext außer einer Kennung:
  Datei = b"N8GBAK" + Version(1) + scrypt-Salt(16) + Nonce(12) + AES-256-GCM(tar.gz)
Schlüssel = scrypt(Superadmin-Passwort, Salt, n=2^15, r=8, p=1, 32 Byte).

WICHTIG: Ohne das Superadmin-Passwort zum Zeitpunkt des Backups lässt sich die Datei nicht öffnen.
"""
from __future__ import annotations

import io
import json
import os
import socket
import sqlite3
import tarfile
import tempfile
import time

from . import __version__

MAGIC = b"N8GBAK"
VERSION = 1
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 15, 8, 1


class BackupError(Exception):
    pass


def _key(password: str, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    return Scrypt(salt=salt, length=32, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P).derive(password.encode("utf-8"))


def encrypt(data: bytes, password: str) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt, nonce = os.urandom(16), os.urandom(12)
    header = MAGIC + bytes([VERSION]) + salt + nonce
    return header + AESGCM(_key(password, salt)).encrypt(nonce, data, header)


def decrypt(blob: bytes, password: str) -> bytes:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if len(blob) < 35 or not blob.startswith(MAGIC):
        raise BackupError("Keine N8-Gateway-Backupdatei")
    if blob[6] != VERSION:
        raise BackupError(f"Unbekannte Backup-Version {blob[6]}")
    header, salt, nonce = blob[:35], blob[7:23], blob[23:35]
    try:
        return AESGCM(_key(password, salt)).decrypt(nonce, blob[35:], header)
    except InvalidTag:
        raise BackupError("Passwort falsch oder Datei beschädigt") from None


def create(db, data_dir: str, password: str, user: str) -> tuple[str, bytes]:  # noqa: ANN001
    """Erzeugt das verschlüsselte Backup. Rückgabe: (Dateiname, Inhalt)."""
    with tempfile.TemporaryDirectory() as tmp:
        snap = os.path.join(tmp, "gateway.db")
        from pathlib import Path

        from . import n8_dbcrypt
        with db.lock:
            db.conn.commit()
            n8_dbcrypt.export_plain(Path(db.path), db.key, Path(snap))   # konsistente Klartext-Kopie im laufenden Betrieb
        manifest = {"app": "N8 Gateway", "version": __version__, "created": time.time(),
                    "created_by": user, "host": socket.gethostname(),
                    "contents": ["Einstellungen (inkl. Zugangsdaten, Funk, Display)", "Benutzer", "Last Heard & Statistik", "Ereignisse"],
                    "counts": {"users": len(db.list_users()),
                               "lastheard": db.conn.execute("SELECT COUNT(*) FROM lastheard").fetchone()[0]}, "db_encrypted": bool(getattr(db, "encrypted", False))}
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            tar.add(snap, arcname="gateway.db")
            sysjson = os.path.join(data_dir, "system.json")
            if os.path.exists(sysjson):
                tar.add(sysjson, arcname="system.json")
            m = json.dumps(manifest, indent=2, ensure_ascii=False).encode()
            ti = tarfile.TarInfo("manifest.json")
            ti.size = len(m)
            ti.mtime = int(time.time())
            tar.addfile(ti, io.BytesIO(m))
    name = time.strftime(f"n8gateway-backup-{socket.gethostname()}-%Y%m%d-%H%M.n8gbak")
    return name, encrypt(buf.getvalue(), password)


def inspect(blob: bytes, password: str) -> tuple[dict, bytes]:
    """Entschlüsselt, prüft den Inhalt und gibt (Manifest, DB-Bytes) zurück."""
    raw = decrypt(blob, password)
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
            names = tar.getnames()
            if "gateway.db" not in names or "manifest.json" not in names:
                raise BackupError("Backup unvollständig")
            manifest = json.loads(tar.extractfile("manifest.json").read())
            dbbytes = tar.extractfile("gateway.db").read()
    except (tarfile.TarError, json.JSONDecodeError) as e:
        raise BackupError(f"Backup beschädigt: {e}") from None
    if not dbbytes.startswith(b"SQLite format 3"):
        raise BackupError("Datenbank im Backup ungültig")
    return manifest, dbbytes


def restore_into(db, dbbytes: bytes) -> None:  # noqa: ANN001
    """Spielt die Datenbank aus dem Backup ein. Ist die laufende Datenbank verschlüsselt (N8 DB-Crypt), wird die Kopie
    vorher mit dem Schlüssel dieses Geräts verschlüsselt und die Datei getauscht."""
    from pathlib import Path

    from . import n8_dbcrypt
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(db.path))) as tmp:
        p = os.path.join(tmp, "restore.db")
        with open(p, "wb") as f:
            f.write(dbbytes)
        src = sqlite3.connect(p)
        ok = src.execute("PRAGMA integrity_check").fetchone()[0]
        if ok != "ok":
            src.close()
            raise BackupError(f"Datenbank im Backup fehlerhaft: {ok}")
        if not getattr(db, "encrypted", False):
            with db.lock:
                src.backup(db.conn)
                db.conn.commit()
            src.close()
        else:
            src.close()
            n8_dbcrypt.encrypt_file(Path(p), db.key)
            with db.lock:
                db.conn.close()
                os.replace(p, db.path)
                for sfx in ("-wal", "-shm"):
                    try:
                        os.unlink(db.path + sfx)
                    except OSError:
                        pass
    # Schema ergänzen, falls das Backup von einer älteren Version stammt (öffnet die Datei neu)
    db.__init__(db.path, db.key)
