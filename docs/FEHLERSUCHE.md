# Fehlersuche

**Zuerst immer:** `sudo /opt/n8gateway/install.sh --diagnose` – zeigt Platine, Version, Dienste, Port, Gruppen des
Dienstbenutzers, alle **Schnittstellen** (`/dev/serial0`, `ttyS*`, `i2c-*`, `spidev*`, `gpiochip*`, `hidraw*`),
**Soundkarten**, einen **I2C-Scan** (Display-Adresse), die gespeicherten SA818-Werte, DB-Crypt und die letzten
Logzeilen; gespeichert in `/tmp/n8gateway-diagnose.txt`, ohne Passwörter.

## Funkmodul (SA818)

| Symptom | Ursache / Lösung |
|---|---|
| „Kein SA818 gefunden“ | **TX/RX gekreuzt?** (Modul-RXD an Platine-TXD, Pin 8). UART eingeschaltet? `ls /dev/ttyS* /dev/serial0` – fehlt sie: `sudo /opt/n8gateway/install.sh --hw` und neu starten. Modul mit Strom (3,3–4,5 V, PD auf HIGH)? |
| „SA818 antwortet auf AT+DMOCONNECT mit nichts“ | serielle Konsole liegt noch auf der UART (Raspberry Pi: `console=serial0` in `cmdline.txt`) – `--hw` nimmt sie herunter; Baudrate 9600 |
| „… lässt sich nicht öffnen: Permission denied“ | Dienstbenutzer nicht in `dialout`: System → 🔐 Berechtigungen & sudo → **Korrigieren** oder `sudo /opt/n8gateway/install.sh --fix-perms` |
| Modul wird bei jedem Start „neu geschrieben“ | ältere Firmware (vor V4) kann die Einstellung nicht zurückmelden – dann wird sie jedes Mal geschrieben; das schadet nicht |
| AFU-Frequenz wird abgelehnt | Frequenz außerhalb 144–146 / 430–440 MHz oder Band passt nicht zum Modul (SA818-U = 70 cm, SA818-V = 2 m) |
| Empfang, aber Squelch öffnet nicht | Squelch-Leitung: SA818 **SQ ist bei Empfang LOW** → *Squelch-GPIO invertieren* an; Squelch-Wert zu hoch; mit Ton: Empfangston muss zum Sender passen |
| Gateway sendet, aber kein Ton | Lautstärke-/Pegelregler (Wiedergabe-Pegel %), MIC_IN-Verkabelung, Pegel FRN → Funk |
| Ton nach FRN zu leise/laut, CTCSS hörbar | Aufnahme-Pegel %, Modul-Lautstärke (6), AGC; Hochpass im Modul und *Funk: Hochpass 300 Hz* an |
| Antwortet nichts beim PTT-Test (428) | Warntafel noch nicht bestätigt – erst Antenne/Dummy-Load anschließen und bestätigen |

## Funkgerät & Interface

