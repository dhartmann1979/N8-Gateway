<p align="center">
  <img src="docs/logo.png" width="160" alt="N8 Gateway Logo">
</p>

<h1 align="center">N8 Gateway</h1>
<p align="center"><b>FRN-Gateway mit Funkmodul – SA818 direkt gesteuert, CM108, Serial, GPIO, Display – im Die-N8schicht-Design.</b><br>
Reines Python, komplett im Webbrowser eingerichtet. Für DietPi auf Orange Pi Zero und Raspberry Pi.</p>

<p align="center">
  <img src="docs/screenshots/live-frn.png" width="900" alt="Live-Ansicht – FRN-Station spricht, wird über das SA818 ausgesendet">
</p>

N8 Gateway verbindet einen **FreeRadioNetwork-Raum (FRN)** mit einem **Funkgerät** – am einfachsten mit einem
**SA818/SA868-Modul** direkt am 40-Pin-Header, alternativ mit jedem Funkgerät über eine **CM108-USB-Soundkarte**
oder ein **serielles Interface**. Es ist ein reines **Gateway** (FRN-Client-Typ 1, „Gateway“) bzw. auf Wunsch ein
**Crosslink** (Typ 0) – **keine Client-Funktion** (kein „PC Only“).

Alles im Stil von N8-Client und N8 Crosslink: Live-Ansicht wie ein Funkgerät, Last Heard, Statistik, Adminportal mit
Baummenü, Updates, Keep-Alive, Absturz-Erkennung, verschlüsselte Datenbank und Backups – und das alles im Browser.

<table align="center"><tr>
<td width="150" align="center"><a href="docs/IMAGE.md"><img src="docs/screenshots/image-builder/app-icon.png" width="128" alt="N8 Gateway Image-Builder"></a></td>
<td>
<h3>💾 N8 Gateway Image-Builder – das fertige SD-Karten-Image per App</h3>
Platine wählen, WLAN und Passwort eintragen, Image bauen, <b>SD-Karte direkt aus der App schreiben und prüfen</b> – fertig. Ohne Shell, ohne Bildschirm, ohne Zusatzprogramm.<br><br>
<b>Download:</b>
<a href="https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-Windows-x64.zip">🪟 Windows</a> ·
<a href="https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-macOS.zip">🍎 macOS</a> ·
<a href="https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-Linux-x64.tar.gz">🐧 Linux</a> ·
<a href="docs/IMAGE.md">📖 Anleitung mit Bildern</a>
</td>
</tr></table>

> ⚠️ **Nie ohne Antenne senden!** Ein SA818/SA868 oder Funkgerät ohne Antenne oder Dummy-Load kann beim Senden in
> Sekunden die Endstufe zerstören. Das Webinterface zeigt dazu eine Warntafel und lässt ohne Bestätigung nichts senden.

---

## Funktionen

