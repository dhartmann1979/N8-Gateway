# Changelog

Alle Änderungen an N8 Gateway. Versionierung nach [SemVer](https://semver.org/lang/de/).

## [0.3.0] – 2026-11-29

### 💾 N8 Image-Builder: fertiges SD-Karten-Image per App – für Windows, macOS und Linux

Neu ist der **N8 Image-Builder**, eine Desktop-App (Flutter/Dart) im Design der N8schicht. Sie baut ein SD-Karten-Image,
das beim ersten Start **ohne Tastatur, Bildschirm und Shell** zum laufenden N8 Gateway wird. Anleitung mit Bildern:
[docs/IMAGE.md](docs/IMAGE.md). Die Programme baut GitHub Actions und veröffentlicht sie als Release `v0.3.0`.

**🧭 Sieben Schritte mit Anleitung (Deutsch/Englisch)**
- **Willkommen:** was man braucht, wie es abläuft, Warnung „nie ohne Antenne senden“, Hinweis auf lizenzfreien Betrieb.
- **Platine:** Orange Pi Zero / Zero LTS, Zero 2, Zero 3, Raspberry Pi (1 bis 5, Zero) und ASUS Tinker Board – jeweils mit
  schematischer Draufsicht, Anschlusstabelle für das SA818 und farbiger Stiftleiste (UART, PTT, Squelch, Spannung, Masse).
- **Netzwerk:** Gerätename (`http://<name>.local/`), LAN oder LAN + WLAN mit Ländercode, DHCP oder feste Adresse.
- **System:** System-Passwort (root/dietpi) mit Erklärung des Unterschieds zum Web-Login n8schicht/n8schicht, Zeitzone,
  Sprache, Tastatur, Dropbear oder OpenSSH, Titel und Port; unter „Erweitert“ Debian-Version, Repo-Zweig, eigenes Image.
- **Image bauen:** Zusammenfassung, Speicherort, Fortschritt je Schritt (Suchen, Laden, Prüfsumme, Entpacken, Bootloader,
  Einstellungen), Abbrechen, Protokoll.
- **SD-Karte:** Raspberry Pi Imager (empfohlen, inkl. „OS-Anpassungen: Nein“), balenaEtcher oder `dd`; Warnung vor dem
  Formatieren-Dialog von Windows.
- **Erster Start:** Antenne, Karte, Strom, 15–30 Minuten warten, Adresse zum Kopieren, Anmeldung, Hilfe bei Problemen.

**🛡️ Der robuste Weg**
- Grundlage ist immer das **offizielle DietPi-Image** von dietpi.com (bevorzugt Trixie, sonst Bookworm). Es wird über
  seine **SHA-256-Prüfsumme** kontrolliert und im Zwischenspeicher behalten; abgebrochene Downloads werden fortgesetzt.
- Die App ändert nur Textdateien in der FAT-Partition des Images (`dietpi.txt`, `dietpi-wifi.txt`, `dietpiEnv.txt` bzw.
  `config.txt`/`cmdline.txt`) und legt `Automation_Custom_Script.sh` dazu – mit einem eigenen FAT12/16/32-Treiber
  (lange Dateinamen, alle FAT-Kopien, Wachsen des Stammverzeichnisses), **ohne Einhängen und ohne Administratorrechte**.
  Getestet gegen `mkfs.fat`, `mtools` und `fsck.fat`.
- Der Zeitstempel der Dateien wird auf „jetzt“ gesetzt – DietPi übernimmt Dateien aus der Partition DIETPISETUP nur,
  wenn sie neuer sind.
- Keine großen Dateien im Repo: Images und Bootloader kommen beim Bauen von den offiziellen Servern.
- Auf die SD-Karte schreibt ein bewährtes Programm (Raspberry Pi Imager/balenaEtcher) – die App kann so nie
  versehentlich eine falsche Festplatte löschen.

**🍊 Orange Pi Zero 1 und Zero 2 – ohne eigenes DietPi-Image**
- DietPi bietet für diese beiden Platinen kein Image mehr an. Der Image-Builder nimmt das offizielle Image der verwandten
  Platine (NanoPi NEO bzw. Orange Pi Zero 3), schreibt den **offiziellen Armbian-U-Boot** der richtigen Platine ab 8 KiB
  hinein (Paket aus `apt.armbian.com`, über SHA-256 geprüft) und stellt den passenden **Device Tree** ein
  (`sun8i-h2-plus-orangepi-zero.dtb` bzw. `allwinner/sun50i-h616-orangepi-zero2.dtb`). Die Ersteinrichtung hält das
  U-Boot-Paket des Spender-Boards fest, damit ein Update den Bootloader nicht zurücktauscht.
- Dieser Weg ist inoffiziell und auf echter Hardware noch nicht erprobt.

**📡 VoltNode-Belegung am Orange Pi Zero**
- Aus [dhartmann1979/VoltNode](https://github.com/dhartmann1979/VoltNode) übernommen: SA818 an UART1 (Pin 8/10,
  `/dev/ttyS1`), **PTT Pin 12 (PA7)**, **Squelch Pin 26 (PA10)**, beide aktiv high, Ton über den analogen Codec.
- Als Vorbelegung im Image-Builder (Schalter auf der Platinen-Seite) und im Installer (`N8G_PRESET=voltnode`); in der
  Pinbelegung des Webinterfaces beschriftet.

**⌨️ Kommandozeile `n8image`**
- Gleicher Kern wie die App: `n8image boards`, `n8image build --board … [Optionen]`, `n8image check`. Passwort über
  `N8_PASSWORD` oder verdeckte Abfrage, Abbruch mit Strg+C.

### 🧰 Installer

- **Unbeaufsichtigter Modus** `install.sh --auto` bzw. `N8G_AUTO=1`: alle Fragen mit Vorgabe beantwortet, `N8G_TITLE`,
  `N8G_PORT` und `N8G_PRESET` aus der Umgebung, Neustart-Wunsch als `/var/lib/n8gateway/reboot.request`.
- **ASUS Tinker Board / S** (RK3288): Erkennung, Overlays `uart1 i2c1 spi2 spidev2`, SA818 an `/dev/ttyS1`; neu in der
  Platinenauswahl des Webinterfaces mit Pinbelegung (Leitung = Gruppe × 8 + Nummer je `gpiochip`).
- **Orange Pi Zero 2/3:** Overlay-Namen werden jetzt danach gewählt, was der Kernel wirklich mitbringt
  (`i2c3-ph`/`i2c3`, `spidev1_1`/`spi1-cs1-spidev`/…), `overlay_path=allwinner` wird gesetzt.

### 🔁 Ersteinrichtung (`image/firstboot/Automation_Custom_Script.sh`)
- Läuft am Ende von DietPis eigener Einrichtung: wartet auf Netz, klont das Repo, startet `install.sh --auto`, startet bei
  Bedarf nach 2 Minuten neu. Protokoll in `/var/lib/n8gateway/firstboot.log`, Status in der Anmeldemeldung.

### ✅ Tests und CI
- Dart-Tests (27): FAT-Treiber gegen echte Dateisysteme, Konfigurationsdateien (inkl. Bash-Gegenprobe für WLAN-Passwörter
  mit Sonderzeichen), .deb/Paketindex, xz, kompletter Ablauf auf nachgebauten DietPi-Images für Orange Pi Zero (mit
  Bootloader-Tausch) und Raspberry Pi.
- Python-Tests für den Auto-Modus des Installers, die Overlay-Auswahl und die VoltNode-Vorgabe.
- Workflow **Image-Builder**: Tests, App für Linux/Windows/macOS, `n8image`, Release.
- Workflow **Image-Probebau** (bei Änderungen und wöchentlich): prüft alle Download-Quellen und baut für jede Platine ein
  echtes Image aus dem offiziellen DietPi-Image, das anschließend kontrolliert wird (fsck, Device Tree, Overlays, Bootloader).

## [0.2.0] – 2026-11-29

### 📶 WLAN am Orange Pi Zero: gepflegter XR819-Treiber für Kernel 6.12 bis 7.4 und WLAN-Wächter

Der **Orange Pi Zero / Zero LTS** (H2+/H3) – die Platine mit analogem Ein- und Ausgang – hat den WLAN-Chip **XR819**.
Sein Treiber `xradio_wlan` ist nicht im offiziellen Kernel, wird praktisch nicht mehr weiterentwickelt und ist bekannt
instabil. N8 Gateway bringt jetzt eine **eigene, gepflegte Fassung** als DKMS-Paket mit und richtet sie selbst ein.

**🧩 Treiber im Repo (`drivers/xradio`, DKMS-Paket `n8-xradio` 20260901.n8.1)**
- Grundlage ist der aktuelle Stand von fifteenhex/xradio (`3ce657a`, 01.09.2026); der unveränderte Upstream-Code liegt als
  eigener Commit im Repo, die N8-Änderungen als Diff darauf (Übersicht in `drivers/xradio/N8-PATCHES.md`).
- **Linux 7.4:** Upstream baut dort nicht mehr (`ieee80211_sta_ps_transition_ni()` liefert seit 7.4 `void`) – angepasst.
  `mac_pton()` wird ab 7.x aus `<linux/hex.h>` geholt.
- **Geprüft:** Kreuzkompiliert für armhf (`sunxi_defconfig`) gegen **6.12, 6.18, 6.19, 7.0, 7.1, 7.2, 7.3 und 7.4-rc4** –
  alle ohne Fehler. Der komplette DKMS-Ablauf (`add` → `build` → `install`, Ziel `updates/dkms`) wurde gegen 7.3 durchgespielt.
- Warnungen im alten Hersteller-Code brechen den Bau nicht mehr ab (Kernel mit `CONFIG_WERROR=y`).
- Das Modul liegt unter `updates/dkms` und hat damit **Vorrang** vor dem Treiber, den Armbian/DietPi im Kernel mitliefern.
  Nach Kernel-Updates baut DKMS es automatisch neu.

**🛡️ Stabilität**
- **Kein Hänger mehr beim Neustart/Entladen nach einem Chip-Fehler:** Beendete sich der Treiber-Thread nach einem
  Bus-/Firmwarefehler, griff das spätere `kthread_stop()` auf freigegebenen Speicher zu (Use-after-free) – der bekannte
  „Orange Pi Zero hängt beim Reboot“-Fehler. Der Treiber hält jetzt eine Referenz auf den Thread.
- **Chip-Start mit Wiederholung:** Scheitert nach einem Kaltstart der Firmware-Start („Firmware Startup Timeout“), versucht
  der Treiber es bis zu 3× mit vollem SDIO-Reset, statt WLAN bis zum Handeingriff wegzulassen (`init_retries`).
- **Feste MAC-Adresse:** Ohne Eintrag im Device Tree nahm der Treiber bei jedem Start eine zufällige MAC – neue
  DHCP-Adresse nach jedem Neustart. Jetzt aus der SoC-Seriennummer abgeleitet (lokal verwaltet, `02:…`, bleibt gleich);
  eigene MAC über `macaddr=`.
- **Stromsparen aus** (`power_save=0`, gesetzt in `/etc/modprobe.d/n8-xradio.conf`): keine verzögerten oder verlorenen
  Pakete mehr im FRN-Audiostrom (kostet ca. 0,5 W).
- **Fehler sichtbar:** Nach einem schweren Fehler brechen wartende Befehle sofort ab statt in Zeitüberschreitungen zu
  laufen; im Kernel-Log steht die feste Kennung `xradio fatal:`. Startfehler sind jetzt Fehlermeldungen statt Debug-Zeilen.

**🐕 WLAN-Wächter (`n8gateway-wlanwatch.timer`)**
- Jede Minute als root: meldet der Treiber `xradio fatal:` oder antwortet – wenn das Netz über WLAN läuft – der Router
  3 Runden nicht, wird der Treiber neu geladen (setzt den Chip über SDIO zurück) und die Schnittstelle wieder hochgebracht.
- Höchstens 3× pro Stunde; `WATCH=0` in `/etc/default/n8g-wlan` nur beobachten. Die Datei wird nur gelesen, nie ausgeführt.
- Protokoll `/var/lib/n8gateway/wlan.log` (auf 300–500 Zeilen begrenzt, passt zum RAM-Log von DietPi).

**🛠️ Installer, Update, Deinstallation**
- Neues Werkzeug `scripts/n8g-wlan.sh` (`detect`, `status [--json]`, `install [--now]`, `remove`, `reload`, `watch`,
  `setup-watch`, `remove-watch`).
- `install.sh` erkennt den XR819 (SDIO `0020:2281` bzw. Device Tree `xradio,xr819`) und baut in Schritt 4 den Treiber –
  inklusive passender Kernel-Header (DietPi/Armbian: `linux-headers-current-sunxi`) und Firmware-Prüfung. Zero 2/3 und
  Raspberry Pi bleiben unberührt.
- Läuft das Netz während der Installation über WLAN, wird der neue Treiber erst nach dem **Neustart** aktiv – die
  SSH-Verbindung reißt nicht ab. Der Installer fragt am Ende nach dem Neustart.
- Bei jedem Update wird der Treiber nur neu gebaut, wenn sich seine Version geändert hat.
- Neue Option `install.sh --wlan`; `--diagnose` zeigt den WLAN-Zustand; die Berechtigungsprüfung kennt den WLAN-Wächter
  und `--fix-perms` richtet ihn bei Bedarf neu ein.
- `uninstall.sh` entfernt den Wächter; den Treiber nur auf Nachfrage (Vorgabe behalten, damit ein WLAN-Gerät erreichbar bleibt).

**🧪 Tests & Doku**
- `tests/test_wlan_xr819.py` (12 Tests): Treiberquelle und DKMS-Datei, alle N8-Fixes vorhanden, Erkennung über SDIO und
  Device Tree, `status --json`, Wächter (lädt bei Fehlerkennung genau einmal neu, Router-Prüfung erst nach 3 Runden,
  Begrenzung pro Stunde, Beobachtungsmodus, Einstellungsdatei wird nie ausgeführt), Timer-Dateien, Installer-Einbindung –
  alles gegen nachgebautes `/sys` und Attrappen, ohne das System anzufassen.
- `tools/xradio-buildtest.sh`: Build-Test gegen beliebig viele vorbereitete Kernel-Bäume.
- Doku: Installation (neuer Abschnitt *WLAN am Orange Pi Zero*), Betrieb (Watchdogs), Fehlersuche (WLAN-Tabelle), Technik,
  Deinstallation, README. Keine neuen Screenshots – an der Weboberfläche hat sich nichts geändert.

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
