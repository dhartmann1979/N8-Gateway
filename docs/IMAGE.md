<p align="center"><img src="screenshots/image-builder/logo.png" width="600" alt="N8 Gateway Image-Builder"></p>

# 💾 Fertiges SD-Karten-Image – N8 Gateway Image-Builder

Der **N8 Gateway Image-Builder** ist ein Programm für **Windows, macOS und Linux**. Er baut dir in wenigen Minuten ein
SD-Karten-Image, das beim ersten Start **ganz allein** zum laufenden N8 Gateway wird – ohne Tastatur, ohne Bildschirm,
ohne Shell. Danach geht es wie gewohnt im Browser weiter.

**Neu in 1.0.0:** Der Builder zeigt für **jede Platine die komplette Verdrahtung** – SA818, Ton, Display (I2C und SPI)
und die ganze Stiftleiste – als farbigen Schaltplan, den du **als Bild speichern** oder als Text kopieren kannst. Dazu
kommen drei weitere Platinen mit **eingebautem analogem Ton** (NanoPi NEO, NanoPi NEO2 / NEO2 Black, Radxa ROCK Pi S),
eine Platinen-Galerie mit Filter und ein überarbeitetes Design.

<p align="center"><img src="screenshots/image-builder/1-willkommen.png" width="820" alt="N8 Gateway Image-Builder – Willkommen"></p>

## Inhalt