| | |
|---|---|
| 📡 **SA818 direkt** | Modul wird an allen seriellen Schnittstellen **automatisch gesucht**, die **Firmware gelesen** und im Webinterface angezeigt. **Bei jedem Start** wird die Einstellung zurückgelesen und nur bei Abweichung neu geschrieben. **SA868S** (ab 1.8.0) wird an der Firmware erkannt: Sendeleistung, Filter nach Datenblatt, Kanäle abhören |
| 🆓 **Lizenzfrei als Standard** | Bei der Einrichtung wählst du **70 cm (SA818-U)** oder **2 m (SA818-V)** – dazu gibt es fertige Kanallisten **PMR446 (16 Kanäle)** und **Freenet (6 Kanäle)**, 12,5 kHz, RX = TX |
| 🗂️ **CPS & Freifunk ⇄ AFU** | Schalter **Funkbetrieb: 🆓 Freifunk / 🎓 AFU** oben im Admin-Menü. Freifunk = PMR446 (≤ 500 mW ERP) bzw. Freenet (≤ 1 W ERP), Leistung nur in den echten Stufen des Moduls. **CPS-Seite**: Kanalspeicher, Import von Frequenzlisten und **RepeaterMap** (CHIRP-CSV, CSV, JSON), **Bandpläne**, **Profile** (Grundeinstellungen sichern, voreinstellen, als Datei exportieren/importieren) – ab 1.12.0 |
| 🎓 **AFU-Modus** | Mit Amateurfunk-Zulassung: Frequenz frei per **Frequenzregler oder direkter Eingabe** (144–146 / 430–440 MHz), Kanalbreite, getrennte RX/TX |
| 🎚️ **Fein einstellbar** | **CTCSS** (38 Töne) und **DCS** (normal/invertiert) getrennt für Senden und Empfang, **Lautstärke 1–8**, **Squelch 0–8**, Pre-/De-Emphasis, Hoch- und Tiefpass, Squelch-Tail |
| 🔌 **Jedes Funkgerät** | PTT und Squelch über **GPIO** (40-Pin-Header, mit Pinbelegung je Platine), **CM108/CM119-Soundkarte** (HID-GPIO, Lautstärketasten als Squelch) oder **serielles Interface** (RTS/DTR, CTS/DSR/DCD/RI) |
| ⚖️ **Impressum & Datenschutz** | `/impressum` und `/datenschutz`, in jeder Fußzeile verlinkt; im Adminpanel unter 🎨 Darstellung pflegbar (Vorlage oder eigener Text), Hinweisbalken solange nicht bestätigt – [Anleitung](docs/IMPRESSUM-DATENSCHUTZ.md) |
| 🎙️ **VOX** | Für Funkgeräte ohne Squelch-Leitung – **Standard: aus** |
| 💡 **Status-LEDs** | Bis zu 8 LEDs an freien GPIO-Pins: Betrieb, TX, RX, FRN, **RS232-Interface**, **CM108**, GPIO, SA818, Fehler, Antenne – Funktion, Pin und Logik frei wählbar, dieselben LEDs in der Live-Ansicht |
| 🖥️ **Display** | **0,91″ bis 10,1″**: **I2C-Zeichen-LCD** 16×2/20×4 (HD44780 + PCF8574), **I2C-/SPI-OLED** (SSD1306, SH1106, SH1107, SSD1309, SSD1327, SSD1322, SSD1331, SSD1351 …), **SPI-TFT** (ST7735, ST7789, ILI9341, ILI9486/9488) und **große Displays über HDMI, DSI oder SPI-Kerneltreiber** (Framebuffer bis 1920×1080) – 34 fertige Vorlagen, eigene Kategorie **„Display“** mit Hardware, **Stil & Optik** (Live-Vorschau) und **Beispiele & Größen**. [Mehr …](docs/DISPLAY.md) |
| 🧭 **Einrichtung im Browser** | Der Shell-Installer bringt nur das Nötigste auf die Platine (Netzwerk, UART/I2C/SPI, Dienst). Danach führt ein **Assistent im Webinterface** durch Funkmodul, Band, Kanal, Anschluss und FRN-Zugang |
| 🔀 **Routing** | FRN → Funk und Funk → FRN einzeln schaltbar, Sperrzeit gegen Echo, Sende-Höchstdauer, Quittungston, Kennung in CW |
| 🔊 **Audio im Browser** | Soundkarte wählen (CM108, Orange-Pi-Codec, Raspberry Pi), **Mischpult mit Kanalzügen** – Fader, **REC** und **MUTE** unter dem Regler, **flüssige VU-Meter** für Ein- und Ausgang, MASTER – mit Empfehlung je Kartenart und Warnungen (Mithör-Schleife!), **Einpegeln** mit Vorschlag, Aufnahme-Test im Browser, Testton mit/ohne PTT, VOX – gespeichert und beim Start gesetzt |
| 🎚️ **Klang & AGC** | AGC und Limiter je Richtung, FRN-Ton aufbereitet, CTCSS-Reste vom Funkgerät gefiltert – wirkt sofort |
| 🔐 **N8 DB-Crypt** | Datenbank mit SQLCipher (AES-256) verschlüsselt – Schlüssel aus einem Salt, das nur du kennst; Assistent im Webinterface oder schon im Installer |
| 💾 **Backup** | vollständig verschlüsselte Sicherung (Schlüssel: Superadmin-Passwort), Wiederherstellen im Webinterface, per CLI oder im Installer |
| ⬆️ **Updates** | stündliche Prüfung, „Update jetzt“ im Webinterface, automatischer **Rollback**, wenn die neue Version nicht startet |
| 🐕 **Keep-Alive & Abstürze** | Watchdogs für FRN, Funk und Display, systemd-Watchdog, Keep-Alive von außen, Absturz-Erkennung mit Ursache |
| 📶 **WLAN (ab 1.9.0)** | Netze **suchen**, mit Passwort verbinden, **mehrere WLAN-Profile** mit Manager (anlegen, bearbeiten, Reihenfolge, automatisch, umschalten), feste IP oder DHCP, Ländercode – jede Änderung mit **Rückfall**, wenn die Verbindung nicht kommt; LAN bleibt unberührt. Auf dem Orange Pi Zero mit XR819-Treiberstatus und WLAN-Wächter |
| 🌐 **Netz, Ports & Domains** | alle Ports an einer Stelle, eigene Domains mit Let's Encrypt |
| 👥 **Benutzer & Zugang** | Rollen, Sitzungen, Protokoll, Pflicht zur Änderung des Standard-Logins |
| 📰 **Portal-Feed** | Live-Zusammenfassung für die Portal-Seite des adn-frn-server (`POST /api/n8/feed`, nur LAN, verschlüsselt mit dem Sync-Schlüssel, ohne IPs, Ports und Konten) |
| 🌍 **9 Sprachen** | Deutsch, Englisch, Französisch (auch Belgien), Ungarisch, Schwedisch, Niederländisch, Italienisch, Spanisch |