| Symptom | Ursache / Lösung |
|---|---|
| „Keine CM108/CM119-Soundkarte gefunden“ | USB-Soundkarte steckt nicht oder ist kein C-Media-Chip; `aplay -l`, `lsusb`. Mit Vorführmodus geht es ohne |
| Orange Pi Zero / NanoPi NEO: `aplay -l` → „keine Soundkarten gefunden“, Audio-Seite: „Cannot get card index for Codec“ | Der analoge Codec ist im Device-Tree aus. Bis 1.6.0 fehlte das Overlay `analog-codec`. Ab **1.6.1** trägt es der Installer ein (auch beim Update): `overlays=… uart1 i2c0 spi-spidev analog-codec` in `/boot/dietpiEnv.txt`, die Codec-Module lädt `/etc/modules-load.d/n8gateway-audio.conf` beim Start; danach **neu starten**. Prüfen: `lsmod | grep -E 'sun4i_codec|sun8i_codec'`. Von Hand: `dietpi-config` → Audio Options → Soundkarte `h3-analogue`. Danach heißt die Karte `Codec` (`plughw:CARD=Codec,DEV=0`) |
| `aplay -l` im Terminal zeigt die Karte, das Webinterface aber „Keine Soundkarte gefunden“ | Bis 1.6.2 wurde die deutsche Ausgabe von `aplay -l` („Karte 0 … Gerät 0“) nicht erkannt. Ab **1.6.3** behoben – Update einspielen. Gegenprobe: `LC_ALL=C aplay -l` |
| „Aufnahme beendet: arecord: pcm_read … Eingabe-/Ausgabefehler (plughw:CARD=Codec…)“ alle 10 s | Beim Orange-Pi-Codec ist keine Aufnahmequelle an – ohne sie läuft der ADC nicht. Ab 1.7.5 schaltet das Gateway „Mic1“ selbst ein (zusätzlich öffnet es den Codec ab 1.7.1 mit 48 kHz). Von Hand: `amixer -c Codec sset Mic1 cap` und `sudo systemctl restart n8gateway`, oder Audio-Seite → Empfehlung setzen. An echter Hardware (Orange Pi Zero, DietPi) bestätigt. |
| PTT über GPIO tut nichts | falsche **Leitungsnummer** (Raspberry Pi: BCM, Orange Pi: (Bank − A) × 32 + Nummer – Tabelle im Webinterface), Pin gehört zu UART/I2C/SPI, `gpio`-Gruppe fehlt (`--fix-perms`) |
| CM108-PTT tut nichts | GPIO der Soundkarte (meist 3), `plugdev`-Rechte auf `/dev/hidraw*` (udev-Regel, `--fix-perms`) |
| Gateway sendet dauernd | Squelch-Logik vertauscht (*invertieren*) oder VOX-Schwelle zu niedrig; *Sende-Höchstdauer* begrenzt das |
| Status-LED bleibt dunkel | 💡 Status-LEDs → **💡 Test**; Meldung „nicht verfügbar“ = Pin von UART/I2C/SPI oder anderem Dienst belegt; LED verpolt oder *aktiv low* falsch; Vorwiderstand |
| VoltNode (Orange Pi Zero) sendet nicht / Squelch tot | 📌 **Belegung übernehmen** (PTT Leitung 7, Squelch Leitung 10, beide nicht invertiert); Soundkarte = Codec des Orange Pi |
| Echo / Ping-Pong | *Sperrzeit nach dem Senden* erhöhen, Squelch-Nachlauf prüfen |

## Audio (🔊 Audio)

