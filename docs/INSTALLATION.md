# Installation & Update

N8 Gateway wird in **zwei Teilen** eingerichtet:

1. **In der Shell** – nur das, was ohne Netzwerk bzw. ohne Browser nicht geht: Netzwerk, Pakete, Schnittstellen
   (UART, I2C, SPI), Dienstbenutzer, Python-Umgebung, Superadmin, optional Datenbank-Verschlüsselung, Dienst.
2. **Im Webinterface** – alles Weitere: Funkmodul, Band, Kanal, PTT/Squelch, FRN-Zugang, Display. Ein
   **Einrichtungsassistent** öffnet sich nach dem ersten Login von selbst.

## Voraussetzungen

| | |
|---|---|
| Betriebssystem | **DietPi** (empfohlen), Raspberry Pi OS, Armbian, Debian 12/13 |
| Platine | **Orange Pi Zero / Zero LTS**, **Orange Pi Zero 2 / Zero 3**, **Raspberry Pi** mit 40-Pin-Header (B+, 2, 3, 4, 5, Zero / Zero 2) – x86 geht für Tests auch |
| Architektur | armhf, arm64, amd64 |
| Funk | SA818/SA868-Modul am UART **oder** Funkgerät an CM108-USB-Soundkarte **oder** Funkgerät an Soundkarte + serielles Interface |
| Netz | ausgehend: FRN-Server (TCP 10024), Updates (HTTPS zu github.com) |
| Zugangsdaten | FRN-Konto (E-Mail + Passwort) – fehlt es, im Webinterface unter ⚙️ FRN „📧 Passwort anfordern“ |

> ⚠️ **Antenne zuerst!** Vor dem ersten Einschalten Antenne oder 50-Ω-Dummy-Load an das SA818 bzw. Funkgerät.
> Ohne Last kann die Endstufe beim Senden in Sekunden kaputtgehen.

## DietPi vorbereiten

