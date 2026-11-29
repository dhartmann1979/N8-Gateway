# Changelog

Alle Änderungen an N8 Gateway. Versionierung nach [SemVer](https://semver.org/lang/de/).

## [0.1.0] – 2026-11-29

### 📻 Erste Version: FRN-Gateway mit SA818-Steuerung, CM108, seriellem Interface, VOX und Gerätedisplay

N8 Gateway ist eine eigenständige Python-Lösung im Stil von N8-Client: ein Funkgerät oder SA818-Modul wird als **Gateway**
(FRN-Client-Typ 1) oder **Crosslink** (Typ 0) mit einem FRN-Raum verbunden – vollständig über das Webinterface bedient.
Eine Client-Funktion („PC Only“) gibt es bewusst nicht.

**🛠️ Geführte Installation (Shell bis das Netz steht, danach Webinterface)**
- `install.sh` in acht Schritten für **DietPi** (auch Raspberry Pi OS, Armbian, Debian) auf **Orange Pi Zero / Zero LTS / Zero 2 / Zero 3**
  und der **Raspberry-Pi-Familie mit 40-Pin-Header**.
- Schritt 1 prüft IP-Adresse, Standard-Gateway und Internet und bietet bei Bedarf **dietpi-config** (bzw. nmtui / raspi-config) an –
  weiter geht es erst, wenn das Netz steht.
- Platinenerkennung; **UART, I2C und SPI** werden eingeschaltet (Raspberry Pi über `config.txt`, serielle Konsole wird von der UART
  genommen; Orange Pi über Overlays in `dietpiEnv.txt` / `armbianEnv.txt`). Originale bleiben als `*.n8g-orig` liegen.
- Dienstbenutzer `n8gateway` in `dialout audio gpio i2c spi plugdev`, **udev-Regeln** für GPIO, I2C, SPI, CM108 und Serial.
- Web-Port Standard **80** (belegt → 8080), Login **n8schicht / n8schicht** mit Änderungspflicht beim ersten Anmelden.
- Optional **N8 DB-Crypt** (SQLCipher) mit Salt, optionales Einspielen einer `.n8gbak`-Sicherung bei Neuinstallation.
- Neue Optionen `--hw` (Schnittstellen, Gruppen, udev erneut einrichten) und `--diagnose` (Platine, Schnittstellen, I2C-Scan,
  Soundkarten, SA818-Werte, Log – ohne Passwörter).

**🧭 Einrichtungsassistent im Webinterface**
- Öffnet sich nach dem ersten Login: Willkommen → **Funkmodul** (SA818 70 cm / 2 m, Modulsuche) → **Kanal** → **Interface**
  (PTT/Squelch über GPIO, CM108 oder seriell, mit Platinen-Vorschlag) → **FRN** → **Fertig** (Zusammenfassung, Speichern und starten).

**⚠️ Warntafel „Nie ohne Antenne senden“**
- Rote Warntafel auf jeder Seite, bis Antenne bzw. Dummy-Load bestätigt ist. Vorher sendet das Gateway nicht; PTT-Test und Senden
  antworten mit 428.

**📡 SA818 / SA868 direkt gesteuert**
- Bei der Einrichtung wählt man das Modul: **70 cm** (SA818-U) oder **2 m** (SA818-V).
- Fertige Kanallisten: **PMR446** (16 Kanäle, 70 cm) und **Freenet** (6 Kanäle, 2 m). **Lizenzfrei ist Standard.**
- **Amateurfunk-Modus** mit Frequenzregler und Direkteingabe, auf 144–146 bzw. 430–440 MHz begrenzt.
- CTCSS (38 Töne) und DCS, getrennt für Senden und Empfang; Squelch 0–8, Lautstärke 1–8, Filter (Preemphasis, Hochpass, Tiefpass),
  Squelch-Tail, Bandbreite 12,5/25 kHz.
- **Automatische Modulsuche** an allen seriellen Schnittstellen; die **Firmware** wird gelesen und in der Oberfläche angezeigt.
- **Prüfung bei jedem Start**: die Einstellung wird zurückgelesen (`AT+DMOREADGROUP`) und nur bei Abweichung neu geschrieben.
- Feldstärke (`AT+RSSI?`) in der Live-Ansicht.
- Der FRN-Login meldet Frequenz und Ton im Band-Feld, z. B. `446.00625FM CTC88.5`.

**🎛️ Funkgerät & Interface**
- PTT und Squelch über **GPIO** (Linux-GPIO-Zeichengerät, keine Zusatzbibliothek), **CM108/CM119**-USB-Soundkarte (HID-GPIO) oder
  **seriell** (RTS/DTR, CTS/DSR/DCD/RI). Pinbelegung der Platinen im Webinterface.
- **VOX** als Alternative zum Squelch – **ab Werk aus**.
- Sperrzeit nach dem Senden, Sende-Höchstdauer, Vor- und Nachlauf, Kennung (Rufzeichen/Ansage).

**🖥️ Gerätedisplay – I2C-OLED und SPI-LCD**
- Treiber SSD1306, SSD1309, SSD1322, SSD1327, SSD1331, SSD1351, SH1106, SH1107 (I2C/SPI-OLED) sowie ST7735, ST7789, ILI9341, ILI9486, ILI9488 (SPI-LCD) in vielen Größen.
- Eigene Kategorie **🎨 Stil & Optik**: Farbschemata (z. B. N8 Nacht), OLED-Farbe, Schrift, Aufteilungen (Standard, Groß, Pegel …),
  Live-Vorschau im Browser.
- Abdunkeln, Ausschalten nach Ruhezeit, Pixelversatz gegen Einbrennen; bis 8 Bilder/s beim Sprechen.

**🌙 Alles von N8-Client und den N8-Systemen**
- Live-Ansicht wie ein Funkgerät mit Pegel und Audio-Spektrum, Last Heard, Statistik, Netze.
- FRN mit Master & Backup, Fehlerprotokoll, Passwort anfordern; AGC, Limiter, Filter.
- Adminportal im Baummenü: **Netz, Ports & Domains**, **Benutzer & Zugang**, **System** (Update stündlich mit Rollback,
  Berechtigungen & sudo, Dienste, Keep-Alive, Abstürze), Backup.
- N8 DB-Crypt, Keep-Alive/Absturzerkennung, N8 Theme, N8 Kit, Site-Icon-Set, Portal-Feed `POST /api/n8/feed` (nur LAN, verschlüsselt),
  Link-Liste über Kreuz.
- Oberfläche in **9 Sprachen** (Deutsch, Englisch vollständig; Französisch, Ungarisch, Schwedisch, Niederländisch, Italienisch,
  Spanisch für die wichtigsten Gateway-Texte).

**📚 Doku & Tests**
- [README](README.md), [Installation](docs/INSTALLATION.md), neues [Handbuch](docs/HANDBUCH.md) (ersetzt KONFIGURATION.md),
  [Fehlersuche](docs/FEHLERSUCHE.md), [Technik](docs/TECHNIK.md), [Anleitung in 9 Sprachen](docs/anleitung/README.md),
  Screenshots in `docs/screenshots/` (erzeugt mit `tests/screenshots.js`).
- Neue Tests `tests/test_sa818.py` (Kanallisten, AFU-Grenzen, Töne, Prüfen & Schreiben, Modulsuche) und `tests/test_gateway_api.py`
  (Antennen-Sperre, Assistent, Display-Treiber und -Größen, FRN-Kennung, VOX aus).