1. [Download](#1-download)
2. [Was die App macht – der robuste Weg](#2-was-die-app-macht--der-robuste-weg)
3. [Schritt für Schritt](#3-schritt-für-schritt)
4. [Unterstützte Platinen und Images](#4-unterstützte-platinen-und-images) · [Verdrahtung je Platine](#verdrahtung-je-platine)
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
| 🐧 Linux DEB / RPM / Arch | `n8-gateway-imagebuilder_…_amd64.deb`, `n8-gateway-imagebuilder-….x86_64.rpm`, `n8-gateway-imagebuilder-…-x86_64.pkg.tar.zst` | `sudo apt install ./….deb`, `sudo dnf install ./….rpm` oder `sudo pacman -U ….pkg.tar.zst`; danach Startmenü → N8 Gateway Image-Builder, im Terminal `n8-gateway-imagebuilder` bzw. `n8image`. Oder die Paketquelle einbinden (unten) |
| 🐧 Linux (x64) | [N8-Gateway-Image-Builder-Linux-x64.tar.gz](https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-Linux-x64.tar.gz) | entpacken, `N8-Gateway-Image-Builder/N8-Gateway-Image-Builder` starten (braucht GTK 3). `./menue-eintrag.sh` legt einen Eintrag mit hochauflösenden Icons im Startmenü an |
| 🍓 Linux ARM64 (Raspberry Pi 4/5 mit 64-Bit-System, ARM-Notebooks) | `n8-gateway-imagebuilder_…_arm64.deb`, `….aarch64.rpm`, `…-aarch64.pkg.tar.zst`, `N8-Gateway-Image-Builder-Linux-arm64.tar.gz` | wie bei x64, nur mit den ARM64-Dateien (`uname -m` zeigt `aarch64`) |
| 🪟 Windows ARM64 | [N8-Gateway-Image-Builder-Windows-arm64.zip](https://github.com/dhartmann1979/N8-Gateway/releases/latest/download/N8-Gateway-Image-Builder-Windows-arm64.zip) | wie Windows x64 |
| ⌨️ Kommandozeile | `n8image-Windows-x64.exe`, `n8image-Windows-arm64.exe`, `n8image-Linux-x64`, `n8image-Linux-arm64`, `n8image-macOS-arm64` | siehe [Abschnitt 7](#7-kommandozeile-n8image) |

**Paketquelle einbinden** (Updates kommen dann mit den normalen System-Updates):

```bash
# Debian, Ubuntu, Mint
curl -fsSL https://dhartmann1979.github.io/adn-frn-server/n8schicht.gpg | sudo tee /usr/share/keyrings/n8schicht.gpg >/dev/null
echo "deb [signed-by=/usr/share/keyrings/n8schicht.gpg] https://dhartmann1979.github.io/adn-frn-server/deb stable main" | sudo tee /etc/apt/sources.list.d/n8schicht.list
sudo apt update && sudo apt install n8-gateway-imagebuilder

# Fedora, openSUSE
sudo curl -fsSL -o /etc/yum.repos.d/n8schicht.repo https://dhartmann1979.github.io/adn-frn-server/n8schicht.repo
sudo dnf install n8-gateway-imagebuilder            # openSUSE: sudo zypper addrepo https://dhartmann1979.github.io/adn-frn-server/n8schicht.repo && sudo zypper install n8-gateway-imagebuilder

# Arch, CachyOS, Manjaro – Schlüssel holen, Fingerabdruck mit der Seite N8-Software vergleichen, dann:
curl -fsSL https://dhartmann1979.github.io/adn-frn-server/n8schicht.asc | sudo pacman-key --add -
sudo pacman-key --lsign-key <Fingerabdruck>
printf '\n[n8schicht]\nServer = https://dhartmann1979.github.io/adn-frn-server/arch/$arch\n' | sudo tee -a /etc/pacman.conf
sudo pacman -Sy n8-gateway-imagebuilder
```

Alle Schritte mit Bildern und Kopier-Knöpfen: **[N8-Software im Portal](https://www.auf-der-nachtschicht.de/software)**.

Das Paket bringt hochauflösende Icons (16–512 px, HiDPI) für **GNOME und KDE** mit; Dock, Taskleiste und Alt+Tab zeigen beim Ausführen das N8-Logo.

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
* **Schreiben auf die SD-Karte** (neu in 1.6.0) macht die App direkt: Laufwerk wählen, bestätigen, schreiben,
  zurücklesen und per SHA-256 prüfen. **Systemlaufwerke werden nie angeboten** (auch nicht mit „alle zeigen“), große
  interne Platten (> 256 GB) nur auf ausdrücklichen Wunsch. Wer lieber **Raspberry Pi Imager** oder **balenaEtcher**
  nimmt, findet die Anleitung darunter.

Was im Image eingetragen wird:

| Datei | Inhalt |
|---|---|
| `dietpi.txt` | unbeaufsichtigte Einrichtung (`AUTO_SETUP_AUTOMATED=1`), Passwort, Gerätename, Sprache, Zeitzone, Tastatur, LAN/WLAN, DHCP oder feste IP, SSH-Server, Pakete `git ca-certificates curl avahi-daemon`, Umfrage aus |
| `dietpi-wifi.txt` | WLAN-Name und -Passwort (nur wenn WLAN gewählt) |
| `dietpiEnv.txt` (Allwinner, Rockchip) | Overlays für **UART, I2C und SPI**, beim Orange Pi Zero / NanoPi NEO auch **`analog-codec`** (analoger Ton, ab 1.6.1), ggf. Device Tree (`fdtfile`) |
| `config.txt` / `cmdline.txt` (Raspberry Pi) | `enable_uart=1`, `dtparam=i2c_arm=on`, `dtparam=spi=on`; serielle Konsole aus `cmdline.txt` entfernt (dort hängt das SA818) |
| `Automation_Custom_Script.sh` | Ersteinrichtung des N8 Gateways ([Abschnitt 6](#6-was-beim-ersten-start-passiert)) |

Bei den Nicht-Raspberry-Images liegen diese Dateien in der kleinen Partition **DIETPISETUP** am Ende des Images.
DietPi übernimmt sie beim ersten Start nur, wenn sie **neuer** sind als die eigenen – die App setzt deshalb den
Zeitstempel auf „jetzt“.

## 3. Schritt für Schritt

### Schritt 1 – Willkommen

Was du brauchst, wie es abläuft, und die wichtigste Regel: **Nie ohne Antenne senden.**

### Schritt 2 – Platine

<p align="center"><img src="screenshots/image-builder/2-platine.png" width="820" alt="Platine wählen – Galerie mit Ton-Filter, Orange Pi Zero mit VoltNode-Belegung"></p>

Alle Platinen als Galerie. Jede Karte zeigt, wie der **Ton** angeschlossen wird:

| Plakette | Bedeutung |
|---|---|
| 🟢 **Analog-Codec ein + aus** / **Analog-Klinke ein + aus** | Ton-Ein- und -Ausgang sind eingebaut – das SA818 hängt **ohne Soundkarte** direkt dran |
| 🟠 **Analog aus + USB-Mikro** | nur ein analoger Ausgang; für den Empfangston eine USB-Soundkarte (CM108) |
| 🔵 **USB-Soundkarte** | Ton komplett über eine USB-Soundkarte (CM108) |

Mit dem Filter **„Analoger Ton eingebaut“** bleiben nur die Platinen, die ohne Zusatzteile auskommen. Darunter der
**Steckbrief**: Modell (z. B. Raspberry Pi 5 oder NanoPi NEO2 Black), DietPi-Image, Schnittstelle des SA818, WLAN,
Ton-Anschluss, ob die Belegung schon an echter Hardware geprüft ist, sowie die vier wichtigsten Pins (RXD, TXD, PTT,
Squelch) mit Knopf **„Komplette Verdrahtung ansehen“**.

<p align="center"><img src="screenshots/image-builder/2-platine-analog.png" width="820" alt="Filter Analoger Ton eingebaut – NanoPi NEO2"></p>

Beim **Orange Pi Zero** ist die Belegung des **VoltNode**-Aufsatzes
([github.com/dhartmann1979/VoltNode](https://github.com/dhartmann1979/VoltNode)) vorbelegt:

| SA818 | Orange Pi Zero | Leitung |
|---|---|---|
| RXD | Pin 8 (PG6, UART1 TX) | `/dev/ttyS1` |
| TXD | Pin 10 (PG7, UART1 RX) | `/dev/ttyS1` |
| PTT | Pin 12 (PA7) | GPIO-Leitung 7, aktiv high |
| SQ (Squelch) | Pin 26 (PA10) | GPIO-Leitung 10, aktiv high |
| Ton | analoger Codec (Line-Out → MIC_IN, AF_OUT → MIC1), eingeschaltet per Overlay `analog-codec` + `CONFIG_SOUNDCARD=h3-analogue` | `plughw:CARD=Codec,DEV=0` |

Mit eingeschalteter Vorbelegung startet das Gateway schon fertig eingestellt. Alles bleibt im Webinterface änderbar.

<details><summary>Raspberry Pi (Bild)</summary>
<p align="center"><img src="screenshots/image-builder/2-platine-rpi.png" width="820" alt="Platine Raspberry Pi"></p>
</details>

### Schritt 3 – Verdrahtung (neu)

<p align="center"><img src="screenshots/image-builder/3-verdrahtung.png" width="820" alt="Verdrahtung SA818 am Orange Pi Zero"></p>

Für die gewählte Platine zeigt der Builder **fünf Pläne** – links die Platine, rechts das Gerät, dazwischen farbige
Leitungen mit Pfeil in Signalrichtung und den nötigen Bauteilen:

| Reiter | Inhalt |
|---|---|
| 📡 **Funkmodul SA818** | UART über Kreuz (TX → RXD, RX ← TXD), PTT, Squelch (SQ), PD an 3,3 V, VBAT an 5 V, Masse, Antenne, H/L (Sendeleistung) |
| 🎚️ **Ton** | AF_OUT → Eingang der Platine (mit 1 µF und Spannungsteiler 10 kΩ/1 kΩ), Ausgang der Platine → MIC_IN (1 µF, 10-kΩ-Trimmer), Masse |
| ▭ **Display I2C** | OLED 0,91″–1,3″ oder Zeichen-LCD: VCC, GND, SCL, SDA |
| 🖥️ **Display SPI** | TFT/OLED: VCC, GND, SCK, MOSI, CS, DC, RST, Hintergrundlicht |
| ▦ **Stiftleiste** | die ganze Leiste farbig nach Verwendung, bei Codec-Platinen zusätzlich die Audio-Leiste |

Unter dem Plan stehen die **Verbindungstabelle**, **„Gut zu wissen“** (z. B. PTT/SQ sind beim SA818 low-aktiv) und eine
**Einkaufsliste**. **Als Bild speichern** legt den Plan als PNG in den Ausgabeordner (`N8-Verdrahtung_<platine>_<reiter>.png`)
– zum Ausdrucken für die Werkbank. **Als Text kopieren** bzw. **Alle Pläne als Text** kopiert die Tabellen in die
Zwischenablage. Belegungen, die noch nicht an echter Hardware geprüft sind, tragen einen gelben Hinweis.

<details><summary>Weitere Pläne (Orange Pi Zero: Ton, Display I2C, Display SPI, Stiftleiste)</summary>

<p align="center"><img src="screenshots/image-builder/verdrahtung-opi-zero-ton.png" width="820" alt="Ton am Orange Pi Zero"></p>
<p align="center"><img src="screenshots/image-builder/verdrahtung-opi-zero-display-i2c.png" width="820" alt="I2C-Display am Orange Pi Zero"></p>
<p align="center"><img src="screenshots/image-builder/verdrahtung-opi-zero-display-spi.png" width="820" alt="SPI-Display am Orange Pi Zero"></p>
<p align="center"><img src="screenshots/image-builder/verdrahtung-opi-zero-stiftleiste.png" width="820" alt="Stiftleiste und 13-Pin-Audio-Leiste des Orange Pi Zero"></p>
</details>

### Schritt 4 – Netzwerk

<p align="center"><img src="screenshots/image-builder/3-netzwerk.png" width="820" alt="Netzwerk"></p>

* **Gerätename** – unter `http://<name>.local/` findest du das Gateway später.
* **LAN** geht immer. **WLAN** zusätzlich mit Name, Passwort und Land.
  Beim **Orange Pi Zero** bitte für den ersten Start trotzdem ein LAN-Kabel nehmen: Der WLAN-Chip XR819 läuft erst
  richtig, wenn das Gateway seinen gepflegten Treiber gebaut hat.
* **IP-Adresse** automatisch (DHCP, empfohlen) oder fest.

### Schritt 5 – System

<p align="center"><img src="screenshots/image-builder/4-system.png" width="820" alt="System"></p>

Es gibt **zwei verschiedene Zugänge**:

| | Benutzer | Passwort |
|---|---|---|
| System (SSH, Konsole) | `root` und `dietpi` | das hier vergebene **System-Passwort** |
| Weboberfläche | `n8schicht` | `n8schicht` – muss beim ersten Anmelden geändert werden |

Außerdem: Zeitzone, Systemsprache, Tastatur, SSH-Server (Dropbear oder OpenSSH), Titel und Port der Weboberfläche.
Unter **Erweitert**: Debian-Version, Zweig des Repos und ein eigenes, schon geladenes DietPi-Image.

### Schritt 6 – Image bauen

<p align="center"><img src="screenshots/image-builder/5-bauen.png" width="820" alt="Image bauen"></p>

Zusammenfassung prüfen, Ordner wählen (Vorgabe: *Downloads*), **Image bauen**. Die App zeigt jeden Schritt mit
Fortschritt. Das fertige Image ist etwa 1–2 GB groß.

### Schritt 7 – SD-Karte

<p align="center"><img src="screenshots/image-builder/6-sd-karte.png" width="820" alt="SD-Karte direkt schreiben"></p>

**Direkt aus der App (neu in 1.6.0):**

1. microSD-Karte in den Kartenleser stecken, **Aktualisieren** drücken.
2. Die Karte in der Liste anklicken. Gezeigt werden nur Wechseldatenträger und USB-/SD-Laufwerke bis 256 GB.
   **Systemlaufwerke** (eingehängt als `/`, `/boot`, `/home`, `/usr` … bzw. Windows-Start-/Systemplatte,
   macOS-Startvolume) **fehlen immer** – auch mit dem Haken „Auch interne und große Laufwerke zeigen“.
3. **Auf SD-Karte schreiben** → Sicherheitsabfrage: Gerät, Name und Größe prüfen, Haken „Ja, alles auf diesem
   Laufwerk darf gelöscht werden“ setzen, **Jetzt schreiben**.
4. Das System fragt **einmal** nach dem Administrator-Passwort (Linux: `pkexec`/Polkit, macOS: Systemdialog,
   Windows: Benutzerkontensteuerung).
5. Die App hängt die Karte aus, schreibt (MB/s und Restzeit) und liest danach alles zurück. Erst wenn die
   **SHA-256-Prüfsumme** von Image und Karte gleich ist, steht dort **Fertig ✓**.

<p align="center">
  <img src="screenshots/image-builder/6-sd-karte-schreiben.png" width="400" alt="Schreiben mit Fortschritt">
  <img src="screenshots/image-builder/6-sd-karte-fertig.png" width="400" alt="Geschrieben und geprüft">
</p>

**Abbrechen** ist jederzeit möglich – die Karte ist danach unbrauchbar und muss neu geschrieben werden.
Ist die Karte kleiner als das Image, lässt die App sie gar nicht erst auswählen.

**Andere Wege:** Wer keine Administrator-Rechte hat, nimmt den
**[Raspberry Pi Imager](https://www.raspberrypi.com/software/)** (funktioniert für alle Platinen):
*Betriebssystem wählen → Eigenes Image → Datei wählen → SD-Karte wählen*. Bei der Frage nach
**OS-Anpassungen „Nein“** wählen – die Einstellungen stecken schon im Image. Alternativ
**[balenaEtcher](https://etcher.balena.io/)** oder `dd`.

> ⚠️ **Windows** fragt nach dem Schreiben oft, ob der Datenträger formatiert werden soll – **Abbrechen!**

### Schritt 8 – Erster Start

<p align="center"><img src="screenshots/image-builder/7-erster-start.png" width="820" alt="Erster Start"></p>

1. **Antenne** (oder Dummy-Load) an das SA818.
2. SD-Karte einstecken, LAN-Kabel anschließen, **Strom an**.
3. **15–30 Minuten warten** (Orange Pi Zero mit WLAN-Treiber etwas länger). Am Ende startet die Platine einmal neu.
4. Im Browser **`http://<name>.local/`** öffnen (oder die IP aus dem Router), mit **n8schicht / n8schicht** anmelden,
   neues Passwort setzen – der **Einrichtungsassistent** übernimmt.

## 4. Unterstützte Platinen und Images

| Platine | DietPi-Image | SA818 | Ton | Hinweis |
|---|---|---|---|---|
| **Orange Pi Zero / Zero LTS** (H2+/H3) ⭐ | `NanoPiNEO-ARMv7` + Armbian-U-Boot | `/dev/ttyS1` | 🟢 Codec, 13-Pin-Leiste | [Bootloader-Tausch](#5-orange-pi-zero-1-und-zero-2-bootloader-tausch), VoltNode-Vorbelegung, an Hardware geprüft |
| **NanoPi NEO** (H3) 🆕 | `NanoPiNEO-ARMv7` | `/dev/ttyS1` | 🟢 Codec, 4-polige Audio-Leiste | offizielles Image, 24-Pin-Header |
| **NanoPi NEO2 / NEO2 Black** (H5) 🆕 | `NanoPiNEO2-ARMv8` / `NanoPiNEO2Black-ARMv8` | `/dev/ttyS1` | 🟢 Codec, 4-polige Audio-Leiste (anders belegt als NEO) | offizielles Image, 64 Bit |
| **Radxa ROCK Pi S** (RK3308) 🆕 | `ROCKPiS-ARMv8` | `/dev/ttyS3` | 🟢 Codec, Header 2 | SA818 an UART3 (Header 2, Pin 39/40), Konsole bleibt UART0; I2C1/SPI2 per eigenem Overlay |
| **ASUS Tinker Board / S** (RK3288) | `ASUSTB-ARMv7` | `/dev/ttyS1` | 🟢 3,5-mm-Headset-Buchse (CTIA) | Konsole bleibt auf UART2 (Pin 32/33) |
| **Orange Pi Zero 2** (H616) | `OrangePiZero3-ARMv8` + Armbian-U-Boot | `/dev/ttyS5` | 🟠 Line-Out + USB-Mikro | [Bootloader-Tausch](#5-orange-pi-zero-1-und-zero-2-bootloader-tausch) |
| **Orange Pi Zero 3** (H618) | `OrangePiZero3-ARMv8` | `/dev/ttyS5` | 🟠 Line-Out + USB-Mikro | offizielles Image |
| **Raspberry Pi 3 / 4 / 400 / Zero 2 W** | `RPi234-ARMv8` | `/dev/serial0` | 🔵 USB-Soundkarte | |
| **Raspberry Pi 5 / 500** | `RPi5-ARMv8` | `/dev/serial0` | 🔵 USB-Soundkarte | |
| **Raspberry Pi 2** | `RPi2-ARMv7` | `/dev/serial0` | 🔵 USB-Soundkarte | |
| **Raspberry Pi 1 B+ / Zero / Zero W** | `RPi1-ARMv6` | `/dev/serial0` | 🔵 USB-Soundkarte | |

**Warum diese Platinen?** Gesucht waren Einplatinenrechner, die einen **analogen Audio-Codec mit Ein- und Ausgang**
schon an Bord haben und für die es ein **offizielles DietPi-Image** gibt – dann braucht es außer dem SA818 und ein paar
passiven Bauteilen nichts. Das trifft auf die Allwinner H2+/H3/H5 (Orange Pi Zero, NanoPi NEO/NEO2), den Rockchip RK3308
(ROCK Pi S) und das Tinker Board (Headset-Buchse) zu. Die Zero 2/3 (H616/H618) führen nur den Ausgang heraus, der
Raspberry Pi hat gar keinen analogen Eingang.

> ℹ️ Die Belegungen von NanoPi NEO/NEO2, ROCK Pi S, Tinker Board und Orange Pi Zero 2/3 stammen aus den Unterlagen der
> Hersteller (FriendlyELEC-Wiki, Radxa-Doku) und sind **an echter Hardware noch ungeprüft**. Die Images selbst baut und
> prüft der wöchentliche Probebau. Rückmeldungen bitte als Issue.

### Verdrahtung je Platine

Der Reiter **Ton** im Builder für jede Platine mit eingebautem Codec:

| Platine | Empfang (SA818 AF_OUT →) | Senden (→ SA818 MIC_IN) | Masse |
|---|---|---|---|
| Orange Pi Zero | 13-Pin-Leiste Pin 12 **MIC-P** (Pin 11 MIC-N an Masse) | Pin 8 **LINEOUT-L** | Pin 2 |
| NanoPi NEO | Audio-Leiste Pin 4 **MICIN1P** (Pin 3 MICIN1N an Masse) | Pin 1 **LINEOUT-L** | Stiftleiste Pin 6 |
| NanoPi NEO2 / Black | Audio-Leiste Pin 1 **MIC-P** (Pin 2 MIC-N an Masse) | Pin 4 **LINEOUT-L** | Stiftleiste Pin 6 |
| ROCK Pi S | Header 2 Pin 50 **MICP1** (Pin 49 MICN1 an Masse) | Pin 52 **LINEOUT_L** | Pin 27 |
| Tinker Board / S | Klinke **Hülse** (Mikrofon) | Klinke **Spitze** (Kopfhörer links) | Ring 2 |

<table><tr>
<td><img src="screenshots/image-builder/verdrahtung-nanopi-neo-ton.png" alt="NanoPi NEO – Ton"></td>
<td><img src="screenshots/image-builder/verdrahtung-rockpi-s-ton.png" alt="ROCK Pi S – Ton"></td>
</tr><tr>
<td><img src="screenshots/image-builder/verdrahtung-tinker-ton.png" alt="Tinker Board – Ton"></td>
<td><img src="screenshots/image-builder/verdrahtung-rpi-ton.png" alt="Raspberry Pi – Ton über USB-Soundkarte"></td>
</tr></table>

<details><summary>ROCK Pi S: SA818 und beide Stiftleisten</summary>
<p align="center"><img src="screenshots/image-builder/verdrahtung-rockpi-s-sa818.png" width="820" alt="ROCK Pi S – SA818 an UART3"></p>
<p align="center"><img src="screenshots/image-builder/verdrahtung-rockpi-s-stiftleiste.png" width="820" alt="ROCK Pi S – Header 1 und 2"></p>
</details>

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

**Geht etwas schief** (kein Internet, Paketquelle gestört, Webinterface antwortet nicht), richtet die Ersteinrichtung
den Dienst **`n8gateway-firstboot`** ein: er wiederholt sie bei jedem Start, höchstens 5-mal, und entfernt sich nach
Erfolg selbst. Die Anmeldemeldung nennt dann Fehler, Versuch und die Befehle zum Prüfen. Ausführlich:
[Fehlersuche → Webinterface nach dem ersten Start](FEHLERSUCHE.md#webinterface-nach-dem-ersten-start-eines-images-nicht-erreichbar).

Prüfen auf dem Gerät (per SSH):

```bash
cat /var/lib/n8gateway/firstboot.json      # {"ok": true, …} = fertig
systemctl status n8gateway                 # Dienst läuft?
journalctl -u n8gateway -n 50 --no-pager   # Meldungen des Gateways
```

## 7. Kommandozeile `n8image`

Gleicher Kern wie die App – praktisch für Skripte oder ohne grafische Oberfläche:

```bash
n8image boards                                    # Platinen und Modelle
N8_PASSWORD='geheim123' n8image build --board opi-zero --preset voltnode \
    --hostname funkgw --wifi-ssid Hausnetz --wifi-key 'wlanpasswort'
n8image build --board rpi --variant rpi5 --static 192.168.1.50/24 --gateway 192.168.1.1
n8image check                                     # alle Quellen erreichbar?
n8image wiring --board nanopi-neo                 # Verdrahtung SA818, Ton, Displays als Tabelle (--lang en)
n8image drives                                    # SD-Karten/USB-Laufwerke (--all: auch interne, nie System)
n8image write --image N8-Gateway_….img --device /dev/sdb    # schreiben + prüfen (--no-verify, --yes)
n8image build --board opi-zero … --write /dev/sdb # bauen und gleich auf die Karte schreiben
n8image help                                      # alle Optionen
```

`write` fragt zur Sicherheit nach dem Gerätenamen – genau so, wie er bei `--device` steht (Windows:
`\\.\PhysicalDrive2` oder nur die Nummer aus `n8image drives`). Erst dann wird geschrieben. `--yes` überspringt die Frage – nur in
Skripten verwenden, die das Gerät selbst geprüft haben. Systemlaufwerke lehnt `write` immer ab. Als normaler
Benutzer wird über `pkexec` bzw. den macOS-Dialog nach dem Passwort gefragt; als root (`sudo n8image write …`) geht
es ohne Rückfrage nach dem Passwort.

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
| Gerät bootet, Webinterface kommt nicht | bis 1.4.0: fehlender Compiler unter DietPi (pip scheiterte an `spidev`). Mit 1.5.0 behoben – auf dem Gerät `sudo bash /boot/Automation_Custom_Script.sh`, neues Image nicht nötig. Siehe [Fehlersuche](FEHLERSUCHE.md#webinterface-nach-dem-ersten-start-eines-images-nicht-erreichbar) |
| SD-Karte fehlt in der Liste | **Aktualisieren**; Karte steckt in einem internen Leser, der nicht als Wechseldatenträger gilt → Haken „Auch interne und große Laufwerke zeigen“. Systemlaufwerke erscheinen absichtlich nie |
| „Keine Administrator-Rechte“ beim Schreiben | Linux: Polkit (`pkexec`) fehlt → `sudo n8image write …` oder Raspberry Pi Imager; Passwortdialog abgebrochen → erneut |
| „Prüfung fehlgeschlagen“ | Karte oder Kartenleser defekt/gefälscht – andere Karte nehmen; kein Gerät damit starten |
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
  `test/wiring_test.dart` prüft die Verdrahtung jeder Platine (UART über Kreuz, Ton, Displays, kein Pin doppelt).
* Verdrahtung: Pins, Ton-Anschluss (`audio`) und SA818-Belegung (`sa818`) stehen in `image/boards.json`, die Pläne
  rechnet `builder/lib/core/wiring.dart` aus (gleich für App und `n8image wiring`), gezeichnet von `lib/ui/wiring_view.dart`.
* Screenshots: `flutter build linux --release`, dann z. B.
  `bash tool/screenshots.sh ../docs/screenshots/image-builder 3-verdrahtung N8_PAGE=2 N8_BOARD=opi-zero N8_TAB=0 N8_WINDOW_HEIGHT=1760`
  (`N8_TAB` 0–4 = Reiter der Verdrahtung, `N8_FILTER=analog`, `N8_LANG=en`, `N8_DEMO=1`, `N8_DONE=1`).
* Workflows: **Image-Builder** (Tests, Apps für Windows/macOS/Linux, CLI, Release) und **Image-Probebau** (echte
  DietPi-Images).