1. DietPi-Image für die Platine von [dietpi.com](https://dietpi.com) auf die Speicherkarte schreiben.
2. Starten und die Grundeinrichtung (Passwort, Zeitzone) abschließen. LAN steckt man einfach an; für WLAN vorher
   `dietpi-wifi.txt` auf der Karte ausfüllen oder später `dietpi-config` → *Network Options*.
3. `apt-get install -y git`

## Installation

```bash
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

| Schritt | Inhalt |
|---|---|
| 1 **Netzwerk** | prüft IP-Adresse, Standard-Gateway und Internet. Fehlt etwas, bietet der Installer **dietpi-config** (bzw. nmtui / raspi-config) an und prüft danach erneut – erst wenn das Netz steht, geht es weiter |
| 2 **Pakete** | python3, venv, libgsm (FRN), sqlite3, espeak-ng (Ansage), alsa-utils (CM108), i2c-tools, gpiod, Schriften |
| 3 **Schnittstellen** | erkennt die Platine und schaltet **UART (SA818), I2C (OLED) und SPI (LCD)** ein: Raspberry Pi über `config.txt` (`enable_uart`, `i2c_arm`, `spi`) und nimmt die serielle Konsole von der UART; Orange Pi über Overlays in `dietpiEnv.txt` / `armbianEnv.txt` (`uart1 i2c0 spi-spidev` bzw. `uart5 i2c3 spi1`). Die Originale bleiben als `*.n8g-orig` liegen |
| 4 **Benutzer & Dateien** | Dienstbenutzer `n8gateway` in den Gruppen `dialout audio gpio i2c spi plugdev` (fehlende Gruppen werden angelegt), **udev-Regeln** für GPIO, I2C, SPI, CM108 und Serial (`/etc/udev/rules.d/99-n8gateway.rules`), Programm nach `/opt/n8gateway` |
| 5 **Python** | venv mit allen Paketen inkl. `luma.oled`/`luma.lcd` (Display) und **SQLCipher** (DB-Crypt), Selbsttest des GSM-Codecs |
| 5a **Backup** | bei Neuinstallation optional eine `.n8gbak`-Datei + Superadmin-Passwort einspielen – dann ist alles wie vorher |
| 6 **Webinterface** | Web-Port (Standard **80**; belegt → Vorschlag 8080), Name des Gateways. Standard-Login **n8schicht / n8schicht** – das Webinterface verlangt beim ersten Login ein eigenes Passwort (oder hier gleich setzen) |
| 7 **DB-Crypt** | optional: Datenbank mit SQLCipher verschlüsseln. Der Installer erzeugt ein **Salt**, zeigt es einmal an und lässt es zur Kontrolle eingeben – **aufschreiben!** Geht auch später im Webinterface |
| 8 **Dienst** | systemd-Dienst mit Watchdog, Update-Auslöser, sudo-Freigaben fürs Webinterface (mit `visudo` geprüft), Keep-Alive, Berechtigungsprüfung; fragt, ob z. B. SvxLink abgeschaltet werden soll, damit nicht zwei Programme dasselbe Funkgerät nutzen |

Am Ende steht die Adresse da, z. B. **`http://192.168.1.50/`**. Wurden Schnittstellen eingeschaltet, fragt der
Installer nach einem **Neustart** – danach sind `/dev/ttyS1`, `/dev/i2c-0` usw. da.

Alle Einstellungen liegen danach in `/opt/n8gateway/data/gateway.db`.

## Weiter im Webinterface

1. `http://<IP>/` öffnen, oben rechts **🔐 Anmelden** mit **n8schicht / n8schicht**, eigenes Passwort setzen.
2. Die **Warntafel** „Nie ohne Antenne senden“ bestätigen, sobald Antenne bzw. Dummy-Load dran ist.
3. **🧭 Einrichtung starten** – der Assistent fragt in sechs Schritten:
   - **Funkmodul**: SA818 direkt steuern? **70 cm** (SA818-U, PMR446) oder **2 m** (SA818-V, Freenet); 🔎 Modul suchen liest die Firmware
   - **Kanal**: **Lizenzfrei (Standard)** mit Kanalliste oder **Amateurfunk** mit freier Frequenz; CTCSS, Squelch, Lautstärke
   - **Interface**: PTT und Squelch über GPIO, CM108 oder seriell (mit Platinen-Vorschlag)
   - **FRN**: Rufzeichen, Name, Ort, Server, Raum, E-Mail, Passwort
   - **Fertig**: Zusammenfassung, Warntafel bestätigen, **Speichern und starten**

Alles lässt sich später unter **⚙️ Admin** fein einstellen – siehe [Handbuch](HANDBUCH.md).

## Installer-Optionen

```bash
sudo /opt/n8gateway/install.sh                 # Update / neu einrichten (fragt)
sudo /opt/n8gateway/install.sh --hw            # UART, I2C, SPI (erneut) einschalten, Gruppen und udev
sudo /opt/n8gateway/install.sh --check-perms   # Berechtigungen und sudo prüfen (ändert nichts)
sudo /opt/n8gateway/install.sh --fix-perms     # … und korrigieren
sudo /opt/n8gateway/install.sh --diagnose      # Fehlerbericht: Platine, Schnittstellen, I2C-Scan, Soundkarten, Log
```

## Kommandozeile

```bash
CLI="sudo -u n8gateway env N8G_DB=/opt/n8gateway/data/gateway.db /opt/n8gateway/venv/bin/python -m n8gateway.cli"
$CLI board            # Platine, GPIO-Chips, serielle Schnittstellen
$CLI sa818-scan       # SA818 an allen seriellen Schnittstellen suchen, Firmware lesen, Port speichern
$CLI sa818-program --verify   # Einstellung prüfen, bei Abweichung schreiben
$CLI show sa818       # Einstellungen ansehen (Passwörter maskiert)
$CLI set sa818 channel 3
$CLI db-status        # N8 DB-Crypt
```

## Update

Im Webinterface unter **⚙️ Admin → 🖥️ System → ⬆️ Update** („Update jetzt“) oder auf der Konsole:

```bash
sudo /opt/n8gateway/update.sh
```

Das Update behält alle Einstellungen. Startet die neue Version nicht, stellt `update.sh` die vorige automatisch
wieder her (**Rollback**) und meldet das im Webinterface. Hat sich am Programm nichts geändert, bleibt der Dienst
einfach laufen (FRN bleibt verbunden).

## HTTPS / Domain

Ab Werk liefert das Gateway das Webinterface selbst auf Port 80 aus. Für eine eigene Domain mit Let's Encrypt
zuerst unter **🌐 Netz, Ports & Domains → 🔌 Ports** den Web-Port z. B. auf **8080** stellen, dann unter
**🔒 Domains & HTTPS** die Domain anlegen – nginx übernimmt dann Port 80/443.
