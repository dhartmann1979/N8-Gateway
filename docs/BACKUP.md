# Backup & Wiederherstellung

> ## 🔐 WICHTIG – das Superadmin-Passwort ist der Schlüssel
> Jedes Backup ist **vollständig verschlüsselt**. Der Schlüssel ist das **Passwort des Superadmins zum Zeitpunkt des Backups**.
> **Ohne dieses Passwort lässt sich das Backup nicht wiederherstellen** – auch nicht durch den Entwickler.
> Änderst du dein Superadmin-Passwort (Benutzermenü → 🔑 Passwort ändern), gilt für **neue** Backups das neue Passwort, für ältere weiter das alte – mach nach dem Wechsel gleich ein neues Backup.
> Bewahre das Superadmin-Passwort im **Passwortsafe** auf, am besten zusammen mit dem Namen der Backupdatei.
> Wird das Passwort später geändert, brauchen ältere Backups weiterhin das alte Passwort.

## Inhalt

Gesichert wird alles, was N8 Gateway ausmacht:

* Einstellungen inkl. Zugangsdaten (FRN), SA818-, Funk- und Display-Einstellungen
* Benutzer
* Last Heard, Statistik, Ereignisse
* ID-Listen, Talkgroups, Avatare

Die Datenbank wird im laufenden Betrieb konsistent kopiert (SQLite-Backup-API).

## Format – kein Klartext

```
<name>.n8gbak = "N8GBAK" | Version | Salt (16) | Nonce (12) | AES-256-GCM( tar.gz: gateway.db, manifest.json, system.json )
Schlüssel     = scrypt(Superadmin-Passwort, Salt, N=2^15, r=8, p=1) → 256 Bit
```

Auch das Manifest (Datum, Version, Umfang) ist verschlüsselt. Ein falsches Passwort und jede Veränderung der Datei fallen beim Entschlüsseln auf (GCM-Authentifizierung).

## Im Webinterface (Admin → 💾 Backup & Neuanfang, nur Superadmin)

* **Backup erstellen:** Superadmin-Passwort eingeben → „Verschlüsseltes Backup erstellen“ → Download `n8gateway-backup-<rechner>-<datum>.n8gbak`.
* **Wiederherstellen:** Datei und Passwort angeben → **Prüfen** (zeigt Datum, Version, Umfang) → **Wiederherstellen**. Das Gateway startet neu, danach neu anmelden.

## Auf der Kommandozeile

```bash
cd /opt/n8gateway
sudo -u n8gateway venv/bin/python -m n8gateway.cli backup --out /tmp        # fragt das Superadmin-Passwort
sudo -u n8gateway venv/bin/python -m n8gateway.cli restore /tmp/<datei>.n8gbak
sudo systemctl restart n8gateway
```

Beim Neuinstallieren fragt `install.sh` direkt nach einem Backup, und `uninstall.sh` bietet vorher eines an.
