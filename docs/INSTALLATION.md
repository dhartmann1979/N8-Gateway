# Installation & Update

N8 Gateway wird in **zwei Teilen** eingerichtet:

1. **In der Shell** – läuft seit 1.10.0 **vollständig autonom, ohne eine einzige Rückfrage**, bis das Webinterface
   antwortet: Netzwerk (wartet, bis es steht), Pakete, Schnittstellen (UART, I2C, SPI, Ton), Dienstbenutzer,
   Python-Umgebung, Dienst, Prüfung des Webinterfaces – und, wenn nötig, ein Neustart nach 15 s.
2. **Im Webinterface** – alles Weitere: Funkmodul, Band, Kanal, PTT/Squelch, FRN-Zugang, Display. Ein
   **Einrichtungsassistent** öffnet sich nach dem ersten Login von selbst.

> 🧮 **Python-Pakete:** numpy und Pillow kommen fertig aus Debian (`python3-numpy`, `python3-pil`), der Rest von PyPI –
> nichts Großes wird auf der Platine kompiliert. Bei wenig Arbeitsspeicher schaltet der Installer für diesen Schritt
> vorübergehend 1 GB Auslagerung ein. Dafür installiert er `build-essential`, `meson`, `ninja-build` und `python3-dev`.

> 💾 **Ohne Shell:** Der [N8 Gateway Image-Builder](IMAGE.md) baut ein fertiges Image, das beim ersten Start genau diesen
> Installer unbeaufsichtigt ausführt (`install.sh --auto`). Diese Seite beschreibt den Weg von Hand.

## Voraussetzungen

| | |
|---|---|
| Betriebssystem | **DietPi** (empfohlen), Raspberry Pi OS, Armbian, Debian 12/13 |
| Platine | **Orange Pi Zero / Zero LTS**, **Orange Pi Zero 2 / Zero 3**, **Raspberry Pi** mit 40-Pin-Header (B+, 2, 3, 4, 5, Zero / Zero 2), **ASUS Tinker Board / S**, **NanoPi NEO / NEO2 / NEO2 Black**, **Radxa ROCK Pi S** – x86 geht für Tests auch |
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

Das ist alles – **keine Fragen**, einfach laufen lassen (Orange Pi Zero: 15–30 Minuten). Am Ende steht die Adresse da.
Wer wie früher gefragt werden möchte (Port, Name, eigenes Passwort, DB-Crypt, Backup einspielen): `sudo ./install.sh --fragen`.

![Installer läuft autonom bis zum Webinterface](screenshots/installer-autonom.png)