## Schnellstart

### 💾 Am einfachsten: fertiges Image mit dem N8 Gateway Image-Builder

<p align="center"><a href="docs/IMAGE.md"><img src="docs/screenshots/image-builder/logo.png" width="520" alt="N8 Gateway Image-Builder"></a></p>

Die App **N8 Gateway Image-Builder** (Download: [Windows](https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-Windows-x64.zip) ·
[macOS](https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-macOS.zip) · [Linux](https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-Linux-x64.tar.gz))
lädt das offizielle DietPi für deine Platine, trägt Netzwerk, Passwort und die SA818-Schnittstellen ein und legt die
Ersteinrichtung bei. Karte schreiben, Antenne dran, einschalten, 15–30 Minuten warten, `http://n8gateway.local/` öffnen.
Anleitung mit Bildern: **[docs/IMAGE.md](docs/IMAGE.md)**.

<p align="center"><img src="docs/screenshots/image-builder/2-platine.png" width="700" alt="N8 Gateway Image-Builder – Platine wählen, Pinbelegung VoltNode"></p>

### 🧰 Von Hand

1. **DietPi** auf die Speicherkarte schreiben, starten, Grundeinrichtung abschließen.
2. Auf der Konsole (oder per SSH):

```bash
apt-get install -y git
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

3. Der Installer läuft **autonom, ohne Rückfragen** bis zum erreichbaren Webinterface: er wartet aufs **Netzwerk**,
   installiert die Pakete, schaltet **UART, I2C, SPI** und den Ton ein, richtet den Dienst ein, prüft das Webinterface
   und startet bei Bedarf selbst neu. Am Ende steht die Adresse da: `http://<IP>/` (mit Rückfragen: `./install.sh --fragen`)
4. Im Browser mit **n8schicht / n8schicht** anmelden, eigenes Passwort setzen – dann führt der **Einrichtungsassistent**
   durch alles Weitere.

<p align="center"><img src="docs/screenshots/assistent-2.png" width="600" alt="Einrichtungsassistent – Funkmodul 70 cm oder 2 m"></p>

## Unterstützte Hardware

