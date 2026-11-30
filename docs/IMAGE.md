<p align="center"><img src="screenshots/image-builder/logo.png" width="600" alt="N8 Gateway Image-Builder"></p>

# 💾 Fertiges SD-Karten-Image – N8 Gateway Image-Builder

Der **N8 Gateway Image-Builder** ist ein Programm für **Windows, macOS und Linux**. Er baut dir in wenigen Minuten ein
SD-Karten-Image, das beim ersten Start **ganz allein** zum laufenden N8 Gateway wird – ohne Tastatur, ohne Bildschirm,
ohne Shell. Danach geht es wie gewohnt im Browser weiter.

<p align="center"><img src="screenshots/image-builder/1-willkommen.png" width="820" alt="N8 Gateway Image-Builder – Willkommen"></p>

## Inhalt

1. [Download](#1-download)
2. [Was die App macht – der robuste Weg](#2-was-die-app-macht--der-robuste-weg)
3. [Schritt für Schritt](#3-schritt-für-schritt)
4. [Unterstützte Platinen und Images](#4-unterstützte-platinen-und-images)
5. [Orange Pi Zero 1 und Zero 2: Bootloader-Tausch](#5-orange-pi-zero-1-und-zero-2-bootloader-tausch)
6. [Was beim ersten Start passiert](#6-was-beim-ersten-start-passiert)
7. [Kommandozeile `n8image`](#7-kommandozeile-n8image)
8. [Fehlersuche](#8-fehlersuche)
9. [Für Entwickler](#9-für-entwickler)

## 1. Download

Fertige Programme hängen an jedem **[Release](https://github.com/dhartmann1979/N8-Gateway/releases/latest)** und werden
bei jeder neuen Version automatisch von GitHub Actions gebaut. Die Links unten zeigen immer auf die neueste Version.
Das blaue SD-Karten-Symbol mit der Pille **IMAGE-BUILDER** ist das Erkennungszeichen der App – im Startmenü, im Dock
und in der Taskleiste.

<p align="center"><img src="screenshots/image-builder/app-icon.png" width="128" alt="App-Symbol N8 Gateway Image-Builder"></p>

| System | Download | Start |
|---|---|---|
| 🪟 Windows 10/11 (64 Bit) | [N8-Gateway-Image-Builder-Windows-x64.zip](https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-Windows-x64.zip) | entpacken, `N8-Gateway-Image-Builder.exe` starten. Meldet Windows „Der Computer wurde geschützt“: *Weitere Informationen → Trotzdem ausführen* |
| 🍎 macOS 12 oder neuer | [N8-Gateway-Image-Builder-macOS.zip](https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-macOS.zip) | entpacken, „N8 Gateway Image-Builder“ in *Programme* ziehen, **beim ersten Mal Rechtsklick → Öffnen** (die App ist nicht von Apple signiert) |
| 🐧 Linux (x64) | [N8-Gateway-Image-Builder-Linux-x64.tar.gz](https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-Linux-x64.tar.gz) | entpacken, `N8-Gateway-Image-Builder/N8-Gateway-Image-Builder` starten (braucht GTK 3). `./menue-eintrag.sh` legt einen Eintrag mit Symbol im Startmenü an |
| ⌨️ Kommandozeile | `n8image-Windows-x64.exe`, `n8image-Linux-x64`, `n8image-macOS-arm64` | siehe [Abschnitt 7](#7-kommandozeile-n8image) |

Administratorrechte braucht die App **nicht**.

## 2. Was die App macht – der robuste Weg

Statt ein eigenes Betriebssystem zu bauen, nimmt der Image-Builder **das offizielle DietPi-Image** für deine Platine
und ändert nur ein paar Textdateien darin. Das ist der robusteste Weg: Kernel, Treiber und Updates kommen weiter von
DietPi, das N8 Gateway kommt beim ersten Start frisch aus diesem Repo.

```
dietpi.com ──► DietPi_<Platine>-Trixie.img.xz ──► SHA-256 prüfen ──► entpacken
                                                                        │
         Armbian-U-Boot (nur Orange Pi Zero 1/2) ──────────────────────►│
                                                                        ▼
        dietpi.txt · dietpi-wifi.txt · dietpiEnv.txt / config.txt · Automation_Custom_Script.sh
                                                                        │
                                                                        ▼
                                               N8-Gateway_<modell>_<name>_<datum>.img
```

* **Nichts Großes im Repo:** Images und Bootloader werden beim Bauen von den offiziellen Servern geladen
  (`dietpi.com/downloads/images`, `apt.armbian.com`) und über ihre **SHA-256-Prüfsummen** kontrolliert.
* **Kein Einhängen, kein root:** Die App liest die Partitionstabelle (MBR/GPT) und ändert die FAT-Partition mit den
  Konfigurationsdateien direkt in der Image-Datei – mit einem eigenen FAT12/16/32-Treiber, der gegen `mkfs.fat`,
  `mtools` und `fsck.fat` getestet ist. Deshalb funktioniert alles gleich unter Windows, macOS und Linux.
* **Zwischenspeicher:** Das DietPi-Image wird nur einmal geladen. Ein zweites Image (z. B. für ein weiteres Gateway)
  ist in einer Minute fertig. Abgebrochene Downloads werden fortgesetzt.
* **Datenschutz:** WLAN- und System-Passwort landen nur im Image auf deinem Computer.
* **Schreiben auf die SD-Karte** übernimmt ein bewährtes Programm (**Raspberry Pi Imager** oder **balenaEtcher**).
  Die App zeigt, wie – so kann kein Programmfehler versehentlich die falsche Festplatte löschen.

Was im Image eingetragen wird:

| Datei | Inhalt |
|---|---|
| `dietpi.txt` | unbeaufsichtigte Einrichtung (`AUTO_SETUP_AUTOMATED=1`), Passwort, Gerätename, Sprache, Zeitzone, Tastatur, LAN/WLAN, DHCP oder feste IP, SSH-Server, Pakete `git ca-certificates curl avahi-daemon`, Umfrage aus |
| `dietpi-wifi.txt` | WLAN-Name und -Passwort (nur wenn WLAN gewählt) |
| `dietpiEnv.txt` (Allwinner, Rockchip) | Overlays für **UART, I2C und SPI**, ggf. Device Tree (`fdtfile`) |
| `config.txt` / `cmdline.txt` (Raspberry Pi) | `enable_uart=1`, `dtparam=i2c_arm=on`, `dtparam=spi=on`; serielle Konsole aus `cmdline.txt` entfernt (dort hängt das SA818) |
| `Automation_Custom_Script.sh` | Ersteinrichtung des N8 Gateways ([Abschnitt 6](#6-was-beim-ersten-start-passiert)) |

Bei den Nicht-Raspberry-Images liegen diese Dateien in der kleinen Partition **DIETPISETUP** am Ende des Images.
DietPi übernimmt sie beim ersten Start nur, wenn sie **neuer** sind als die eigenen – die App setzt deshalb den
Zeitstempel auf „jetzt“.

## 3. Schritt für Schritt

### Schritt 1 – Willkommen

Was du brauchst, wie es abläuft, und die wichtigste Regel: **Nie ohne Antenne senden.**

### Schritt 2 – Platine

<p align="center"><img src="screenshots/image-builder/2-platine.png" width="820" alt="Platine wählen – Orange Pi Zero mit VoltNode-Belegung"></p>

Platine anklicken, beim Raspberry Pi das Modell wählen. Die App zeigt eine **Draufsicht**, die **Anschlusstabelle für
das SA818** und die ganze **Stiftleiste** (UART cyan, PTT orange, Squelch pink).

Beim **Orange Pi Zero** ist die Belegung des **VoltNode**-Aufsatzes
([github.com/dhartmann1979/VoltNode](https://github.com/dhartmann1979/VoltNode)) vorbelegt:

| SA818 | Orange Pi Zero | Leitung |
|---|---|---|
| RXD | Pin 8 (PG6, UART1 TX) | `/dev/ttyS1` |
| TXD | Pin 10 (PG7, UART1 RX) | `/dev/ttyS1` |
| PTT | Pin 12 (PA7) | GPIO-Leitung 7, aktiv high |
| SQ (Squelch) | Pin 26 (PA10) | GPIO-Leitung 10, aktiv high |
| Ton | analoger Codec (Line-Out → MIC_IN, AF_OUT → MIC1) | `plughw:CARD=Codec,DEV=0` |

Mit eingeschalteter Vorbelegung startet das Gateway schon fertig eingestellt. Alles bleibt im Webinterface änderbar.

<details><summary>Raspberry Pi (Bild)</summary>
<p align="center"><img src="screenshots/image-builder/2-platine-rpi.png" width="820" alt="Platine Raspberry Pi"></p>
</details>

### Schritt 3 – Netzwerk

<p align="center"><img src="screenshots/image-builder/3-netzwerk.png" width="820" alt="Netzwerk"></p>

* **Gerätename** – unter `http://<name>.local/` findest du das Gateway später.
* **LAN** geht immer. **WLAN** zusätzlich mit Name, Passwort und Land.
  Beim **Orange Pi Zero** bitte für den ersten Start trotzdem ein LAN-Kabel nehmen: Der WLAN-Chip XR819 läuft erst
  richtig, wenn das Gateway seinen gepflegten Treiber gebaut hat.
* **IP-Adresse** automatisch (DHCP, empfohlen) oder fest.

### Schritt 4 – System

<p align="center"><img src="screenshots/image-builder/4-system.png" width="820" alt="System"></p>

Es gibt **zwei verschiedene Zugänge**:

| | Benutzer | Passwort |
|---|---|---|
| System (SSH, Konsole) | `root` und `dietpi` | das hier vergebene **System-Passwort** |
| Weboberfläche | `n8schicht` | `n8schicht` – muss beim ersten Anmelden geändert werden |

Außerdem: Zeitzone, Systemsprache, Tastatur, SSH-Server (Dropbear oder OpenSSH), Titel und Port der Weboberfläche.
Unter **Erweitert**: Debian-Version, Zweig des Repos und ein eigenes, schon geladenes DietPi-Image.

### Schritt 5 – Image bauen

<p align="center"><img src="screenshots/image-builder/5-bauen.png" width="820" alt="Image bauen"></p>

Zusammenfassung prüfen, Ordner wählen (Vorgabe: *Downloads*), **Image bauen**. Die App zeigt jeden Schritt mit
Fortschritt. Das fertige Image ist etwa 1–2 GB groß.

### Schritt 6 – SD-Karte

<p align="center"><img src="screenshots/image-builder/6-sd-karte.png" width="820" alt="SD-Karte schreiben"></p>

Empfohlen ist der **[Raspberry Pi Imager](https://www.raspberrypi.com/software/)** (funktioniert für alle Platinen):
*Betriebssystem wählen → Eigenes Image → Datei wählen → SD-Karte wählen*. Bei der Frage nach
**OS-Anpassungen „Nein“** wählen – die Einstellungen stecken schon im Image. Alternativ
**[balenaEtcher](https://etcher.balena.io/)** oder `dd`.

> ⚠️ **Windows** fragt nach dem Schreiben oft, ob der Datenträger formatiert werden soll – **Abbrechen!**

### Schritt 7 – Erster Start

<p align="center"><img src="screenshots/image-builder/7-erster-start.png" width="820" alt="Erster Start"></p>

1. **Antenne** (oder Dummy-Load) an das SA818.
2. SD-Karte einstecken, LAN-Kabel anschließen, **Strom an**.
3. **15–30 Minuten warten** (Orange Pi Zero mit WLAN-Treiber etwas länger). Am Ende startet die Platine einmal neu.
4. Im Browser **`http://<name>.local/`** öffnen (oder die IP aus dem Router), mit **n8schicht / n8schicht** anmelden,
   neues Passwort setzen – der **Einrichtungsassistent** übernimmt.

## 4. Unterstützte Platinen und Images

| Platine | DietPi-Image | SA818 | Hinweis |
|---|---|---|---|
| **Orange Pi Zero / Zero LTS** (H2+/H3) ⭐ | `NanoPiNEO-ARMv7` + Armbian-U-Boot | `/dev/ttyS1` | [Bootloader-Tausch](#5-orange-pi-zero-1-und-zero-2-bootloader-tausch), VoltNode-Vorbelegung |
| **Orange Pi Zero 2** (H616) | `OrangePiZero3-ARMv8` + Armbian-U-Boot | `/dev/ttyS5` | [Bootloader-Tausch](#5-orange-pi-zero-1-und-zero-2-bootloader-tausch) |
| **Orange Pi Zero 3** (H618) | `OrangePiZero3-ARMv8` | `/dev/ttyS5` | offizielles Image |
| **Raspberry Pi 3 / 4 / 400 / Zero 2 W** | `RPi234-ARMv8` | `/dev/serial0` | |
| **Raspberry Pi 5 / 500** | `RPi5-ARMv8` | `/dev/serial0` | |
| **Raspberry Pi 2** | `RPi2-ARMv7` | `/dev/serial0` | |
| **Raspberry Pi 1 B+ / Zero / Zero W** | `RPi1-ARMv6` | `/dev/serial0` | |
| **ASUS Tinker Board / S** (RK3288) | `ASUSTB-ARMv7` | `/dev/ttyS1` | Konsole bleibt auf UART2 (Pin 32/33) |

Bevorzugt wird **Debian Trixie**, sonst Bookworm. Die Liste steht in [`image/boards.json`](../image/boards.json).
Der Workflow **Image-Probebau** prüft jede Woche, ob alle Images und Bootloader noch erreichbar sind, und baut
für jede Platine ein echtes Image, das anschließend kontrolliert wird (Konfig-Partition mit `fsck`, Device Tree und
Overlays im Root-Dateisystem vorhanden, Bootloader an der richtigen Stelle).

## 5. Orange Pi Zero 1 und Zero 2: Bootloader-Tausch

DietPi bietet für den **Orange Pi Zero (1)** und den **Zero 2** **kein eigenes Image** mehr an. Der Image-Builder
nimmt deshalb das offizielle Image einer **eng verwandten Platine mit demselben Chip** und macht es passend:

| | Grundlage | Bootloader (offizielles Armbian-Paket) | Device Tree |
|---|---|---|---|
| Zero / Zero LTS | NanoPi NEO (H3) | `linux-u-boot-orangepizero-current` (armhf) | `sun8i-h2-plus-orangepi-zero.dtb` |
| Zero 2 | Orange Pi Zero 3 (H616) | `linux-u-boot-orangepizero2-current` (arm64) | `allwinner/sun50i-h616-orangepi-zero2.dtb` |

* Das Paket wird aus dem Paketindex von `apt.armbian.com` gesucht (neueste Version), über SHA-256 geprüft und
  `u-boot-sunxi-with-spl.bin` daraus wie bei Armbian **ab 8 KiB** in das Image geschrieben (vorher wird der Bereich
  bis 1 MiB geleert).
* `fdtfile=` in `dietpiEnv.txt` wählt den Device Tree der richtigen Platine – er ist im DietPi-Kernel schon enthalten.
* Damit ein späteres Update den Bootloader nicht zurücktauscht, hält die Ersteinrichtung das DietPi-Paket des
  Spender-Boards fest (`apt-mark hold linux-u-boot-nanopineo-current` bzw. `…-orangepizero3-current`).

> ℹ️ Dieser Weg ist **inoffiziell** – DietPi unterstützt die Kombination nicht ausdrücklich. Auf echter Hardware ist er
> beim ersten Release noch nicht erprobt; Rückmeldungen bitte als Issue.

## 6. Was beim ersten Start passiert

1. **DietPi** bootet, vergrößert das Dateisystem, übernimmt die Dateien aus DIETPISETUP bzw. `/boot`, richtet
   Netzwerk, Passwort, Sprache und Zeitzone ein, macht ein Update und installiert `git`, `curl`, `avahi-daemon`.
2. Am Ende startet DietPi **`/boot/Automation_Custom_Script.sh`** – die Ersteinrichtung des N8 Gateways:
   * hält ggf. das Bootloader-Paket fest,
   * wartet auf Netz/DNS, klont dieses Repo nach `/opt/n8gateway-src` (Zweig wie in der App gewählt),
   * startet **`install.sh --auto`** – den gleichen Installer wie von Hand, nur ohne Rückfragen: Pakete,
     UART/I2C/SPI, Dienstbenutzer, beim Orange Pi Zero der **WLAN-Treiber XR819**, Python, Dienst. Titel, Port und
     Vorbelegung (z. B. VoltNode) kommen aus der App,
   * startet die Platine nach 2 Minuten **einmal neu**, wenn Overlays oder Treiber neu sind.
3. Danach läuft das Gateway. Alles Weitere – SA818, Kanal, FRN – im Webinterface mit dem **Einrichtungsassistenten**.

Protokoll: **`/var/lib/n8gateway/firstboot.log`**, Kurzstatus beim Anmelden per SSH (`/etc/motd`) und in
`/var/lib/n8gateway/firstboot.json`. Erneut ausführen: `sudo bash /boot/Automation_Custom_Script.sh`.

## 7. Kommandozeile `n8image`

Gleicher Kern wie die App – praktisch für Skripte oder ohne grafische Oberfläche:

```bash
n8image boards                                    # Platinen und Modelle
N8_PASSWORD='geheim123' n8image build --board opi-zero --preset voltnode \
    --hostname funkgw --wifi-ssid Hausnetz --wifi-key 'wlanpasswort'
n8image build --board rpi --variant rpi5 --static 192.168.1.50/24 --gateway 192.168.1.1
n8image check                                     # alle Quellen erreichbar?
n8image help                                      # alle Optionen
```

Ohne `--password` bzw. `N8_PASSWORD` fragt das Werkzeug verdeckt nach. Downloads landen im Zwischenspeicher
(`--cache`, Vorgabe im Temp-Ordner), `--image` nimmt ein schon geladenes DietPi-Image.

## 8. Fehlersuche

| Problem | Lösung |
|---|---|
| **Weiter** oder die Schritte links reagieren nicht | Fehler bis Version 0.5.0 – die [neueste Version](https://github.com/dhartmann1979/N8-Gateway/releases/latest) laden (ab 0.5.1 behoben) |
| „Kein DietPi-Image …“ | DietPi hat ein Image umbenannt. Neuere App-Version laden; der wöchentliche Probebau meldet solche Änderungen |
| Download bricht ab | erneut auf **Image bauen** – der Download wird fortgesetzt |
| „Prüfsumme stimmt nicht“ | Datei wurde gelöscht, einfach erneut bauen (Netz/Proxy prüfen) |
| Gateway nach 30 min nicht erreichbar | im Router nach dem Gerätenamen suchen; per SSH `cat /var/lib/n8gateway/firstboot.log` |
| `.local`-Name geht nicht | IP aus dem Router nehmen (manche Android-Geräte kennen mDNS nicht) |
| macOS: „App kann nicht geöffnet werden“ | Rechtsklick → Öffnen, oder *Systemeinstellungen → Datenschutz & Sicherheit → Trotzdem öffnen* |
| Orange Pi Zero bootet nicht | Karte neu schreiben; Rückmeldung mit Foto der seriellen Ausgabe (Debug-UART, 115200 Baud) als Issue |

## 9. Für Entwickler

* Quelltext: [`builder/`](../builder/) (Flutter/Dart). Kern ohne Oberfläche in `builder/lib/core/`, Kommandozeile in
  `builder/bin/n8image.dart`.
* Board-Katalog und Ersteinrichtung: [`image/`](../image/). Nach Änderungen dort `dart run tool/embed.dart` im
  Ordner `builder` ausführen (ein Test prüft, dass beides übereinstimmt); Platinenbilder mit
  `python3 tool/make_board_svgs.py` neu zeichnen.
* App-Symbol und Schriftzug: `python3 tool/make_branding.py` (SVG → PNG über Chromium/Playwright) erzeugt
  `assets/logos/app-icon.png`, `image-builder-logo.png`, die macOS-Symbole und `windows/runner/resources/app_icon.ico`.
* Tests: `cd builder && flutter test` (braucht unter Linux `dosfstools`, `mtools`, `xz-utils`).
* Workflows: **Image-Builder** (Tests, Apps für Windows/macOS/Linux, CLI, Release) und **Image-Probebau** (echte
  DietPi-Images).
