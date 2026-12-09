# Changelog

Alle Änderungen an N8 Gateway. Versionierung nach [SemVer](https://semver.org/lang/de/).

## [1.13.0] – 2026-12-09

### ⏱️ Kein Ticken mehr im Sekundentakt im Funk-Audio

**Was war**
- Im Ton war im **Sekundentakt ein Ticken** zu hören. Ursache war das **S-Meter**: Bei offenem Squelch hat das Gateway das
  SA818 **jede Sekunde** über die serielle Leitung nach dem RSSI gefragt (`AT+RSSI?`). Jede dieser Abfragen ist im
  NF-Ausgang des Moduls als kurzes **Knacken** zu hören (Modul-Prozessor wacht auf, UART-Pegel auf der gemeinsamen Masse) –
  und ging so mit dem Empfang ins FRN.
- Zusätzlich hat das **Gerätedisplay** jedes Bild neu über I2C/SPI geschickt, auch wenn sich nichts geändert hatte – bei
  der Uhr also mindestens jede Sekunde das ganze Bild. Auch das kann am Orange Pi im analogen Ton ticken.

**Was jetzt gilt (alles Standard, nichts einzustellen)**
- Bei offenem Squelch fragt das S-Meter das Modul nur noch **einmal beim Öffnen**. Während dieser einen Abfrage
  (≈ 0,1–0,2 s) geht **Stille** ins Netz statt des Knackens; der Wert bleibt bis zum Ende des Durchgangs stehen.
- Bei ruhigem Kanal (Squelch zu) wird wie bisher alle 5 s gemessen – dann geht kein Ton ins Netz. Beim Senden nie.
- Neue Einstellung **📡 SA818 Funkmodul → S-Meter bei Empfang**: *Einmal beim Öffnen (Standard)*, *Bei Empfang nicht
  abfragen* oder *Jede Sekunde – tickt im Ton!* (das alte Verhalten, nur zum Messen). Wird im CPS-Profil mitgesichert.
- Das Display schickt **nur noch geänderte Bilder** über den Bus; der Zähler *Bilder* zählt nur noch echte Übertragungen.

**Technik**
- `n8gateway/radio/port.py`: `_rssi_due()`, `_rssi_query()`, `rssi_blanking()`; neue Konstanten `RSSI_IDLE_S`,
  `RSSI_BLANK_TAIL_S` (0,12 s Nachlauf wegen der Aufnahme-Puffer). `_on_frame` leitet während der Abfrage Stille weiter.
- DB: `sa818.rssi_rx` (Standard `start`). `n8gateway/display/service.py`: `last_frame`.
- Tests: `tests/test_tick.py` (6 Tests: kein Sekundentakt bei offenem Squelch, einmal je Öffnen, Modi aus/jede Sekunde, nie beim
  Senden/Abhören, Stille während der Abfrage, Display schickt gleiches Bild nicht erneut). Alle 349 Tests grün.
- Doku: [Handbuch → S-Meter](docs/HANDBUCH.md#-s-meter-ab-181), [Fehlersuche → Audio](docs/FEHLERSUCHE.md#audio--audio),
  [Technik](docs/TECHNIK.md#ticken-im-sekundentakt-ab-1130), [Anleitung](docs/anleitung/README.md) (Schritt 11, 9 Sprachen),
  Screenshot `docs/screenshots/admin-smeter-empfang.png`.
- ⚠️ An echter Hardware ungeprüft. Tickt es danach weiter: 📡 SA818 → *Bei Empfang nicht abfragen*, Display und Status-LEDs
  testweise aus, am Orange Pi Zero möglichst LAN statt WLAN (WLAN-Sendepulse können ebenfalls in den Codec einstreuen).

## [1.12.0] – 2026-12-06

### 🗂️ CPS – Kanäle & Profile, Umschaltung Freifunk ⇄ AFU direkt im Menü

**🆓 Freifunk ⇄ 🎓 AFU im Admin-Menü**
- Oben im Admin-Baummenü steht auf jeder Admin-Seite der Schalter **Funkbetrieb: 🆓 Freifunk | 🎓 AFU** – auch auf dem Handy
  über dem eingeklappten Menü.
- **Freifunk** = lizenzfrei: auf 70 cm **PMR446** (16 Kanäle, 12,5 kHz, **höchstens 500 mW ERP**), auf 2 m **Freenet**
  (6 Kanäle, 12,5 kHz, **höchstens 1 W ERP**). **AFU** = Frequenz frei im Amateurfunkband, Leistung niedrig oder hoch.
- Der Wechsel auf AFU fragt nach (nur mit Zulassung und eigenem Rufzeichen) – auch der Server lehnt ihn ohne Bestätigung ab.
- Gespeichert wird sofort; die Funkseite startet neu, das Modul wird geprüft und bei Abweichung neu geschrieben, FRN meldet
  das neue Band. Die letzte AFU-Frequenz bleibt gemerkt, ohne sie startet AFU auf FM-Simplex (145,2875 / 433,4500 MHz).

**⚡ Sendeleistung – nur, was die Hardware kann**
- Die CPS zeigt die **echten Leistungsstufen** laut Datenblatt: **SA868S** niedrig 24–26 dBm (≈ 251–398 mW) / hoch 31–33 dBm
  (≈ 1,26–2 W), per AT-Befehl umschaltbar. **SA818** niedrig 27 dBm ± 1 dB / hoch ≈ 1 W – nur über den **H/L-Pin** auf der
  Platine, die Software kann ihn nicht schalten (wird angezeigt, nicht vorgetäuscht).
- Bei Freifunk ist nur die Stufe wählbar, die sicher unter der Grenze bleibt (PMR446 und Freenet: niedrig); „hoch“ ist
  gesperrt und sagt warum. Einen mW-Regler gibt es bewusst nicht – das Modul kennt keine Zwischenwerte.
- **Kein DMR**: PMR446 und Freenet erlauben zwar auch Digitalfunk, das SA818/SA868S kann aber nur analoges FM.

**📒 Kanalspeicher, 📥 Frequenzlisten und RepeaterMap**
- Neue Seite **⚙️ Admin → 📡 Betrieb → 🗂️ CPS – Kanäle & Profile** mit Kanalspeicher (bis 500 Einträge): aktuelle Einstellung
  speichern, ▶ einstellen, umbenennen, löschen, suchen; Export als **CHIRP-CSV**.
- **Import** mit Vorschau aus **CHIRP-CSV**, **CSV mit Kopfzeile** (z. B. `Rufzeichen;QRG;Ablage;CTCSS;Locator;Ort;Betriebsart`,
  Dezimalkomma, Ablage in MHz oder kHz) und **JSON** (z. B. ein RepeaterMap-Export). Relais: TX des Gateways = Eingabe,
  RX = Ausgabe. Digitale Relais (DMR, D-STAR, C4FM, M17, TETRA …), andere Bänder und Einträge ohne Frequenz werden mit Grund
  übersprungen; PMR446-/Freenet-Frequenzen werden Freifunk-Kanäle.
- **📍 Eigener Locator** (oder automatisch aus dem FRN-Ort): Entfernung zu jedem Relais, Liste danach sortiert.

**👤 Profile – Grundeinstellungen sichern und voreinstellen**
- **💾 Grundeinstellung als Profil sichern**: Band, Freifunk/AFU, Kanal/Frequenz, Töne, Kanalbreite, Leistung, Squelch,
  Lautstärke, Filter, Schwanzton, Startprüfung, S-Meter-Kalibrierung, Schnittstelle und Kanalspeicher (bis 20 Profile).
- **⭐ Voreinstellung** und **↩️ Auf Voreinstellung zurücksetzen**; Profile als Datei herunterladen und (auch auf einem anderen
  Gateway) mit Vorschau laden. Dateiformat `n8-gateway-cps` (JSON); jede Datei wird geprüft, die fremde Schnittstelle nicht
  übernommen.

**🗺️ Bandpläne**
- Eingebaut: **IARU Region 1 (vereinfacht)** für 2 m und 70 cm und **Lizenzfrei**. Im AFU-Modus zeigt ein Balken die Segmente
  (grün = FM), die eigene Sendefrequenz und eine Warnung, wenn dort kein FM vorgesehen ist.
- Eigene Bandpläne als CSV (`von;bis;nutzung;fm`) oder JSON importieren (bis 10), löschen, exportieren.

**Technik**
- Neu: `n8gateway/radio/cps.py`, `n8gateway/web/cps_api.py`, `n8gateway/web/static/gateway-cps.js`; DB-Abschnitt `cps`,
  `sa818.afu_last`. Übersetzungen der neuen Menü- und Seitentexte (EN, Kurzformen in ES/FR/HU/IT/NL/SV).
- Tests: `tests/test_cps.py` (16 Tests: Leistungsgrenzen je Modul, Umschaltung mit Bestätigung, Kanalprüfung, CHIRP/CSV/JSON-
  Import und -Export, Bandplan-Import, Profile hin und zurück, Zugriffsschutz). Screenshots: `node tests/screenshots.js cps`.
- Doku: [Handbuch → CPS](docs/HANDBUCH.md#️-cps--kanäle--profile), [Anleitung](docs/anleitung/README.md) (Schritt 13, 9 Sprachen),
  [Technik → CPS](docs/TECHNIK.md#cps-ab-1120).
- ⚠️ An echter Hardware ungeprüft: Umschaltung und Leistungsstufe am SA868S bitte einmal mit Leistungsmesser bestätigen.

## [1.11.1] – 2026-12-06

### 🧰 N8 Guard 1.2.1 – Pfade ohne Rücksicht auf Groß-/Kleinschreibung

**Was neu ist**
- `n8_guard.py` ist jetzt **1.2.1** und wieder dieselbe Datei wie im Portal (adn-frn-server 2.79.0), im N8-HotSpot (3.5.2) und
  in den anderen N8-Systemen.
- Die Pfade mit größerer Grenze (`big=…`, seit 1.2) gelten jetzt **ohne Rücksicht auf Groß-/Kleinschreibung**. Das Portal braucht
  das für ActiveSync und EWS (`/Microsoft-Server-ActiveSync`, `/EWS/Exchange.asmx`); für n8-gateway ändert sich an den Grenzen nichts.

**Technik**
- Test: `test_big_body_prefix_ignores_case` (`tests/test_n8_guard.py`).
- Doku: [Sicherheit → N8 Guard](docs/SICHERHEIT.md).

## [1.11.0] – 2026-12-06

### 🛡️ Härtung wie im N8-HotSpot – strenge Content-Security-Policy, WebSocket nur von der eigenen Seite

Die Sicherheitsfixes aus N8-HotSpot 3.0–3.5 sind jetzt auch im Gateway.

**🛡️ Kein Inline-Code mehr – `script-src 'self'`**
- Die Weboberfläche läuft mit einer Content-Security-Policy **ohne `'unsafe-inline'`** für Skripte. Der Browser führt nur noch
  Skripte aus, die als Datei vom Gateway kommen. Sollte jemals HTML in die Seite gelangen (Rufzeichen aus FRN, Servername,
  Ereignistext), läuft darin enthaltener Code nicht – eine zweite Schutzschicht neben dem Escapen.
- Das Farbschema kam bisher als Inline-Skript in die Seite; jetzt als JSON in `data-theme` an der neuen Datei
  `static/theme-boot.js`. Das Skript am Seitenende (Sprachumschalter, Schlagzeilen) steht in `static/gateway-boot.js`.
- Die Netz-Logos auf den Karten nutzten `onload`/`onerror` im HTML; jetzt `data-load="ok"` / `data-err="remove"` mit einem
  gemeinsamen Verteiler in `static/gateway.js`.
- `n8_security.py` bleibt die gemeinsame Datei aller N8-Systeme; das Gateway verschärft die Regel in `web/server.py`.
- Im Browser geprüft: Live, Statistik, Gateway und **alle 26 Admin-Seiten** sowie Impressum und Datenschutz ohne eine einzige
  CSP-Meldung.

**🔌 WebSocket nur von der eigenen Seite**
- `/ws`, `/ws/audio` und `/ws/sound` weisen eine **fremde Webseite** jetzt mit Close-Code **4403** ab (Schutz gegen Cross-Site
  WebSocket Hijacking). Bisher bekam eine fremde Seite über `/ws` noch die öffentliche Sicht. Werkzeuge ohne `Origin` (kein
  Browser) bekommen wie bisher nur die öffentliche Sicht ohne IPs und Ports. Das Mithören versucht es nach 4403 nicht endlos neu.

**⚡ Live-Meldungen einmal serialisiert, langsame Browser getrennt**
- Jede Live-Meldung wird je Sicht (angemeldet/öffentlich) nur noch **einmal** in JSON verwandelt – nicht für jeden Browser neu.
- Nimmt ein Browser **5 Sekunden** lang nichts ab (hängendes Handy, schlechtes WLAN), wird er getrennt und verbindet sich von
  selbst neu – statt Speicher und Zeit zu binden. Gilt für Live-Daten, Mithören und die VU-Meter.

**📦 Kleinere Anfragen, Portal-Feed nacheinander**
- Größte Anfrage von 64 MB auf **4 MB** gesenkt – auch ohne Längenangabe (chunked) wird mitgezählt. Nur **Backup einspielen**
  (die ganze Datenbank als base64) darf weiter bis 64 MB groß sein.
- Portal-Feed (`/api/n8/feed`): höchstens **256 KB**, und die Anfragen werden **nacheinander** entschlüsselt – jede kostet ein
  scrypt mit 16 MB Speicher, auch eine mit falschem Schlüssel. Viele gleichzeitige Anfragen können das Gateway so nicht mehr
  lahmlegen.

**⚖️ Fußzeile**
- „GitHub·Impressum“ klebte zusammen. Die Links von N8 Legal haben jetzt sauberen Abstand (`footer .n8legal-links`).

**🧰 Gemeinsame Dateien**
- **N8 Guard 1.2** (`n8gateway/n8_guard.py`, in allen N8-Systemen gleich): neuer Parameter `big` – einzelne Pfade dürfen
  größere Anfragen schicken, alles andere bleibt klein.
- **N8 Admin-Kit** (`scripts/n8-admin.sh`) auf den Stand des N8-HotSpot gebracht: Unter `set -euo pipefail` konnten
  `fix-perms`, Keep-Alive und Absturz-Wächter auf einer frischen Installation still abbrechen (fehlende Unit oder Datei).
  Jetzt mit `|| true` abgesichert – wie im Hotspot seit 3.2.1/3.2.2.

**🧪 Tests & Doku**
- Neu `tests/test_hardening_111.py`: CSP-Header `script-src 'self'`, keine Inline-Skripte/-Handler in Seite und Skripten,
  Theme als `data-theme`, WebSocket 4403 von fremder Seite (auch Mithören), eine Live-Meldung = ein `json.dumps`, 413 über 4 MB,
  Backup einspielen weiter möglich, Portal-Feed über 256 KB abgewiesen, Abstand in der Fußzeile.
- `tests/test_n8_guard.py`: große Anfragen nur für die genannten Pfade.
- Doku: [Sicherheit](docs/SICHERHEIT.md) – CSP, Live-Verbindung, Größe einer Anfrage, Portal-Feed.

## [1.10.0] – 2026-12-06

### 🔇 Brummen beim Senden beseitigt (Brummschutz)

**Problem**
- Beim Senden über das Mikrofon war ein **Brummen** zu hören – mit derselben Hardware unter PiCQ nicht. Im Gateway kamen
  mehrere Ursachen zusammen, die PiCQ nicht hat:
  1. **Zwei AGCs hintereinander:** Jeder Durchgang wurde am Eingang (z. B. FRN) *und* am Ausgang (Funk) geregelt. Leises
     Brummen und Rauschen in den Sprechpausen lag über der Torschwelle (−50 dBFS) und wurde **zweimal um bis zu 15 dB**
     angehoben – aus kaum hörbar wurde deutlich hörbar. PiCQ regelt nicht.
  2. **Kein Filter vor dem Sender:** Zum Funkmodul ging der Ton ohne Hochpass. Brummen (50/100/150 Hz) und Gleichanteil
     aus dem FRN-Ton bzw. der Klangaufbereitung landeten am Mikrofon-Eingang des SA818.
  3. **Mithör-Wege im Mischpult:** Beim Orange-Pi-Codec können *Mic1*, *Mic2* und *Line In* direkt auf LINEOUT – also an den
     Mikrofon-Eingang des SA818 – gehen, mit *Mic1 Boost* bis +42 dB verstärkt. Ein gespeichertes Mischpult mit einem
     dieser Wege an legte das Masse-Brummen und den NF-Ausgang des Moduls auf den Sender. Bei der CM108 entsprechend
     *Mic* als Wiedergabe und die AGC der Karte.
  4. **SA818-Filterbits verkehrt:** Beim SA818 (nicht SA868S) schickte das Gateway `AT+SETFILTER=0,1,1` und meinte damit
     „Hochpass und Tiefpass an“ – laut Datenblatt und dem Werkzeug *sa818* (W6IPA) heißt **1 aber „aus“**. Der
     NF-Hochpass des Moduls war also abgeschaltet: CTCSS und Brummen unter 300 Hz liefen ungefiltert durch.

**Behoben – alles ab Werk eingestellt, ohne dass man etwas tun muss**
- **Nur eine AGC je Durchgang:** Regelt das Ziel selbst (*AGC Ausgang*), läuft der Eingang nur noch durch Filter und
  Limiter. Die Torschwelle steht jetzt auf **−42 dBFS** (bisher −50): Pausen, Brummen und Rauschen werden nicht mehr
  hochgezogen. Wer den alten Wert nie geändert hat, bekommt den neuen beim Update automatisch.
- **Neu: Brumm-Filter vor dem Sender** – Hochpass **300 Hz mit 24 dB/Oktave** (Butterworth 4. Ordnung) vor dem
  Mikrofon-Eingang des Funkmoduls: 100 Hz sind rund 38 dB leiser, 50 Hz über 60 dB, Sprache ab 300 Hz bleibt.
  Einstellbar unter ⚙️ Admin → 🎚️ Klang & AGC → *Senden: Brumm-Filter (Hz)*, 0 = aus.
- **Hochpass vom Funkgerät nach FRN** ebenfalls mit 24 dB/Oktave (bisher 12 dB/Oktave – 100 Hz nur 19 dB leiser).
- **Brummschutz im Mischpult bei jedem Öffnen der Soundkarte**, auch über gespeicherte Regler: Codec *Mic1*, *Mic2*,
  *Line In* als Wiedergabe aus und auf 0, *Mixer*/*Mixer Reversed* nehmen nicht auf, *DAC Reversed* aus; CM108/USB *Mic*
  als Wiedergabe aus und auf 0, *Auto Gain Control* aus. Die Aufnahme (*Mic1* bzw. *Mic* nimmt auf) bleibt. Was umgestellt
  wurde, steht im Ereignisprotokoll („… Mithören aus (Brummschutz)“). Abschaltbar mit `radio.mixer_hum_guard = false`.
  Die 🔊 Audio-Seite warnt zusätzlich, wenn *Mic2* oder *Line In* als Wiedergabe an sind.
- **SA818-Filter:** `AT+SETFILTER` jetzt beim SA818 wie beim SA868S – jede Stufe **0 = an**, 1 = aus. Standard ist damit
  wirklich `AT+SETFILTER=0,0,0` (Pre-/De-Emphasis, Hochpass, Tiefpass an). Wird bei jedem Start ins Modul geschrieben.

**Was man von Hand noch tun kann, wenn es weiter brummt**
- 🔊 Audio → *Mic1 Boost* senken (0 dB statt +24 dB) und dafür *ADC Gain* anheben – der Boost verstärkt Masse-Brummen
  am MIC1-Eingang mit.
- Netzteil mit sauberer Masse; Gateway und Funkmodul nicht über die USB-Masse eines Laptops versorgen.
- Prüfen: `amixer -c Codec scontents` – bei *Mic1* muss `Playback … [off]` stehen.

### 🤖 Installer läuft autonom bis zum Webinterface

**Wunsch (Daniel):** „Der Installer soll bis hin zur Weboberfläche autonom laufen.“

**Neu**
- `sudo ./install.sh` stellt **keine einzige Frage** mehr: Port 80 (belegt → 8080 …), Name „N8 Gateway“, Standard-Login
  n8schicht / n8schicht (Änderung im Webinterface verpflichtend), UART/I2C/SPI/Ton an, DB-Crypt später im Webinterface,
  Neustart übers Webinterface erlaubt, SvxLink/RemoteTrx werden abgeschaltet. Vorhandene Installation → Update, alle
  Einstellungen bleiben.
- **Netzwerk:** fehlt Internet, wartet der Installer bis zu 3 Minuten (`N8G_NET_WAIT`) auf DHCP bzw. WLAN und läuft
  dann weiter – statt auf eine Eingabe zu warten.
- **apt/dpkg fragen nie nach:** `/etc/apt/apt.conf.d/90n8gateway-noninteractive` (vorhandene Konfigurationsdateien
  bleiben), dazu `DEBIAN_FRONTEND=noninteractive`, `NEEDRESTART_MODE=a`. `uninstall.sh` entfernt die Datei wieder.
- **Ende:** prüft, dass das Webinterface wirklich antwortet (bis 240 s), zeigt die Adresse und startet – falls
  Schnittstellen, Ton oder WLAN-Treiber neu eingerichtet wurden – **nach 15 s selbst neu** (Strg+C bricht ab,
  `N8G_NO_REBOOT=1` schaltet das ab). Antwortet das Webinterface nicht: Status und Log, Rückgabe 4.
- Der alte geführte Weg mit Rückfragen bleibt: `sudo ./install.sh --fragen` (oder `N8G_AUTO=0`). Die Ersteinrichtung der
  Images (`--auto`) bleibt unverändert und fordert den Neustart nur an.
- Nebenbei: Die Berechtigungsprüfung meldete nach der Installation `venv/…/certifi/cacert.pem` als beschreibbar und
  konnte es nicht korrigieren – Zertifikatslisten in der venv verlieren jetzt das Schreibrecht für Gruppe/andere.

**Geprüft**
- Kompletter Lauf in einem frischen Ubuntu-24.04-Container mit systemd **und angeschlossenem Terminal** (`script`): keine
  Rückfrage, Webinterface antwortet, Rückgabe 0; danach zweiter Lauf als Update (ebenfalls ohne Frage).
- Neue Tests: Brummschutz Codec/CM108, Brumm-Filter (100 Hz > 30 dB leiser, 1 kHz < 1 dB), keine doppelte AGC,
  SA818-Filterbefehl, autonomer Modus, Warten aufs Netzwerk.

## [1.9.1] – 2026-12-05

### 🌐 Englische Kopfleiste: „Links“ statt „Left“

**Problem**
- In der englischen Oberfläche stand im Kopf beim Link-Menü **„🔗 Left ▾“** statt „🔗 Links ▾“. Ursache: Die Audio-Seite
  benannte den Aufnahme-Kanal schlicht „Links“/„Rechts“, und der Übersetzungseintrag „Links“ → „Left“ galt für die ganze
  Seite – auch für das Link-Menü.

**Behoben**
- Der Aufnahme-Kanal heißt jetzt eindeutig **„Linker Kanal“ / „Rechter Kanal“** (EN „Left channel“/„Right channel“, dazu ES,
  FR, HU, IT, NL, SV). Der allgemeine Eintrag „Links“ → „Left“ ist entfernt; das Link-Menü heißt wieder in allen Sprachen
  richtig (EN „Links“, FR „Liens“, ES „Enlaces“ …).
- Geprüft im Browser: englische Kopfleiste zeigt „🔗 Links ▾“, die Kanalauswahl auf 🔊 Audio „Mono mix (both channels) ·
  Left channel · Right channel“.

## [1.9.0] – 2026-12-05

### 📶 WLAN-Verwaltung mit Suche und Profil-Manager

**Ausgangslage**
- WLAN ließ sich bisher nur auf der Konsole einrichten (`dietpi-config`, Image-Builder beim ersten Start). Ein Wechsel des
  Netzes, ein zweites Netz oder eine feste IP-Adresse ging im Webinterface nicht – und ein Tippfehler im Passwort konnte
  ein Gateway ohne LAN aussperren.

**Neu: ⚙️ Admin → 🌐 Netz, Ports & Domains → 📶 WLAN**
- **Status:** verbundenes Netz mit Signal (Balken, dBm, %), IP-Adresse (DHCP/fest), Kanal und Band, Router,
  Zugangspunkt, Übertragungsrate, MAC, Ländercode, LAN-Schnittstelle („bleibt unberührt“) und Schnittstelle der
  Standardroute.
- **🔍 Netze suchen:** alle Netze in Reichweite – je Name der stärkste Zugangspunkt, Anzahl Zugangspunkte, 2,4/5/6 GHz,
  Kanal, Verschlüsselung (WPA, WPA2, WPA2/WPA3, WPA3, offen; Enterprise/WEP angezeigt, aber nicht unterstützt). Versteckte
  Netze werden gezählt und über **➕ Verstecktes Netz** von Hand verbunden.
- **📶 Verbinden** mit Passwortabfrage (👁️ zeigen): Netz wird als Profil gespeichert, nach oben gesetzt und sofort verbunden.
- **⭐ WLAN-Profile (Manager, Wunsch von Daniel):** beliebig viele Profile **anlegen, bearbeiten** (Name, Passwort,
  Sicherheit, versteckt), **löschen**, Reihenfolge mit **▲ ▼** (oben = bevorzugt) und je Profil **„Automatisch“**. Das Gateway
  verbindet sich selbst mit dem obersten Profil in Reichweite und nimmt das nächste, wenn ein Netz wegfällt.
  **📶 Umschalten** wechselt sofort; **💾 Speichern** legt ein Profil ab, ohne das Netz zu wechseln; **📶 Speichern & umschalten**
  beides. Nach einer Suche steht bei jedem Profil „in Reichweite · %“ bzw. „nicht in Reichweite“.
- **🌐 IP-Adresse im WLAN:** Automatisch (DHCP) oder fest mit Präfix, Gateway und bis zu drei DNS-Servern – vorher geprüft
  (gültig, nicht Netz-/Broadcast-Adresse, Gateway im selben Netz).
- **🗺️ Ländercode** (Standard DE, Kanäle 1–13).
- **🧩 XR819 (Orange Pi Zero):** Treiber (N8-DKMS oder Kernel) mit Version, geladen/power_save, Firmware, **WLAN-Wächter**,
  schwere Treiberfehler seit dem Start, letztes Neuladen und die letzten Protokollzeilen – die seit 0.2.0 vorbereitete Anzeige
  (`n8g-wlan.sh status --json`) ist jetzt im Webinterface.

**↩️ Schutz gegen Aussperren**
- Jede Änderung sichert zuerst die alten Dateien, schreibt dann die neue Einstellung, verbindet **nur die
  WLAN-Schnittstelle** neu und prüft bis zu 60 s: richtiges Netz **und** IP-Adresse? Wenn nicht, kommt die alte Einstellung
  zurück und das Gateway verbindet sich wieder wie vorher. Der Hinweis oben nennt den Grund (z. B. „Das Gateway blieb im
  bisherigen Netz – Passwort falsch?“) und mit welchem Netz es wieder verbunden ist.
- Das letzte Profil lässt sich ohne verbundenes LAN nicht löschen bzw. auf „nicht automatisch“ stellen.
- Die Änderung läuft als eigener Dienst `n8gateway-wifi-apply` weiter, auch wenn der Browser beim Netzwechsel die Verbindung
  verliert; immer nur eine Änderung gleichzeitig. Kommt die Anfrage über dieses WLAN, warnt die Seite vorher.
- LAN (`eth0`) wird nie angefasst: in `/etc/network/interfaces` wird nur der Block der WLAN-Schnittstelle neu geschrieben.

**Technik & Sicherheit**
- Neuer root-Helfer **`n8g-wifi.sh`** (ruft `n8gateway/wifi.py` mit dem Python des Systems und `-I` auf, nur
  Standardbibliothek). In `/etc/sudoers.d/n8gateway` stehen nur die festen Befehle `status`, `scan`, `connect`, `save`,
  `forget`, `priority`, `ip`, `country` – **ohne Platzhalter**. Eingaben inkl. Passwort kommen als JSON über stdin, nie über
  die Befehlszeile. Prüfung im Webinterface **und** im Helfer. Schreibende Befehle verlassen die Dienst-Sandbox wie
  `n8g-certs.sh` über `systemd-run`.
- DietPi/Debian: ifupdown + wpa_supplicant (`/etc/wpa_supplicant/wpa_supplicant.conf`, Kopfzeilen bleiben erhalten). WPA/WPA2
  wird nur als PSK-Schlüssel gespeichert (wie `wpa_passphrase`), Namen mit Umlauten/Sonderzeichen als Hex. Ein in DietPi
  abgeschaltetes WLAN (`#allow-hotplug wlan0`) wird beim Verbinden eingeschaltet. Mit NetworkManager arbeitet der Helfer
  über `nmcli` und eigene `n8g-*.nmconnection`-Dateien.
- Suche über `wpa_cli scan`/`scan_results`, ohne laufenden wpa_supplicant über `iw dev … scan`.
- Ergebnis, Sicherung und Protokoll unter `/var/lib/n8gateway/wifi/` (nur root), zusätzlich Journal `n8g-wifi` und
  Ereignisprotokoll des Gateways.
- Installer: `iw` und `wpasupplicant` nur auf Platinen mit WLAN-Schnittstelle; `n8g-wifi.sh` in Berechtigungsprüfung
  (root:root 755) und `system.json` (`"wifi": true`). **Nach dem Update** sind die neuen sudo-Freigaben automatisch da.
- Alle Texte in 9 Sprachen (DE, EN, FR, FR-BE, HU, SV, NL, IT, ES).

**Tests & Doku**
- `tests/test_wifi.py` (16 Tests): PSK-Testvektor IEEE 802.11i, wpa_supplicant.conf lesen/schreiben, LAN-Block bleibt Zeichen
  für Zeichen gleich, Parser für `iw`, `wpa_cli`, `nmcli`, Eingabeprüfung, Verbinden mit Erfolg und **Rückfall bei falschem
  Passwort** (Dateien wieder exakt wie vorher), feste IP, Aussperr-Schutz, Profile anlegen/umbenennen/automatisch aus,
  Reihenfolge, Ländercode, Webinterface-Endpunkte.
- Handbuch: neuer Abschnitt **📶 WLAN** mit 11 Screenshots; Anleitung in allen Sprachen um „12. WLAN einrichten“ ergänzt;
  BETRIEB.md und SICHERHEIT.md um den neuen Helfer ergänzt. Screenshots: `node tests/screenshots.js wifi`.
- **An echter Hardware noch ungeprüft** (Orange Pi Zero mit XR819, Raspberry Pi).

## [1.8.1] – 2026-12-05

### 📡 SA868S: Fehler „Modul meldet nach dem Schreiben …“ behoben · 📶 S-Meter aus dem RSSI

**Das Problem (gemeldet von Daniel mit SA868S_V1.0, PMR K6)**
- Nach dem Start stand das Funkmodul auf **Fehler**: „Modul meldet nach dem Schreiben (0, '446.0687', '446.0687', '0000',
  1, '0000'), erwartet (1, '446.0688', '446.0688', '0000', 1, '0000')“, und die Firmware wurde als „–“ angezeigt.
- **Ursache 1:** 1.8.0 schreibt beim SA868S im ersten Feld die Leistung („1“ = niedrig). Das Modul meldet beim
  Zurücklesen (`AT+DMOREADGROUP`, steht nicht im SA868S-Datenblatt) dort aber immer „0“. Der Vergleich hielt das für eine
  Abweichung. Die Frequenz war **kein** Fehler: 446,06875 MHz wird als 446.0687 bzw. 446.0688 gemeldet, das lag schon
  vorher in der Toleranz (± 0,7 kHz).
- **Ursache 2:** Bei einem Fehler wurde die gelesene Firmware nicht in den Status übernommen – darum „Firmware –“.

**Was behoben ist**
- Beim SA868S vergleicht das Gateway beim Rücklesen nur Frequenzen, Töne und Squelch – nicht das Leistungsfeld.
- Weil die Leistung nicht rücklesbar ist, setzt das Gateway beim SA868S bei jedem Start den Kanal einmal neu, damit die
  Leistung sicher stimmt (lizenzfrei niedrig). Meldung: „Leistung meldet das SA868S nicht zurück – Kanal mit Leistung
  niedrig neu gesetzt“.
- Die Firmware wird auch bei Fehlern angezeigt, und die beim Start gelesene Firmware wird gespeichert (damit stimmt die
  SA868S-Erkennung auf der Seite sofort).

**Neu: 📶 S-Meter für den HF-Empfang**
- Aus dem RSSI-Wert des Moduls (`AT+RSSI?`) entsteht ein **S-Meter**: im Live-Instrument *Funkmodul* (Kopfzeile zeigt
  z. B. „S7“), auf der Karte *SA818* und groß oben auf der Seite **📡 SA818 Funkmodul** – mit Skala S1–S9 und
  S9+20/+40/+60, Farbverlauf grün → gelb → rot und Spitzenmarke für den laufenden Durchgang.
- Skala nach **IARU Region 1** über 30 MHz: **S9 = −93 dBm, 6 dB je Stufe**.
- **Die Umrechnung RSSI → dBm steht in keinem Datenblatt** (SA818/SA868S: nur „größer = stärker“). Darum einstellbar:
  **dBm = Nullpunkt + RSSI × Steigung**, Vorgabe −200 dBm und 1,0 (ein ruhiger Kanal mit RSSI ≈ 47 zeigt S0). Überall als
  **ungeprüft** gekennzeichnet.
- **🎯 Ruhe = S0**: bei freiem Kanal den jetzigen RSSI-Wert zum Nullpunkt machen (`POST /api/admin/sa818/smeter-zero`,
  nur bei geschlossenem Squelch).
- Messung bei offenem Squelch **jede Sekunde**, sonst alle 5 s, beim Senden und beim Kanal-Abhören nie.

**So testest du am Gerät**
1. Update auf 1.8.1, dann **📡 SA818 Funkmodul → 🔍 Modul prüfen**: Status grün, Firmware „SA868S_V1.0“.
2. Bei freiem Kanal **🎯 Ruhe = S0** drücken. Mit einem Handfunkgerät in einigen Metern Abstand senden: das S-Meter
   sollte deutlich steigen. Mit einem Messsender lassen sich Nullpunkt und Steigung genau einstellen.
3. Leistung prüfen (optional): Stromaufnahme beim Senden – laut Datenblatt niedrig 450–550 mA, hoch 900–1000 mA.

**Tests**
- `tests/test_sa818.py`: simuliertes SA868S wie Daniels Modul (meldet im ersten Feld immer 0, rastet 446.0688 auf
  446.0687) – kein Fehler mehr, zweiter Start setzt die Leistung neu; SA818 vergleicht weiter alle Felder; S-Meter-Skala
  (S0/S1/S5/S9/S9+20), Kalibrierung, „Ruhe = S0“.
- `tests/test_gateway_api.py`: „Ruhe = S0“ ohne RSSI wird abgelehnt.
- Screenshots `live-smeter.png`, `admin-smeter.png`, `admin-sa868s*.png` neu.

## [1.8.0] – 2026-12-05

### 📡 SA868S: Zusatzfunktionen nach ausgelesener Firmware

**Ausgangslage**
- Ein Modul mit der Firmware **`SA868S_V1.0`** wurde bisher wie ein SA818 behandelt. Laut **Datenblatt NiceRF SA868S
  V1.7** unterscheidet sich der Befehlssatz aber an entscheidenden Stellen.
- **Wichtig:** Beim SA868S ist das erste Feld von `AT+DMOSETGROUP` die **Sendeleistung** (0 = hoch, 1 = niedrig), nicht
  die Kanalbreite. Das Gateway schickte im lizenzfreien Betrieb bisher „0“ – beim SA868S heißt das **hohe Leistung
  (≈ 2 W)** auf PMR446/Freenet. Das ist behoben.

**Neu**
- **Erkennung an der Firmware:** Beginnt die Kennung mit `SA868S` (beim Suchen, beim Start oder aus der gespeicherten
  Firmware), schaltet das Gateway auf den SA868S-Befehlssatz. Oben auf der Seite **📡 SA818 Funkmodul** steht dann
  **🧩 Erkannt: SA868S** mit allen Zusatzfunktionen und der Quelle. Jede Funktion trägt die Marke
  **„an Hardware ungetestet“**, bis sie an einem echten Modul bestätigt ist.
- **Sendeleistung:** **Lizenzfrei immer niedrig** (fest, auch wenn „hoch“ gespeichert wäre). Im **AFU-Modus** neue Auswahl
  **🔋 Niedrig (24–26 dBm)** / **⚡ Hoch (≈ 2 W, 31–33 dBm)**, Vorgabe niedrig. Hinweis: Liegt der H/L-Pin auf GND, ist das
  Modul laut Datenblatt fest auf niedrig.
- **Kanalbreite:** Das SA868S kann nur **12,5 kHz** – die 25-kHz-Auswahl verschwindet, an ihrer Stelle steht die Leistung.
  Eine gespeicherte 25-kHz-Einstellung wird beim SA868S nicht ins Modul geschrieben.
- **Filter nach Datenblatt:** `AT+SETFILTER` – beim SA868S ist jede Stufe **0 = an, 1 = aus** (alle an =
  `AT+SETFILTER=0,0,0`). Beim SA818 bleibt alles wie bisher.
- **📶 Kanäle abhören:** Neuer Knopf (nur SA868S). Das Modul hört mit `S+Frequenz` jeden Kanal der Liste ab
  (lizenzfrei) bzw. die eingestellte Frequenz (AFU) und meldet **belegt** oder **frei** – als Kachelraster auf der Seite.
  **Es wird nicht gesendet.** Mit Squelch 0 geht das laut Datenblatt nicht, das Gateway sagt es dann. Weil das
  Datenblatt offenlässt, ob `S+` die Einstellung verändert, wird danach die eigene Einstellung wieder geschrieben.
  Während des Abhörens pausiert die RSSI-Abfrage. Neue Schnittstelle `POST /api/admin/sa818/listen`.
- **Signalstärke:** `AT+RSSI?` liefert beim SA868S `RSSI:XXX` – wird wie bisher gelesen und angezeigt.
- **Schwanzton:** `AT+SETTAIL` steht **nicht** im SA868S-Datenblatt. Das Gateway versucht es weiter; lehnt das Modul ab,
  steht das nur im Protokoll („Schwanzton: nicht gesetzt“). Der Schalter ist beim SA868S entsprechend beschriftet.
- Protokoll und Prüfmeldung nennen die Leistung („Leistung niedrig (lizenzfrei fest)“), die Live-Daten enthalten die
  Modulfamilie.

**Nicht im Datenblatt – daher nicht behauptet**
- `AT+VERSION` und `AT+DMOREADGROUP` stehen nicht im SA868S-Datenblatt. Das Gerät meldet die Firmware trotzdem
  (so wird es erkannt); kann es die Einstellung nicht zurückmelden, schreibt das Gateway sie beim Start wie bei alten
  SA818-Firmwares einfach neu.
- Zwischen Datenblatt-Tabelle (400–480 MHz) und Befehlsbeschreibung (400–470 MHz) gibt es einen Widerspruch beim
  UHF-Bereich. PMR446 und das 70-cm-AFU-Band liegen in beiden Bereichen.

**Nach dem Update**
- Einmal **🔍 Modul prüfen**: Ein SA868S, das bisher mit hoher Leistung lief, wird als Abweichung erkannt und auf niedrig
  gestellt (lizenzfrei).

**Tests**
- `tests/test_sa818.py`: simuliertes SA868S nach Datenblatt (Leistung im ersten Feld, `S+` → `S=0/1`, `RSSI:XXX`,
  `SETTAIL`/`READGROUP` unbekannt): Erkennung, lizenzfrei immer niedrig, AFU hoch/niedrig, keine 25 kHz, Filter-Polarität,
  Programmieren und Prüfen, Abhören aller 16 PMR-Kanäle mit Zurückschreiben, Squelch 0 abgelehnt, SA818 unverändert.
- `tests/test_gateway_api.py`: Fähigkeiten in `/api/admin/sa818` und `/check` nach gespeicherter Firmware.
- Screenshots `admin-sa868s.png`, `admin-sa868s-afu.png`, `admin-sa868s-abhoeren.png`
  (`N8G_DEMO_SA868S=1 python3 tests/demo_server.py`, `node tests/screenshots.js sa868s`).

**Doku**
- Handbuch: neuer Abschnitt *SA868S – Zusatzfunktionen nach Firmware*; Anleitung (9 Sprachen) Abschnitt 5 ergänzt;
  README und TECHNIK.

## [1.7.5] – 2026-12-05

### 🎙️ Orange-Pi-Codec: Aufnahmequelle wird eingeschaltet – die eigentliche Ursache des pcm_read-Fehlers

**Das Problem**
- Auch mit 48 kHz (1.7.1) brach die Aufnahme am Codec des Orange Pi Zero alle 10 s ab: „arecord: pcm_read:2272:
  Lesefehler: Eingabe-/Ausgabefehler (plughw:CARD=Codec,DEV=0)“, die Statuszeile blieb bei „Funk Soundkarte fehlt“,
  im FRN kam kein Ton an.
- **Ursache:** Im Werkszustand ist beim Codec des H2+/H3 **keine Aufnahmequelle eingeschaltet** (Mic1, Mic2, Line In,
  Mixer – alle „nocap“). Ohne aktive Quelle läuft der ADC nicht, und `arecord` meldet nach dem Zeitlimit einen
  Ein-/Ausgabefehler. Das Gateway setzte beim Start nur die einfachen Pegel „Mic“/„Capture“ – die gibt es beim Codec
  nicht, also wurde gar nichts eingeschaltet.

**Was behoben ist**
- Beim Start ohne gespeichertes Mischpult setzt das Gateway für den Codec jetzt die **Empfehlung** der Audio-Seite:
  Mic1 nimmt auf (Ton vom Funkgerät an MIC1), Mic1-Mithören aus, Line Out und DAC an.
- Zusätzlich vor jedem Öffnen: Ist auf der Aufnahmekarte **keine** Aufnahmequelle an (auch bei gespeichertem Mischpult),
  wird der Aufnahme-Schalter für das Funkgerät eingeschaltet (Codec: Mic1, CM108: Mic) und im Ereignisprotokoll gemeldet.
- **An echter Hardware bestätigt:** Orange Pi Zero mit DietPi – mit eingeschalteter Mic1-Aufnahme läuft der Ton.

**Tests**
- `tests/test_sound.py`: Codec im Werkszustand → Mic1 nimmt auf, Line Out an, keine CM108-Pegel; gespeicherter Stand
  mit Mic1-Aufnahme aus → wird repariert; schon aktive Quelle → nichts geändert.

## [1.7.4] – 2026-12-05

### ⬆️ Update-Dialog meldet „zurückgenommen“ nur noch, wenn es wirklich so ist

**Das Problem**
- Der Update-Dialog im Webinterface hörte nach 20 s auf zu warten, wenn noch die alte Version antwortete. Auf dem
  Orange Pi Zero laufen apt und pip da aber noch minutenlang – der Dialog zeigte „Das Update wurde zurückgenommen –
  es läuft wieder die vorherige Version“, obwohl das Update im Hintergrund weiterlief.

**Was behoben ist**
- Der Dialog wartet jetzt (bis 10 min), bis die **neue Version antwortet** oder `update.sh` ein **frisches Ergebnis**
  geschrieben hat. Nur ein echtes Rollback-Ergebnis zeigt „zurückgenommen“.
- Kommt in der Zeit kein Ergebnis: „Das Update läuft noch im Hintergrund – bitte in ein paar Minuten neu laden“.
- Zusammen mit 1.7.3 (Installer wartet beim Update bis 240 s auf die Weboberfläche) klappt „Jetzt aktualisieren“ auf
  dem Orange Pi Zero. Einstellungen, Passwort und FRN-Zugang bleiben dabei immer erhalten.

**Tests**
- `tests/test_update_dialog.py` (Playwright, echter Dialog aus `n8-kit.js` mit beschleunigter Uhr): Installer braucht
  70 s → Dialog wartet und meldet „installiert“; ohne Ergebnis kein falsches „zurückgenommen“; echter Rollback wird gemeldet.

## [1.7.3] – 2026-12-05

### ⏱️ Update auf langsamen Platinen wird nicht mehr zurückgenommen

**Das Problem**
- Das Update 1.6.3 → 1.7.1 über „Jetzt aktualisieren“ endete auf dem Orange Pi Zero mit „Weboberfläche wird geprüft ✗ –
  Das Update wurde zurückgenommen“. Der Installer gab der neuen Version nach dem Neustart nur **60 s**, bis
  `/api/info` antworten musste. Auf dem H2+/H3 braucht der Python-Start (FastAPI, numpy, Datenbank) nach einem Update
  länger – also Rollback, obwohl die neue Version in Ordnung war.

**Was behoben ist**
- Beim Update wartet der Installer jetzt wie beim Erststart bis zu **240 s** und meldet alle 30 s, dass er noch wartet.
- Ist der Dienst endgültig gescheitert (`systemctl is-failed`), wird nicht unnötig weitergewartet – dann greift der
  Rollback wie bisher sofort.
- **Einstellungen bleiben immer erhalten:** Update und Rollback tauschen nur das Programm. Passwort, FRN-Zugang und alle
  Einstellungen in `/opt/n8gateway/data` werden nicht angefasst.

**Tests**
- `tests/test_firstboot_web.py`: Update wartet auf eine Platine, die erst nach 150 s antwortet; bricht ab, wenn der
  Dienst „failed“ ist.

## [1.7.2] – 2026-12-05

### ⚠️ Antennen-Warnung nach dem Bestätigen nur noch als schmale Leiste

**Das Problem**
- Auch wenn längst bestätigt war, dass Antenne oder Dummy-Load angeschlossen sind, stand auf den Seiten
  **📡 SA818 Funkmodul**, **📻 Funkgerät & Interface** (Abschnitt *Test*) und **🧭 Einrichtung** weiter die große
  gelb-schwarze Warntafel „NIE OHNE ANTENNE SENDEN!“ mit dem langen Erklärtext – auf der SA818-Seite gleich oben über
  allem anderen. Nach der Bestätigung war das zu groß.

**Jetzt**
- **Vor der Bestätigung bleibt alles wie bisher** (Sicherheitsvorgabe): große Tafel mit Warnschild, Erklärtext und
  **✅ Antenne ist angeschlossen** oben auf jeder Seite; PTT-Test, Kennung und „Jetzt ins Modul schreiben“ fragen nach.
- **Nach der Bestätigung** wird daraus eine **schmale, einzeilige Leiste**: dezent gelber Rand links, kleines ⚠️,
  „**Nie ohne Antenne senden!** ✅ Antenne bestätigt“ – etwa ein Drittel der bisherigen Höhe (49 statt 145 Pixel auf der
  SA818-Seite, 32 Pixel auf Funkgerät & Einrichtung).
- Auf der SA818-Seite steht der Schalter **„Antenne bzw. Dummy-Load ist angeschlossen (gespeichert)“** mit in derselben
  Zeile. **Schalter aus** → sofort wieder die große Tafel (auf der Seite und oben), **Schalter an** → wieder die Leiste –
  ohne die Seite neu zu laden, ungespeicherte Eingaben bleiben stehen.
- Maßgeblich ist nur die **gespeicherte** Bestätigung (`sa818.antenna_ack`). Ein einmaliges „Ja“ in der Rückfrage vor
  einem PTT-Test macht die Tafel nicht klein.
- Der **Einrichtungsassistent** zeigt die Tafel weiterhin immer groß – dort wird die Antenne ja gerade erst bestätigt.
- Helles Design: eigene, gut lesbare Farben für die Leiste (dunkles Ocker statt Gelb auf Weiß).
- Übersetzt in alle 9 Sprachen („Antenne bestätigt“ / „Antenna confirmed“ / …). Für Screenreader ist die Leiste ein
  Hinweis (`role="note"`), die große Tafel bleibt ein Alarm (`role="alert"`).

**Doku**
- Handbuch (Abschnitt *Nie ohne Antenne senden*) mit Vorher/Nachher-Screenshots, Anleitung in allen Sprachen um die
  Leiste ergänzt; Screenshots *SA818 Funkmodul* (DE/EN) und *Funkgerät & Interface* neu.

**Technik**
- `antennaPanel(extra, wizard)` erzeugt die Tafel mit Lang- und Kurztext; `.antenna-warn.slim` blendet um.
  `antennaSync()` schaltet alle Tafeln (`data-ant`) beim Bestätigen oder Zurücknehmen um, `antennaAcked()` liest die
  gespeicherte Bestätigung.
- Neue Tests `tests/test_antenna_slim.py`.

## [1.7.1] – 2026-12-05

### 🔊 Orange-Pi-Codec: Aufnahme läuft – 48 kHz an der Karte, 8 kHz im Gateway

**Das Problem**
- Mit dem analogen Codec des Orange Pi Zero blieb die Statuszeile bei „Funk Soundkarte fehlt“. Im Protokoll alle
  10 s: „Aufnahme beendet: arecord: pcm_read:2272: Lesefehler: Eingabe-/Ausgabefehler (plughw:CARD=Codec,DEV=0)“ –
  der Watchdog öffnete die Karte neu, 2 s später brach sie wieder ab.
- **Ursache:** Das Gateway öffnete die Karte mit 8 kHz und 20-ms-Perioden (160 Abtastwerte). Der Codec des H2+/H3
  (`sun4i-codec`) liefert so keine Daten – nach dem Zeitlimit meldet ALSA einen Ein-/Ausgabefehler. USB-Soundkarten
  (CM108) können 8 kHz, darum fiel es dort nicht auf.

**Was behoben ist**
- Der Codec wird jetzt mit **48 kHz** geöffnet (Aufnahme und Wiedergabe). Das Gateway rechnet selbst auf 8 kHz um –
  mit einem FIR-Tiefpass (Grenzfrequenz 3,6 kHz) und Zustand über die Rahmengrenzen, also ohne Knacken. Eine
  20-ms-Periode hat damit 960 Abtastwerte.
- CM108 und andere USB-Karten bleiben bei 8 kHz. Neue Einstellung `radio.audio_rate` (`auto`, `8000`, `16000`,
  `24000`, `48000`) – `auto` nimmt 48 kHz nur für den Codec.
- Startete der Dienst, **bevor** es eine Soundkarte gab (Overlay/Modul kam erst später), öffnete der Funk-Port die
  Karte danach nie von selbst. Jetzt wird sie geöffnet, sobald sie da ist.

**Tests**
- `tests/test_sound.py`: 48 kHz für den Codec, 8 kHz für CM108, Umrechnung rahmenweise (1 kHz bleibt, 6 kHz wird
  unterdrückt, Amplitude stimmt), Durchlauf mit nachgebautem `arecord`/`aplay` (Aufruf mit `-r 48000`, Rahmen à 20 ms
  bei 8 kHz), Neuöffnen nach Start ohne Karte.
## [1.7.0] – 2026-12-05

### 🔑 Erster Login und Passwortänderung genau wie beim N8 Hotspot

Der erste Login mit **n8schicht / n8schicht** und die Pflicht-Passwortänderung sehen jetzt so aus und laufen so ab wie
beim **N8 Hotspot** (Vorlage 3.3) – Dialog, Felder, Prüfungen, Texte und Optik sind 1:1 übernommen.

**Login-Fenster**
- Neu: gestrichelter gelber Kasten **🔑 Erste Anmeldung** mit *Benutzer: n8schicht* und *Passwort: n8schicht* und dem Satz
  „Danach eigenes Passwort setzen – der Werks-Login gilt dann nicht mehr.“ Ein **Klick** auf den Kasten trägt Benutzername
  und Passwort ein und setzt den Fokus auf *Anmelden*.
- Der Kasten erscheint nur, solange der Werks-Login gilt; der Benutzername wird nicht mehr von selbst vorbelegt
  (wie beim Hotspot).

**🔑 Mein Konto – direkt nach dem Werks-Login**
- Wer sich mit dem Werks-Login anmeldet, bekommt sofort den Dialog **🔑 Mein Konto** mit dem Hinweis
  „Du nutzt den Werks-Login. Wähle einen eigenen Benutzernamen und ein eigenes Passwort – der Werks-Login funktioniert
  danach nicht mehr.“
- Felder wie beim Hotspot: **Benutzername** (vorbelegt, darf geändert werden), **Aktuelles Passwort**,
  **Neues Passwort (mind. 8)**, **Wiederholen**; Knöpfe **Später** und **Speichern**; Fehler rot unter den Feldern.
- Prüfungen wie beim Hotspot: neue Passwörter gleich („Die neuen Passwörter sind verschieden.“), aktuelles Passwort richtig
  („Das aktuelle Passwort ist falsch.“, Fehlversuch gebremst), nicht das Werkspasswort („Bitte wähle ein anderes Passwort
  als das Werkspasswort.“), mindestens 8 Zeichen, Benutzername 3–32 Zeichen aus Buchstaben, Ziffern, `. _ -` und noch frei.
- Nach **Speichern**: „Gespeichert. Bitte neu anmelden.“ – **alle** Anmeldungen des Kontos enden, die Seite lädt neu.
  Mit einem neuen Benutzernamen gibt es `n8schicht` danach nicht mehr; Rolle (Superadmin) bleibt.
- Das Benutzermenü (Avatar ▾) heißt jetzt **🔑 Mein Konto** statt „Passwort ändern“ und öffnet denselben Dialog.

**Banner, solange der Werks-Login gilt**
- Neuer Text wie beim Hotspot: „⚠️ **Der Werks-Login n8schicht / n8schicht ist noch aktiv.** Jeder in deinem Netz könnte
  dein Gateway verändern. Bitte setze ein eigenes Passwort.“ mit Knopf **Jetzt ändern** (öffnet *Mein Konto*).
- Speichern im Adminbereich wird bis dahin weiter abgelehnt, jetzt mit „Bitte zuerst ein eigenes Passwort setzen
  (👤 → Mein Konto).“

**Technik**
- Neu: `POST /api/auth/password` (`old`, `new`, `username`) wie beim Hotspot; `POST /api/login` meldet `default_login`.
- `Database.rename_user()` und `Database.end_sessions()`.
- Alle neuen Texte in Deutsch, Englisch, Spanisch, Französisch, Ungarisch, Italienisch, Niederländisch und Schwedisch.

**Tests**
- `tests/test_account_hotspot.py`: `default_login` beim Login, jede Prüfung mit genauem Text, Umbenennen + neues Passwort
  (alle Sitzungen enden, Werks-Login gilt nicht mehr), nur Passwort, ohne Anmeldung 401, Adminsperre, Dialogtexte.
- `tests/test_firstboot_web.py`: Kasten „Erste Anmeldung“ mit Klick zum Eintragen und Hotspot-Optik.
- Durchgeklickt im Browser: Kasten anklicken → Anmelden → *Mein Konto* öffnet sich → Fehler (Werkspasswort,
  verschiedene Passwörter) → *Später* → Banner → *Jetzt ändern* → Name + Passwort speichern → abgemeldet, Werks-Login aus.

**Doku**
- Handbuch, Anleitung (DE/EN), Installation und Sicherheit beschreiben den neuen Ablauf; neue Screenshots
  `anmeldung-erster-login.png`, `mein-konto-dialog.png`, `mein-konto-fehler.png`, `mein-konto-erster-login.png`,
  `banner-werks-login.png`.

## [1.6.3] – 2026-12-05

### 🔊 Soundkarte im Webinterface auch bei deutscher Systemsprache

**Das Problem**
- Im Terminal zeigte `aplay -l` die Karte „Codec“, das Webinterface (Admin → Audio) meldete aber weiter
  „Keine Soundkarte gefunden“ – auch nach „Geräte neu suchen“ und einem Neustart des Dienstes.
- **Ursache:** Die Geräteliste wird aus der Ausgabe von `aplay -l` / `arecord -l` gelesen. Mit deutscher Systemsprache
  (DietPi mit `AUTO_SETUP_LOCALE=de_DE`, so auch jedes Image vom Image-Builder mit deutscher Sprache) steht dort
  „**Karte** 0: Codec …, **Gerät** 0: …“ statt „card 0 … device 0“. Das Muster erkannte nur die englische Fassung.

**Was behoben ist**
- `aplay`, `arecord` und `amixer` laufen für alles, was das Gateway auswertet, mit `LC_ALL=C` – die Ausgabe ist immer
  englisch, egal welche Systemsprache eingestellt ist.
- Zusätzlich erkennt das Muster auch die deutsche Fassung („Karte … Gerät …“).
- Wirkt sofort nach dem Update – kein Neustart des Geräts nötig.

**Tests**
- `tests/test_sound.py`: deutsche und englische `aplay -l`-Ausgabe werden erkannt, die Werkzeuge laufen mit `LC_ALL=C`.

## [1.6.2] – 2026-12-05

### 🔊 Codec-Kernelmodule werden beim Start immer geladen

- Neu: `/etc/modules-load.d/n8gateway-audio.conf` lädt die Kernelmodule des analogen Codecs
  (`sun4i_codec`, `sun8i_codec_analog`, `sun8i_adda_pr_regmap`) bei jedem Start – unabhängig vom Autoload durch udev.
- Gilt für Orange Pi Zero, NanoPi NEO und NEO2. Eingetragen vom Installer, beim Erststart eines Images und beim
  **Update** – auch auf Geräten, auf denen das Overlay `analog-codec` schon von Hand (dietpi-config) gesetzt wurde.
- Es werden nur Module eingetragen, die es im Kernel gibt (`modinfo`) – ein fehlender Name ließe
  `systemd-modules-load.service` fehlschlagen. Die Deinstallation entfernt die Datei wieder.
- Prüfen: `lsmod | grep -E 'sun4i_codec|sun8i_codec'` und `aplay -l` (Karte `Codec`).

**Tests**
- `tests/test_install_auto.py`: Datei enthält nur vorhandene Module, wird auch geschrieben, wenn das Overlay schon da
  war, die Deinstallation räumt sie weg.

## [1.6.1] – 2026-12-05

### 🔊 Orange Pi Zero / NanoPi NEO: analoger Ton wird eingeschaltet – Soundkarte „Codec“ ist wieder da

**Das Problem**
- Auf dem Orange Pi Zero (Image und Installation von Hand) gab es **keine Soundkarte**: `aplay -l` meldete
  „keine Soundkarten gefunden“, die Audio-Seite „Cannot get card index for Codec … Kein passendes Gerät gefunden
  (plughw:CARD=Codec,DEV=0)“.
- **Ursache:** Im Device-Tree des Orange Pi Zero (und des NanoPi NEO) ist der analoge Codec **aus**. Er wird erst mit dem
  Overlay **`analog-codec`** eingeschaltet – das trugen weder der Installer noch der Image-Builder ein. Die Vorbelegung
  (VoltNode) zeigte also auf eine Karte, die es gar nicht gab.

**Was behoben ist**
- **Installer** (`hw_sunxi`, `hw_nanopi`): trägt `analog-codec` in `/boot/dietpiEnv.txt` ein – genau wie
  *dietpi-config → Audio Options → Soundkarte „h3-analogue“*. Ergebnis:
  `overlays=usbhost1 usbhost2 uart1 i2c0 spi-spidev analog-codec`. Dazu `CONFIG_SOUNDCARD=h3-analogue` in
  `/boot/dietpi.txt` (nur wenn dort noch keine andere Soundkarte gewählt ist).
- **Update:** Bestehende Geräte bekommen das Overlay beim Update automatisch. Danach **einmal neu starten**.
- **Image-Builder:** Orange Pi Zero und NanoPi NEO bekommen `analog-codec` in `dietpiEnv.txt` und
  `CONFIG_SOUNDCARD=h3-analogue` in `dietpi.txt` – neue Images haben den Ton sofort. Neuer Katalog-Eintrag
  `dietpi_txt` je Platine in `image/boards.json`.
- **Sicher:** Das Overlay wird nur eingetragen, wenn es die `.dtbo`-Datei im Kernel gibt – ein unbekanntes Overlay
  würde U-Boot sonst **alle** Overlays verwerfen lassen (UART/I2C/SPI wären weg). NanoPi NEO2 (H5) bekommt es nur
  vom Installer, wenn `sun50i-h5-analog-codec.dtbo` vorhanden ist.
- Konfigurationsdateien werden mit `sed --follow-symlinks` geändert – ein Link `/boot/dietpiEnv.txt` bleibt ein Link.
- **Gateway:** Fehlt die eingestellte Karte, nimmt der Funk-Port eine passende vorhandene (gleiche Art, sonst die
  einzige brauchbare – HDMI nie) und meldet das. Gibt es gar keine Soundkarte, steht im Protokoll ein klarer Hinweis
  auf das Overlay statt der ALSA-Meldung.

**Sofort-Hilfe ohne Update**
- `dietpi-config` → Audio Options → Soundkarte `h3-analogue` → neu starten. Danach heißt die Karte `Codec`.

**Tests**
- `tests/test_install_auto.py`: Overlay wird an eine echte `dietpiEnv.txt` vom Orange Pi Zero angehängt, zweiter Lauf ändert nichts,
  ohne `.dtbo` wird nichts eingetragen, `CONFIG_SOUNDCARD` wird gesetzt, eine gewählte `usb-dac` bleibt, Symlink bleibt,
  Update trägt nach, Image-Katalog enthält das Overlay.
- `tests/test_sound.py`: Ersatzkarte bei fehlendem „Codec“, HDMI nie, Hinweis ohne Soundkarte.
- `builder/test/customize_test.dart`: fertiges Orange-Pi-Zero-Image enthält `analog-codec` und `CONFIG_SOUNDCARD=h3-analogue`.

## [1.6.0] – 2026-12-05

### 💾 Image-Builder: SD-Karte direkt aus der App schreiben – mit Prüfung

Bisher baute der Image-Builder das Image, und zum Schreiben brauchte man ein zweites Programm (Raspberry Pi Imager,
balenaEtcher). Jetzt geht beides in **einer** App – unter Windows, macOS und Linux, und genauso auf der Kommandozeile.

**So geht's (Seite „SD-Karte“)**
1. Karte einstecken, **Aktualisieren**.
2. Laufwerk anklicken – Name, Gerät (`/dev/sdb`, `/dev/disk4`, `PhysicalDrive2`), Anschluss und Größe stehen dabei.
3. **Auf SD-Karte schreiben** → Sicherheitsabfrage „Alles auf der Karte wird gelöscht“ mit Gerät, Name und Größe.
   **Jetzt schreiben** geht erst, wenn der Haken „Ja, alles auf diesem Laufwerk darf gelöscht werden“ gesetzt ist.
4. Einmal das Administrator-Passwort (Linux: Polkit/`pkexec`, macOS: Systemdialog, Windows: Benutzerkontensteuerung).
5. Die App hängt die Karte aus, schreibt mit **Fortschritt, MB/s und Restzeit**, liest danach alles zurück und
   vergleicht die **SHA-256-Prüfsumme**. Erst wenn sie stimmt: **Fertig ✓**. **Abbrechen** geht jederzeit.

**Sicherheit – die falsche Platte kann nicht erwischt werden**
- **Systemlaufwerke werden nie angeboten** – auch nicht mit „Auch interne und große Laufwerke zeigen“ und auch nicht
  auf der Kommandozeile mit `--all`:
  - Linux: Laufwerke mit einer Partition auf `/`, `/boot`, `/boot/efi`, `/home`, `/usr`, `/var`, `/opt`, `/srv` oder Swap
  - macOS: das Startvolume und interne Platten
  - Windows: Start- und Systemplatte (`IsBoot`/`IsSystem`), schreibgeschützte und Offline-Platten
- Ohne den Haken zeigt die App nur **Wechseldatenträger und USB-/SD-/MMC-Laufwerke bis 256 GB**.
- Ist die Karte kleiner als das Image, lässt sie sich nicht auswählen.
- Direkt vor dem Schreiben wird die Laufwerksliste **neu gelesen**: Steckt inzwischen eine andere Karte drin oder ist
  das Laufwerk plötzlich ein Systemlaufwerk, wird abgebrochen. Das Schreib-Hilfsskript prüft das als root ein
  zweites Mal.

**Technik**
- Linux/macOS: ein kleines Hilfsskript mit Administrator-Rechten schreibt mit `dd` (macOS auf `/dev/rdiskN`, viel
  schneller). Die App streamt das Image über eine Named Pipe hinein und rechnet die Prüfsumme dabei mit; zum Prüfen
  liest `dd` die Karte über eine zweite Pipe zurück. Die App selbst braucht keine Root-Rechte.
- Windows: PowerShell-Hilfsskript über die Benutzerkontensteuerung – Datenträger leeren (`Clear-Disk`), Rohzugriff
  auf `\\.\PhysicalDriveN`, Prüfung per SHA-256, Fortschritt über eine Statusdatei. Das erste MiB wird zuletzt
  geschrieben, damit Windows nicht mitten im Schreiben eine halbe Partitionstabelle einbindet.
- Klare Fehlermeldungen auf Deutsch und Englisch: keine Admin-Rechte, Laufwerk weg, Aushängen fehlgeschlagen,
  Karte zu klein, Prüfung fehlgeschlagen (= Karte/Leser defekt oder gefälscht), abgebrochen.

**Kommandozeile `n8image`**
- `n8image drives [--all]` – SD-Karten und USB-Laufwerke als Liste (Systemlaufwerke markiert).
- `n8image write --image DATEI --device GERÄT [--no-verify] [--yes] [--all]` – schreiben und prüfen, mit
  Fortschrittsbalken. Zur Bestätigung muss der Gerätename eingetippt werden (`--yes` nur für Skripte).
- `n8image build … --write GERÄT` – bauen und gleich auf die Karte schreiben.

**Raspberry Pi Imager, balenaEtcher, dd** stehen weiter auf derselben Seite unter „Andere Wege“ – für Rechner ohne
Administrator-Rechte.

**Doku und Screenshots**
- `docs/IMAGE.md`: Schritt 7 neu (Auswahl, Fortschritt, Fertig), `n8image drives/write`, drei neue Zeilen in der
  Fehlersuche. Neue Screenshots `6-sd-karte.png`, `6-sd-karte-schreiben.png`, `6-sd-karte-fertig.png`.
- README und Anleitung: „SD-Karte direkt aus der App schreiben“.

**Tests**
- `builder/test/sd_writer_test.dart`: Laufwerkslisten von `lsblk` (Systemplatte, eMMC-boot0, Loop, leerer Kartenleser),
  `diskutil` (Startvolume, intern/extern) und `Get-Disk` (IsBoot/IsSystem/Offline/schreibgeschützt) werden richtig gefiltert;
  Hilfsskripte enthalten die Sicherheitsprüfungen; **echter Schreib- und Prüflauf auf ein Loop-Gerät** (Inhalt und
  SHA-256 stimmen, Abbrechen, verweigertes Admin-Passwort).
- `builder/test/write_page_test.dart`: Systemlaufwerk taucht nie auf, große Platten erst mit Haken, „Jetzt schreiben“
  erst nach dem Bestätigungs-Haken.

## [1.5.3] – 2026-12-05

### 🧩 Installer: alle C-Erweiterungen auf armhf/ARM64 ohne Recommends geprüft – cffi und SQLCipher bauen wieder

**Das Problem**
- Auf einer armv7-Platine (Python 3.13, DietPi) brach `pip` beim Bauen von **cffi** ab:
  `fatal error: ffi.h: Datei oder Verzeichnis nicht gefunden`. cffi wird von `cryptography` gebraucht und hat für
  armv7 **kein fertiges Paket auf PyPI** – pip baut es also selbst und braucht dafür die Header von libffi.
  DietPi installiert keine „Recommends“, darum fehlte `libffi-dev`.
- Beim kompletten Probelauf kam noch ein zweiter Fehler ans Licht: **SQLCipher** (N8 DB-Crypt) ließ sich auf armhf
  nicht installieren. `sqlcipher3` ab 0.6 baut OpenSSL und SQLCipher über Conan komplett selbst – das scheitert auf der
  Platine, die Datenbank-Verschlüsselung stand dann nicht zur Verfügung.

**Was behoben ist**
- Schritt 2 installiert zusätzlich **`libffi-dev`, `libssl-dev` und `pkg-config`** – die Header, die C-Erweiterungen
  brauchen, wenn es kein fertiges Rad gibt. Dazu **`python3-cffi`** aus Debian (reicht für ältere cryptography;
  neuere verlangen cffi ≥ 2, das baut pip jetzt fehlerfrei in rund einer Minute).
- SQLCipher: zuerst das fertige Rad (`sqlcipher3-binary` auf x86_64, `sqlcipher3` auf ARM64), sonst
  **`sqlcipher3` 0.5.x gegen `libsqlcipher-dev` aus Debian** – baut auf armhf ohne Conan und ohne OpenSSL-Eigenbau.
- Geprüft: Welche Pakete haben für armv7/aarch64 **kein** fertiges Rad? armv7: cffi, numpy, Pillow, spidev,
  SQLCipher. aarch64: nur spidev. numpy/Pillow kommen aus Debian (seit 1.5.1), spidev/cffi baut pip mit den Headern,
  SQLCipher wie oben.

**Geprüft auf armhf**
- Kompletter `install.sh --auto` in einem armv7-Container (Ubuntu 24.04, **ohne Recommends**, wie DietPi):
  läuft durch, danach laden `numpy`, `PIL`, `cffi`, `cryptography`, `spidev`, `uvicorn`, `fastapi`, `luma.oled`,
  `pydantic_core`, `aiohttp` und `sqlcipher3` aus der Gateway-Umgebung.

**Reparatur auf einem Gerät, das abgebrochen ist**
- `cd` in den geklonten Ordner, `git pull`, dann `sudo ./install.sh` – oder bei einem Image
  `sudo bash /boot/Automation_Custom_Script.sh`. Läuft das Gateway schon, holt **System → Update** den Fix
  (das Update ruft den Installer auf und baut SQLCipher nach).

**Tests**
- `tests/test_firstboot_web.py`: libffi-dev/libssl-dev/pkg-config in der Paketliste, python3-cffi aus Debian,
  Reihenfolge SQLCipher (erst fertiges Rad, dann 0.5.x gegen die System-Bibliothek).

## [1.5.2] – 2026-12-04

### 💬 Installer: Fragen sind wieder sichtbar – kein scheinbarer Hänger bei Schritt 3/8

**Das Problem**
- Bei der Installation von Hand blieb `install.sh` bei **Schritt 3/8** stehen, bis man Enter drückte.
- **Ursache:** Die Fragen des Installers wurden mit `read -p … 2>/dev/null` gestellt. `read -p` schreibt die
  Aufforderung aber nach stderr – die war nach `/dev/null` umgeleitet. Die Frage „UART (SA818), I2C (OLED) und SPI (LCD)
  jetzt einschalten? [J/n]“ war also **unsichtbar**, der Installer wartete auf eine Antwort, die niemand sehen konnte.
  Das betraf alle Fragen (Port, Titel, Passwort, DB-Crypt, Reboot-Erlaubnis, Netzwerk-Menü).

**Was behoben ist**
- Neue Hilfsfunktion `tty_read`: Die Aufforderung geht ausdrücklich ans Terminal (`/dev/tty`), gelesen wird von dort.
  Ohne Terminal gilt wie bisher die Vorgabe.
- Unbeaufsichtigt (`--auto`, Image-Builder) ändert sich nichts – dort wird weiterhin nichts gefragt.

**Tests**
- `tests/test_firstboot_web.py`: Fragen werden über ein echtes Pseudo-Terminal (`script`) gestellt – die Aufforderung
  „… [J/n]:“ muss in der Ausgabe stehen, Enter übernimmt die Vorgabe, eine Eingabe wird übernommen.

## [1.5.1] – 2026-12-04

### 🧮 numpy und Pillow nie mehr aus dem Quelltext – kein Abbruch durch Speichermangel

**Das Problem**
- Bei der Installation von Hand (`sudo ./install.sh`) baute `pip` **numpy aus dem Quelltext**. Auf der Platine reichte
  der Arbeitsspeicher nicht – der Kernel beendete den Compiler (`cc: fatal error: Getötet signal terminated program
  cc1`, `metadata-generation-failed` bei numpy). 1.5.0 nahm numpy/Pillow nur auf armhf aus Debian, auf ARM64 und
  anderen Platinen versuchte pip es weiter selbst.

**Was behoben ist**
- **numpy und Pillow kommen jetzt auf jeder Platine fertig aus Debian** (`python3-numpy`, `python3-pil`). Die
  Python-Umgebung wird immer mit `--system-site-packages` angelegt; eine vorhandene venv (älterer Installer,
  abgebrochener Versuch) wird umgestellt.
- `pip` darf numpy und Pillow **nie aus dem Quelltext bauen** (`--only-binary=numpy,pillow`) – passt etwas nicht,
  kommt sofort eine klare Meldung statt eines Abbruchs nach einer Stunde.
- **Wenig Arbeitsspeicher:** Hat die Platine unter 2 GB RAM und weniger als 512 MB Auslagerung, schaltet der Installer
  für die Python-Pakete vorübergehend **1 GB Swap** ein (`/var/tmp/n8gateway-install.swap`) und entfernt ihn danach
  wieder – auch bei einem Abbruch.
- **Raspberry Pi 1 / Zero (ARMv6):** fertige Pakete von piwheels.org, PyPI hat dafür keine.

**Gerät mit dem Fehler reparieren** – im Quellordner, aus dem installiert wurde:

```bash
cd /pfad/zu/N8-Gateway && git pull && sudo ./install.sh
```

Bei einem Image vom Image-Builder genügt `sudo bash /boot/Automation_Custom_Script.sh`.

**Tests**
- `tests/test_firstboot_web.py`: numpy/Pillow immer aus Debian, `--only-binary`, piwheels für ARMv6, Swap nur bei
  wenig RAM und ohne vorhandenen Swap (wird danach wieder entfernt).
- Probelauf `install.sh --auto` im systemd-Container ohne empfohlene Pakete: numpy und Pillow aus
  `/usr/lib/python3/dist-packages`, Dienst aktiv, kein Swap-Rest.

## [1.5.0] – 2026-12-04

### 🚀 Webinterface kommt nach dem ersten Start eines Images zuverlässig online · 🔑 Login-Hinweis beim ersten Login

**Das Problem**
- Ein mit dem **N8 Gateway Image-Builder** gebautes Image bootete einwandfrei, aber das **Webinterface kam nie
  online** – der Setup-Abschluss im Browser war nicht möglich.
- **Ursache** (im DietPi-ähnlichen Testsystem nachgestellt): DietPi installiert keine „empfohlenen“ Pakete und damit
  **keinen C-Compiler**. Das Python-Modul `spidev` (SPI-Displays) gibt es nur als Quelltext – `pip` konnte es nicht
  bauen, `install.sh` brach in Schritt 5 ab, und der Dienst `n8gateway` wurde **nie angelegt**. Betroffen waren alle
  Platinen. Auf dem Orange Pi Zero (armhf) fehlten zusätzlich fertige Pakete für numpy und Pillow.

**Was behoben ist**
- **Installer:** installiert vor den Python-Paketen jetzt `build-essential`, `meson`, `ninja-build` und `python3-dev`
  (Hinweis von Daniel) – damit baut `pip` alle Module, auch ohne „empfohlene“ Pakete.
- **armhf (Orange Pi Zero, NanoPi NEO, Tinker Board, Raspberry Pi 32 Bit):** numpy und Pillow kommen fertig aus Debian
  (`python3-numpy`, `python3-pil`, Python-Umgebung mit `--system-site-packages`) – sonst hätte der erste Start
  stundenlang kompiliert. Eine venv aus einem abgebrochenen Versuch wird dafür umgestellt. Mindestversion Pillow 9.4
  (Debian Bookworm).
- **pip** wird bei einem Fehler nach 15 s ein zweites Mal versucht; scheitert es endgültig, nennt der Installer
  den Grund statt still abzubrechen.
- **Kein Hänger ohne Internet:** Unbeaufsichtigt (`--auto`) fragt der Installer nie mehr nach dem Netzwerk. Vorher hätte
  er an `tty1` – wo DietPi die Ersteinrichtung startet, aber niemand sitzt – ewig auf eine Eingabe gewartet.
- **Ersteinrichtung mit Wiederholung:** Schlägt der erste Start fehl (kein Internet, Paketquelle gestört, Webinterface
  antwortet nicht), richtet `Automation_Custom_Script.sh` den Dienst **`n8gateway-firstboot`** ein. Er wiederholt die
  Ersteinrichtung bei jedem Start – höchstens 5-mal – und entfernt sich nach Erfolg selbst. Ein nötiger Neustart
  (UART/I2C/SPI, WLAN-Treiber) passiert auch nach einem Fehler.
- **Ehrlicher Status:** Antwortet das Webinterface nach der Installation nicht (bis zu 4 Minuten Wartezeit auf kleinen
  Platinen), meldet die Ersteinrichtung einen Fehler statt „fertig“. Die **Anmeldemeldung** per SSH zeigt Adresse mit
  Port, Login und die Befehle zum Prüfen (`systemctl status n8gateway`, `journalctl -u n8gateway -n 50`).
- **Keep-Alive bei Neuinstallation:** `n8-admin.sh setup-keepalive` brach bei einer frischen Installation ab, weil
  `crashwatch.json` noch fehlte (`set -e` + `chown`). Keep-Alive und Absturz-Wächter werden jetzt gleich beim ersten
  Start eingerichtet.
- **Rechte:** Die Ersteinrichtung setzt `umask 022` – Quelle und Programm sind nur für root beschreibbar, die
  Rechteprüfung meldet „alles in Ordnung“.
- **Dienst:** `TimeoutStartSec` von 90 auf 300 s – Python lädt auf einem Orange Pi Zero beim ersten Start spürbar
  länger.
- **Hardware reißt das Webinterface nicht mehr mit:** Wirft der Start der Funk-Hardware (SA818, Soundkarte, GPIO,
  Display) einen Fehler oder hängt er länger als 2 Minuten, läuft das Webinterface trotzdem – mit Meldung im
  Ereignis-Log. So kommt man immer an die Einstellungen, um sie zu korrigieren.

**Schon gebautes Image? Kein neues nötig.** Die Ersteinrichtung holt den Installer immer frisch von GitHub. Auf dem
Gerät per SSH einmal:

```bash
sudo bash /boot/Automation_Custom_Script.sh
```

**🔑 Login-Hinweis beim ersten Login (Wunsch von Daniel)**
- Solange das Standard-Passwort gilt, zeigt das **Login-Fenster** einen gelben Kasten mit den Werks-Zugangsdaten:
  **Benutzername `n8schicht`, Passwort `n8schicht`**. Der Benutzername ist schon eingetragen.
- Nach der Passwortänderung verschwindet der Hinweis. Die Übersetzung (EN) ist dabei.
- `GET /api/me` liefert dafür `factory_login` (nur `true`, solange niemand angemeldet ist und `n8schicht` noch das
  Werks-Passwort hat).

**Diagnose auf dem Gerät**

```bash
cat /var/lib/n8gateway/firstboot.json            # {"ok": true, …} = fertig
tail -n 60 /var/lib/n8gateway/firstboot.log      # Protokoll der Ersteinrichtung
systemctl status n8gateway                       # Dienst läuft?
journalctl -u n8gateway -n 50 --no-pager         # Meldungen des Gateways
sudo /opt/n8gateway/install.sh --diagnose        # alles zusammen als Bericht
```

**Doku**
- [Fehlersuche](docs/FEHLERSUCHE.md#webinterface-nach-dem-ersten-start-eines-images-nicht-erreichbar): neuer Abschnitt
  „Webinterface nach dem ersten Start eines Images nicht erreichbar“ mit Befehlen und Befund-Tabelle.
- [Image-Builder](docs/IMAGE.md): Wiederholungsdienst, Prüfbefehle, neue Zeile in der Fehlersuche.
- [Handbuch](docs/HANDBUCH.md) und [Anleitung](docs/anleitung/de/README.md): Login-Hinweis, neuer Screenshot
  `docs/screenshots/anmeldung-erster-login.png`.

**Technik / Tests**
- `tests/test_firstboot_web.py` (14 Tests): Build-Werkzeuge, armhf-Pakete, kein Terminal-Hänger (mit echtem Terminal
  über `script`), `svc_own` unter `set -e`, Start-Timeout, Hardwarefehler beim Start, Wiederholungsdienst (anlegen,
  zählen, nach 5 Versuchen aufhören, nach Erfolg entfernen), eingebettetes Skript im Image-Builder aktuell,
  `factory_login` bis zur Passwortänderung.
- Probelauf der kompletten Ersteinrichtung in einem systemd-Container **ohne empfohlene Pakete** (wie DietPi) und mit
  Terminal an der Konsole: vorher Abbruch bei `spidev`, jetzt Dienst und Keep-Alive aktiv, Webinterface antwortet,
  Rechteprüfung „alles in Ordnung“. Der Fehlerpfad (Quelle nicht erreichbar) richtet den Wiederholungsdienst ein.
- `builder/lib/core/embedded.dart` neu erzeugt (Ersteinrichtungs-Skript im Image-Builder).

## [1.4.0] – 2026-12-03

### 🍓 Gateway Image-Builder und n8image für ARM64: Raspberry Pi 4/5, Snapdragon- und andere ARM-Notebooks

**Was neu ist**
- Den **N8 Gateway Image-Builder** und das Kommandozeilen-Werkzeug **n8image** gibt es für Linux und Windows jetzt auch für
  **ARM64**:

  | Datei | Für |
  |---|---|
  | `n8-gateway-imagebuilder_1.4.0-1_arm64.deb` | Raspberry Pi OS (64 Bit), Debian, Ubuntu auf ARM64 |
  | `n8-gateway-imagebuilder-1.4.0-1.aarch64.rpm` | Fedora, openSUSE auf ARM64 |
  | `n8-gateway-imagebuilder-1.4.0-1-aarch64.pkg.tar.zst` | Arch Linux ARM, Manjaro ARM |
  | `N8-Gateway-Image-Builder-Linux-arm64.tar.gz` | alle anderen ARM64-Distributionen |
  | `N8-Gateway-Image-Builder-Windows-arm64.zip` | Windows 11 auf ARM |
  | `n8image-Linux-arm64`, `n8image-Windows-arm64.exe` | Kommandozeile |

- Die **N8-Paketquelle** führt die ARM64-Pakete mit – apt, dnf und pacman nehmen die passende Architektur selbst.
  Anleitung: **[N8-Software → N8-Gateway](https://www.auf-der-nachtschicht.de/software/gateway)**.
- Die Release-Seite listet die ARM64-Dateien in einer eigenen Zeile.
- 32-Bit-Systeme (armhf) gibt es nicht – Flutter baut Desktop-Programme nur für 64 Bit.

**Technik**
- Workflow-Matrix um `ubuntu-22.04-arm` und `windows-11-arm` erweitert; Flutter kommt dort aus dem Git-Repository.
- `linux/packaging/build-packages.sh` nimmt die Architektur als 5. Wert (`amd64`/`arm64`), `nfpm.yaml` hat `arch: ${N8_ARCH}`.
- Prüfung im Workflow: Architektur des DEB-Pakets passt zur Matrix.

## [1.3.0] – 2026-12-03

### 📦 Image-Builder als DEB, RPM und Arch-Paket · Paketquelle · hochauflösende Icons für GNOME und KDE

**Was neu ist**
- Den **N8 Gateway Image-Builder** gibt es für Linux jetzt zusätzlich als Paket **`n8-gateway-imagebuilder`**:

  | Paket | Für |
  |---|---|
  | `n8-gateway-imagebuilder_1.3.0-1_amd64.deb` | Debian 12+, Ubuntu 22.04+, Linux Mint 21+ |
  | `n8-gateway-imagebuilder-1.3.0-1.x86_64.rpm` | Fedora, openSUSE |
  | `n8-gateway-imagebuilder-1.3.0-1-x86_64.pkg.tar.zst` | Arch, CachyOS, Manjaro |
  | `N8-Gateway-Image-Builder-Linux-x64.tar.gz` | alle anderen, wie bisher |

- Das Paket enthält die grafische App **und** das Kommandozeilen-Werkzeug: `/usr/bin/n8-gateway-imagebuilder` und `/usr/bin/n8image`.
- Die Pakete liegen auch in der **signierten Paketquelle der N8schicht** (`https://dhartmann1979.github.io/adn-frn-server`, apt, dnf/zypper, pacman) –
  zusammen mit dem N8-Client und dem Hotspot-Image-Builder. Anleitung je Distribution mit Bildern:
  **[N8-Software → N8-Gateway](https://www.auf-der-nachtschicht.de/software/gateway)**.

**🖼️ Hochauflösende Icons für GNOME und KDE**
- Neues Icon-Set im hicolor-Schema: PNG in **16 bis 512 px**, jeweils auch in doppelter Auflösung (`@2`) für HiDPI.
- Die App meldet sich mit der Kennung `de.n8schicht.n8_image_builder` (Startmenü-Datei, `StartupWMClass`, Fenster-Icon) –
  **Dock, Taskleiste, Alt+Tab und die KDE-Fensterleiste zeigen damit beim Ausführen das N8-Logo**, unter X11 und Wayland.
  Ohne installiertes Icon-Thema setzt die App das Fenster-Icon aus ihren eigenen Dateien.
- `menue-eintrag.sh` aus dem tar.gz legt das Icon-Set für den eigenen Benutzer an, verlinkt `~/.local/bin/n8-gateway-imagebuilder`,
  frischt die Caches auf und entfernt den alten Eintrag `N8-Gateway-Image-Builder.desktop`. `./menue-eintrag.sh --entfernen` räumt alles weg.

**Technik**
- Pakete mit nFPM 2.43 (`builder/linux/packaging/nfpm.yaml`, `build-packages.sh`), Icon-Set mit `builder/tool/linux_icons.py`.
- Der Linux-Build läuft auf **Ubuntu 22.04** (glibc 2.35), damit der Image-Builder auch auf Debian 12 und Mint 21 startet.
- Die Release-Seite listet DEB, RPM und Arch-Paket mit Link auf die Anleitung im Portal.

## [1.2.0] – 2026-12-02

### 🆘 Notzugang vom Portal

**Was neu ist**
- N8 Gateway nimmt den **Notzugang des N8-Portals** an: einen Admin-Zugang für den Notfall, wenn die eigenen Konten kaputt, vergessen
  oder gesperrt sind. Festgelegt wird er im Portal (adn-frn-server ab 2.71: 🔐 Admin → 👥 Benutzer & Zugang → 🆘 Notzugang).
- Er kommt mit dem **Portal-Feed** – verschlüsselt und signiert mit dem Sync-Schlüssel, nur aus einer gültigen Anfrage des Portals,
  **nur als scrypt-Hash**, nie als Passwort. Jeder Stand trägt eine Revision; nur eine neuere wird übernommen, ein alter Stand hebt
  keinen Widerruf auf. Unvernünftige scrypt-Werte werden abgelehnt.
- **Anmelden** im normalen Anmeldefenster: Scheitert die normale Anmeldung und passen Name und Passwort zum Notzugang, entsteht beim
  ersten Gebrauch ein Superadmin-Konto mit seinem Namen (Anzeigename „🆘 Notzugang“, ohne nutzbares eigenes Passwort). Wo das Superadmin-Passwort verlangt wird, gilt das Passwort des Notzugangs.
- **5 falsche Passwörter in 15 Minuten** sperren den Notzugang 15 Minuten.
- **Widerruf im Portal** löscht das angelegte Konto samt Sitzungen, sobald der neue Stand ankommt.
- Jede Anmeldung und jede Sperre meldet N8 Gateway mit der nächsten Zusammenfassung (mit Push sofort) ans Portal – dort Protokoll und
  🔔 Sicherheits-Mail an die Admins. Die Rückmeldung erscheint nie öffentlich.

**Neuer Punkt im Adminbereich: 👥 Benutzer & Zugang → 🆘 Notzugang**
- Zeigt, ob ein Notzugang da ist (Konto, wer ihn wann festgelegt hat, wann er ankam), ob er gerade gesperrt ist, und die letzten
  Ereignisse. **„Notzugang vom Portal auf diesem System annehmen“** (Standard: an) lehnt ihn ab; ein angelegtes Konto wird dann gelöscht.

**Technik**
- Neu: `n8gateway/web/n8_emergency.py` und `web/static/n8-emergency.js` (**N8 Notzugang 1.0**, in allen N8-Repositorys gleich); Zustand unter `n8.emergency` in der Datenbank;
  API `GET/POST /api/admin/emergency`.
- Tests: `tests/test_emergency.py`. Doku: [docs/NOTZUGANG.md](docs/NOTZUGANG.md).

## [1.1.0] – 2026-12-02

### 🔒 Sicherheit verbessert · 🧹 wöchentliche Datenbank-Pflege

- **🧹 Datenbank einmal pro Woche pflegen** (N8 DB-Wartung 1.1, neu in diesem System): Prüfen, Verkleinern (`VACUUM` beim ersten Mal,
  danach `incremental_vacuum`), `ANALYZE`/`PRAGMA optimize`, `-wal` leeren – in der Nacht von Samstag auf Sonntag um 04:00, verpasst
  spätestens nach 8 Tagen. Ergebnis in `dbmaint.json` im Datenordner und im Dienstprotokoll.
- **N8 Guard 1.1:** Auch Anfragen ohne Längenangabe (`Transfer-Encoding: chunked`) werden beim Eintreffen gezählt und über der
  Grenze mit `413` abgewiesen – sie können den Speicher nicht mehr füllen.
- **N8 Admin-Kit angeglichen:** `scripts/n8-admin.sh` und `n8_admin.py` sind wieder in allen N8-Systemen gleich. Die Root-Helfer
  (Keep-Alive, Absturz-Wächter, Rechte) fassen den Datenordner nur noch mit den Rechten des Dienstes an und folgen keinem Symlink (aus
  N8 Gateway 0.10.1). Dazu (Keep-Alive fragt
  Ports nur beim Kernel ab, harmlose Journal-Zeilen werden im Absturzbericht nur gezählt, längere Zeit für „Berechtigungen korrigieren“,
  Demo-Absturzprotokolle).
- Doku: *Sicherheit* um „Verbindungen zwischen den N8-Systemen“ (mit Übersichtsbild) und „Datenbank-Pflege einmal pro Woche“ ergänzt.
- Tests: `tests/test_n8_hardening.py` (DB-Pflege), `tests/test_n8_guard.py` (Anfragen ohne Längenangabe).
- **Master/Backup-Erkennung:** Die Angabe, welcher FRN-Server Master und welcher Backup ist, wird nur noch über HTTPS mit
  Zertifikatsprüfung geglaubt; unverschlüsseltes `http://` nur, wenn der Server im Heimnetz oder auf demselben Rechner steht. Eine
  Umleitung von https auf http zählt als „kein Dashboard“.
- Die Datenbank wird über die bestehende Verbindung gepflegt – auch verschlüsselt mit N8 DB-Crypt.

## [1.0.0] – 2026-12-02

### 🎉 Erste Hauptversion · 💾 Neuer Image-Builder mit Schaltplänen für jede Platine · 🎛️ 3 neue Platinen mit eingebautem Analog-Ton · 🎚️ Audio-Mischpult

![N8 Gateway Image-Builder – Verdrahtung](docs/screenshots/image-builder/3-verdrahtung.png)

**N8 Gateway 1.0.0** ist die erste Hauptversion: alles, was ein Crosslink-/FRN-Gateway mit SA818 braucht, komplett im
Webinterface – und ein **Image-Builder**, der jetzt nicht nur das SD-Karten-Image baut, sondern auch zeigt, **wie alles
verdrahtet wird**. Dazu kommen drei weitere Platinen, an die das SA818 **ohne Soundkarte** direkt angeschlossen wird.

#### 💾 Image-Builder 1.0.0 – hübscher, professioneller, mit Verdrahtung

**🔌 Neuer Schritt „Verdrahtung“ – Schaltpläne für jede Platine**
- Für die gewählte Platine zeichnet der Builder **fünf Pläne** im N8schicht-Design: links die Platine, rechts das Gerät,
  dazwischen farbige Leitungen mit Pfeil in Signalrichtung und den nötigen Bauteilen auf der Leitung.
  - 📡 **Funkmodul SA818:** UART über Kreuz (TX → RXD, RX ← TXD), PTT, Squelch (SQ), PD an 3,3 V, VBAT an 5 V, Masse,
    Antenne (mit Warnung) und H/L für die Sendeleistung – nach dem SA818-Datenblatt (18 Anschlüsse).
  - 🎚️ **Ton:** AF_OUT → Eingang der Platine (1 µF, Teiler 10 kΩ/1 kΩ), Ausgang der Platine → MIC_IN (1 µF, 10-kΩ-Trimmer),
    Masse – je nach Platine an Audio-Leiste, Header, Klinke oder USB-Soundkarte.
  - ▭ **Display I2C** (OLED, Zeichen-LCD) und 🖥️ **Display SPI** (TFT/OLED mit DC, RST, Hintergrundlicht).
  - ▦ **Stiftleiste:** ganze Leiste farbig nach Verwendung (UART, PTT, Squelch, I2C, SPI, DC/RST, Ton, Spannung, Masse),
    bei Codec-Platinen zusätzlich die Audio-Leiste (z. B. 13-Pin-Leiste des Orange Pi Zero), beim ROCK Pi S beide Header.
- Unter jedem Plan: **Verbindungstabelle**, **„Gut zu wissen“** (z. B. PTT und SQ sind beim SA818 low-aktiv) und eine
  **Einkaufsliste**.
- **Als Bild speichern** legt den Plan als PNG in den Ausgabeordner (`N8-Verdrahtung_<platine>_<reiter>.png`) – zum
  Ausdrucken für die Werkbank. **Als Text kopieren** / **Alle Pläne als Text** für Foren und Notizen.
- Neu auf der Kommandozeile: **`n8image wiring --board ID [--lang en]`** gibt alle Pläne als Tabelle aus.

**🖼️ Neues Design**
- **Platinen-Galerie** mit Herstellern, Bild, Chip und **Ton-Plakette** (🟢 Analog-Codec / Klinke ein + aus, 🟠 Analog aus +
  USB-Mikro, 🔵 USB-Soundkarte), Hover-Effekt und Filter **„Analoger Ton eingebaut“**.
- **Steckbrief** der Platine: Modell, DietPi-Image, SA818-Schnittstelle, WLAN, Ton, „an Hardware geprüft / ungeprüft“,
  die vier wichtigsten Pins und der Knopf **„Komplette Verdrahtung ansehen“**.
- Seitenleiste als Zeitleiste mit Untertitel des aktuellen Schritts, **Fortschrittsbalken** unten, gewählte Platine als
  Chip oben rechts (Klick führt zurück zur Auswahl), weiche Übergänge zwischen den Seiten.
- Willkommensseite mit Übersicht aller Platinen, Zusammenfassung vor dem Bauen mit Ton-Anschluss.
- Jetzt **8 Schritte**: Willkommen · Platine · **Verdrahtung** · Netzwerk · System · Image bauen · SD-Karte · Erster Start.
- Version des Builders = Version des Gateways (**1.0.0**).

**🎛️ Neue Platinen mit eingebautem analogem Ton** (offizielle DietPi-Images, im Probebau gebaut und geprüft)

| Platine | DietPi-Image | SA818 | Ton |
|---|---|---|---|
| **NanoPi NEO** (H3) | `NanoPiNEO-ARMv7` | UART1 Pin 8/10, `/dev/ttyS1` | Codec, 4-polige Audio-Leiste |
| **NanoPi NEO2 / NEO2 Black** (H5) | `NanoPiNEO2-ARMv8` / `NanoPiNEO2Black-ARMv8` | UART1 Pin 8/10, `/dev/ttyS1` | Codec, 4-polige Audio-Leiste (anders belegt als NEO) |
| **Radxa ROCK Pi S** (RK3308) | `ROCKPiS-ARMv8` | UART3 Header 2 Pin 39/40, `/dev/ttyS3` | Codec, Header 2 (LINEOUT_L Pin 52, MICP1 Pin 50) |

- Alle Platinen haben jetzt Ton-Angaben im Katalog (`audio`): Orange Pi Zero und die drei neuen über den **Codec**, das
  Tinker Board über die **3,5-mm-Headset-Buchse**, Orange Pi Zero 2/3 mit **Line-Out + USB-Mikro**, Raspberry Pi mit
  **USB-Soundkarte (CM108)**.
- Für jede Platine Vorschläge für **Display-DC/RST** (z. B. Raspberry Pi GPIO24/25 wie im Gateway, Orange Pi Zero PA2/PA3).
- Der Katalog `image/boards.json` (Schema 2) enthält dazu die **SA818-Belegung** (NiceRF-Datenblatt V3.0).

#### 📟 Gateway: die neuen Platinen erkennen und einrichten
- Der Installer und das Gateway erkennen **NanoPi NEO**, **NanoPi NEO2 / NEO2 Black** und **ROCK Pi S** am Device-Tree-Modell
  (`nanopi-neo`, `nanopi-neo2`, `rockpi-s`) – Python (`radio/control.py: board_key`) und `install.sh` nach denselben Regeln.
- Schnittstellen: NanoPi NEO/NEO2 mit den Overlays `uart1 i2c0 spi-spidev` (SPI0), ROCK Pi S mit `uart3` und einem
  **eigenen User-Overlay** für I2C1 und SPI2 (`/boot/overlay-user/n8-rk3308-i2c1-spi2.dtbo`, wird beim ersten Start mit
  `dtc` übersetzt – DietPi bringt für den RK3308 nur UART-Overlays mit).
- Pin-Tabellen mit Leitungsnummern unter ⚙️ Admin und **Vorbelegung** (Knopf „Belegung übernehmen“, Installer): PTT,
  Squelch (SA818 direkt → invertiert), SA818-Schnittstelle, I2C-/SPI-Port und Display-DC/RST. Beim ROCK Pi S liegen PTT
  und Squelch auf `gpiochip2`, DC/RST auf `gpiochip0`.

#### 🎚️ Audio-Seite als Mischpult: Kanalzüge mit Fader, REC- und MUTE-Knopf, flüssige VU-Meter

![Mischpult](docs/screenshots/admin-audio-mischpult.png)

Die Seite **⚙️ Admin → 📡 Betrieb → 🔊 Audio** sieht jetzt aus wie ein echtes Mischpult.

**🎚️ Hauptpult – vier Kanalzüge und MASTER**
- **🎙️ Vom Funkgerät:** Fader für den Aufnahme-Regler der Karte (Codec: ADC Gain, CM108: Mic). Darunter **REC** für den
  Aufnahme-Schalter der Karte, beim Codec ist das *Mic1*, bei der CM108 *Mic*. Oben die Kanalwahl **L · MIX · R** und
  🔍 *Kanal erkennen*, daneben VU-Meter für L und R mit der VOX-Schwelle als pinke Linie.
- **📡 Funk → FRN** und **📻 FRN → Funk** sind digitale Fader von −20 bis +20 dB. Darunter liegen **MUTE** und **0 dB**,
  ein Doppelklick auf den Fader setzt ebenfalls 0 dB. Jeder Zug hat ein VU-Meter nach bzw. vor dem Regler.
- **🔈 Zum Funkgerät:** Fader für den Wiedergabe-Regler der Karte (Codec: Line Out, CM108: Speaker). **MUTE** schaltet den
  Wiedergabe-Schalter der Karte, dazu kommt ein VU-Meter für den Ausgang.
- **MASTER:** große VU-Meter für IN L, IN R und OUT mit dB-Skala, Zahlenwerten und Spitze, dazu die LEDs SQL, PTT, KARTE
  und CLIP.
- **REC** leuchtet rot, **MUTE** gelb, **CLIP** zeigt eine Übersteuerung 2 s lang an. Unten am Zug steht der Name auf
  einem hellen Streifen wie auf Klebeband.

**🎛️ Kanalzüge der Karte**
- Alle Regler der gewählten Karte erscheinen als Kanalzüge. Ein Regler mit Aufnahme- und Wiedergabe-Lautstärke bekommt
  zwei Fader, **REC** und **MON** (Mithören).
- Aus dem Aufnahme-Schalter wird **REC**, aus dem Wiedergabe-Schalter **MUTE**, reine Schalter werden **AN/AUS**.
  Auswahlfelder wie *Line Out Source* stehen oben im Zug.
- Derselbe Regler bleibt in allen Zügen gleich: Zieht man im Hauptpult, wandert der Fader in den Kanalzügen mit.

**📈 VU-Meter flüssig**
- Neue Verbindung **`/ws/sound`** (nur angemeldet und nur von der eigenen Seite): 25 Pegel je Sekunde für Ein- und Ausgang (RMS und Spitze), L/R sowie
  die Werte nach den digitalen Reglern. Bei jedem dritten Wert kommen Spektrum, SQL/PTT, Kanal, Stumm-Zustand und Hotplug
  dazu.
- Der Browser zeichnet die Meter mit jeder Bildschirmaktualisierung: schnell hoch, 24 dB/s zurück, Spitze hält 1,5 s.
  Die Segmente sind grün bis −18 dBFS, gelb bis −6, darüber rot.
- Ohne WebSocket, etwa hinter einem alten Proxy, fragt die Seite wie bisher alle 120 ms ab und versucht es alle 5 s neu.

**🔇 Stumm**
- Neu: `radio.rx_mute` (Funk → FRN) und `radio.tx_mute` (FRN → Funk) wirken sofort.
- Squelch, Durchgang und PTT laufen weiter, nur der Ton ist still. So lässt sich ein Weg kurz abhören oder sperren, ohne
  dass sich am Routing etwas ändert.

**🧩 Technik**
- `mixer.capture_switch()` findet den REC-Schalter der Karte; `GET /api/admin/sound/mixer` liefert ihn als
  `capture_switch`.
- `POST /api/admin/sound` mit `"quiet": true` schreibt beim Ziehen der Fader keine Meldung ins Ereignisprotokoll.
- Die Pegelbalken und Schnellregler aus 0.8.0 sind im Mischpult aufgegangen. Die digitalen Pegel stehen nicht mehr unter
  *VOX*, sondern als Fader im Pult.
- Fehler behoben: Das Eingabefeld für die Testton-Frequenz hatte dieselbe ID wie die Spitzenfrequenz im Spektrum, deshalb
  ging der Testton immer mit 1000 Hz raus. Jetzt gilt der eingegebene Wert.
- Tests: `tests/test_sound.py` hat jetzt 30 Prüfungen. Neu sind REC-Schalter, Stumm in beide Richtungen, leises Speichern,
  `/ws/sound` (Anmeldung, Takt, L/R, Abgriff wird wieder entfernt) und der Aufbau des Pults.

**📖 Doku**
- Handbuch (🔊 Audio, mit Tabelle der Kanalzüge), Anleitung Schritt 11 in 9 Sprachen, Fehlersuche, Technik und README
  sind ergänzt.
- Neue Screenshots: Mischpult, Kanalzug, MASTER und Kanalzüge der Karte.

#### 🧪 Tests
- Neu `builder/test/wiring_test.dart`: für **jede Platine** SA818 komplett und über Kreuz, Ton (Empfang + Senden + Masse),
  beide Display-Arten vollständig, kein Pin doppelt belegt; SA818-Datenblatt (18 Anschlüsse).
- `builder/test/wizard_test.dart` klickt den Assistenten mit dem neuen Schritt durch (Reiter Ton, Stiftleiste).
- Neu `tests/test_boards.py`: Erkennung aus dem Modell-String in Python **und** `install.sh` gleich, jede Platine des
  Builders ist im Gateway bekannt, PTT/Squelch der Vorbelegung passen zum Builder-Katalog.
- Probebau (CI) baut jetzt auch NanoPi NEO, NanoPi NEO2 Black und ROCK Pi S aus echten DietPi-Images und zeigt bei einem
  fehlenden Overlay die vorhandenen an.

#### 📖 Doku
- [docs/IMAGE.md](docs/IMAGE.md): neuer Schritt Verdrahtung, Tabelle aller Platinen mit Ton, „Verdrahtung je Platine“,
  `n8image wiring`, Screenshot-Werkzeug `builder/tool/screenshots.sh`; alle Screenshots des Builders neu.
- [README](README.md), [Handbuch](docs/HANDBUCH.md), [Installation](docs/INSTALLATION.md) und die Anleitung in 9 Sprachen
  um die neuen Platinen und die Verdrahtung ergänzt.

> ℹ️ Die Belegungen der neuen Platinen stammen aus den Unterlagen der Hersteller (FriendlyELEC, Radxa) und sind an echter
> Hardware noch ungeprüft – der Builder weist darauf hin. Rückmeldungen gerne als Issue.

## [0.10.1] – 2026-12-02

### 🛡️ Sicherheits- und Fehlerprüfung · 🔐 Verbindungen zwischen den N8-Systemen durchgehend verschlüsselt

Das ganze Gateway wurde durchgesehen: Webinterface, API, Installer, Update, Keep-Alive, Absturz-Wächter und die Verbindungen zu den
anderen N8-Systemen. Gefundenes ist behoben, dazu zwei neue Testdateien. Nichts einzustellen – einfach aktualisieren.

**🛡️ Root-Helfer fassen den Datenordner nur noch mit den Rechten des Dienstes an**
- Keep-Alive (läuft jede Minute als root), Absturz-Wächter (`crash-hook`), `update.sh` und `install.sh --fix-perms` schreiben, kürzen,
  löschen und ändern Rechte in `/opt/n8gateway/data` jetzt nur noch als Dienstbenutzer `n8gateway` (`setpriv`, ohne PAM) und folgen dort
  keinem Symlink mehr; Eigentümer werden nur noch mit `chown -h` gesetzt. Der Absturz-Wächter öffnet seine Dateien relativ zum Ordner und
  mit `O_NOFOLLOW`. So kann auch ein übernommener Dienst über den Datenordner keine Systemdatei verändern.
- Der interne Zustand des Keep-Alive (Zähler, Neustarts) liegt jetzt bei root unter `/var/lib/n8-admin/n8gateway/` statt im Datenordner;
  der alte Stand wird einmal übernommen.
- Neue Prüfung `tests/test_admin_symlinks.py` (legt als root einen Testbenutzer an und spielt das mit Links im Datenordner durch).

**👥 Anmeldung & Benutzer**
- Mit dem **Standard-Login** `n8schicht / n8schicht` lässt sich nur noch das **eigene** Passwort ändern – andere Konten weder ändern noch löschen.
- Bekommt ein **anderer Benutzer** ein neues Passwort, sind seine bisherigen Anmeldungen sofort beendet (steht im 📜 Protokoll).
- Live-Verbindung (`/ws`) und Mithören (`/ws/audio`) prüfen den `Origin` des Browsers: angemeldete Daten und Mithören gibt es nur für die
  eigene Seite, eine fremde Seite bekommt höchstens die öffentliche Sicht.

**✅ Einstellungen werden auch beim normalen Speichern und beim Import geprüft**
- Web-Adresse nur als IP-Adresse, Ports 1–65535, Update-Quelle nur `besitzer/repository` mit gültigem Branch, Links im Link-Menü nur
  `http(s)://` (keine `javascript:`-Links), Zahlen ohne `NaN`/`∞` (sonst stürzten Pegel und Filter ab), Listen/Objekte mit richtigem Typ,
  Texte höchstens 4000 Zeichen. Eine falsche Web-Adresse konnte bisher verhindern, dass der Dienst wieder startet.
- Zu große Zahlen (z. B. `1e400`) führen nicht mehr zu einem Serverfehler.

**🔐 Verbindungen zwischen den N8-Systemen**
- **News-Ticker:** das Portal wird nur noch über `https://` gefragt (http nur auf demselben Rechner).
- **Impressum & Datenschutz** und **Ticker:** Umleitungen von `https://` auf `http://` werden abgelehnt, Zertifikat immer geprüft.
- **Logos der verbundenen Server:** nur noch über `https://`, kein Rückfall auf `http://`, keine Umleitung auf `http://`.
- **⚡ Push ans Portal:** ins Internet nur über `https://`; `http://` nur noch zu einem Portal im eigenen LAN (der Inhalt ist dort
  weiterhin mit dem Sync-Schlüssel verschlüsselt).
- Übersicht aller Verbindungen und ihres Schutzes neu in [docs/SICHERHEIT.md](docs/SICHERHEIT.md#-verbindungen-zwischen-den-n8-systemen).

**📖 Doku**
- [SICHERHEIT.md](docs/SICHERHEIT.md): neue Abschnitte Sitzungen & Protokoll, Live-Verbindung nur von der eigenen Seite, geprüfte
  Einstellungen, Verbindungen zwischen den N8-Systemen, Root-Helfer und Datenordner – mit neuen Screenshots
  (Benutzer, Sitzungen, Protokoll, Keep-Alive, Berechtigungen).
- [HANDBUCH.md](docs/HANDBUCH.md): neuer Abschnitt 🛡️ Sicherheit. Anleitung (DE/EN): Hinweis zu Standard-Login und Sitzungen.
- `node tests/screenshots.js security` erzeugt die Screenshots der Sicherheits-Seiten.

## [0.10.0] – 2026-12-01

### 📰 News-Ticker des Portals · ⚖️ Impressum & Datenschutz vom Portal übernehmen · ⚡ Widget im Portal live per Push

**📰 News-Ticker unter der Kopfzeile (N8 Kit 1.7.0)**
- Unter der Kopfzeile läuft eine schmale Leiste über die ganze Breite mit den **neuesten Schlagzeilen des N8-Portals** – wie im Live-Dashboard
  des adn-frn-server. Angeheftete zuerst, wichtige in Orange, mit Symbol und Datum; ein Klick öffnet die News, „Alle News →“ die Übersicht.
- Läuft langsam, hält unter der Maus und mit Tastaturfokus an, steht bei „Bewegung reduzieren“ still. Auf dem Handy kompakt (nur Symbol + Titel).
- **Ohne Anfrage aus dem Browser beim Portal:** N8 Gateway holt die Schlagzeilen selbst und reicht sie unter `GET /api/n8/ticker` weiter –
  höchstens alle 2 Minuten für alle Besucher zusammen, bedingt mit `If-None-Match` (ohne Änderung 304), bereinigt (nur bekannte Felder,
  nur http/https-Links, höchstens 15). Fällt das Portal aus, bleibt die letzte Liste bis zu einer Stunde stehen. Passt zur
  Content-Security-Policy (`connect-src 'self'`) und schickt keine Besucherdaten an Dritte.
- Die Leiste verschwindet, wenn das Portal den Ticker abschaltet oder keine News hat.
- Neuer gemeinsamer Baustein **N8 Ticker 1.0** (`n8gateway/web/n8_ticker.py`, nur Standardbibliothek); `n8-kit.js` auf **N8 Kit 1.7.0**
  (`N8Kit.ticker`, Vorgabe für die Kopfzeile jetzt `.n8-topbar, .topbar`), Ticker-Stil in `n8-kit.css`.

**⚖️ Impressum & Datenschutz vom Portal übernehmen (N8 Legal 1.1)**
- **Standard: vom N8-Portal übernehmen** (`https://www.auf-der-nachtschicht.de`) – die Angaben werden nur noch am Portal gepflegt und
  sind in allen N8-Systemen gleich. Abschaltbar mit **✏️ Eigene Angaben** unter 🎨 Darstellung → ⚖️ Impressum & Datenschutz → 🔗 Quelle der Angaben.
- **Stündlicher Abgleich** (erster nach 1,5–5,5 Minuten) und **🔄 Jetzt abgleichen**: bedingter Abruf mit `ETag`/`If-None-Match` – hat
  sich am Portal nichts geändert, antwortet es mit **304, nichts wird übertragen**. Prüfsumme SHA-256, nur `https://`, höchstens 512 KB.
- Übernommene Angaben sind im Adminpanel nur zum Ansehen (🔒) mit Herkunft, Änderungs- und Prüfzeit; die Datenschutzerklärung entsteht
  weiter aus den Funktionen von N8 Gateway.
- Wer eigene, bestätigte Angaben hat, die vom Portal abweichen, behält sie beim ersten Abgleich automatisch („Eigene Angaben“).
- Neu: `GET /api/legal/export` (mit ETag, 304) – jedes N8-System kann selbst Quelle sein; `POST /api/admin/legal/source`,
  `POST /api/admin/legal/sync`. Zustand als `n8.legal.sync` in der SQLite-Datenbank (meta).
- `n8_legal.py` und `n8-legal.js` auf **N8 Legal 1.1.0** (gleich wie im adn-frn-server 2.65.0).

**⚡ Widget im Portal live per Push**
- N8 Gateway meldet sich **selbst beim Portal**, sobald sich etwas ändert – das Widget auf der Portal-Seite ist damit **ohne Verzögerung live**.
  Nur bei echter Änderung (Fingerabdruck ohne Zeit), höchstens 1× je Sekunde, sonst alle 5 Minuten ein Lebenszeichen; das Portal fragt
  dann nur noch alle 15 Minuten. Deutlich **weniger Verkehr** als das bisherige Abfragen alle 30 Sekunden.
- Ziel und Takt kommen verschlüsselt mit jeder Anfrage des Portals (`data.push`, geprüft: http/https-Adresse auf `/api/n8/feed/push`,
  Widget-Nummer, Takt 1–60 s / 30–3600 s). Der Push ist N8PF1-verschlüsselt mit dem Sync-Schlüssel; kein Push vor der ersten Anfrage
  und keiner mehr 30 Minuten nach der letzten. Bei Fehlern wartet N8 Gateway länger (5 s bis 5 min), bei 403/404/410 bis zur nächsten Anfrage.
- Der kleine Push-Thread startet erst, wenn ein Portal fragt. Die Zahlen von heute kommen dafür höchstens alle 10 s aus der Datenbank.
- `n8gateway/n8feed.py` gleich wie im adn-frn-server 2.66.0 (`Pusher`, `push_target_from`).
- **Nur im lokalen Netz:** Das Portal nimmt den Push eines Gateways nur von LAN-Adressen an – wie beim Abruf.

**🧪 Tests**
- `tests/test_n8_ticker.py` (seltener, bedingter, bereinigter Abruf, Ausfall, Adresswechsel), `tests/test_legal.py` (Übernahme vom
  Portal, 304 ohne Übertragung, nur ansehen, eigene Angaben, Export mit ETag, Ticker über den eigenen Server),
  `tests/test_portal_feed.py` (Push nur bei Änderung, Lebenszeichen, verschlüsselt, Widget-Nummer).
- Doku: [docs/HANDBUCH.md](docs/HANDBUCH.md) (Push, Ticker) und [docs/IMPRESSUM-DATENSCHUTZ.md](docs/IMPRESSUM-DATENSCHUTZ.md) mit neuen Screenshots (erfundene Demo-Daten).

## [0.9.0] – 2026-12-01

### 🖥️ Displays von 0,91″ bis 10,1″ – I2C-Zeichen-LCD 16×2/20×4, mehr OLED/TFT, HDMI/DSI/SPI-Framebuffer, Vorlagen und Beispielbilder

![Alle Displays](docs/screenshots/display-uebersicht.png)

Die Kategorie **⚙️ Admin → 🖥️ Display** kann jetzt (fast) alles, was man an ein Gateway hängen möchte – vom kleinen
2-Zeilen-Textdisplay bis zum 10,1″-HDMI-Monitor. Alles im N8schicht-Design, alles im Webinterface eingestellt, mit
Beispielbild für jede Größe. Neue Anleitung: **[Displays von 0,91″ bis 10,1″](docs/DISPLAY.md)**.

**🔤 Neu: Zeichen-LCD mit I2C-Adapter (HD44780 + PCF8574, „1602“/„2004“)**
- 8×2, **16×2**, 20×2, 16×4, **20×4**, 40×2 und 16×1 Zeichen. Eigener Treiber ohne Zusatzpaket: 4-Bit-Betrieb direkt über
  `/dev/i2c-N`, es werden **nur die geänderten Zeichen** übertragen (schont den I2C-Bus), höchstens 4 Aktualisierungen/s.
- Inhalt in festen Zeilen: in Ruhe **Rufzeichen · QRV** und abwechselnd **Frequenz + Uhr** bzw. **FRN-Raum / zuletzt
  gehört**; beim Durchgang **↓ (Funk → FRN) oder ↑ (FRN → Funk) mit Rufzeichen und Sprechzeit** und ein **Pegelbalken**
  aus eigenen Zeichen (5 Stufen je Zeichen). 4-zeilig zusätzlich Titel mit R/T/N-Anzeige und Name · Ort.
- Umlaute und ° aus dem Zeichen-ROM, Frequenz wird für schmale Displays sinnvoll gekürzt („PMR K1 · 446.00625 MHz“ →
  „K1 446.00625“ → „446.00625“).
- Hintergrundlicht über den Adapter, normale oder umgekehrte Logik; *Hintergrundlicht aus nach … s Ruhe*.
- **🔎 Suchen** findet jetzt auch PCF8574-/PCF8574A-Adressen (0x20–0x27, 0x38–0x3F) und sagt, ob OLED oder Zeichen-LCD.
- Vorschau, Live-Ansicht und Beispielbilder zeigen ein **naturgetreues Bild des Moduls** (5×8-Punktmatrix mit
  unbeleuchteten Punkten) in der gewählten **Modulfarbe**: N8schicht (Nachtblau/Cyan), Blau, Gelbgrün, Schwarz,
  Bernstein, Rot.
- Der Anschlussplan auf der Hardware-Seite warnt vor dem **5-V-Pegel** der Adapter-Pull-ups an den 3,3-V-GPIOs.

| 16×2 | 20×4 |
|---|---|
| ![LCD 16×2](docs/screenshots/display-lcd1602.png) | ![LCD 20×4](docs/screenshots/display-lcd2004-gruen.png) |

**🖥️ Neu: große Displays über den Framebuffer – HDMI, DSI und SPI mit Kerneltreiber**
- Treiber **Framebuffer `/dev/fbN`**: 5″/7″/10,1″-HDMI-Displays, das offizielle 7″-Raspberry-Pi-Display (DSI) und
  SPI-Panels, die der Kernel selbst kennt (z. B. 4″ ST7796 über `mipi-dbi-spi`/fbtft). 320×240 bis 1920×1080.
- 16 Bit (RGB565), 24 und 32 Bit, Zeilenlänge aus `/sys/class/graphics`, Drehen 90/180/270° in N8 Gateway,
  Helligkeit über `/sys/class/backlight`, Ausschalten über `blank`.
- **🔎 Erkennen** listet alle Framebuffer mit Name, Auflösung und Farbtiefe und übernimmt den passenden.
- Installer: Dienstbenutzer zusätzlich in der Gruppe **`video`**.

**📐 Neu: große Aufteilung ab 480×320**
- Kopfzeile mit N8-Kachel, Uhr und RX/TX/NET, eine **große Sprecherkarte** (Richtung, Rufzeichen, Name · Ort, Sprechzeit,
  Pegel und Verlauf) und daneben – hochkant darunter – **„Zuletzt gehört“** mit den letzten Rufzeichen, Richtung und
  Zeit. Fußzeile mit Kanal/Frequenz, Raum, RSSI und (wenn gewünscht) IP-Adresse. Alle Farbstile und Aufteilungen.

![HDMI 1280×800](docs/screenshots/display-hdmi-1280x800.png)

**⚫🟦 Mehr OLED- und TFT-Treiber**
- Neu: **SSD1305**, **CH1115**, **SSD1325**, **SSD1362** (OLED), **PCD8544** (Nokia 5110), **ST7567**, **UC1701X**
  (einfarbige Grafik-LCDs). Weitere Größen: SSD1306 64×32, SH1106 128×32/128×128, SH1107 80×128, SSD1322 256×48/256×32/
  128×64, SSD1351 96×96, ST7789 **320×170** (1,9″).
- **ST7789 mit Versatz** (luma kann das selbst nicht): 1,14″ 240×135, 1,69″ 280×240 und 1,9″ 320×170 sitzen jetzt richtig.
- **ILI9486 quer (480×320)** funktioniert: luma kann das Panel nur hochkant – N8 Gateway öffnet es hochkant und dreht um 90°.
- *Farben invertieren* schaltet beim ST7789 die Invertierung jetzt aus (luma schaltet sie immer ein) – für Panels ohne IPS.

**🧩 Neu: Vorlagen (Modell) – 34 Displays von 0,91″ bis 10,1″**
- Oben auf **🔌 Hardware**: eine Auswahl nach Gruppen (Zeichen-LCD · OLED · TFT · Große Displays). Eine Vorlage setzt
  Treiber, Anschluss, Größe, Versatz, BGR und Invertierung – Pins und Stil bleiben.
- Links daneben ein **Beispielbild** des gewählten Displays und der **Anschlussplan** passend zur Displayart.

**🖼️ Neu: Seite „Beispiele & Größen“**
- Alle Vorlagen mit dem eingestellten Farbstil und Beispieldaten, umschaltbar **Funk → FRN · FRN → Funk · Ruhe**;
  **Übernehmen** setzt die Vorlage mit einem Klick.
- **🎨 Stil & Optik**: Vorschau zusätzlich mit *Beispiel Funk* / *Beispiel FRN*; beim Zeichen-LCD nur die Einstellungen,
  die dort Sinn ergeben (Modulfarbe statt Farbstil/Schrift).

![Beispiele & Größen](docs/screenshots/admin-display-beispiele-oben.png)

**🐞 Behoben**
- SPI-TFTs **ohne Hintergrundlicht-Leitung** (Standard −1) brachen beim Start mit „int() argument … NoneType“ ab.
- Änderungen an *SPI-Takt*, *Hintergrundlicht-Leitung*, *Versatz*, *BGR* und *Invertieren* starteten das Display nicht
  neu (falsche Schlüsselnamen) – jetzt wirken sie sofort.

**📚 Doku**
- Neue Anleitung [docs/DISPLAY.md](docs/DISPLAY.md): Anschlusspläne (Zeichen-LCD, OLED, TFT, HDMI/DSI), Pegelwandler,
  Framebuffer-Overlays, **alle 34 Vorlagen mit Beispielbild** (Funk → FRN und Ruhe), Fehlersuche.
- Beispielbilder: `python3 tools/display_examples.py` (Bilder unter `docs/screenshots/display/`, Übersichtstafel),
  Screenshots der Display-Seiten: `node tests/screenshots.js display`.
- Handbuch, Anleitung (DE/EN), Technik und README ergänzt.

**🧪 Tests**
- `tests/test_display.py` (84 Tests): jede Vorlage rendert in jeder Szene, große Aufteilung in allen Stilen/Größen,
  Zeichen-LCD-Zeilen passen immer, Treiber gegen einen nachgebauten I2C-Bus (Startfolge, nur geänderte Zeichen,
  Hintergrundlicht), Framebuffer 16/32 Bit mit Zeilenlänge und Drehung, jede luma-Vorlage öffnet mit der richtigen Größe,
  ST7789-Versatz, API und Neustart bei Hardware-Änderungen.

*Nicht an echter Hardware geprüft: die Zeichen-LCD-Ansteuerung folgt dem HD44780-Datenblatt, Versatzwerte der TFT-Vorlagen
stammen aus Datenblättern und gängigen Beispielen. Rückmeldungen mit Modellbezeichnung gern als Issue.*

## [0.8.0] – 2026-12-01

### 🔍 Audio: automatische Erkennung, Aufnahme-Kanal, Schnellregler und Live-Spektrum – sauber auspegeln

![Spektrum](docs/screenshots/admin-audio-spektrum.png)

Ausbau der Seite **⚙️ Admin → 📡 Betrieb → 🔊 Audio** aus 0.7.0, damit das Auspegeln wirklich sauber geht.

**🔍 Automatische Hardware-Erkennung**
- Das Gateway sucht die **beste Karte fürs Funkgerät**: Sie muss aufnehmen und wiedergeben können. Die Reihenfolge ist
  CM108, dann Orange-Pi-Codec, dann andere USB-Karten. HDMI und der Kopfhörerausgang des Raspberry Pi werden nie gewählt.
- Steht noch „default“ oder fehlt die eingestellte Karte, zeigt die Seite den Vorschlag mit **✔ Diese Karte verwenden**.
  **🔍 Automatisch wählen** geht jederzeit.
- **🔌 Hotplug:** Ein- und Ausstecken wird alle 2 s erkannt. Es gibt eine Meldung im Ereignisprotokoll, und die Audio-Seite
  lädt ihre Liste neu. Ist die gewählte Karte wieder da und die Aufnahme abgerissen, öffnet das Gateway sie **von selbst
  neu**, ohne Neustart (höchstens alle 10 s).

**🎚️ Aufnahme-Kanal wählen und erkennen**
- Neu: **Mono-Mix**, **Links** oder **Rechts**. Wirkt sofort und wird gespeichert (`radio.capture_channel`).
- Hintergrund: Am Orange-Pi-Codec hängt das Funkgerät oft nur an einem Kanal. Der bisherige Mono-Mix kostete dann 6 dB
  und mischte das Rauschen des leeren Kanals dazu.
- **🔍 Kanal erkennen** hört 3 s zu, vergleicht links und rechts (10 dB Unterschied = ein Kanal) und stellt den Kanal mit
  dem Ton ein. Die Balken **L** und **R** unter dem Pegel zeigen beide Seiten live.

![Aufnahme-Kanal](docs/screenshots/admin-audio-kanal.png)

**🎚️ Schnellregler**
- Unter dem Pegel liegen **Aufnahme-** und **Wiedergabe-Lautstärke** der Karte in Betrieb (Codec: ADC Gain / Line Out,
  CM108: Mic / Speaker).
- Sie wirken schon beim Ziehen, zeigen dB an und werden gespeichert. So siehst du Regler und Pegel gleichzeitig.

**🎛️ Live-Spektrum mit Wasserfall**
- 64 Bänder von 0 bis 4 kHz, etwa achtmal pro Sekunde, mit Spitzenhaltung (1 s) und einem **Wasserfall** der letzten
  Sekunden.
- CTCSS/Brummen (< 300 Hz) und der Sprachbereich (300–3000 Hz) sind farbig hinterlegt.
- Die **Spitzenfrequenz** wird auf wenige Hz genau angezeigt (FFT mit Parabel-Interpolation), ideal mit einem Testton.

**🧩 Technik**
- `arecord` nimmt immer zweikanalig auf; `audio_io.split_channels()` und `audio_io.proc_cards()` sind neu.
- Neu in `RadioPort`: `_watch_cards()` und `_open_audio()`.
- Neue Routen: `POST /api/admin/sound/autodetect` und `POST /api/admin/sound/channel-detect`.
- `GET /api/admin/sound/level` liefert jetzt auch Spektrum, Pegel links/rechts, Spitzenfrequenz und `cards_rev`.
- Im Vorführmodus hängt das Funkgerät wie beim VoltNode am linken Kanal.
- Tests: `tests/test_sound.py` hat jetzt 25 Prüfungen, neu sind Erkennung, Kanal, Hotplug, Spektrum und Spitzenfrequenz.

**📖 Doku**
- Handbuch (Audio), Anleitung in 9 Sprachen (Schritt 11), Fehlersuche und Technik sind ergänzt, die Screenshots neu.

## [0.7.0] – 2026-12-01

### 🔊 Audio-Einstellungen direkt im Webinterface – Soundkarte, Mischpult, Pegel live, Einpegeln, Aufnahme- und Testton

![Audio](docs/screenshots/admin-audio.png)

Neue Seite **⚙️ Admin → 📡 Betrieb → 🔊 Audio**. Bisher waren Soundkarte, Pegel in % und VOX über mehrere Seiten
verteilt, und alles Feinere ging nur per SSH mit `alsamixer`. Jetzt steht alles rund um den Ton an einer Stelle – und
wirkt sofort.

**🎛️ Soundkarte**
- Alle gefundenen Karten als Kacheln mit ihrer **Art**: 🎧 USB-Soundkarte **CM108/CM119**, 🍊 **analoger Codec des Orange Pi**
  (H2+/H3, VoltNode), 🍓 Kopfhörerausgang des **Raspberry Pi** (nur Wiedergabe), 📺 HDMI (ungeeignet). Dazu, was die Karte
  kann (Aufnahme/Wiedergabe), ob sie in Betrieb ist und ob ihr Mischpult gespeichert ist.
- Aufnahme- und Wiedergabegerät, Puffer und *Mischpult beim Start setzen*; ein Kartenwechsel wirkt nach dem Neustart
  (Hinweisbalken wie gewohnt).

**🎚️ Mischpult der Karte – wie `alsamixer`, aber im Browser**
- Jeder Regler mit Aufnahme-/Wiedergabe-Lautstärke (Prozent **und** dB), Verstärkung, den Schaltern *nimmt auf* / *an*
  und Auswahlfeldern (z. B. *Line Out Source*). Die für Funk wichtigen Regler oben, alle übrigen aufklappbar.
- Jede Änderung wirkt **sofort** und wird **gespeichert** (💾 am Regler) – beim Start setzt das Gateway sie wieder.
- **⭐ Empfohlene Einstellung** je Kartenart. Orange-Pi-Codec: Line Out 81 % an, DAC 100 % an, Mic1 nimmt auf,
  Mic1-Mithören aus, Mic1 Boost niedrig, ADC Gain 57 %, Line In/Mic2/Mixer aus. CM108: Speaker 70 %, Mic Aufnahme 50 %,
  Mic-Mithören aus, Karten-AGC aus.
- **Warnungen** für die typischen Fehler: **Mithör-Weg an** (der Empfang läuft direkt zurück zum Funkgerät – Pfeifen,
  Echo), Mic nimmt nicht auf, Line Out/Speaker/DAC stumm, Karten-AGC an.
- **💾 Alle Regler speichern** übernimmt den kompletten Stand (auch was per SSH gestellt wurde), **↺ Gespeichertes
  verwerfen** kehrt zu den einfachen Pegeln in % zurück.

![Mischpult](docs/screenshots/admin-audio-mischpult.png)

**📊 Pegel live**
- Zwei Balken in dBFS (−60 … 0, grün/gelb/rot): **vom Funkgerät** mit Spitzenmarke (1,5 s, rot bei Übersteuerung)
  und VOX-Schwelle, **zum Funkgerät** mit dem, was gerade ausgegeben wird. LEDs für SQL, PTT, Soundkarte und ein
  Übersteuerungs-Zähler. Fünfmal pro Sekunde, ohne dass ein Durchgang laufen muss.

![Pegel live](docs/screenshots/admin-audio-pegel.png)

**🎯 Einpegeln mit Vorschlag**
- 6 s messen, während jemand auf der Frequenz spricht: Sprachpegel (RMS), Spitze, Übersteuerungen, Urteil *passt /
  zu leise / zu laut / übersteuert* gegenüber dem **Ziel** (Standard −20 dBFS, einstellbar).
- Vorschlag für den Aufnahme-Regler der Karte (Codec: ADC Gain, CM108: Mic) in echten Stufen – über den dB-Bereich des
  Reglers aus `amixer cget` – und, falls der Regler nicht reicht, digital *Pegel Funk → FRN*. **✔ Übernehmen** stellt beides.

![Einpegeln](docs/screenshots/admin-audio-einpegeln.png)

**🎧 Aufnahme-Test und 🔊 Testton**
- **⏺ 5 s aufnehmen & anhören**: Ton direkt von der Soundkarte (vor der AGC), Wiedergabe im Browser mit Hüllkurve.
- **Testton** mit Frequenz, Pegel und Dauer – **ohne PTT** nur auf den Ausgang (Kopfhörer/Oszilloskop), **mit PTT**
  übers Funkgerät nur mit bestätigter Warntafel (*nie ohne Antenne senden!*).

**🎚️ Digitale Pegel & 🎙️ VOX**
- *Pegel Funk → FRN* und *FRN → Funk* als Schieberegler (±20 dB), VOX ein/aus (**Standard weiterhin: aus**), Schwelle,
  Ansprech- und Haltezeit – wirken jetzt **sofort**, ohne Neustart.

**🔁 Sonstiges**
- Die bisherige Seite *🎚️ Audio & AGC* heißt jetzt **🎚️ Klang & AGC** (Inhalt unverändert).
- 📻 Funkgerät & Interface verweist auf die neue Seite; gespeicherte Mischpult-Regler ersetzen beim Start die einfachen
  Pegel in % für diese Karte.
- Englische Oberfläche und Menünamen in allen Sprachen ergänzt.

**🧩 Technik**
- Neu: `n8gateway/radio/mixer.py` (amixer lesen/stellen, Kartenart, Empfehlungen, Warnungen, Vorführ-Mischpult),
  `n8gateway/web/sound_api.py` (Routen `/api/admin/sound…`), `n8gateway/web/static/gateway-sound.js`.
- `RadioPort`: `apply_mixer()` beim Start, Spitzenwert/Übersteuerungen, Abgriffe für Einpegeln und Aufnahme, `test_tone()`;
  Soundkarten-Ausgabe meldet ihren Pegel (`out_level`). Neue Einstellungen `radio.mixer_saved`, `radio.level_target_dbfs`.
- Neuer Test `tests/test_sound.py` (21 Prüfungen: amixer-Ausgabe von CM108 und Codec, amixer-Aufrufe, Kartenart,
  Warnungen, Empfehlung, Start mit gespeichertem Mischpult, Webinterface, Einpegeln/Aufnahme/Testton mit laufender
  Funkseite, Warntafel beim Testton mit PTT).

**📖 Doku**
- Handbuch: neuer Abschnitt [🔊 Audio](docs/HANDBUCH.md#-audio-soundkarte-mischpult-pegel) mit Screenshots;
  Anleitung in 9 Sprachen Schritt 11 *Audio einstellen*; Fehlersuche *Audio*; Technik *Audio: Mischpult (ALSA)*.

## [0.6.0] – 2026-11-30

### ⚖️ Impressum und Datenschutzerklärung – auf jeder Seite, im Adminpanel pflegbar (N8 Legal, gleich in allen N8-Systemen)

**📄 Öffentliche Seiten**
- **`/impressum`** – Angaben nach § 5 DDG (Name, Anschrift, Kontakt), Verantwortlicher nach § 18 Abs. 2 MStV, Haftung für Inhalte und
  Links, Hinweis zur Verbraucherschlichtung.
- **`/datenschutz`** – Datenschutzerklärung mit Verantwortlichem, Server-Protokollen, Cookies (nur technisch notwendige: Sitzung,
  Sprache, Anzeige), Benutzerkonten, Funkbetrieb und Live-Anzeige (Rufzeichen, Sprecher, Raum), Statistiken, Hosting/TLS und den Rechten nach Art. 15–21 und 77 DSGVO.
- Beide Seiten werden **auf dem Server erzeugt** – lesbar ohne Anmeldung und ohne JavaScript, im N8-Design.
- In der **Fußzeile** stehen jetzt **„Impressum · Datenschutz“**.

**⚙️ Adminpanel: 🎨 Darstellung → ⚖️ Impressum & Datenschutz**
- Betreiber & Anschrift (Name, Verein/Club/Firma, Straße, PLZ/Ort, Land, Rufzeichen), Kontakt & Verantwortung (E-Mail, Telefon,
  Verantwortlicher nach MStV, Register/USt-IdNr., Hosting-Anbieter), Zusatztext fürs Impressum.
- E-Mail wahlweise **verschleiert** (`info(at)…`, Vorgabe) oder als Mail-Link.
- Datenschutzerklärung als **Vorlage** (aus den Angaben und den Funktionen von N8 Gateway erzeugt, mit Ergänzung) oder als **eigener
  Text**; „📋 Vorlage übernehmen“ kopiert die Vorlage zum Anpassen. Texte in Markdown light, sicher umgewandelt (kein HTML/Script).
- **💾 Speichern & bestätigen**, **⟲ Standard**, Vorschau-Knöpfe; jede Änderung steht im Admin-Protokoll (`legal_changed`).
- Gespeichert als ein Wert in der SQLite-Datenbank des Dashboards.

**🔔 Vorbelegung und Hinweisbalken**
- Vorbelegt mit **Dennis Prohl · info(at)auf-der-nachtschicht.de** (Die N8schicht). Wer N8 Gateway selbst betreibt, trägt seine eigenen
  Angaben ein.
- Bis die Angaben **bestätigt** sind und Name, E-Mail und **Postanschrift** vorliegen, sehen Admins nach der Anmeldung einen
  **Hinweisbalken** („Jetzt prüfen“) und im Menü ein **!** – auch bestehende Installationen nach diesem Update.

**🧩 Technik**
- Neuer gemeinsamer Baustein **N8 Legal 1.0** (n8gateway/web/n8_legal.py, n8gateway/web/static/n8-legal.js) – dieselben Dateien in adn-frn-server, HBlink4-FreeRadioID, N8 Crosslink,
  N8-HotSpot und N8-Gateway.
- Neue Routen: `GET /impressum`, `GET /datenschutz`, `GET /api/legal`, `GET|POST /api/admin/legal`, `POST /api/admin/legal/reset`.
- Neuer Test `tests/test_legal.py`; neue Anleitung [docs/IMPRESSUM-DATENSCHUTZ.md](docs/IMPRESSUM-DATENSCHUTZ.md) mit
  Screenshots; `IMPRESSUM.md` im Repository.

## [0.5.1] – 2026-11-30

### 🛠️ N8 Gateway Image-Builder: „Weiter“ funktioniert wieder

**🐞 Fehler behoben: Man konnte im Assistenten nicht weiterklicken**
- In den Versionen 0.3.0 bis 0.5.0 blieb die App auf der ersten Seite stehen: **Weiter**, **Zurück**, die Schritte in
  der Seitenleiste, die Platinenauswahl und die Sprachumschaltung DE/EN taten scheinbar nichts. Auf allen Systemen
  (Windows, macOS, Linux) gleich.
- Ursache: Die Oberfläche hörte nur ganz oben auf Änderungen. Die Seiten selbst sind als feste (`const`) Bausteine
  eingebaut – Flutter hat sie deshalb nach einem Klick nicht neu gezeichnet, obwohl sich der Zustand geändert hatte.
  Die Screenshots der Anleitung wurden direkt auf der jeweiligen Seite gestartet, darum fiel es dort nicht auf.
- Lösung: Neuer `AppScope` (InheritedNotifier). Jede Seite und jeder Baustein, der Einstellungen anzeigt, meldet sich
  dort an und wird bei jeder Änderung neu gezeichnet.
- Nebenbei: Die Glas-Karten haben eine eigene durchsichtige Material-Fläche, damit die Klick-Effekte von „Erweitert“
  und „Protokoll“ sichtbar sind.

**✅ Test**
- Neuer Oberflächentest `builder/test/wizard_test.dart`: klickt den Assistenten mit **Weiter** durch, wählt eine andere
  Platine, prüft, dass **Weiter** ohne System-Passwort gesperrt und nach der Eingabe frei ist, testet **Zurück**, die
  Seitenleiste und die Sprachumschaltung. Der Test schlägt mit der alten Version fehl und läuft bei jedem Release mit.

**📖 Doku**
- [docs/IMAGE.md](https://github.com/dhartmann1979/N8-Gateway/blob/main/docs/IMAGE.md), Fehlersuche: neuer Eintrag
  „Weiter reagiert nicht“ → neueste Version laden.

**📸 Bilder**

![N8 Gateway Image-Builder – Platine wählen](https://raw.githubusercontent.com/dhartmann1979/N8-Gateway/main/docs/screenshots/image-builder/2-platine.png)

## [0.5.0] – 2026-11-30

### 💾 N8 Gateway Image-Builder: eigenes Gesicht – sofort erkennbar

Der Image-Builder sah bisher aus wie das Gateway selbst (gleiches Symbol, Name „N8 Image-Builder“). Jetzt hat er ein
eigenes Erkennungszeichen und heißt überall gleich: **N8 Gateway Image-Builder**.

**🎨 Eigenes App-Symbol im N8schicht-Design**
- Blaue **SD-Karte mit „N8“** und orangem Download-Pfeil auf dem Nachthimmel mit Mond, darunter die Pille
  **IMAGE-BUILDER** – damit unterscheidet man die App auf einen Blick vom Gateway-Symbol.
- Gilt überall: Windows (`.exe` und Taskleiste), macOS (Dock, alle Größen bis 1024 px), Linux (Fenster und Startmenü).
- Neuer Schriftzug „N8 Gateway / Image-Builder“ für README, Release und Doku.
- Erzeugt mit `builder/tool/make_branding.py` (SVG → PNG), damit sich das Symbol jederzeit neu bauen lässt.

**🏷️ Ein Name überall**
- Fenstertitel, macOS-App, Windows-Programm und Dateiinfos: **N8 Gateway Image-Builder** (`N8-Gateway-Image-Builder.exe`,
  `N8 Gateway Image-Builder.app`, `N8-Gateway-Image-Builder` unter Linux).
- In der App: großes Symbol mit Schriftzug oben in der Seitenleiste, Symbol und Name auch auf der Willkommensseite.

**📥 Downloads leichter zu finden**
- Neue Dateinamen ohne Versionsnummer: `N8-Gateway-Image-Builder-Windows-x64.zip`, `N8-Gateway-Image-Builder-macOS.zip`,
  `N8-Gateway-Image-Builder-Linux-x64.tar.gz`, Kommandozeile `n8image-Windows-x64.exe`, `n8image-Linux-x64`,
  `n8image-macOS-arm64`. So zeigen die Links in README und Doku immer auf die **neueste Version**
  (`releases/latest/download/…`).
- **README:** hervorgehobener Kasten ganz oben mit App-Symbol und direkten Download-Links für Windows, macOS und Linux;
  im Schnellstart der Schriftzug mit Links.
- **Release-Text:** oben Schriftzug, Download-Tabelle mit direkten Links und Kurzanleitung je System – automatisch bei
  jeder Version, Titel und Text danach aus dem CHANGELOG.
- **Linux:** im Archiv liegen jetzt Symbol, `.desktop`-Datei und `menue-eintrag.sh`, das die App mit Symbol ins
  Startmenü einträgt (nur für den eigenen Benutzer, ohne root).

**📖 Doku**
- [docs/IMAGE.md](https://github.com/dhartmann1979/N8-Gateway/blob/main/docs/IMAGE.md): Schriftzug, App-Symbol,
  Download-Tabelle mit direkten Links, Hinweis zu `make_branding.py`; alle Screenshots neu.
- README, Installation, Handbuch und Anleitung (9 Sprachen) nennen die App einheitlich „N8 Gateway Image-Builder“.

**📸 Bilder**

![N8 Gateway Image-Builder – Schriftzug](https://raw.githubusercontent.com/dhartmann1979/N8-Gateway/main/docs/screenshots/image-builder/logo.png)
![N8 Gateway Image-Builder – Willkommen](https://raw.githubusercontent.com/dhartmann1979/N8-Gateway/main/docs/screenshots/image-builder/1-willkommen.png)
![N8 Gateway Image-Builder – Platine (Englisch)](https://raw.githubusercontent.com/dhartmann1979/N8-Gateway/main/docs/screenshots/image-builder/en-platine.png)

## [0.4.0] – 2026-11-29

### 💡 Status-LEDs an GPIO · 🧷 Orange Pi Zero mit VoltNode-Belegung · 📌 Pinbelegung per Knopf

**💡 Status-LEDs**
- Neue Seite **⚙️ Admin → Betrieb → 💡 Status-LEDs**: bis zu **8 LEDs** an freien GPIO-Pins, jede mit frei wählbarer
  **Funktion**, **Leitung** (GPIO-Nummer wie bei PTT/Squelch), **Logik** (aktiv high/low) und Bezeichnung.
- Funktionen: Betrieb (dauernd oder Herzschlag), Senden (PTT), Empfang (Squelch offen), FRN verbunden (blinkt beim
  Verbinden), Funkseite bereit, SA818 in Ordnung, **RS232-/Seriell-Interface**, **CM108-Soundkarte**, GPIO-Interface,
  Fehler, Antenne nicht bestätigt.
- Interface-LEDs (RS232, CM108, GPIO): an = bereit, flackert bei PTT/Squelch über dieses Interface, blinkt = Fehler.
- Fehler-LED: Verbindung länger als *Fehler-LED nach … s* (Standard 30) weg, Interface- oder Display-Fehler.
- **💡 Test** je LED (3 s), Live-Anzeige aller Zustände, Warnung bei doppelt belegten Leitungen (PTT, Squelch, Display
  DC/RST/Licht, andere LED) und bei Pins von UART/I2C/SPI. Änderungen wirken sofort, ohne Neustart des Gateways.
- **Live-Ansicht:** die LED-Leiste im Funkgerät zeigt zusätzlich **RS232**, **CM108**, **GPIO** (nur die benutzten
  Interfaces) und **ERR**. Die Live-Daten tragen die Zustände ohne Pin-Nummern.
- Neuer Dienst `n8gateway/leds.py` (10 Hz, schaltet nur bei Änderung), vom Watchdog überwacht; Absturz-Zuordnung „Status-LEDs“.

**🧷 Orange Pi Zero: Belegung der VoltNode**
- Die Vorbelegung für den Orange Pi Zero folgt der SA818-Platine [VoltNode](https://github.com/dhartmann1979/VoltNode)
  (aus dem KiCad-Schaltplan gelesen): PTT an **Pin 12 (PA7, Leitung 7)** über NPN-Transistor, Squelch an **Pin 26 (PA10,
  Leitung 10)** über PNP-Transistor mit 10 kΩ nach GND – beide nicht invertiert –, SA818 an **UART1 `/dev/ttyS1`**,
  Ton über den Codec des Orange Pi. TX und RX haben auf der VoltNode eigene Hardware-LEDs.
- Status-LEDs auf freien Pins: Pin 7 (PA6) Betrieb/Herzschlag, Pin 16 (PA19) FRN, Pin 18 (PA18) Fehler. I2C0 (Pin 3/5)
  bleibt fürs OLED frei, Display-I2C-Bus 0.

**📌 Pinbelegung per Knopf (Orange Pi Zero, Raspberry Pi)**
- **📌 Belegung übernehmen** unter 📻 Funkgerät & Interface, 💡 Status-LEDs und im Assistenten (Schritt *Interface*):
  PTT, Squelch, SA818-UART, Display-I2C-Bus und Status-LEDs für die erkannte Platine. Danach bleibt jeder Pin frei
  einstellbar – auf dem Raspberry Pi jeder freie GPIO.
- Raspberry Pi: PTT Pin 32 (GPIO12) und Squelch Pin 36 (GPIO16), beide **invertiert** (SA818 direkt: LOW-aktiv), SA818 an
  `/dev/serial0`, LEDs Pin 29/33/37/31/13 (GPIO5 Herzschlag, GPIO13 TX, GPIO26 RX, GPIO6 FRN, GPIO27 Fehler).
- Der Installer belegt bei einer **Neuinstallation** auf Orange Pi Zero und Raspberry Pi gleich passend vor; `N8G_PRESET=voltnode`
  (Image-Builder) setzt dazu auch die Status-LEDs.
- Konsole: `n8gateway.cli board-preset [opi-zero|rpi]`; API `POST /api/admin/board-preset`, `GET /api/admin/leds`,
  `POST /api/admin/leds/test`.

**Doku & Tests**
- [Handbuch](docs/HANDBUCH.md): 💡 Status-LEDs, 🧷 Orange Pi Zero mit VoltNode-Belegung, 📌 Belegung übernehmen;
  README, Installation, Fehlersuche, Technik; Screenshots `admin-status-leds.png`, `live-leds.png`.
- Übersetzungen der neuen Texte (EN vollständig, ES/FR/HU/IT/NL/SV die wichtigsten).
- Neuer Test `tests/test_leds.py` (Zustände, Blinkmuster, Konflikte, VoltNode-Belegung, GPIO-Ansteuerung, API).

**📸 Bilder**

![Status-LEDs im Adminbereich](docs/screenshots/admin-status-leds.png)
![LED-Leiste in der Live-Ansicht](docs/screenshots/live-leds.png)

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

**📸 Bilder**

![N8 Image-Builder – Platine wählen](docs/screenshots/image-builder/2-platine.png)
![N8 Image-Builder – Image bauen](docs/screenshots/image-builder/5-bauen.png)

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

**📸 Bilder**

![Live-Ansicht](docs/screenshots/live-frn.png)
![Einrichtungsassistent – Kanal](docs/screenshots/assistent-3.png)
![SA818 im Adminbereich](docs/screenshots/admin-sa818.png)

