# Technik & Protokolle

## Aufbau

```
n8gateway/
  app.py            Start: Gateway (Router + FRN + Funk + Display) und Webserver (uvicorn) in einem asyncio-Prozess
  core.py           Router: aktive Quelle, Ziele, Sperrzeit, Time-Out, Last Heard, Live-Daten
  frn.py            FRN-Client (TCP) – GSM 06.10 WAV49 über libgsm; Gateway: CL 1, Crosslink: CL 0
  frn_cluster.py    Master & Backup erkennen, Rückkehr zum Master
  radio/port.py     Funkseite: Soundkarte, PTT/Squelch, VOX, Kennung, SA818-Prüfung beim Start
  radio/control.py  PTT/Squelch über GPIO (gpiod-ABI über ioctl), CM108-HID, seriell (RTS/DTR, CTS/DSR/DCD/RI); Platinen und Pinbelegung
  radio/sa818.py    SA818/SA868: AT-Befehle, Kanallisten PMR446/Freenet, AFU-Grenzen, Suche, Prüfen & Schreiben;
                    capabilities(Firmware) → SA868S-Befehlssatz (Leistung, Filter 0 = an, S+ Abhören)
  radio/audio_io.py ALSA-Soundkarte (Aufnahme/Wiedergabe 8 kHz), Vorführmodus
  leds.py           Status-LEDs: Zustand je Funktion (TX, RX, FRN, RS232, CM108, GPIO, SA818, Fehler …), GPIO-Ausgänge, 10 Hz
  display/render.py Bild für das Gerätedisplay (Pillow): Stile, Schriften, Aufteilungen, Treiber und Größen
  display/profiles.py Display-Vorlagen 0,91″–10,1″
  display/charlcd.py Zeichen-LCD HD44780 über I2C-Adapter PCF8574 (Text, Vorschau, Treiber)
  display/fbdev.py  große Displays über den Framebuffer (HDMI, DSI, SPI mit Kerneltreiber)
  display/service.py Display-Dienst: luma.oled/luma.lcd über I2C/SPI, Zeichen-LCD, Framebuffer, Abdunkeln, Vorschau
  audio/            AGC, Limiter, Filter, Spektrum
  n8_dbcrypt.py     N8 DB-Crypt (SQLCipher), gleich in allen N8-Systemen
  db.py             SQLite: Einstellungen, Benutzer, Sitzungen, Last Heard, Ereignisse
  web/              FastAPI, WebSocket, Webinterface (HTML/CSS/JS, N8 Theme, N8 Kit)
```

Internes Audioformat: 8 kHz, 16 Bit mono, Rahmen zu 20 ms (160 Samples).

## Ablauf eines Durchgangs

```
FRN-Station spricht ─▶ FRN (GSM, 200-ms-Pakete) ─▶ Router ─▶ Funk: PTT an, Vorlauf, Ton, Nachlauf, PTT aus ─▶ Funkgerät/SA818
Funkgerät empfängt ─▶ Squelch (GPIO/CM108/seriell) bzw. VOX ─▶ Soundkarte ─▶ Router ─▶ FRN: TX-Anfrage, GSM ─▶ Raum
```

* genau eine aktive Quelle; die Gegenseite ist während der Durchsage gesperrt (Last-Heard-Status „blockiert“)
* nach jeder Aussendung gilt die Sperrzeit (kein Echo über Squelch-Nachlauf)
* Sende-Höchstdauer beendet überlange Durchgänge

## FRN

Login `CT:<VX>2014003</VX><EA>…</EA><PW>…</PW><ON>Call, Name</ON><CL>1</CL><BC>446.00625FM CTC88.5</BC>…<NT>Raum</NT>`,
Antwort Protokollversion + `<AL>OK|ADMIN|OWNER|NETOWNER|WRONG|BLOCK</AL>`. Danach `RX0`, `ST:0` und Polling mit `P`.

| Betriebsart | `<CL>` | `<BC>` |
|---|---|---|
| Gateway | 1 | aus Frequenz und Ton: SA818 (Kanalliste bzw. AFU-Frequenz) oder Funkgerät-Einstellung, z. B. `149.025FM`, `446.00625FM CTC88.5` |
| Crosslink | 0 | frei eingetragen (Standard `Crosslink`) |