| Symptom | Ursache / Lösung |
|---|---|
| **Brummen beim Senden** (FRN → Funk) oder auf FRN, wenn man ins Handfunkgerät spricht | Seit 1.10.0 von selbst behoben (**Brummschutz**): Mithör-Wege aus (Codec: *Mic1*, *Mic2*, *Line In* als Wiedergabe; CM108: *Mic* als Wiedergabe und *AGC*), nur eine AGC je Durchgang, Brumm-Filter 300 Hz zum Sender, SA818-Hochpass wirklich an. Bleibt es: 🔊 Audio → *Mic1 Boost* senken (0 dB statt +24 dB) und *ADC Gain* höher; Netzteil mit sauberer Masse, Funkmodul nicht über die USB-Masse eines Laptops versorgen. Prüfen: `amixer -c Codec scontents` – bei *Mic1* muss `Playback … [off]` stehen |
| **Ticken im Sekundentakt** im Ton (Funk → FRN oder zum Funkgerät) | Bis 1.12 fragte das S-Meter bei offenem Squelch jede Sekunde den RSSI des SA818 über die serielle Leitung ab – jede Abfrage knackt im NF. Ab 1.13.0 von selbst behoben: nur noch **einmal beim Öffnen**, dabei stumm (📡 SA818 → *S-Meter bei Empfang*). Tickt es weiter: dort *Bei Empfang nicht abfragen* wählen; Display (I2C/SPI) und Status-LEDs testweise ausschalten; WLAN-Antenne/Netzteil vom NF-Kabel weg, am Orange Pi Zero möglichst LAN statt WLAN |
| Funkgerät hört seinen eigenen Empfang / Pfeifen | Mithör-Weg an: CM108 „Mic“ als Wiedergabe, Codec „Mic1“ als Wiedergabe – die Seite warnt; **⭐ Empfohlene Einstellung** schaltet ihn aus |
| „Vom Funkgerät“ bleibt bei –, kein Ton nach FRN | Aufnahme-Karte falsch, „Mic“/„Mic1“ *nimmt auf* aus, Squelch geschlossen – **🎧 Aufnahme-Test** zeigt, was ankommt |
| Ton nach FRN verzerrt, Zähler *Übersteuert* steigt | **🎯 Einpegeln** → Vorschlag übernehmen; beim SA818 zusätzlich die Modul-Lautstärke (📡 SA818) senken |
| Kein Ton zum Funkgerät | „Line Out“/„Speaker“ stumm (Warnung), Wiedergabe-Karte falsch – **🔈 Testton ohne PTT** und „Zum Funkgerät“ beobachten |
| Mischpult: „amixer fehlt“ | Paket `alsa-utils` – System → Berechtigungen → **Korrigieren** oder `sudo apt install alsa-utils` |
| Mischpult-Regler springen nach dem Neustart zurück | *Mischpult beim Start setzen* aus oder nichts gespeichert – **💾 Alle Regler speichern** |
| Pegel am Codec 6 dB zu leise, Rauschen | Funkgerät hängt nur an einem Kanal – **🔍 Kanal erkennen** (oder *Aufnahme-Kanal* links/rechts) |
| Im Mischpult leuchtet **MUTE** gelb, kein Ton | Weg ist stumm geschaltet (Funk → FRN / FRN → Funk digital, *Zum Funkgerät* = Line Out/Speaker der Karte aus) – MUTE antippen |
| **REC** unter *Vom Funkgerät* aus, VU-Meter L/R bleiben unten | Aufnahme-Schalter der Karte aus (Codec: Mic1, CM108: Mic) – REC antippen oder **⭐ Empfohlene Einstellung** |
| VU-Meter ruckeln | Die Seite fragt ohne WebSocket nur alle 120 ms ab – Reverse-Proxy muss `/ws/sound` als WebSocket durchreichen (wie `/ws`) |
| Spektrum zeigt viel unter 300 Hz | CTCSS des Funkgeräts kommt durch – beim SA818 *Hochpass* an, sonst 🎚️ Klang & AGC → *Funk: Tiefen-Filter* |
| USB-Soundkarte abgezogen und wieder eingesteckt, kein Ton | Das Gateway öffnet die gewählte Karte von selbst neu (Ereignis „🔌 Soundkarte wieder geöffnet“, spätestens nach ~10 s); bekommt sie eine andere Kartennummer, ist das egal – gewählt wird nach Namen (`CARD=Device`) |
| Orange-Pi-Codec fehlt in der Liste | Codec im System aus: `dietpi-config` → Audio Options → Soundkarte `default` / H3-Codec einschalten, dann neu starten |

## Display

| Symptom | Ursache / Lösung |
|---|---|
| „I2C device not found: /dev/i2c-1“ | I2C nicht eingeschaltet oder anderer Bus: Raspberry Pi **1**, Orange Pi Zero **0**, Zero 3 **3**. `ls /dev/i2c-*`, `sudo i2cdetect -y 0` |
| Display bleibt dunkel, I2C-Scan findet nichts | Verkabelung SDA/SCL (Pin 3/5), 3,3 V; Adresse 0x3C oder 0x3D (**🔎 Suchen**) |
| SPI-Display weiß/bunt/verschoben | DC/RST-Leitung, Treiber und Größe, *Versatz*, *BGR*, *LCD invertieren* (manche ST7789) |
| OLED brennt ein | *Pixelversatz* an, *Abdunkeln* / *Ausschalten nach … s* setzen |

## WLAN am Orange Pi Zero (XR819)

