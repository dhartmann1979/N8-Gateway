# Deinstallation & von vorn beginnen

Es gibt drei Wege – vom sanften Zurücksetzen bis zum kompletten Entfernen. **Vorher immer ein Backup erstellen** (siehe [BACKUP.md](BACKUP.md)).

| Ziel | Weg | Was bleibt |
|---|---|---|
| Verlauf leeren | Admin → 💾 Backup & Neuanfang → „Last Heard, Statistik und Ereignisse löschen“ | Einstellungen, Benutzer |
| Einstellungen neu machen | dort „Alle Einstellungen auf Standard“ | Benutzer, Verlauf |
| Wie frisch installiert | dort „Alles“ → Login danach **n8schicht / n8schicht** | Programm, Dienste, sudo |
| Programm neu installieren, Daten behalten | `sudo /opt/n8gateway/uninstall.sh` → **1** | `/opt/n8gateway/data` |
| Komplett entfernen | `sudo /opt/n8gateway/uninstall.sh` → **2** | nur die Backups in `/root/n8gateway-backups` |

Das Zurücksetzen im Webinterface verlangt das Superadmin-Passwort zur Bestätigung.

## Ablauf von `uninstall.sh`

1. **Auswahl:** Daten behalten oder alles entfernen.
2. **Backup anbieten:** Es wird mit dem Superadmin-Passwort verschlüsselt und nach `/root/n8gateway-backups/` geschrieben.
3. **Dienste entfernen:** `n8gateway`, Update-Auslöser (`n8gateway-update.path/.service`) und sudo-Freigaben (`/etc/sudoers.d/n8gateway`).
4. **nginx-Konfiguration** entfernen, optional auch das Let's-Encrypt-Zertifikat.
5. **Programm** entfernen. Bei „alles“ zusätzlich Daten, Dienstbenutzer `n8gateway` und optional den Quellcode in `/usr/local/src/N8-Gateway`.
6. **Keep-Alive, WLAN-Wächter und udev-Regeln** werden entfernt. Den **N8-WLAN-Treiber XR819** (Orange Pi Zero, DKMS) entfernt `uninstall.sh` nur auf Nachfrage (Vorgabe: behalten) – läuft das Netz über WLAN, wäre das Gerät sonst nach dem nächsten Neustart womöglich nicht mehr erreichbar. UART, I2C und SPI bleiben in der Bootkonfiguration eingeschaltet (abschalten mit `dietpi-config` bzw. `raspi-config`).
7. **Alte Dienste wieder einschalten:** z. B. SvxLink, falls der Installer es abgeschaltet hatte. Er hat sie sich in `/var/lib/n8gateway/disabled-services` gemerkt.

Ohne Rückfragen:

```bash
sudo /opt/n8gateway/uninstall.sh --keep-data --yes     # Programm weg, Daten bleiben
sudo /opt/n8gateway/uninstall.sh --purge --yes         # alles weg (ohne Backup-Frage: --no-backup)
```

## Neu beginnen

```bash
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

* Wurden die Daten behalten, erkennt der Installer die vorhandene Datenbank und fragt: aktualisieren oder neu einrichten.
* Nach einem kompletten Entfernen fragt der Installer gleich zu Beginn nach einem **Backup (.n8gbak)**. Mit dem Superadmin-Passwort von damals wird alles wiederhergestellt (Einstellungen, Zugangsdaten, Benutzer, Last Heard).