## SA818

UART 9600 Baud 8N1, Befehle mit `\r\n`:

| Befehl | Antwort | Wofür |
|---|---|---|
| `AT+DMOCONNECT` | `+DMOCONNECT:0` | Verbindung |
| `AT+VERSION` | `+VERSION:SA818_V4.2` | Firmware |
| `AT+DMOREADGROUP` | `+DMOREADGROUP:0,446.0062,446.0062,0008,4,0008` | Einstellung zurücklesen (ab V4) |
| `AT+DMOSETGROUP=BW,TX,RX,TXT,SQ,RXT` | `+DMOSETGROUP:0` | Kanal: BW 0 = 12,5 kHz, Töne `0000` / CTCSS `0001`–`0038` / DCS `023N`, `023I` |
| `AT+SETFILTER=PRE,HPF,LPF` | `+DMOSETFILTER:0` | Filter – jede Stufe 0 = an, 1 = aus (SA818 und SA868S, seit 1.10.0) |
| `AT+DMOSETVOLUME=1…8` | `+DMOSETVOLUME:0` | Lautstärke |
| `AT+SETTAIL=0/1` | `+DMOSETTAIL:0` | Squelch-Tail |
| `AT+RSSI?` | `RSSI=034` | Feldstärke |

Beim Vergleich gilt für Frequenzen eine Toleranz von 0,7 kHz (Rundung der Firmware auf 4 Stellen).

## CPS (ab 1.12.0)

`radio/cps.py` (Logik, ohne Web) und `web/cps_api.py` (Endpunkte), Oberfläche `static/gateway-cps.js`. Einstellungen im
Abschnitt `cps` der Datenbank: `channels` (Kanalspeicher, max. 500), `profiles` (max. 20), `default_profile`, `bandplans`
(eigene, max. 10), `locator`. In `sa818` neu: `afu_last` (letzte AFU-Frequenz für die Umschaltung).

| Endpunkt | Wofür |
|---|---|
| `GET /api/admin/cps` | Dienste, Leistungsstufen (`power_info`), Kanäle, Profile, Bandpläne, Segment der Sendefrequenz |
| `POST /api/admin/sa818/op` `{op, confirm}` | Freifunk ⇄ AFU (Menü-Schalter); AFU ohne `confirm` → 428 |
| `POST /api/admin/cps/power` `{level}` | low/high – nur SA868S (AT), nur erlaubte Stufe |
| `POST /api/admin/cps/channels` · `/channel/current` · `/channel/apply` | Kanalspeicher speichern, aktuelle Einstellung anlegen, Eintrag einstellen |
| `POST /api/admin/cps/import` `{what: channels·profile·bandplan, text, preview, mode}` | Import mit Vorschau |
| `GET /api/admin/cps/export?what=profile·chirp·bandplan` · `/profile/export?name=` | Dateien |
| `POST /api/admin/cps/profile/save·apply·reset·default·delete` | Profile |

Jede Änderung am Funkmodul wird mit `sa818.group_command` geprüft, gespeichert und mit `gw.restart()` wirksam: Modul prüfen
und bei Abweichung schreiben, FRN-Band neu melden. Leistungsstufen laut Datenblatt (`POWER_LEVELS`): SA868S per erstem Feld
von `AT+DMOSETGROUP`, SA818 nur H/L-Pin (keine Software-Umschaltung). Grenzen `SERVICES`: PMR446 500 mW ERP, Freenet 1 W
ERP – eine Stufe ist nur erlaubt, wenn ihr Datenblatt-Höchstwert darunter liegt. Profil-Dateien: JSON
`{"format": "n8-gateway-cps", "version": 1, "name", "created", "settings": {…}, "channels": […]}`; `port`/`baud` werden nur
mit `with_hw` übernommen und müssen `/dev/tty…` sein.

## PTT und Squelch

* **GPIO:** Linux-GPIO-Zeichengerät (`/dev/gpiochip*`, v1-ABI per ioctl, keine Zusatzbibliothek); „auto“ wählt den Chip mit den
  Header-Pins. Pull-up/-down für den Squelch-Eingang.