| Symptom | Ursache / Lösung |
|---|---|
| WLAN fällt nach Stunden aus, Gerät nur per LAN/Konsole erreichbar | Chip/Firmware hängt. `sudo /opt/n8gateway/scripts/n8g-wlan.sh status` – „Treiber: aus dem Kernel“ → `sudo /opt/n8gateway/install.sh --wlan`. Der WLAN-Wächter lädt den N8-Treiber danach selbst neu (`/var/lib/n8gateway/wlan.log`) |
| nach jedem Neustart andere IP-Adresse | zufällige MAC des alten Treibers – mit dem N8-Treiber fest (aus der SoC-Seriennummer). Eigene MAC: `macaddr=02:…` in `/etc/modprobe.d/n8-xradio.conf` |
| `wlan0` fehlt nach dem Start, im Log „Firmware Startup Timeout“ | der N8-Treiber versucht es 3× mit SDIO-Reset; bleibt es dabei: Firmware prüfen (`status` → „Firmware fehlt“, Paket `armbian-firmware`), Netzteil (≥ 2 A) prüfen |
| `install` scheitert: „Kernel-Header nicht installierbar“ | Header-Paket passend zum Kernel fehlt im Repository (DietPi: `apt install linux-headers-current-sunxi`). Kernel und Header müssen dieselbe Version haben – ggf. erst `apt full-upgrade` und Neustart |
| Treiberbau scheitert | Protokoll `/tmp/n8g-wlan-build.log` bzw. `/var/lib/dkms/n8-xradio/*/build/make.log` an den Entwickler |
| Wächter lädt ständig neu | höchstens 3× pro Stunde; Router aus? Nur beobachten: `WATCH=0` in `/etc/default/n8g-wlan` |
| Ping-Aussetzer / Audio stockt über WLAN | `cat /sys/module/xradio_wlan/parameters/power_save` muss `N` sein (Stromsparen aus); sonst `install.sh --wlan` und Neustart |

## Webinterface nach dem ersten Start eines Images nicht erreichbar

Die Ersteinrichtung läuft beim ersten Start **im Hintergrund** (DietPi-Update, Pakete, Python) – auf einem Orange Pi
Zero dauert das 20–40 Minuten, auf einem Raspberry Pi 4/5 etwa 10 Minuten. Danach startet die Platine bei Bedarf
einmal neu. Erst dann antwortet das Webinterface. Kommt es danach nicht, per SSH anmelden (Benutzer `root`, Passwort
aus der App) – die Anmeldemeldung zeigt schon den Stand. Dann der Reihe nach:

```bash
cat /var/lib/n8gateway/firstboot.json            # Kurzstatus: {"ok": true, …} = fertig
tail -n 60 /var/lib/n8gateway/firstboot.log      # Protokoll der Ersteinrichtung – Fehler stehen kurz vor dem Ende
systemctl status n8gateway                       # läuft der Dienst? (active (running))
journalctl -u n8gateway -n 50 --no-pager         # Meldungen des Gateways
systemctl status n8gateway-firstboot             # gibt es nur, wenn ein Versuch fehlschlug – wiederholt beim Start
ss -ltnp | grep python                           # auf welchem Port lauscht das Webinterface?
sudo /opt/n8gateway/install.sh --diagnose        # alles zusammen als Bericht (ohne Passwörter)
```

| Befund | Ursache / Lösung |
|---|---|
| Protokoll endet mit `Failed building wheel for spidev` bzw. `No such file or directory: '…-gcc'` | Fehler bis 1.4.0: DietPi installiert keinen Compiler. Ab **1.5.0** behoben – einfach `sudo bash /boot/Automation_Custom_Script.sh` (holt den aktuellen Installer) |
| `cc: fatal error: Getötet … cc1`, `metadata-generation-failed` bei **numpy** | Speichermangel beim Bauen von numpy – bis 1.5.0. Ab **1.5.1** kommen numpy/Pillow aus Debian: `git pull && sudo ./install.sh` im Quellordner bzw. `sudo bash /boot/Automation_Custom_Script.sh` |
| `fatal error: ffi.h: Datei oder Verzeichnis nicht gefunden` bei **cffi** (armv7) | Header von libffi fehlten (DietPi ohne Recommends) – bis 1.5.2. Ab **1.5.3** installiert der Installer `libffi-dev`: `git pull && sudo ./install.sh` |
| „SQLCipher nicht installierbar“ auf armhf | bis 1.5.2: neues `sqlcipher3` baute per Conan selbst. Ab **1.5.3** wird gegen `libsqlcipher-dev` gebaut – Update einspielen (System → Update) bzw. `git pull && sudo ./install.sh` |
| `firstboot.json` fehlt, `firstboot.log` fehlt | DietPi ist mit seiner Ersteinrichtung noch nicht fertig: `tail -f /var/lib/dietpi/logs/dietpi-firstrun-setup.log` |
| „Quelle … ließ sich nicht laden (kein Internet?)“ | Netz/DNS prüfen (`ping -c3 github.com`). Der Dienst `n8gateway-firstboot` versucht es bei jedem Start erneut (bis zu 5-mal), von Hand: `sudo bash /boot/Automation_Custom_Script.sh` |
| „Webinterface antwortet nicht“, Dienst `activating`/`failed` | `journalctl -u n8gateway -n 80` – letzte Zeilen zeigen den Python-Fehler; `sudo /opt/n8gateway/install.sh --fix-perms`, danach `sudo systemctl restart n8gateway` |
| Dienst läuft, Browser erreicht nichts | richtige Adresse? `hostname -I` zeigt die IP, `ss -ltnp` den Port (Standard 80, ist 80 belegt → 8080). `.local`-Namen kennt nicht jedes Gerät – IP nehmen |