| Schritt | Inhalt |
|---|---|
| 1 **Netzwerk** | prüft IP-Adresse, Standard-Gateway und Internet. Fehlt es, **wartet** der Installer bis zu 3 Minuten (`N8G_NET_WAIT`), bis DHCP bzw. WLAN steht, und läuft dann weiter. Mit `--fragen` bietet er stattdessen **dietpi-config** (bzw. nmtui / raspi-config) an |
| 2 **Pakete** | python3, venv, libgsm (FRN), sqlite3, espeak-ng (Ansage), alsa-utils (CM108), i2c-tools, gpiod, Schriften |
| 3 **Schnittstellen** | erkennt die Platine und schaltet **UART (SA818), I2C (OLED) und SPI (LCD)** ein: Raspberry Pi über `config.txt` (`enable_uart`, `i2c_arm`, `spi`) und nimmt die serielle Konsole von der UART; Orange Pi über Overlays in `dietpiEnv.txt` / `armbianEnv.txt` (`uart1 i2c0 spi-spidev` und für den analogen Ton `analog-codec` samt `CONFIG_SOUNDCARD=h3-analogue` in `dietpi.txt` – wie *dietpi-config → Audio*, Zero 2/3: `uart5 i2c3-ph spidev1_1` – je nachdem, welche Overlays der Kernel hat; Tinker Board: `uart1 i2c1 spi2 spidev2`; NanoPi NEO/NEO2: `uart1 i2c0 spi-spidev analog-codec`; ROCK Pi S: `uart3` + eigenes Overlay für I2C1/SPI2). Die Originale bleiben als `*.n8g-orig` liegen |
| 4 **Benutzer & Dateien** | Dienstbenutzer `n8gateway` in den Gruppen `dialout audio gpio i2c spi plugdev` (fehlende Gruppen werden angelegt), **udev-Regeln** für GPIO, I2C, SPI, CM108 und Serial (`/etc/udev/rules.d/99-n8gateway.rules`), Programm nach `/opt/n8gateway`. **Orange Pi Zero / Zero LTS:** baut den gepflegten **WLAN-Treiber XR819** (DKMS) und richtet den **WLAN-Wächter** ein – siehe [WLAN am Orange Pi Zero](#wlan-am-orange-pi-zero-xr819) |
| 5 **Python** | venv mit allen Paketen inkl. `luma.oled`/`luma.lcd` (Display) und **SQLCipher** (DB-Crypt), Selbsttest des GSM-Codecs |
| 5a **Backup** | bei Neuinstallation optional eine `.n8gbak`-Datei + Superadmin-Passwort einspielen – dann ist alles wie vorher |
| 6 **Webinterface** | Pinbelegung für die Platine (Orange Pi Zero = VoltNode, Raspberry Pi: PTT, Squelch, SA818-UART, Status-LEDs), Web-Port (Standard **80**; belegt → Vorschlag 8080), Name des Gateways. Standard-Login **n8schicht / n8schicht** – das Webinterface verlangt beim ersten Login ein eigenes Passwort (oder hier gleich setzen) |
| 7 **DB-Crypt** | optional: Datenbank mit SQLCipher verschlüsseln. Der Installer erzeugt ein **Salt**, zeigt es einmal an und lässt es zur Kontrolle eingeben – **aufschreiben!** Geht auch später im Webinterface |
| 8 **Dienst** | systemd-Dienst mit Watchdog, Update-Auslöser, sudo-Freigaben fürs Webinterface (mit `visudo` geprüft), Keep-Alive, Berechtigungsprüfung; fragt, ob z. B. SvxLink abgeschaltet werden soll, damit nicht zwei Programme dasselbe Funkgerät nutzen |

Am Ende prüft der Installer, dass das Webinterface wirklich antwortet, und zeigt die Adresse, z. B.
**`http://192.168.1.50/`**. Wurden Schnittstellen, Ton oder WLAN-Treiber eingerichtet, **startet er nach 15 s selbst neu**
(Strg+C bricht ab, `N8G_NO_REBOOT=1` schaltet das ab) – danach sind `/dev/ttyS1`, `/dev/i2c-0` und die Soundkarte da.
Antwortet das Webinterface nicht, zeigt er Dienststatus und Log und endet mit Rückgabe 4 (`sudo ./install.sh --diagnose`).

Alle Einstellungen liegen danach in `/opt/n8gateway/data/gateway.db`.

## Weiter im Webinterface

1. `http://<IP>/` öffnen, oben rechts **🔐 Anmelden** mit **n8schicht / n8schicht** – danach öffnet sich **🔑 Mein Konto** (wie beim N8 Hotspot): eigenen Benutzernamen und eigenes Passwort setzen, neu anmelden.
2. Die **Warntafel** „Nie ohne Antenne senden“ bestätigen, sobald Antenne bzw. Dummy-Load dran ist.
3. **🧭 Einrichtung starten** – der Assistent fragt in sechs Schritten:
   - **Funkmodul**: SA818 direkt steuern? **70 cm** (SA818-U, PMR446) oder **2 m** (SA818-V, Freenet); 🔎 Modul suchen liest die Firmware
   - **Kanal**: **Lizenzfrei (Standard)** mit Kanalliste oder **Amateurfunk** mit freier Frequenz; CTCSS, Squelch, Lautstärke
   - **Interface**: PTT und Squelch über GPIO, CM108 oder seriell – **📌 Belegung übernehmen** für Orange Pi Zero (VoltNode) und Raspberry Pi
   - **FRN**: Rufzeichen, Name, Ort, Server, Raum, E-Mail, Passwort
   - **Fertig**: Zusammenfassung, Warntafel bestätigen, **Speichern und starten**

Alles lässt sich später unter **⚙️ Admin** fein einstellen – siehe [Handbuch](HANDBUCH.md).

## Installer-Optionen

```bash
sudo /opt/n8gateway/install.sh                 # Update – autonom, alle Einstellungen bleiben
sudo /opt/n8gateway/install.sh --fragen        # mit Rückfragen (Update oder neu einrichten, Port, Passwort, DB-Crypt …)
sudo /opt/n8gateway/install.sh --hw            # UART, I2C, SPI (erneut) einschalten, Gruppen und udev
sudo /opt/n8gateway/install.sh --wlan          # WLAN-Treiber XR819 (Orange Pi Zero) bauen/aktualisieren + Wächter
sudo /opt/n8gateway/install.sh --check-perms   # Berechtigungen und sudo prüfen (ändert nichts)
sudo /opt/n8gateway/install.sh --fix-perms     # … und korrigieren
sudo /opt/n8gateway/install.sh --diagnose      # Fehlerbericht: Platine, Schnittstellen, I2C-Scan, Soundkarten, Log
```

## WLAN am Orange Pi Zero (XR819)

Der **Orange Pi Zero / Zero LTS** hat den WLAN-Chip **XR819**. Sein Treiber (`xradio_wlan`) ist nicht im offiziellen
Kernel, wird nicht mehr weiterentwickelt und ist bekannt instabil. N8 Gateway bringt deshalb eine **gepflegte Fassung**
mit (`drivers/xradio`, Grundlage fifteenhex/xradio) – gebaut und geprüft für **Linux 6.12 bis 7.4**:

* hängt nicht mehr beim **Neustart / Entladen** nach einem Chip-Fehler,
* startet den Chip nach einem Kaltstart bis zu **3× mit SDIO-Reset**, statt WLAN bis zum Handeingriff wegzulassen,
* **feste MAC-Adresse** (aus der SoC-Seriennummer) statt einer zufälligen bei jedem Start – die DHCP-Adresse bleibt,
* **Stromsparen aus** (`power_save=0`): keine verzögerten oder verlorenen Pakete im FRN-Audiostrom,
* Fehler stehen im Kernel-Log (`xradio fatal:`); der **WLAN-Wächter** lädt den Treiber dann neu (setzt den Chip zurück).

Der Installer erledigt das in Schritt 4 von selbst, nur auf Platinen mit XR819 (Zero 2/3 und Raspberry Pi bleiben
unberührt). Gebaut wird per **DKMS** – nach Kernel-Updates automatisch neu. Die Kernel-Header holt der Installer
(DietPi/Armbian: `linux-headers-current-sunxi`); der Bau dauert auf dem Zero einige Minuten. Läuft das Netz während
der Installation über WLAN, wird der neue Treiber erst **nach dem Neustart** aktiv (die Verbindung bleibt solange stehen).

```bash
sudo /opt/n8gateway/scripts/n8g-wlan.sh status     # Chip, Treiber (N8-DKMS oder Kernel), Firmware, MAC, Wächter
sudo /opt/n8gateway/scripts/n8g-wlan.sh install    # bauen/aktualisieren (= install.sh --wlan)
sudo /opt/n8gateway/scripts/n8g-wlan.sh reload     # Treiber neu laden (WLAN kurz weg!)
sudo /opt/n8gateway/scripts/n8g-wlan.sh remove     # N8-Treiber entfernen, Kernel-Treiber gilt wieder
```

Der Wächter (`n8gateway-wlanwatch.timer`, jede Minute) lädt den Treiber neu, wenn er `xradio fatal:` meldet oder –
wenn das Netz über WLAN läuft – der Router 3 Runden nicht antwortet; höchstens 3× pro Stunde. Einstellbar in
`/etc/default/n8g-wlan` (`WATCH=0` nur beobachten, `PING_FAILS=3`, `MAX_RELOADS=3`); Protokoll in
`/var/lib/n8gateway/wlan.log`. Treiber-Optionen (`power_save`, `macaddr`, `init_retries`) stehen in
`/etc/modprobe.d/n8-xradio.conf`. Alle Änderungen am Treiber: [drivers/xradio/N8-PATCHES.md](../drivers/xradio/N8-PATCHES.md).

> **Tipp:** Wo es geht, den Orange Pi Zero per **LAN-Kabel** anschließen – auch der verbesserte XR819 schafft nur
> wenige Mbit/s (für FRN reichen 13 kbit/s).

## Kommandozeile

```bash
CLI="sudo -u n8gateway env N8G_DB=/opt/n8gateway/data/gateway.db /opt/n8gateway/venv/bin/python -m n8gateway.cli"
$CLI board            # Platine, GPIO-Chips, serielle Schnittstellen
$CLI board-preset     # Pinbelegung der erkannten Platine übernehmen (opi-zero = VoltNode, rpi)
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

## Autonom (Standard) und `--auto`

```bash
sudo N8G_TITLE="Funkgateway" N8G_PORT=80 N8G_PRESET=voltnode ./install.sh --auto
```

Ohne Schalter läuft der Installer genauso: alle Fragen werden mit der Vorgabe beantwortet (Ausgabe „→ … (automatisch)“),
Passwörter bleiben leer (das Webinterface verlangt beim ersten Anmelden ein eigenes), apt/dpkg fragen nie nach
(`/etc/apt/apt.conf.d/90n8gateway-noninteractive`: vorhandene Konfigurationsdateien bleiben). Einziger Unterschied von
`--auto`: statt selbst neu zu starten, legt der Installer `/var/lib/n8gateway/reboot.request` an. So arbeitet die Ersteinrichtung der Images vom [N8 Gateway Image-Builder](IMAGE.md).
`N8G_PRESET=voltnode` setzt die Belegung des VoltNode-Aufsatzes (SA818 `/dev/ttyS1`, PTT Leitung 7, Squelch Leitung 10,
Ton über den analogen Codec).