* **CM108/CM119:** HID-Report an `/dev/hidraw*` (GPIO 1–8), Squelch über die Lautstärketasten (Volume−/Volume+) des Chips.
* **Seriell:** PTT über RTS oder DTR, Squelch über CTS, DSR, DCD oder RI (pyserial).

## Status-LEDs

`leds.compute()` leitet aus Router, Ports, Display und Einstellungen für jede Funktion einen Zustand ab: `off`, `on`,
`blink` (1 Hz), `fast` (4 Hz, Aktivität) oder `beat` (Herzschlag). Der Dienst schaltet zehnmal pro Sekunde, aber nur bei
Änderung, über dieselbe GPIO-Schicht wie PTT/Squelch (`GpioLine`, v1-ABI). Die Live-Daten (`/ws`, `"leds"`) tragen die
Zustände ohne Pin-Nummern. Platinen-Vorbelegung: `radio/control.py` → `BOARD_PRESETS` (Orange Pi Zero = VoltNode).

## Audio: Mischpult (ALSA)

`radio/mixer.py` liest das Mischpult über `amixer -c KARTE scontents` (kein Python-Audiopaket) in Regler mit
Wiedergabe-/Aufnahme-Lautstärke (roh, %, dB), Schaltern und Auswahl. Gestellt wird in **rohen Stufen**
(`amixer sset 'Mic,0' capture 8`, `… playback mute`, `… cap/nocap`, Auswahl per Text). `card_kind()` erkennt CM108,
den H3-Codec des Orange Pi, den Kopfhörerausgang des Raspberry Pi und HDMI; `RECOMMENDED` enthält je Art die
Grundeinstellung, `warnings()` typische Fehler (Mithör-Schleife, nimmt nicht auf, stumm, Karten-AGC).

Gespeichert wird in `radio.mixer_saved` (`{karte: {"Regler,0": {pvol, cvol, pswitch, cswitch, enum}}}`, Prozent);
`RadioPort.apply_mixer()` setzt das beim Start – für Karten ohne gespeicherten Stand wie bisher die einfachen Pegel
`mixer_capture_pct`/`mixer_playback_pct`. Im Vorführmodus bildet `SimMixer` CM108 und Codec im Speicher nach.

Webschnittstelle (`web/sound_api.py`, alles mit Anmeldung): `GET/POST /api/admin/sound` (Karten, Pegel, VOX – Pegel und
VOX sofort, Kartenwechsel nach Neustart), `GET/POST /api/admin/sound/mixer`, `POST …/mixer/recommended|save|forget`,
`GET /api/admin/sound/level` (Pegel, Spitze, Übersteuerungen, Ausgang), `POST /api/admin/sound/calibrate` (misst über
einen Abgriff `RadioPort.taps`, Vorschlag über den dB-Bereich des Reglers aus `amixer cget`), `POST /api/admin/sound/record`
(WAV, 8 kHz mono), `POST /api/admin/sound/tone` (mit PTT nur nach Warntafel).

**0.8.0 – Erkennung, Kanal, Spektrum:** `arecord` nimmt immer **zweikanalig** auf (`plughw` verdoppelt bei Mono-Karten);
`audio_io.split_channels()` liefert Mono nach `radio.capture_channel` (mix/left/right, live umschaltbar) und die Pegel
links/rechts je Rahmen. `POST /api/admin/sound/channel-detect` vergleicht beide Seiten über einige Sekunden (10 dB
Unterschied = ein Kanal). Hotplug: `RadioPort._watch_cards()` liest alle 2 s `/proc/asound/cards`, meldet Änderungen
(`cards_rev` in `/api/admin/sound/level`) und öffnet die gewählte Karte neu, wenn die Aufnahme abgerissen ist (höchstens alle
10 s). `POST /api/admin/sound/autodetect` wählt die beste Karte (CM108 > Codec > USB; nie HDMI/RPi-Kopfhörer). Spektrum:
`SpectrumMeter(bands=64, size=512, nfft=1024)` über die Aufnahme, Spitzenfrequenz per FFT mit Parabel-Interpolation.