## FRN, Dienst, Updates

| Symptom | Ursache / Lösung |
|---|---|
| FRN „Login abgelehnt (WRONG)“ | Admin → 🌐 FRN → **📋 FRN-Fehlerprotokoll** zeigt den Grund. Meist falsches Passwort – **📧 Passwort anfordern** |
| FRN „BLOCK“ | Konto im Raum gesperrt – Raum-Admin fragen |
| FRN: „multiple connections …“ | mit denselben Zugangsdaten läuft noch eine Verbindung (z. B. SvxLink) – beenden |
| Gateway stürzt ab / startet immer wieder neu | Admin → System → **💥 Abstürze**: Art, betroffener Teil (*SA818*, *Funk*, *Display*, *Datenbank ← Funk* …) und vollständiges Protokoll. Konsole: `sudo /opt/n8gateway/scripts/n8-admin.sh crashes` |
| Dienst startet nicht, Ursache unklar | von Hand starten: `sudo systemctl stop n8gateway; cd /opt/n8gateway && sudo -u n8gateway env N8G_DB=/opt/n8gateway/data/gateway.db venv/bin/python -m n8gateway --port 8080` |
| `[Errno 13] … bind on address ('0.0.0.0', 80)` beim Start von Hand | normal – beim Start von Hand fehlt das Port-Recht des Dienstes (`CAP_NET_BIND_SERVICE`); mit `--port 8080` testen |
| Webinterface nach Update nicht erreichbar | `update.sh` stellt die vorige Version automatisch wieder her (Update-Log). Sonst `sudo journalctl -u n8gateway -n 60`, `--diagnose` |
| „sudo nicht eingerichtet“ im Adminportal | einmal `sudo /opt/n8gateway/update.sh` |
| Login n8schicht geht nicht | es gibt schon andere Benutzer. Passwort neu setzen: `echo 'neu12345' \| sudo -u n8gateway env N8G_DB=/opt/n8gateway/data/gateway.db /opt/n8gateway/venv/bin/python -m n8gateway.cli admin n8schicht` |
| Datenbank lässt sich nicht öffnen (DB-Crypt) | Schlüsseldatei `data/.dbkey` fehlt – mit dem Salt wiederherstellen: `… -m n8gateway.cli db-key-recover` (siehe [Handbuch](HANDBUCH.md#-db-crypt)) |
| Webinterface ohne Live-Daten hinter nginx | WebSocket-Weiterleitung fehlt (`Upgrade`/`Connection`-Header, siehe `systemd/nginx-n8gateway.conf`) |
| Update wird zurückgenommen („Weboberfläche wird geprüft“ ✗) | vor 1.7.3 wartete der Installer nur 60 s und der Dialog nur 20 s – auf dem Orange Pi Zero zu kurz (oft lief das Update im Hintergrund weiter). Ab 1.7.4 behoben. Einstellungen bleiben bei Update und Rollback immer erhalten. Ursache sehen: `tail -60 /opt/n8gateway/data/update.log` und `journalctl -u n8gateway -n 80` |

Mehr Details im Log: in `/etc/systemd/system/n8gateway.service` an `ExecStart` ein ` --debug` anhängen,
`systemctl daemon-reload && systemctl restart n8gateway`.