| Platine | Header | SA818-UART | I2C | SPI |
|---|---|---|---|---|
| Raspberry Pi (alle mit 40-Pin-Header: B+, 2, 3, 4, 5, Zero/Zero 2) | 40 Pin | `/dev/serial0` (Pin 8/10) | I2C-1 (Pin 3/5) | SPI-0 (Pin 19/21/23/24) |
| Orange Pi Zero / Zero LTS (H2+/H3) – Belegung der [VoltNode](https://github.com/dhartmann1979/VoltNode) (PTT Pin 12, COS Pin 26) | 26 Pin | `/dev/ttyS1` (UART1, Pin 8/10) | I2C-0 (Pin 3/5) | SPI-1 (Pin 19/21/23/24) |
| Orange Pi Zero 2 / Zero 3 (H616/H618) | 26 Pin | `/dev/ttyS5` (UART5, Pin 8/10) | I2C-3 (Pin 3/5) | SPI-1 |
| ASUS Tinker Board / S (RK3288) | 40 Pin | `/dev/ttyS1` (UART1, Pin 8/10) | I2C-1 (Pin 3/5) | SPI-2 (Pin 19/21/23/24) |
| NanoPi NEO (H3) / NEO2 / NEO2 Black (H5) – Ton über den eingebauten Codec (Audio-Leiste) | 24 Pin | `/dev/ttyS1` (UART1, Pin 8/10) | I2C-0 (Pin 3/5) | SPI-0 (Pin 19/21/23/24) |
| Radxa ROCK Pi S (RK3308) – Ton über den eingebauten Codec (Header 2) | 2 × 26 Pin | `/dev/ttyS3` (UART3, Header 2 Pin 39/40) | I2C-1 (Pin 3/5) | SPI-2 (Pin 19/21/23/24) |

Wie SA818, Ton und Display an jeder dieser Platinen angeschlossen werden, zeigt der
[Image-Builder](docs/IMAGE.md#3-schritt-für-schritt) im Schritt **Verdrahtung** als Schaltplan (auch als Bild speicherbar).

**VoltNode** (SA818-Aufsatz für den Orange Pi Zero): PTT an Pin 12 (PA7), Squelch an Pin 26 (PA10) – als Vorbelegung im
Image-Builder und im Installer (`N8G_PRESET=voltnode`).

**WLAN am Orange Pi Zero / Zero LTS:** Für den WLAN-Chip XR819 bringt N8 Gateway einen gepflegten, stabileren Treiber
mit (DKMS, Linux 6.12 bis 7.4) und einen WLAN-Wächter – der Installer richtet beides selbst ein.
Details: [Installation → WLAN am Orange Pi Zero](docs/INSTALLATION.md#wlan-am-orange-pi-zero-xr819).

Für Orange Pi Zero und Raspberry Pi belegt der Installer PTT, Squelch, SA818-UART und Status-LEDs gleich passend vor
(**📌 Belegung übernehmen** im Webinterface) – alle Pins bleiben frei änderbar.
Die vollständige Pinbelegung jeder Platine steht im Webinterface unter **📻 Funkgerät & Interface** und im
[Handbuch](docs/HANDBUCH.md#-anschluss-am-40-pin-header).

## Dokumentation

| | |
|---|---|
| 💾 [Fertiges Image (N8 Gateway Image-Builder)](docs/IMAGE.md) | App für Windows, macOS, Linux: Image bauen, SD-Karte schreiben, erster Start |
| 📘 [Anleitung in 9 Sprachen](docs/anleitung/README.md) | Schritt für Schritt mit Bildern |
| 🖥️ [Displays 0,91″–10,1″](docs/DISPLAY.md) | Zeichen-LCD, OLED, TFT, HDMI/DSI: Anschluss, Vorlagen, alle Beispielbilder |
| 📗 [Handbuch](docs/HANDBUCH.md) | alle Einstellungen: SA818, Funkgerät & Interface, 🔊 Audio (Soundkarte, Mischpult, Pegel), VOX, Display, Routing, Klang & AGC, FRN |
| 🧰 [Installation & Update](docs/INSTALLATION.md) | DietPi, Platinen, Schnittstellen, Installer-Optionen |
| 🛠️ [Betrieb](docs/BETRIEB.md) | Watchdogs, Keep-Alive, Abstürze, Updates, sudo & Berechtigungen |
| 🔐 [Sicherheit & DB-Crypt](docs/SICHERHEIT.md) | Anmeldung, Header, N8 Guard, Datenbank-Verschlüsselung |
| ⚖️ [Impressum & Datenschutz](docs/IMPRESSUM-DATENSCHUTZ.md) | Angaben des Betreibers pflegen, Vorlage der Datenschutzerklärung, Hinweisbalken |
| 💾 [Backup](docs/BACKUP.md) · ♻️ [Deinstallation](docs/DEINSTALLATION.md) · 🔎 [Fehlersuche](docs/FEHLERSUCHE.md) · ⚙️ [Technik](docs/TECHNIK.md) | |

## Screenshots

| | |
|---|---|
| <img src="docs/screenshots/admin-sa818.png" width="440" alt="SA818"> | <img src="docs/screenshots/admin-display-stil.png" width="440" alt="Display – Stil & Optik"> |
| **📡 SA818** – Firmware, Prüfung beim Start, Kanalliste, CTCSS, Squelch, Lautstärke | **🖥️ Display – Stil & Optik** mit Live-Vorschau |
| <img src="docs/screenshots/admin-funkgeraet.png" width="440" alt="Funkgerät & Interface"> | <img src="docs/screenshots/banner-antenne-assistent.png" width="440" alt="Warntafel"> |
| **📻 Funkgerät & Interface** – PTT, Squelch, Pinbelegung | **⚠️ Warntafel** – nie ohne Antenne senden |
| <img src="docs/screenshots/admin-audio-mischpult.png" width="440" alt="Audio – Mischpult"> | <img src="docs/screenshots/admin-audio-einpegeln.png" width="440" alt="Audio – Einpegeln"> |
| **🎚️ Audio – Mischpult** mit Kanalzügen, REC/MUTE und VU-Metern | **🎯 Einpegeln** mit Vorschlag für den Aufnahme-Regler |

## Lizenz

MIT – © Die N8schicht. Siehe [LICENSE](LICENSE).

---

⚖️ [Impressum](IMPRESSUM.md)