**Mischpult (nach 0.10.0):** Die Audio-Seite zeichnet Kanalzüge (`gateway-sound.js`: `hwStrip`, `digStrip`, `fader`).
REC = ALSA *capture switch*, MUTE = *playback switch* aus (Hardware) bzw. `radio.rx_mute` / `radio.tx_mute` (digital: in
`RadioPort._on_frame` bzw. `tx_audio` wird der Rahmen durch Stille ersetzt, Squelch/PTT bleiben). Den REC-Knopf des
Eingangs liefert `mixer.capture_switch()` (Codec: Mic1, CM108: Mic) als `capture_switch` im Mischpult-JSON.
VU-Meter: `WebSocket /ws/sound` (Sitzungs-Cookie und gleicher Origin wie `/ws/audio`, sonst Code 4401) hängt einen Abgriff an `RadioPort.taps`, sammelt je
40 ms das Maximum von RMS, Spitze, L und R und schickt `{"t":"vu", i, ip, l, r, o, frn, tx, run}`; jedes dritte Mal dazu
`spec`, `hz`, `cos`, `ptt`, `clips`, `channel`, `cards_rev`, `rx_mute`, `tx_mute`. Der Browser glättet mit
`requestAnimationFrame` (Anstieg sofort, Abfall 24 dB/s, Spitze 1,5 s) und zeichnet die Segmente in `<canvas>`; ohne
WebSocket fällt er auf `GET /api/admin/sound/level` alle 120 ms zurück.

## Ticken im Sekundentakt (ab 1.13.0)

- **Ursache:** `RadioPort._rssi_loop` öffnete bei offenem Squelch jede Sekunde die UART des SA818 und schickte `AT+RSSI?`.
  Jeder Austausch (Modul-MCU wacht auf, UART-Pegel auf gemeinsamer Masse) ist im NF-Ausgang als Knacken zu hören → Ticken im
  Sekundentakt im Ton nach FRN. Dazu schickte `DisplayService.loop` jedes Bild (Uhr mit Sekunden) neu über I2C/SPI.
- **Jetzt:** `_rssi_due()` entscheidet: Kanal ruhig (Squelch zu, kein PTT, kein Nachlauf) alle `RSSI_IDLE_S` = 5 s,
  bei offenem Squelch nach `sa818.rssi_rx` – `start` (Standard: eine Abfrage beim Öffnen), `off`, `live` (jede Sekunde, alt).
  Während der Abfrage beim Öffnen ist `rssi_blank` gesetzt, danach `RSSI_BLANK_TAIL_S` = 0,12 s Nachlauf (Puffer der
  Aufnahme); `_on_frame` leitet in dieser Zeit Stille weiter.
- Display: `last_frame` (Bild-Bytes bzw. Zeilen des Zeichen-LCD) – Gleiches geht nicht erneut auf den Bus; `frames` zählt
  nur noch tatsächlich übertragene Bilder.
- Tests: `tests/test_tick.py`.

## Display

Jedes Bild wird mit Pillow in der Größe und Farbtiefe des Displays gerechnet (`1` einfarbig, `L` Graustufen, `RGB`) und über
luma.oled/luma.lcd ausgegeben. Beim Sprechen bis zu 8 Bilder/s, in Ruhe 1 Bild/s; unverändert wird nichts übertragen.
Auf Platinen ohne RPi.GPIO steuert ein kleiner Ersatz (`GpioShim`) DC, RST und Hintergrundlicht über das GPIO-Zeichengerät
(ohne Hintergrundlicht-Pin wird das Schalten übersprungen).

