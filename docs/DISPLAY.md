<p align="center"><img src="logo.png" width="120" alt="N8 Gateway"></p>

# 🖥️ Displays am N8 Gateway – von 0,91″ bis 10,1″

N8 Gateway zeigt auf einem angeschlossenen Display, was am Gateway passiert: wer gerade spricht (Funk → FRN oder
FRN → Funk), Sprechzeit, Pegel, Frequenz/Kanal, FRN-Raum, Uhr und – auf großen Displays – die Liste „Zuletzt gehört“.
Alles im Design der N8schicht und vollständig über die Weboberfläche eingestellt: **⚙️ Admin → 🖥️ Display**.

<p align="center"><img src="screenshots/display-uebersicht.png" width="100%" alt="Alle Displays im Überblick"></p>

## Inhalt

1. [Welche Displays gehen?](#welche-displays-gehen)
2. [Einrichten in drei Schritten](#einrichten-in-drei-schritten)
3. [Zeichen-LCD 16×2 / 20×4 an I2C](#zeichen-lcd-162--204-an-i2c)
4. [OLED an I2C oder SPI](#oled-an-i2c-oder-spi)
5. [TFT an SPI](#tft-an-spi)
6. [Große Displays: HDMI, DSI und SPI mit Kerneltreiber](#große-displays-hdmi-dsi-und-spi-mit-kerneltreiber)
7. [Stil & Optik](#stil--optik)
8. [Alle Vorlagen mit Beispielbildern](#alle-vorlagen-mit-beispielbildern)
9. [Fehlersuche](#fehlersuche)

## Welche Displays gehen?

| Art | Anschluss | Größen | Treiber in N8 Gateway |
|---|---|---|---|
| 🔤 **Zeichen-LCD** mit I2C-Adapter (HD44780 + PCF8574, „LCM1602 IIC“) | I2C | 8×2, **16×2**, 20×2, 16×4, **20×4**, 40×2, 16×1 Zeichen | eigener Treiber, ohne Zusatzpaket |
| ⚫ **OLED** einfarbig / Graustufen / Farbe | I2C oder SPI | 0,91″–3,12″, 64×32 bis 256×64 | luma.oled: SSD1306, SH1106, SSD1305, SSD1309, CH1115, SH1107, SSD1327, SSD1325, SSD1322, SSD1362, SSD1331, SSD1351 |
| 🟦 **TFT-LCD** und einfarbige Grafik-LCDs | SPI | 0,96″–3,5″, 84×48 bis 480×320 | luma.lcd: ST7735, ST7789 (mit Versatz), ILI9341, ILI9486, ILI9488, PCD8544 (Nokia 5110), ST7567, UC1701X |
| 🖥️ **Große Displays** | HDMI, DSI oder SPI mit Kerneltreiber | 2,8″–10,1″ (und größer), 320×240 bis 1920×1080 | Framebuffer `/dev/fbN` – 16, 24 oder 32 Bit |

Ab 480×320 schaltet die Anzeige automatisch auf die **große Aufteilung** um: Kopfzeile mit N8-Kachel, Uhr und
RX/TX/NET, eine große Sprecherkarte mit Pegel und Verlauf und daneben (hochkant: darunter) **„Zuletzt gehört“**.

## Einrichten in drei Schritten

1. **Anschließen** (siehe unten) und I2C bzw. SPI einschalten – der Installer macht das; nachträglich mit
   `sudo /opt/n8gateway/install.sh --hw` oder `dietpi-config` → *Advanced Options*.
2. **⚙️ Admin → 🖥️ Display → 🔌 Hardware**: oben eine **Vorlage (Modell)** wählen. Treiber, Anschluss, Größe und Versatz
   werden passend gesetzt; links erscheint gleich ein **Beispielbild** und darunter, **wie das Display angeschlossen wird**.
   *Display verwenden* einschalten, **💾 Speichern** – das Display startet ohne Neustart des Gateways.
3. **🎨 Stil & Optik**: Farbstil, Schrift, Aufteilung und was angezeigt wird. Die Vorschau zeigt sofort das Ergebnis
   (*Live*, *Ruhe*, *Beispiel Funk*, *Beispiel FRN*).

<p align="center"><img src="screenshots/admin-display-hardware.png" width="90%" alt="Display – Hardware"></p>

Unter **🖼️ Beispiele & Größen** sind alle Vorlagen mit deinem Farbstil nebeneinander zu sehen – ein Klick auf
**Übernehmen** setzt die Vorlage.

<p align="center"><img src="screenshots/admin-display-beispiele-oben.png" width="90%" alt="Beispiele & Größen"></p>

## Zeichen-LCD 16×2 / 20×4 an I2C

Die günstigen blauen oder gelbgrünen Textdisplays mit aufgelötetem I2C-Adapter (PCF8574). N8 Gateway spricht sie direkt
über `/dev/i2c-N` an – im 4-Bit-Betrieb, und es überträgt nur die Zeichen, die sich geändert haben.

| Adapter-Pin | Raspberry Pi / Orange Pi (Header) |
|---|---|
| GND | GND (Pin 6) |
| VCC | **5 V** (Pin 2 oder 4) |
| SDA | SDA (Pin 3) |
| SCL | SCL (Pin 5) |

> ⚠️ **3,3 V-Pegel beachten:** Der Adapter zieht SDA und SCL mit seinen Widerständen auf 5 V. Die GPIOs von Raspberry Pi
> und Orange Pi vertragen nur 3,3 V. Entweder die beiden Pull-up-Widerstände auf dem Adapter auslöten oder einen
> I2C-Pegelwandler (z. B. BSS138-Modul) dazwischen setzen.

- **Adresse:** meist `0x27` (PCF8574), `0x3F` (PCF8574A). **🔎 Suchen** findet sie und schreibt dazu, ob es ein OLED oder ein
  Zeichen-LCD ist.
- **Kontrast:** blaues Poti auf dem Adapter. Sieht man nur Kästchen in der oberen Zeile, Kontrast zurückdrehen.
- **Hintergrundlicht:** schaltet N8 Gateway über den Adapter (P3). Bei Adaptern mit umgekehrter Logik
  *Hintergrundlicht am Adapter → umgekehrt* wählen. *Hintergrundlicht aus nach … s Ruhe* spart Strom.
- **Anzeige:** eigene Zeichen für Pegelbalken (5 Stufen je Zeichen) und Pfeile ↓ Empfang / ↑ Senden; Umlaute aus dem
  Zeichen-ROM.

| 16×2 – Funk → FRN | 16×2 blau – Ruhe | 20×4 – Ruhe | 20×4 gelbgrün – FRN → Funk |
|---|---|---|---|
| <img src="screenshots/display-lcd1602.png" width="220"> | <img src="screenshots/display-lcd1602-blau.png" width="220"> | <img src="screenshots/display-lcd2004.png" width="220"> | <img src="screenshots/display-lcd2004-gruen.png" width="220"> |

Was wo steht:

| Zustand | 2 Zeilen | 4 Zeilen |
|---|---|---|
| Ruhe | Rufzeichen · QRV/OFFLINE – darunter abwechselnd Frequenz + Uhr bzw. FRN-Raum / zuletzt gehört | Titel · R/T/N – Rufzeichen · QRV – Kanal/Frequenz · Uhr – Raum bzw. zuletzt gehört |
| Funk → FRN | ↓ Rufzeichen · Sprechzeit – Pegelbalken | Titel – ↓ Rufzeichen · Sprechzeit – Name · Ort – Pegelbalken |
| FRN → Funk | ↑ Rufzeichen · Sprechzeit – Pegelbalken | wie oben mit ↑ |

<p align="center"><img src="screenshots/admin-display-zeichen-lcd.png" width="90%" alt="Zeichen-LCD einrichten"></p>

## OLED an I2C oder SPI

**I2C (4 Pins):** GND · VCC → 3,3 V (Pin 1) · SDA → Pin 3 · SCL → Pin 5. Adresse `0x3C`, selten `0x3D`.
**SPI (7 Pins):** wie TFT unten, ohne Hintergrundlicht. Einfarbige OLEDs werden ohne Kantenglättung gezeichnet,
damit auch kleine Schrift scharf bleibt; **OLED-Farbe** (weiß, blau, gelb/blau zweifarbig …) gilt nur für Vorschau und
Live-Ansicht. Gegen Einbrennen: *Pixelversatz jede Minute*, *Abdunkeln* und *Ausschalten nach … s Ruhe*.

## TFT an SPI

| Display | Raspberry Pi | Orange Pi Zero |
|---|---|---|
| VCC | 3,3 V (Pin 1/17) | 3,3 V |
| GND | GND | GND |
| SCL / SCK | SCLK (Pin 23) | SPI1 CLK (Pin 23) |
| SDA / MOSI | MOSI (Pin 19) | SPI1 MOSI (Pin 19) |
| CS | CE0 (Pin 24) | SPI1 CS (Pin 24) |
| DC / RS | frei wählbar, Vorgabe GPIO 24 (Pin 18) | frei wählbar |
| RST | frei wählbar, Vorgabe GPIO 25 (Pin 22) | frei wählbar |
| BL / LED | 3,3 V oder eine GPIO (*Hintergrundlicht*) | 3,3 V oder GPIO |

DC, RST und Hintergrundlicht schaltet N8 Gateway selbst über das GPIO-Zeichengerät – das klappt auf Raspberry Pi **und**
Orange Pi. Die Vorlagen bringen die üblichen Werte für **Versatz** (z. B. 1,14″ ST7789: 40/53, 0,96″ ST7735: 1/26) und
**BGR** mit. Ist das Bild trotzdem verschoben, Versatz anpassen; sind Rot und Blau vertauscht, *Farben BGR* umschalten;
sind die Farben invertiert, *Farben invertieren*.

Das 3,5″-ILI9486-Panel kann der luma-Treiber nur hochkant ansteuern – N8 Gateway dreht es für quer selbst um 90°.

## Große Displays: HDMI, DSI und SPI mit Kerneltreiber

Ab etwa 4″ (und für alle HDMI-/DSI-Displays bis 10,1″ und mehr) zeichnet N8 Gateway direkt in den **Framebuffer**:

- **HDMI-Monitor oder -Display (5″, 7″, 10,1″ …)** und das **offizielle 7″-Raspberry-Pi-Display (DSI)** erscheinen als
  `/dev/fb0`.
- **SPI-Panels mit Kerneltreiber** (z. B. 4″ ST7796, 3,5″ „Waveshare 35a“) über ein Overlay in `/boot/config.txt`
  (Raspberry Pi) bzw. `dietpiEnv.txt` – sie erscheinen meist als `/dev/fb1`. Beispiel Raspberry Pi:
  `dtoverlay=mipi-dbi-spi,speed=48000000` mit passender Init-Datei oder `dtoverlay=piscreen` / `waveshare35a`.
- **🔎 Erkennen** listet alle Framebuffer mit Name, Auflösung und Farbtiefe und übernimmt den letzten gefundenen.
- Unterstützt werden 16 Bit (RGB565), 24 Bit und 32 Bit; die Zeilenlänge kommt aus `/sys/class/graphics/fbN/stride`.
- **Helligkeit** über `/sys/class/backlight` (falls vorhanden), **Ausschalten** über `blank`.
- **Drehen** 90/180/270° rechnet N8 Gateway selbst (der Framebuffer kann das nicht).
- Der Dienstbenutzer `n8gateway` braucht die Gruppe `video` – der Installer trägt sie ein.

> 💡 Auf HDMI blinkt sonst der Text-Cursor der Konsole durchs Bild. Abhilfe: `vt.global_cursor_default=0` und
> `consoleblank=0` an die Kernel-Kommandozeile (`/boot/cmdline.txt`) anhängen.

| 3,5″ 480×320 – FRN → Funk | 10,1″ HDMI 1280×800 – Funk → FRN |
|---|---|
| <img src="screenshots/display-ili9486-480x320.png" width="420"> | <img src="screenshots/display-hdmi-1280x800.png" width="420"> |

## Stil & Optik

<p align="center"><img src="screenshots/admin-display-stil.png" width="90%" alt="Stil & Optik"></p>

Farbstile *N8 Nacht*, *OLED Schwarz*, *Bernstein-LCD*, *Grün-LCD*, *Arktis Weiß*, *Hoher Kontrast*; Schriften Rajdhani (N8),
Inter, IBM Plex Sans, Exo 2, Barlow, JetBrains Mono; Aufteilungen *Standard*, *Groß*, *Pegel*, *Minimal*; Ruhebild *Status*,
*Uhr* oder *N8-Logo*. Beim Zeichen-LCD gibt es stattdessen die **Farbe des Moduls** (N8schicht, Blau, Gelbgrün, Schwarz,
Bernstein, Rot) – sie wirkt nur auf Vorschau und Live-Ansicht, das echte Modul hat seine Farbe ja schon.

## Alle Vorlagen mit Beispielbildern

Beispieldaten: DL1ABC spricht vom Funk ins FRN, Kanal PMR K1, Raum Deutschland. Alle Bilder sind mit
`python3 tools/display_examples.py` erzeugt und liegen unter [`screenshots/display/`](screenshots/display/).

### 🔤 Zeichen-LCD (I2C, 2 oder 4 Zeilen)

| Vorlage | Diagonale | Treiber · Anschluss | Größe | Funk → FRN | Ruhe |
|---|---|---|---|---|---|
| `lcd0802` LCD 8×2 (HD44780, I2C-Adapter) | 1,9″ | HD44780 · I2C | 8 Zeichen × 2 Zeilen | <img src="screenshots/display/lcd0802-rx.png" width="260"> | <img src="screenshots/display/lcd0802-idle.png" width="260"> |
| `lcd1602` LCD 16×2 „1602“ (HD44780, I2C-Adapter PCF8574) | 2,6″ | HD44780 · I2C | 16 Zeichen × 2 Zeilen | <img src="screenshots/display/lcd1602-rx.png" width="260"> | <img src="screenshots/display/lcd1602-idle.png" width="260"> |
| `lcd2002` LCD 20×2 (HD44780, I2C-Adapter) | 3,3″ | HD44780 · I2C | 20 Zeichen × 2 Zeilen | <img src="screenshots/display/lcd2002-rx.png" width="260"> | <img src="screenshots/display/lcd2002-idle.png" width="260"> |
| `lcd1604` LCD 16×4 (HD44780, I2C-Adapter) | 2,9″ | HD44780 · I2C | 16 Zeichen × 4 Zeilen | <img src="screenshots/display/lcd1604-rx.png" width="260"> | <img src="screenshots/display/lcd1604-idle.png" width="260"> |
| `lcd2004` LCD 20×4 „2004“ (HD44780, I2C-Adapter PCF8574) | 3,8″ | HD44780 · I2C | 20 Zeichen × 4 Zeilen | <img src="screenshots/display/lcd2004-rx.png" width="260"> | <img src="screenshots/display/lcd2004-idle.png" width="260"> |
| `lcd4002` LCD 40×2 (HD44780, I2C-Adapter) | 6″ | HD44780 · I2C | 40 Zeichen × 2 Zeilen | <img src="screenshots/display/lcd4002-rx.png" width="260"> | <img src="screenshots/display/lcd4002-idle.png" width="260"> |

### ⚫ OLED (I2C/SPI)

| Vorlage | Diagonale | Treiber · Anschluss | Größe | Funk → FRN | Ruhe |
|---|---|---|---|---|---|
| `oled091` 0,91″ OLED 128×32 (SSD1306, I2C) | 0,91″ | SSD1306 · I2C | 128×32 | <img src="screenshots/display/oled091-rx.png" width="180"> | <img src="screenshots/display/oled091-idle.png" width="180"> |
| `oled095c` 0,95″ Farb-OLED 96×64 (SSD1331, SPI) | 0,95″ | SSD1331 · SPI | 96×64 | <img src="screenshots/display/oled095c-rx.png" width="180"> | <img src="screenshots/display/oled095c-idle.png" width="180"> |
| `oled096` 0,96″ OLED 128×64 (SSD1306, I2C) | 0,96″ | SSD1306 · I2C | 128×64 | <img src="screenshots/display/oled096-rx.png" width="180"> | <img src="screenshots/display/oled096-idle.png" width="180"> |
| `oled096spi` 0,96″ OLED 128×64 (SSD1306, SPI, 7 Pins) | 0,96″ | SSD1306 · SPI | 128×64 | <img src="screenshots/display/oled096spi-rx.png" width="180"> | <img src="screenshots/display/oled096spi-idle.png" width="180"> |
| `oled13` 1,3″ OLED 128×64 (SH1106, I2C) | 1,3″ | SH1106 · I2C | 128×64 | <img src="screenshots/display/oled13-rx.png" width="180"> | <img src="screenshots/display/oled13-idle.png" width="180"> |
| `oled15` 1,5″ OLED 128×128 Graustufen (SSD1327, I2C) | 1,5″ | SSD1327 · I2C | 128×128 | <img src="screenshots/display/oled15-rx.png" width="180"> | <img src="screenshots/display/oled15-idle.png" width="180"> |
| `oled15sh` 1,5″ OLED 128×128 (SH1107, I2C) | 1,5″ | SH1107 · I2C | 128×128 | <img src="screenshots/display/oled15sh-rx.png" width="180"> | <img src="screenshots/display/oled15sh-idle.png" width="180"> |
| `oled15c` 1,5″ Farb-OLED 128×128 (SSD1351, SPI) | 1,5″ | SSD1351 · SPI | 128×128 | <img src="screenshots/display/oled15c-rx.png" width="180"> | <img src="screenshots/display/oled15c-idle.png" width="180"> |
| `oled242` 2,42″ OLED 128×64 (SSD1309, I2C/SPI) | 2,42″ | SSD1309 · SPI | 128×64 | <img src="screenshots/display/oled242-rx.png" width="180"> | <img src="screenshots/display/oled242-idle.png" width="180"> |
| `oled312` 3,12″ OLED 256×64 Graustufen (SSD1322, SPI) | 3,12″ | SSD1322 · SPI | 256×64 | <img src="screenshots/display/oled312-rx.png" width="180"> | <img src="screenshots/display/oled312-idle.png" width="180"> |

### 🟦 TFT-LCD (SPI)

| Vorlage | Diagonale | Treiber · Anschluss | Größe | Funk → FRN | Ruhe |
|---|---|---|---|---|---|
| `tft096` 0,96″ IPS 160×80 (ST7735S, SPI) | 0,96″ | ST7735 · SPI | 160×80 | <img src="screenshots/display/tft096-rx.png" width="180"> | <img src="screenshots/display/tft096-idle.png" width="180"> |
| `tft114` 1,14″ IPS 240×135 (ST7789, SPI) | 1,14″ | ST7789 · SPI | 240×135 | <img src="screenshots/display/tft114-rx.png" width="180"> | <img src="screenshots/display/tft114-idle.png" width="180"> |
| `tft13` 1,3″ IPS 240×240 (ST7789, SPI) | 1,3″ | ST7789 · SPI | 240×240 | <img src="screenshots/display/tft13-rx.png" width="180"> | <img src="screenshots/display/tft13-idle.png" width="180"> |
| `tft144` 1,44″ TFT 128×128 (ST7735, SPI) | 1,44″ | ST7735 · SPI | 128×128 | <img src="screenshots/display/tft144-rx.png" width="180"> | <img src="screenshots/display/tft144-idle.png" width="180"> |
| `tft169` 1,69″ IPS 280×240 (ST7789, SPI) | 1,69″ | ST7789 · SPI | 280×240 | <img src="screenshots/display/tft169-rx.png" width="180"> | <img src="screenshots/display/tft169-idle.png" width="180"> |
| `tft18` 1,8″ TFT 160×128 (ST7735, SPI) | 1,8″ | ST7735 · SPI | 160×128 | <img src="screenshots/display/tft18-rx.png" width="180"> | <img src="screenshots/display/tft18-idle.png" width="180"> |
| `tft19` 1,9″ IPS 320×170 (ST7789, SPI) | 1,9″ | ST7789 · SPI | 320×170 | <img src="screenshots/display/tft19-rx.png" width="260"> | <img src="screenshots/display/tft19-idle.png" width="260"> |
| `tft20` 2,0″ IPS 320×240 (ST7789, SPI) | 2″ | ST7789 · SPI | 320×240 | <img src="screenshots/display/tft20-rx.png" width="260"> | <img src="screenshots/display/tft20-idle.png" width="260"> |
| `tft24` 2,4″ TFT 320×240 (ILI9341, SPI) | 2,4″ | ILI9341 · SPI | 320×240 | <img src="screenshots/display/tft24-rx.png" width="260"> | <img src="screenshots/display/tft24-idle.png" width="260"> |
| `tft28` 2,8″ TFT 320×240 (ILI9341, SPI) | 2,8″ | ILI9341 · SPI | 320×240 | <img src="screenshots/display/tft28-rx.png" width="260"> | <img src="screenshots/display/tft28-idle.png" width="260"> |
| `tft32` 3,2″ TFT 320×240 (ILI9341, SPI) | 3,2″ | ILI9341 · SPI | 320×240 | <img src="screenshots/display/tft32-rx.png" width="260"> | <img src="screenshots/display/tft32-idle.png" width="260"> |
| `tft35` 3,5″ TFT 480×320 (ILI9486, SPI – z. B. „3.5inch RPi LCD (A)“) | 3,5″ | ILI9486 · SPI | 480×320 | <img src="screenshots/display/tft35-rx.png" width="260"> | <img src="screenshots/display/tft35-idle.png" width="260"> |
| `tft35b` 3,5″ TFT 480×320 (ILI9488, SPI) | 3,5″ | ILI9488 · SPI | 480×320 | <img src="screenshots/display/tft35b-rx.png" width="260"> | <img src="screenshots/display/tft35b-idle.png" width="260"> |

### 🖥️ Große Displays (Framebuffer: SPI-Kerneltreiber, HDMI, DSI)

| Vorlage | Diagonale | Treiber · Anschluss | Größe | Funk → FRN | Ruhe |
|---|---|---|---|---|---|
| `fb40` 4,0″ IPS 480×320 (ST7796, SPI über Kerneltreiber → /dev/fb1) | 4″ | fbdev · Framebuffer | 480×320 | <img src="screenshots/display/fb40-rx.png" width="260"> | <img src="screenshots/display/fb40-idle.png" width="260"> |
| `fb50` 5″ HDMI 800×480 | 5″ | fbdev · Framebuffer | 800×480 | <img src="screenshots/display/fb50-rx.png" width="260"> | <img src="screenshots/display/fb50-idle.png" width="260"> |
| `fb70dsi` 7″ DSI 800×480 (offizielles Raspberry-Pi-Touch-Display) | 7″ | fbdev · Framebuffer | 800×480 | <img src="screenshots/display/fb70dsi-rx.png" width="260"> | <img src="screenshots/display/fb70dsi-idle.png" width="260"> |
| `fb70` 7″ HDMI 1024×600 | 7″ | fbdev · Framebuffer | 1024×600 | <img src="screenshots/display/fb70-rx.png" width="260"> | <img src="screenshots/display/fb70-idle.png" width="260"> |
| `fb101` 10,1″ HDMI 1280×800 | 10,1″ | fbdev · Framebuffer | 1280×800 | <img src="screenshots/display/fb101-rx.png" width="260"> | <img src="screenshots/display/fb101-idle.png" width="260"> |

## Fehlersuche

| Problem | Lösung |
|---|---|
| „/dev/i2c-1 fehlt“ | I2C ist aus: `sudo /opt/n8gateway/install.sh --hw`, danach neu starten. Orange Pi Zero: I2C-Bus **0** |
| Zeichen-LCD: nur Kästchen in Zeile 1 | Kontrast-Poti am Adapter drehen; wenn es bleibt: Adresse prüfen (🔎 Suchen) |
| Zeichen-LCD: „antwortet nicht“ | Adresse falsch (0x27 ↔ 0x3F) oder SDA/SCL vertauscht; Pegelwandler/Pull-ups prüfen |
| Zeichen-LCD: Licht aus, Text da | *Hintergrundlicht am Adapter* auf „umgekehrt“ stellen |
| TFT bleibt weiß | DC/RST-Leitung falsch oder SPI aus (`ls /dev/spidev*`) |
| Bild verschoben, Rand mit Pixelmüll | *Versatz waagerecht/senkrecht* anpassen (Vorlage wählen setzt die üblichen Werte) |
| Rot und Blau vertauscht | *Farben BGR statt RGB* umschalten |
| Farben wie Negativ | *Farben invertieren* umschalten |
| Framebuffer: „kein Framebuffer gefunden“ | HDMI/DSI angesteckt? Overlay für das SPI-Panel aktiv? 🔎 Erkennen zeigt, was da ist |
| Framebuffer: „keine Berechtigung“ | Gruppe `video` fehlt: `sudo /opt/n8gateway/install.sh --hw` |

Der Zustand steht oben auf der Hardware-Seite (🟢 läuft / 🔴 Fehler mit Klartext) und auf der Gateway-Seite in der Karte
**Display** – dort auch das Abbild des Displays. *Nicht jede Vorlage ist an echter Hardware geprüft; Rückmeldungen mit
Modellbezeichnung bitte als Issue im Repo.*