| Datei | Aufgabe |
|---|---|
| `display/render.py` | Treiberliste `DRIVERS` (Bus, Farbtiefe, Größen; `mode="char"` = Zeichen-LCD), Stile, Aufteilungen: `_tiny` (≤ 40 px hoch), `_main`, `_large` (ab 480×320 bzw. hochkant ab 300×400: Sprecherkarte, Pegel + Verlauf, „Zuletzt gehört“), `demo_state()` für Beispielbilder |
| `display/profiles.py` | Vorlagen 0,91″–10,1″ (`PROFILES`, `GROUPS`, `find()`): Treiber, Bus, Größe, Versatz, BGR |
| `display/charlcd.py` | Zeichen-LCD: `compose()` (Zeilen aus dem Zustand), `preview()` (Bild des Moduls, 5×8-Punktmatrix), `CharLcd` (HD44780 4-Bit über PCF8574 direkt per `/dev/i2c-N`, nur geänderte Zeichen, CGRAM: Pegelbalken 0–5, ↑, ↓) |
| `display/hd44780_font.py` | Zeichen-ROM A00 (0x20–0xFF) für die Vorschau, Umlaut-Abbildung |
| `display/fbdev.py` | Framebuffer `/dev/fbN`: Größe/Farbtiefe/Zeilenlänge aus `/sys/class/graphics`, RGB565/BGR/BGRA, Drehen, Helligkeit über `/sys/class/backlight`, `blank` |
| `display/service.py` | `open_device()` (Zeichen-LCD, Framebuffer oder luma), ILI9486 quer = hochkant + 90°, Versatz für ST7789, Schleife, Abdunkeln, Pixelversatz |
| `tools/display_examples.py` | Beispielbilder aller Vorlagen nach `docs/screenshots/display/` und die Übersichtstafel |

Vorschau-Endpunkt `POST /api/admin/display/preview` nimmt alle Schlüssel aus `display` plus `_scene`: `idle` (Live-Daten
in Ruhe) oder `demo_rx` / `demo_tx` / `demo_idle0` / `demo_idle` (Beispieldaten). `POST /api/admin/display/detect` sucht
OLED- (0x3C/0x3D) und PCF8574-Adressen (0x20–0x27, 0x38–0x3F) und listet die Framebuffer.

## Live-Anzeige: Pegel und Audio-Spektrum

Für jeden 20-ms-Tonrahmen rechnet der Router Pegel (RMS, Spitze) und ein Spektrum mit 48 Bändern von 0–4 kHz (Mel-Skala),
das über `/ws` an die Seite geht (`{"type":"meter",…}`). Die Werte sind reine Anzeige – geschaltet wird nie über den Pegel
(außer bei eingeschalteter VOX).

## WLAN-Treiber XR819 (Orange Pi Zero)

`drivers/xradio` enthält den Treiber `xradio_wlan` (GPL-2.0, Grundlage fifteenhex/xradio `3ce657a`) als **DKMS-Paket**
`n8-xradio`. Das Modul landet in `/lib/modules/<kernel>/updates/dkms/` und hat damit Vorrang vor einem Treiber aus dem
Kernel (Armbian liefert einen mit). Änderungen: [N8-PATCHES.md](../drivers/xradio/N8-PATCHES.md) – unter anderem
Referenz auf den BH-Thread (Use-after-free beim Entladen), Start-Wiederholung mit `mmc_hw_reset`, MAC aus
`/serial-number` (jhash, lokal verwaltet), Modul-Parameter `power_save`/`macaddr`/`init_retries`, Linux-7.4-Anpassung
(`ieee80211_sta_ps_transition_ni()` ist `void`) und die Log-Kennung `xradio fatal:`.

`scripts/n8g-wlan.sh` erkennt den Chip (SDIO `0020:2281` oder Device Tree `xradio,xr819`), baut/installiert per DKMS,
zeigt den Zustand (`status --json` für spätere Anzeige im Webinterface) und ist der WLAN-Wächter: Er zählt die
Kennungen im Kernel-Log (`dmesg`, kein persistentes Journal nötig) und pingt das Standard-Gateway, wenn die Standardroute
über das WLAN geht. Reaktion: `modprobe -r` / `modprobe` (das setzt den Chip über SDIO zurück), danach `ifup` bei ifupdown.

Build-Test: `tools/xradio-buildtest.sh <kernel-build-dir> …` (armhf, `sunxi_defconfig`). Stand 0.2.0: 6.12, 6.18, 6.19,
7.0, 7.1, 7.2, 7.3, 7.4-rc4 ohne Fehler.
