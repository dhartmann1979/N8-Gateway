# 📗 Handbuch – N8 Gateway

Anmelden über **🔐 Anmelden** oben rechts – Standard **n8schicht / n8schicht**. Erster Login und Passwortänderung laufen
seit 1.7.0 **genau wie beim N8 Hotspot**:

1. Das Login-Fenster zeigt einen gestrichelten gelben Kasten **🔑 Erste Anmeldung** mit *Benutzer: n8schicht* und
   *Passwort: n8schicht*. Ein Klick darauf trägt beides ein.
2. Nach der Anmeldung mit dem Werks-Login geht sofort **🔑 Mein Konto** auf: *„Du nutzt den Werks-Login. Wähle einen eigenen
   Benutzernamen und ein eigenes Passwort – der Werks-Login funktioniert danach nicht mehr.“* Felder: **Benutzername**
   (vorbelegt, darf geändert werden), **Aktuelles Passwort**, **Neues Passwort (mind. 8)**, **Wiederholen** – Knöpfe
   **Später** und **Speichern**.
3. Geprüft wird wie beim Hotspot: aktuelles Passwort richtig, neues Passwort mindestens 8 Zeichen, nicht `n8schicht`,
   beide Eingaben gleich, Benutzername 3–32 Zeichen (Buchstaben, Ziffern, `. _ -`) und noch nicht vergeben.
   Fehler stehen rot unter den Feldern.
4. Nach **Speichern**: „Gespeichert. Bitte neu anmelden.“ – alle Anmeldungen des Kontos enden, die Seite lädt neu, angemeldet
   wird mit den neuen Zugangsdaten. Der Werks-Login gilt nicht mehr, der Kasten im Login-Fenster verschwindet.

Wer **Später** wählt, sieht oben das gelbe Banner *„⚠️ Der Werks-Login n8schicht / n8schicht ist noch aktiv. Jeder in deinem
Netz könnte dein Gateway verändern. Bitte setze ein eigenes Passwort.“* mit **Jetzt ändern**. Bis dahin lässt sich im
Adminbereich nichts speichern („Bitte zuerst ein eigenes Passwort setzen (👤 → Mein Konto).“).

<p align="center"><img src="screenshots/anmeldung-erster-login.png" alt="Login-Fenster beim ersten Login mit dem Kasten Erste Anmeldung" width="40%">
<img src="screenshots/mein-konto-dialog.png" alt="Mein Konto nach dem Werks-Login" width="40%"></p>
<p align="center"><img src="screenshots/mein-konto-fehler.png" alt="Fehlermeldung im Dialog Mein Konto" width="40%"></p>
<p align="center"><img src="screenshots/banner-werks-login.png" alt="Banner: Werks-Login noch aktiv" width="90%"></p>
 Angemeldet zeigt die Kopfleiste
**Avatar + Name ▾** mit ⚙️ Adminbereich, 🔑 Mein Konto und ⏻ Abmelden.

Links steht das **Baum-Menü** wie in allen N8-Systemen:

| Gruppe | Seiten |
|---|---|
| 📡 **Betrieb** | 🏠 Allgemein · 🧭 Einrichtung · 🔀 Betriebsart & Routing · 🌐 FRN · 📻 Funkgerät & Interface · 📡 SA818 Funkmodul · 🔊 Audio · 🎙️ VOX & Kennung · 💡 Status-LEDs · 🎚️ Klang & AGC |
| 🖥️ **Display** | 🔌 Hardware · 🎨 Stil & Optik · 🖼️ Beispiele & Größen |
| 👥 **Benutzer & Zugang** | Benutzer · Sitzungen · Protokoll |
| 🎨 **Darstellung** | Aussehen (N8 Theme) |
| 🌐 **Netz, Ports & Domains** | 📶 WLAN · 🔌 Ports · 🔒 Domains & HTTPS |
| 🖥️ **System** | Gateway & Ereignisse · 🔐 DB-Crypt · ⬆️ Update · 🧩 Dienste · 🔐 Berechtigungen & sudo · 💓 Keep-Alive · 💥 Abstürze · 💾 Backup & Neuanfang |

Alle Werte liegen in SQLite (`/opt/n8gateway/data/gateway.db`, mit DB-Crypt verschlüsselt). Passwörter werden nie im
Klartext angezeigt (Feld leer lassen = unverändert).

> 💾 Neu einrichten ohne Shell: **[N8 Gateway Image-Builder](IMAGE.md)** – fertiges SD-Karten-Image für Orange Pi Zero,
> Raspberry Pi, Tinker Board, NanoPi NEO/NEO2 und ROCK Pi S.

## Inhalt

- [⚠️ Warntafel: nie ohne Antenne senden](#️-warntafel-nie-ohne-antenne-senden)
- [🧭 Einrichtungsassistent](#-einrichtungsassistent)
- [🔀 Betriebsart & Routing](#-betriebsart--routing)
- [📡 SA818 Funkmodul](#-sa818-funkmodul)
- [🗂️ CPS – Kanäle & Profile, Freifunk ⇄ AFU](#️-cps--kanäle--profile)
- [📻 Funkgerät & Interface](#-funkgerät--interface)
- [🔌 Anschluss am 40-Pin-Header](#-anschluss-am-40-pin-header)
- [🧷 Orange Pi Zero mit VoltNode-Belegung](#-orange-pi-zero-mit-voltnode-belegung)
- [🔊 Audio: Soundkarte, Mischpult, Pegel](#-audio-soundkarte-mischpult-pegel)
- [🎙️ VOX & Kennung](#️-vox--kennung)
- [💡 Status-LEDs](#-status-leds)
- [🖥️ Display](#️-display)
- [🎚️ Klang & AGC](#️-klang--agc)
- [🌐 FRN](#-frn)
- [🏠 Allgemein, Portal-Feed, Links](#-allgemein)
- [⚖️ Impressum & Datenschutz](#️-impressum--datenschutz)
- [🔐 DB-Crypt](#-db-crypt)
- [📶 WLAN: Suchen, Profile, IP-Adresse](#-wlan)
- [🔌 Ports · 🔒 Domains & HTTPS](#-ports)
- [🛡️ Sicherheit](#️-sicherheit)
- [Live-Ansicht](#live-ansicht)

## ⚠️ Warntafel: nie ohne Antenne senden

Ein SA818/SA868 oder Funkgerät **ohne Antenne oder Dummy-Load** kann beim Senden in Sekunden die Endstufe zerstören.
Deshalb gilt im ganzen Gateway:

- Solange die Warnung nicht bestätigt ist, steht oben auf jeder Seite die **gelb-schwarze Warntafel**
  mit **✅ Antenne ist angeschlossen**.
- **PTT-Test**, **Kennung senden**, **„Jetzt ins Modul schreiben“** und das Speichern im Assistenten fragen ohne
  Bestätigung nach (der Server antwortet mit *428 – erst bestätigen*).
- Die Bestätigung wird gespeichert (`sa818.antenna_ack`) und lässt sich unter 📡 SA818 jederzeit zurücknehmen –
  z. B. wenn die Antenne abgeschraubt wird.
- **Nach der Bestätigung** (ab 1.7.2) verschwindet die Tafel oben, und auf den Seiten 📡 SA818, 📻 Funkgerät & Interface
  und 🧭 Einrichtung bleibt nur eine **schmale gelbe Leiste**: „⚠️ Nie ohne Antenne senden! ✅ Antenne bestätigt“ – auf
  der SA818-Seite mit dem Schalter zum Zurücknehmen in derselben Zeile. Schalter aus → sofort wieder die große Tafel.
  Im Einrichtungsassistenten bleibt die Tafel immer groß.

| Noch nicht bestätigt | Bestätigt |
|---|---|
| ![Große Warntafel](screenshots/antenne-tafel-offen.png) | ![Schmale Leiste](screenshots/antenne-leiste-bestaetigt.png) |

![Warntafel und Einrichtung](screenshots/banner-antenne-assistent.png)

## 🧭 Einrichtungsassistent

Nach der Installation (`setup_done` = nein) zeigt das Webinterface das Banner **„Das Gateway ist installiert – jetzt
Funkmodul, Band und Kanal festlegen“** mit **🧭 Einrichtung starten**. Später jederzeit unter *Betrieb → 🧭 Einrichtung*.

| Schritt | Inhalt |
|---|---|
| 1 Willkommen | Was der Assistent fragt |
| 2 Funkmodul | SA818/SA868 direkt steuern (an/aus), **70 cm** (SA818-U/SA868-U, 400–480 MHz, Kanalliste PMR446) oder **2 m** (SA818-V/SA868-V, 134–174 MHz, Kanalliste Freenet), Schnittstelle mit **🔎 Modul suchen** (liest die Firmware) |
| 3 Kanal | **🆓 Lizenzfrei (Standard)** – Kanal aus der Liste; oder **🎓 Amateurfunk** – Frequenz per Regler oder Eingabe; CTCSS-Ton, Squelch, Lautstärke |
| 4 Interface | PTT und Squelch (GPIO, CM108, seriell, keine) mit Vorschlag für die erkannte Platine |
| 5 FRN | Rufzeichen, Name, Ort, Server, Raum, E-Mail, Passwort |
| 6 Fertig | Zusammenfassung, Warntafel bestätigen, **✅ Speichern und starten** – das Gateway startet mit den neuen Werten neu |

| | | |
|---|---|---|
| ![1](screenshots/assistent-1.png) | ![2](screenshots/assistent-2.png) | ![3](screenshots/assistent-3.png) |
| ![4](screenshots/assistent-4.png) | ![5](screenshots/assistent-5.png) | ![6](screenshots/assistent-6.png) |

## 🔀 Betriebsart & Routing

![Betriebsart](screenshots/admin-betriebsart.png)

| Betriebsart | FRN-Anmeldung | Wofür |
|---|---|---|
| **🛰️ Gateway** (Standard) | Client-Typ **1** („Gateway“), Band/Kanal wird **automatisch** aus Frequenz und Ton gebildet, z. B. `446.00625FM CTC88.5` | Funkgerät/SA818 am Gateway – der Normalfall |
| **🔀 Crosslink** | Client-Typ **0** („Crosslink“), Band/Kanal frei | wenn das Gateway eine andere Funk-Infrastruktur anbindet |

Einen PC-Client-Betrieb („PC Only“) gibt es bewusst nicht.

Routen (wirken sofort): **FRN → Funk** und **Funk → FRN** einzeln an/aus. Immer nur eine Quelle gleichzeitig; nach
jeder Aussendung gilt eine **Sperrzeit** gegen Echos.

## 📡 SA818 Funkmodul

![SA818](screenshots/admin-sa818.png)

Oben steht der **Modulstatus**: Firmware (z. B. `SA818_V4.2`), RSSI, und ob die Einstellung beim letzten Start
**geprüft** („Gruppe stimmt“) oder **neu geschrieben** wurde. Darunter das Protokoll des letzten Austauschs mit dem
Modul (AT-Befehle und Antworten).

### Beim Start

1. Gibt es keinen Port oder antwortet dort nichts, sucht das Gateway an **allen seriellen Schnittstellen**
   (`/dev/serial0`, `/dev/ttyS*`, `/dev/ttyAMA*`, `/dev/ttyUSB*` …) mit 9600, 19200, 4800 und 38400 Baud.
2. `AT+DMOCONNECT`, `AT+VERSION` → Firmware wird gespeichert und angezeigt.
3. `AT+DMOREADGROUP` (Firmware ab V4) liest die eingestellte Gruppe zurück und vergleicht sie mit der Einstellung –
   Frequenzen mit Toleranz, weil das Modul z. B. 446.00625 je nach Firmware als 446.0062 oder 446.0063 meldet.
4. **Stimmt alles**, werden nur Lautstärke und Filter gesetzt (die kann das Modul nicht zurückmelden).
   **Weicht etwas ab** (oder kann die Firmware nicht zurücklesen), schreibt das Gateway die Gruppe neu und prüft danach
   noch einmal.

Abschaltbar mit *Bei jedem Start prüfen und bei Abweichung neu schreiben* (Standard an).

### Einstellungen

| Feld | Bedeutung |
|---|---|
| SA818/SA868 direkt steuern | an = das Gateway stellt das Modul per UART ein |
| Schnittstelle · Baudrate | z. B. `/dev/ttyS1` (Orange Pi Zero UART1) oder `/dev/serial0` (Raspberry Pi), 9600 Baud; **🔎 Suchen** findet das Modul |
| Funkmodul / Band | **70 cm · SA818-U** oder **2 m · SA818-V** (SA868 gleich) |
| Betriebsart | **Lizenzfrei** (Standard): Kanalliste, 12,5 kHz, RX = TX · **Amateurfunk**: freie Frequenz |
| Kanal | PMR446 K1–K16 (446,00625–446,19375 MHz) bzw. Freenet K1–K6 (149,025–149,1125 MHz) |
| Sende-/Empfangsfrequenz | nur AFU: per **Regler** (Schritt 12,5 kHz) oder **direkt eingeben**; 144–146 bzw. 430–440 MHz, getrennt für RX/TX |
| Kanalbreite | nur AFU: 12,5 kHz (schmal) oder 25 kHz (breit) – beim **SA868S** stattdessen **Sendeleistung** (siehe unten) |
| Ton beim Senden / Empfang | keiner, **CTCSS** (67,0–250,3 Hz, 38 Töne) oder **DCS** (023–754, normal N / invertiert I) – getrennt |
| Squelch (SQL) | 0 = offen · 1 = empfindlich … 8 = nur starke Signale |
| Lautstärke (Modul) | 1–8, Pegel am NF-Ausgang zur Soundkarte (6 ist meist richtig) |
| Pre-/De-Emphasis, Hochpass, Tiefpass | Filter im Modul (`AT+SETFILTER`); Hochpass unterdrückt CTCSS im NF |
| Squelch-Tail unterdrücken | `AT+SETTAIL` – kein Rauschen am Ende mit Ton |
| Signalstärke (RSSI) anzeigen | liest `AT+RSSI?` und zeigt es in der Live-Ansicht |

Unten steht, **was ins Modul geschrieben wird** (`AT+DMOSETGROUP=…`, `AT+SETFILTER=…`) und welches **FRN-Band** daraus
entsteht. **🔍 Modul prüfen** fragt das Modul jetzt, **⚡ Jetzt ins Modul schreiben** schreibt sofort (mit Warntafel),
**💾 Speichern** übernimmt es beim nächsten Start.

### SA868S – Zusatzfunktionen nach Firmware (ab 1.8.0)

Meldet das Modul beim Suchen oder beim Start eine Firmware, die mit **`SA868S`** beginnt (z. B. `SA868S_V1.0`), schaltet
die Seite auf den Befehlssatz aus dem **Datenblatt NiceRF SA868S V1.7** um. Oben erscheint der Kasten
**🧩 Erkannt: SA868S** mit allen Zusatzfunktionen – jede ist mit **„an Hardware ungetestet“** markiert, bis sie an einem
echten Modul bestätigt ist.

![SA868S erkannt](screenshots/admin-sa868s.png)

| Funktion | Was das Gateway macht | Quelle |
|---|---|---|
| **Sendeleistung** | Beim SA868S ist das erste Feld von `AT+DMOSETGROUP` die Leistung (0 = hoch ≈ 2 W / 31–33 dBm, 1 = niedrig / 24–26 dBm) statt der Kanalbreite. **Lizenzfrei immer niedrig**, im **AFU-Modus** wählbar (Vorgabe niedrig). Liegt der **H/L-Pin** auf GND, bleibt das Modul unabhängig davon auf niedrig. | Datenblatt |
| **Kanalbreite** | fest **12,5 kHz** – die Auswahl 25 kHz gibt es beim SA868S nicht | Datenblatt |
| **Filter** | `AT+SETFILTER`: jede Stufe **0 = an, 1 = aus** (alle an = `AT+SETFILTER=0,0,0`) | Datenblatt |
| **📶 Kanäle abhören** | `S+Frequenz` → `S=0` belegt / `S=1` frei – für alle Kanäle der Liste (lizenzfrei) bzw. die eingestellte Frequenz (AFU). **Sendet nicht.** Geht nicht mit Squelch 0. Danach wird die eigene Einstellung wieder geschrieben. | Datenblatt |
| **Signalstärke** | `AT+RSSI?` → `RSSI:XXX` (größer = stärker), Anzeige wie bisher | Datenblatt |
| **Lautstärke, Squelch, Töne** | 1–8, 0–8, 38 CTCSS, DCS normal/invertiert – wie beim SA818 | Datenblatt |
| **Schwanzton** | `AT+SETTAIL` steht **nicht** im SA868S-Datenblatt – wird nur versucht; lehnt das Modul ab, steht das im Protokoll, sonst passiert nichts | – |

![SA868S im AFU-Modus mit Sendeleistung](screenshots/admin-sa868s-afu.png)

![Kanäle abhören](screenshots/admin-sa868s-abhoeren.png)

> **Rücklesen beim SA868S (ab 1.8.1):** `AT+DMOREADGROUP` steht nicht im SA868S-Datenblatt. Das SA868S_V1.0 antwortet
> zwar, meldet im ersten Feld aber immer „0“, auch nachdem „1“ (niedrig) geschrieben wurde. Das Gateway vergleicht beim
> SA868S darum nur Frequenzen, Töne und Squelch und setzt die Leistung bei jedem Start einmal neu
> („Leistung meldet das SA868S nicht zurück – Kanal mit Leistung niedrig neu gesetzt“).

> **Wichtig für ältere Versionen:** Bis 1.7.4 schickte das Gateway auch an ein SA868S im lizenzfreien Betrieb
> „0“ als erstes Feld – beim SA868S bedeutet das **hohe Leistung (≈ 2 W)**. Ab 1.8.0 geht lizenzfrei immer „1“
> (niedrig) raus. Nach dem Update einmal **🔍 Modul prüfen** – die Abweichung wird erkannt und korrigiert.

### 📶 S-Meter (ab 1.8.1)

Aus dem RSSI-Wert des Moduls (`AT+RSSI?`) macht das Gateway ein **S-Meter für den HF-Empfang**: in der Live-Ansicht
(Instrument *Funkmodul* und Karte *SA818*) und groß oben auf der Seite **📡 SA818 Funkmodul**. Bei ruhigem Kanal wird
alle 5 s gemessen, beim Senden nie. Ein weißer Strich zeigt die Spitze des laufenden Durchgangs.

**Kein Ticken mehr (ab 1.13.0):** Jede Abfrage über die serielle Leitung des SA818 ist im Ton als kurzes Knacken zu hören.
Bis 1.12 wurde bei offenem Squelch **jede Sekunde** gefragt – das war das **Ticken im Sekundentakt** im Funk-Audio. Jetzt
gilt die Einstellung **S-Meter bei Empfang** (📡 SA818 Funkmodul):

| Einstellung | Verhalten |
|---|---|
| **Einmal beim Öffnen (Standard)** | Eine Messung, sobald der Squelch aufgeht. Während dieser Abfrage (≈ 0,1–0,2 s) geht Stille ins Netz statt des Knackens. Danach bleibt der Wert bis zum Ende des Durchgangs stehen. |
| Bei Empfang nicht abfragen | Gar keine Abfrage bei offenem Squelch – S-Meter zeigt nur den Ruhewert. |
| Jede Sekunde – tickt im Ton! | Verhalten bis 1.12 (laufendes S-Meter), nur zum Messen. |

![S-Meter bei Empfang](screenshots/admin-smeter-empfang.png)

Außerdem schickt das **Gerätedisplay** nur noch geänderte Bilder über I2C/SPI – vorher ging z. B. für die Uhr jede
Sekunde das ganze Bild über den Bus, was auf dem Orange Pi ebenfalls als Ticken im analogen Ton zu hören sein kann.

![S-Meter in der Live-Ansicht](screenshots/live-smeter.png)

![S-Meter auf der SA818-Seite](screenshots/admin-smeter.png)

- **Skala nach IARU Region 1** (über 30 MHz): **S9 = −93 dBm**, **6 dB je S-Stufe**, darüber S9+20/+40/+60.
- **Umrechnung RSSI → dBm:** steht in **keinem** Datenblatt (SA818 und SA868S sagen nur „größer = stärker“). Darum ist
  sie einstellbar: `dBm = Nullpunkt + RSSI × Steigung`. Vorgabe Nullpunkt −200 dBm, Steigung 1,0 – so zeigt ein ruhiger
  Kanal (RSSI ≈ 47) etwa S0. **Ungeprüft.**
- **🎯 Ruhe = S0:** bei freiem Kanal (Squelch zu) drücken – der jetzige RSSI-Wert wird zum Nullpunkt.
- **Genauer kalibrieren:** mit Messsender oder bekanntem Signal zwei Pegel anlegen (z. B. −93 dBm = S9 und −123 dBm = S4)
  und Steigung/Nullpunkt so einstellen, dass beide passen.

### Kanallisten

| PMR446 (70 cm) | MHz | | Freenet (2 m) | MHz |
|---|---|---|---|---|
| K1 | 446,00625 | | K1 | 149,02500 |
| K2 | 446,01875 | | K2 | 149,03750 |
| K3 | 446,03125 | | K3 | 149,05000 |
| K4 | 446,04375 | | K4 | 149,08750 |
| K5 … K8 | 446,05625 … 446,09375 | | K5 | 149,10000 |
| K9 … K16 | 446,10625 … 446,19375 | | K6 | 149,11250 |

> ⚖️ Lizenzfrei heißt nicht regelfrei: PMR446 und Freenet erlauben nur bestimmte Geräte und Leistungen (PMR446
> 0,5 W ERP, Freenet 1 W ERP). Ein SA818 sendet bis 1 W – Leistung (Pin H/L) und Antenne entsprechend wählen. Für den
> AFU-Modus braucht es eine gültige Amateurfunk-Zulassung und ein eigenes Rufzeichen.

## 🗂️ CPS – Kanäle & Profile

<p align="center"><img src="screenshots/admin-cps.png" width="900" alt="CPS – Freifunk, Leistung, Kanalspeicher, Profile, Bandpläne"></p>

Seit **1.12.0** hat das Gateway eine eigene **CPS** (Kanal-Programmier-Software, wie man sie von Handfunkgeräten kennt) unter
**⚙️ Admin → 📡 Betrieb → 🗂️ CPS – Kanäle & Profile**. Sie bietet nur, was das Funkmodul wirklich kann:
**analoges FM** (das SA818/SA868S kann kein DMR) und die **Leistungsstufen des Moduls** – keine erfundenen mW-Zwischenwerte.

### 🆓 Freifunk ⇄ 🎓 AFU – direkt im Menü

<p align="center"><img src="screenshots/menue-betriebsart-baum.png" width="240" alt="Schalter Funkbetrieb oben im Admin-Menü">
&nbsp;&nbsp;<img src="screenshots/menue-betriebsart-afu.png" width="240" alt="Schalter auf AFU"></p>

Oben im Admin-Baummenü steht auf **jeder** Admin-Seite der Schalter **Funkbetrieb: 🆓 Freifunk | 🎓 AFU**.

| | 🆓 Freifunk (lizenzfrei) | 🎓 AFU (Amateurfunk) |
|---|---|---|
| 70 cm | **PMR446**: 16 Kanäle 446,00625–446,19375 MHz, 12,5 kHz, **höchstens 500 mW ERP** | Frequenz frei 430–440 MHz |
| 2 m | **Freenet**: 6 Kanäle 149,0250–149,1125 MHz, 12,5 kHz, **höchstens 1 W ERP** | Frequenz frei 144–146 MHz |
| Betriebsart | FM analog | FM analog (SA818: 12,5 oder 25 kHz, SA868S: nur 12,5 kHz) |
| Leistung | nur die Stufe, die unter der Grenze bleibt | niedrig oder hoch |

- Der Wechsel auf AFU fragt nach: **nur mit gültiger Zulassung und eigenem Rufzeichen**.
- Beim Wechsel speichert das Gateway sofort, startet die Funkseite neu, **prüft das Modul und schreibt es bei Abweichung neu**;
  FRN meldet danach das neue Band (Frequenz + Ton).
- Zurück auf Freifunk merkt sich das Gateway die letzte AFU-Frequenz – beim nächsten Wechsel auf AFU ist sie wieder da. Ohne
  gemerkte Frequenz startet AFU auf einem FM-Simplex-Kanal (2 m: 145,2875 MHz · 70 cm: 433,4500 MHz).
- Die Umschaltung auf der Seite 📡 SA818 Funkmodul gibt es weiterhin; beide wirken auf dieselbe Einstellung.

### ⚡ Sendeleistung – nur echte Stufen

<p align="center"><img src="screenshots/admin-cps-freifunk.png" width="760" alt="Freifunk PMR446: nur niedrig erlaubt">
<br><img src="screenshots/admin-cps-leistung-afu.png" width="760" alt="AFU: niedrig und hoch"></p>

| Modul | Umschaltung | Niedrig | Hoch | PMR446 (500 mW) | Freenet (1 W) | AFU |
|---|---|---|---|---|---|---|
| **SA868S** | per AT-Befehl (Software) | 24–26 dBm ≈ 251–398 mW | 31–33 dBm ≈ 1,26–2 W | niedrig | niedrig | niedrig/hoch |
| **SA818** | **nur H/L-Pin** auf der Platine | 27 dBm ± 1 dB ≈ 0,4–0,63 W | ≈ 30 dBm ≈ 1 W | H/L auf Masse | H/L auf Masse | Pin nach Wunsch |

Werte laut Datenblatt NiceRF, am Antennenanschluss. Die Grenzen von PMR446 und Freenet gelten als **ERP** – eine Antenne mit
Gewinn erhöht die abgestrahlte Leistung. Beim **SA818** zeigt die Seite die Stufen nur an: die Software kann den H/L-Pin
nicht umschalten. Ein Regler 0–500 mW bzw. 0–1 W wäre gelogen, darum gibt es ihn nicht. Bei den lizenzfreien Diensten gelten
außerdem die Gerätevorgaben der Allgemeinzuteilung.

### 📒 Kanalspeicher

<p align="center"><img src="screenshots/admin-cps-kanalspeicher.png" width="900" alt="Kanalspeicher mit Freifunk-Kanälen und Relais"></p>

- **➕ Aktuelle Einstellung speichern** legt den jetzigen Kanal bzw. die AFU-Frequenz mit Tönen und Squelch als Eintrag an.
- **▶** stellt einen Eintrag sofort ein (AFU-Einträge fragen nach der Zulassung), **✏️** benennt um, **🗑️** löscht.
- Suche über Name, Ort, Locator, Frequenz. Der aktive Kanal ist grün markiert. Höchstens 500 Einträge.
- **⬇️ CHIRP-CSV** gibt den Kanalspeicher im CHIRP-Format aus (für CHIRP und viele Handfunkgeräte).

### 📥 Frequenzlisten und RepeaterMap importieren

<p align="center"><img src="screenshots/admin-cps-import.png" width="900" alt="Vorschau vor dem Import"></p>

**📥 Frequenzliste / RepeaterMap importieren** nimmt eine Datei (höchstens 1 MB) und zeigt zuerst eine **Vorschau**: wie
viele Einträge passen, welche übersprungen werden und warum. Dann **➕ Anhängen** oder **♻️ Kanalspeicher ersetzen**.

| Format | Erkennung | Beispiel |
|---|---|---|
| **CHIRP-CSV** | Spalten `Location, Frequency, Duplex, Offset` | Export aus CHIRP oder RepeaterBook |
| **CSV mit Kopfzeile** | Trenner `;` `,` Tab; Dezimalkomma geht | `Rufzeichen;QRG;Ablage;CTCSS;Locator;Ort;Betriebsart` |
| **JSON** | Liste oder `{"relais": […]}` / `{"repeaters": […]}` | `{"callsign":"DB0XY","output":438.65,"input":431.05,"ctcss":"67.0","mode":"FM"}` |

Erkannte Spaltennamen (Groß-/Kleinschreibung egal): Name/Rufzeichen/Call · Ausgabe/QRG/Output/Frequency (Relais sendet =
dein RX) · Eingabe/Input · Ablage/Offset/Shift (MHz oder kHz) · CTCSS/Subton/Tone · Locator · Ort/City/QTH · Lat/Lon ·
Betriebsart/Mode · Kommentar. Für Relais gilt: **TX des Gateways = Eingabe**, **RX = Ausgabe**.

Übersprungen werden: **digitale Relais** (DMR, D-STAR, C4FM/YSF, M17, TETRA …) – das Modul kann nur FM –, Frequenzen
außerhalb des Bands des Moduls (ein 70-cm-Modul nimmt keine 2-m-Relais) und Einträge ohne Frequenz. Gemischte Relais
(„FM/DMR“) werden übernommen. PMR446- und Freenet-Frequenzen landen als Freifunk-Kanal.

**📍 Eigener Locator** (z. B. JO42 oder JO42AB): damit zeigt die Liste die **Entfernung** zu jedem Relais und sortiert danach.
Leer = der Locator aus dem FRN-Ort (z. B. „Minden - JO42“).

### 👤 Profile – Grundeinstellungen sichern und voreinstellen

<p align="center"><img src="screenshots/admin-cps-profile.png" width="900" alt="Profile mit Voreinstellung"></p>

- **💾 Grundeinstellung als Profil sichern**: Band, Freifunk/AFU, Kanal bzw. Frequenz, Töne, Kanalbreite, Leistung, Squelch,
  Lautstärke, Filter, Schwanzton, Prüfung beim Start, S-Meter-Kalibrierung, Schnittstelle und der ganze Kanalspeicher.
- **⭐ Voreinstellung**: ein Profil ist die Voreinstellung (das erste gesicherte wird es automatisch).
  **↩️ Auf Voreinstellung zurücksetzen** lädt es und schreibt das Modul neu.
- **▶ Laden** stellt ein Profil ein, **⬇️** lädt es als Datei herunter, **🗑️** löscht es. Höchstens 20 Profile.
- **📥 Profil-Datei laden** übernimmt eine Datei (auch von einem anderen Gateway) als neues Profil – mit Vorschau. Die
  Schnittstelle (`/dev/tty…`) übernimmt das Gateway beim Laden nicht, sie bleibt die eigene.
- **⬇️ Aktuelle Einstellung als Datei** sichert den Stand sofort, ohne ein Profil anzulegen.
- Dateiformat `n8-gateway-cps` (JSON, Version 1) – jede Datei wird vor dem Speichern geprüft (Band, Frequenz im Band,
  Töne, Squelch); eine fremde oder kaputte Datei lehnt das Gateway mit Klartext ab.

### 🗺️ Bandpläne

<p align="center"><img src="screenshots/admin-cps-bandplan.png" width="900" alt="Bandplan 70 cm mit Markierung der Sendefrequenz"></p>

Im AFU-Modus zeigt die CPS das Band als Balken: **grün** = Segmente mit FM, **grau** = CW/SSB/Baken/Satelliten, **magenta** =
deine Sendefrequenz. Darunter steht das Segment, und eine Warnung, wenn dort kein FM vorgesehen ist.

- Eingebaut: **IARU Region 1 (vereinfacht)** für 2 m und 70 cm und **Lizenzfrei** (PMR446, Freenet). Maßgeblich ist immer
  der aktuelle Bandplan des DARC/der IARU.
- **📥 Bandplan importieren**: CSV `von;bis;nutzung;fm` (fm = ja/nein, leer = aus dem Text erraten) oder JSON
  `{"name": "…", "segments": [{"from": 438.0, "to": 440.0, "label": "FM-Relais", "fm": true}]}`. Bis zu 10 eigene Pläne.
- **⬇️ Bandplan als JSON** gibt die eigenen Pläne (oder den eingebauten als Vorlage) aus.

## 📻 Funkgerät & Interface

![Funkgerät & Interface](screenshots/admin-funkgeraet.png)

| Feld | Bedeutung |
|---|---|
| Funkseite aktiv | aus = nur FRN, kein Funk |
| Platine | automatisch erkannt (Raspberry Pi, Orange Pi Zero, Orange Pi Zero 2/3) – bestimmt Vorschläge und die Pinbelegung |
| Soundkarte Aufnahme / Wiedergabe | leer = automatisch die erste CM108/CM119-Soundkarte; sonst ALSA-Gerät wählen (**🔄 Geräte neu suchen**) |
| Aufnahme-/Wiedergabe-Pegel (%) | Mischpult der Soundkarte, wird beim Start gesetzt |
| **PTT** | **GPIO** (Leitung am 40-Pin-Header) · **CM108** (GPIO der USB-Soundkarte, meist GPIO3) · **seriell** (RTS oder DTR) · keine (nur hören) |
| **Squelch** | **GPIO** (SA818: Pin SQ, bei Empfang LOW → *invertieren* an) · **CM108** (Lautstärketaste Volume-/Volume+) · **seriell** (CTS/DSR/DCD/RI) · **keine – dann VOX** |
| PTT-Vorlauf / -Nachlauf (ms) | Zeit, bis das Funkgerät nach dem Tasten wirklich sendet, bzw. Halten nach dem letzten Ton |
| Squelch-Nachlauf, Sperrzeit nach dem Senden | gegen Abhacken und Echos |
| Sende-Höchstdauer (s) | Schutz gegen Dauerträger |
| Frequenz / Ton (ohne SA818) | nur für die Anzeige und das FRN-Band – mit SA818 kommt beides vom Modul |
| Quittungston | kurzer Ton aufs Funkgerät nach einem FRN-Durchgang |
| Vorführmodus | ohne Soundkarte und Interface – zum Ausprobieren, es wird nichts gesendet |

Unten: **📢 PTT-Test 2 s mit 1-kHz-Ton** (mit Warntafel), **Squelch simulieren**, **🔇 Nur hören** (Senden sperren) und
die **Pinbelegung** der Platine mit der Leitungsnummer jedes Pins.

## 🔌 Anschluss am 40-Pin-Header

SA818 (bzw. fertige Platinen wie „SA818 HAT“) – **3,3 V-Logik**, das Modul selbst braucht 3,3–4,5 V mit bis zu 1 A
beim Senden (eigene Versorgung oder kräftiger 5-V-Pin über Regler).

| SA818-Pin | Funktion | Raspberry Pi | Orange Pi Zero (H2+/H3) | Orange Pi Zero 2/3 (H616/H618) |
|---|---|---|---|---|
| RXD | UART vom Gateway | Pin 8 (TXD, GPIO14) | Pin 8 (UART1 TX, PG6) | Pin 8 (UART5 TX, PH2) |
| TXD | UART zum Gateway | Pin 10 (RXD, GPIO15) | Pin 10 (UART1 RX, PG7) | Pin 10 (UART5 RX, PH3) |
| PTT | Senden (LOW = senden) | Pin 32 (GPIO12), *invertieren* an | Pin 12 (PA7 = 7) – VoltNode, über Transistor | z. B. Pin 7 (PC9 = 73) |
| SQ | Squelch (LOW = Empfang) | Pin 36 (GPIO16), *invertieren* an | Pin 26 (PA10 = 10) – VoltNode, über Transistor | z. B. Pin 11 (PC6 = 70) |
| AF_OUT | NF zum Mikrofoneingang der USB-Soundkarte | – | – | – |
| MIC_IN | NF vom Kopfhörerausgang der USB-Soundkarte (über Spannungsteiler) | – | – | – |
| H/L | Leistung (offen = hoch, GND = niedrig) | – | – | – |
| PD | Power-Down (HIGH = an) | 3,3 V | 3,3 V | 3,3 V |

**VoltNode** (SA818-Aufsatz für den Orange Pi Zero, [github.com/dhartmann1979/VoltNode](https://github.com/dhartmann1979/VoltNode)):
UART1 an Pin 8/10 (`/dev/ttyS1`), **PTT an Pin 12 (PA7 = Leitung 7)** und **Squelch an Pin 26 (PA10 = Leitung 10)**,
beide über Transistorstufen und damit **aktiv high** (nicht invertieren). Ton über den analogen Codec des Orange Pi Zero
(Line-Out → MIC_IN, AF_OUT → MIC1), keine USB-Soundkarte nötig. Diese Werte setzt die Vorbelegung „VoltNode“ im
[Image-Builder](IMAGE.md) bzw. `N8G_PRESET=voltnode` im Installer.

**ASUS Tinker Board / S:** SA818 an UART1 Pin 8/10 (`/dev/ttyS1`), I2C1 Pin 3/5, SPI2 Pin 19/21/23/24; die serielle
Konsole bleibt auf UART2 (Pin 32/33). Jede GPIO-Bank ist ein eigener `gpiochip`, Leitung = Gruppe × 8 + Nummer
(z. B. GPIO5_B2 = gpiochip5, Leitung 10).

**NanoPi NEO / NEO2 / NEO2 Black:** SA818 an UART1 Pin 8/10 (`/dev/ttyS1`), I2C0 Pin 3/5, SPI0 Pin 19/21/23/24.
Vorbelegung: PTT Pin 12 (PA6 = Leitung 6), Squelch Pin 7 (PG11 = Leitung 203), beide invertiert (SA818 direkt). Ton über den
eingebauten Codec an der 4-poligen Audio-Leiste – beim NEO 1 LINEOUT-L, 2 LINEOUT-R, 3 MICIN1N, 4 MICIN1P; beim NEO2
1 MIC-P, 2 MIC-N, 3 LINEOUT-R, 4 LINEOUT-L.

**Radxa ROCK Pi S:** Die Konsole liegt auf UART0 (Header 1, Pin 8/10), das SA818 deshalb an **UART3 auf Header 2
(Pin 39/40, `/dev/ttyS3`)**. Vorbelegung: PTT Pin 12 (GPIO2_A5), Squelch Pin 16 (GPIO2_B2), beide auf `gpiochip2`; Display
DC/RST auf Pin 15/13 (`gpiochip0`). I2C1 und SPI2 schaltet der Installer mit einem eigenen User-Overlay ein
(`/boot/overlay-user/n8-rk3308-i2c1-spi2.dtbo`). Ton über den Codec auf Header 2: LINEOUT_L Pin 52, MICP1 Pin 50, MICN1 Pin 49.

Schaltpläne für jede Platine zeigt der [Image-Builder](IMAGE.md) im Schritt **Verdrahtung**.

**Leitungsnummer:** Raspberry Pi = BCM-Nummer. Orange Pi: (Bank − A) × 32 + Nummer, z. B. PA7 = 7, PG6 = 6 × 32 + 6 = 198,
PC9 = 2 × 32 + 9 = 73. Die Tabelle im Webinterface rechnet das für jeden Pin aus. Pins von UART, I2C und SPI nicht für
PTT/Squelch verwenden.

**Display:** I2C an Pin 3 (SDA) und 5 (SCL), 3,3 V an Pin 1, GND an Pin 6 (Zeichen-LCD mit I2C-Adapter: VCC an **5 V**,
Pin 2/4 – Pegel beachten, siehe [DISPLAY.md](DISPLAY.md#zeichen-lcd-162--204-an-i2c)). SPI an Pin 19 (MOSI), 23 (SCLK),
24 (CE0) plus DC und RST an freie GPIOs (Standard 24/25 = Raspberry Pi Pin 18/22). HDMI/DSI: einfach anstecken.

### 📌 Belegung übernehmen

Für den **Orange Pi Zero** (VoltNode-Belegung, siehe unten) und den **Raspberry Pi** gibt es eine fertige Vorbelegung:
PTT, Squelch, SA818-UART, I2C-Bus fürs Display und die Status-LEDs. Der Installer setzt sie bei einer Neuinstallation von
selbst, der Assistent bietet sie im Schritt *Interface* an, und unter 📻 Funkgerät & Interface bzw. 💡 Status-LEDs steht
der Knopf **📌 Belegung übernehmen**. Danach ist jede Leitung weiter frei einstellbar – auf dem Raspberry Pi kann jeder
freie GPIO für PTT, Squelch und LEDs genommen werden. Konsole: `$CLI board-preset` (erkannte Platine) oder
`$CLI board-preset rpi`.

## 🧷 Orange Pi Zero mit VoltNode-Belegung

Die Vorbelegung für den Orange Pi Zero folgt der Platine **[VoltNode](https://github.com/dhartmann1979/VoltNode)**
(SA818-Platine, die auf den Orange Pi Zero gesteckt wird; Belegung wie bei SVXLink/ROLink). Damit läuft eine VoltNode ohne
weitere Einstellungen:

| Signal | Header-Pin | Leitung | Schaltung auf der VoltNode | Einstellung |
|---|---|---|---|---|
| PTT | 12 (PA7) | 7 | NPN-Transistor zieht PTT des SA818 auf GND, Hardware-LED „TX“ | GPIO, nicht invertiert (HIGH = senden) |
| Squelch (COS) | 26 (PA10) | 10 | PNP-Transistor am SQ-Ausgang, 10 kΩ nach GND, Hardware-LED „RX“ | GPIO, nicht invertiert (HIGH = Empfang), Pull-down |
| SA818 RXD/TXD | 8 / 10 | UART1 | direkt | `/dev/ttyS1`, 9600 Baud |
| NF Funk → Gateway | Audio-Stiftleiste MIC1P | – | AF_OUT über Koppelkondensator | Soundkarte des Orange Pi (Codec) |
| NF Gateway → Funk | Audio-Stiftleiste LINEOUT_R | – | über Spannungsteiler an MIC_IN | Soundkarte des Orange Pi (Codec) |
| Status-LEDs | 7 (PA6), 16 (PA19), 18 (PA18) | 6, 19, 18 | an freien Pins nachrüsten (LED + 330 Ω nach GND) | Betrieb (Herzschlag), FRN, Fehler |

I2C0 an Pin 3/5 bleibt frei fürs OLED (I2C-Bus **0**).

## 🔊 Audio: Soundkarte, Mischpult, Pegel

![Audio](screenshots/admin-audio.png)

Alles rund um den Ton zum und vom Funkgerät an einer Stelle (**⚙️ Admin → 📡 Betrieb → 🔊 Audio**). Regler wirken
**sofort**, ohne Neustart, und werden in der Datenbank gespeichert – beim Start setzt das Gateway sie wieder.

**🎛️ Soundkarte** – Kacheln mit allen gefundenen Karten und ihrer Art:

| Karte | erkannt an | Hinweis |
|---|---|---|
| 🎧 USB-Soundkarte CM108/CM119 | „USB Audio Device“, „C-Media“, Karte `Device` | Aufnahme über **Mic**, Wiedergabe über **Speaker**, Karten-AGC aus |
| 🍊 Analoger Codec des Orange Pi (H2+/H3) | „H3 Audio Codec“, Karte `Codec` | Aufnahme MIC1 (**Mic1**, **Mic1 Boost**, **ADC Gain**), Wiedergabe LINEOUT (**Line Out**, **DAC**) – VoltNode |
| 🍓 Kopfhörerausgang Raspberry Pi | „bcm2835 Headphones“ | nur Wiedergabe – für Aufnahme eine CM108 |
| 📺 HDMI | „hdmi“ | für Funk ungeeignet |

**🔍 Automatische Erkennung:** Das Gateway sucht die beste Karte fürs Funkgerät – sie muss aufnehmen und wiedergeben
können; CM108 vor Orange-Pi-Codec vor anderen USB-Karten, nie HDMI oder der Kopfhörerausgang des Raspberry Pi. Steht
noch „default“ oder fehlt die eingestellte Karte, zeigt die Seite den Vorschlag mit **✔ Diese Karte verwenden**;
**🔍 Automatisch wählen** geht jederzeit. **🔌 Hotplug:** Ein- und Ausstecken erkennt das Gateway von selbst (Meldung
im Ereignisprotokoll, die Seite lädt die Liste neu); ist die gewählte Karte wieder da, öffnet es sie neu – ohne Neustart.

Darunter **Aufnahme** und **Wiedergabe** wählen, **Puffer** (80 ms) und **Mischpult beim Start setzen**.

**🎚️ Aufnahme-Kanal:** *Mono-Mix* (beide Kanäle gemittelt), *Links* oder *Rechts*. Am Orange-Pi-Codec hängt das
Funkgerät oft nur an einem Kanal – Mono-Mix kostet dann 6 dB und mischt Rauschen dazu. **🔍 Kanal erkennen** hört 3 s
zu (bitte sprechen oder Squelch öffnen), vergleicht links und rechts und stellt den Kanal mit dem Ton ein; die Balken
die VU-Meter *L* und *R* zeigen beide Seiten live. Dieselbe Wahl steht als **L · MIX · R** oben im Kanalzug
*Vom Funkgerät*. Wirkt sofort.

![Aufnahme-Kanal](screenshots/admin-audio-kanal.png)
**💾 Soundkarte übernehmen** – ein Wechsel der Karte wirkt nach dem Neustart des Gateways (Hinweisbalken).

**🎚️ Mischpult** – die Audio-Seite sieht aus wie ein echtes Mischpult. Jeder Weg ist ein **Kanalzug** mit senkrechtem
**Fader**, Skala, Wertanzeige (dB, sonst %), **VU-Meter** daneben und den Knöpfen **unter dem Regler**; unten steht der
Name wie auf einem Klebestreifen. Von links nach rechts:

| Kanalzug | Fader | Knöpfe unter dem Regler | VU-Meter |
|---|---|---|---|
| 🎙️ **Vom Funkgerät** | Aufnahme-Regler der Karte (Codec: ADC Gain, CM108: Mic) | **REC** = Aufnahme-Schalter der Karte (Codec: Mic1, CM108: Mic), oben **L · MIX · R** und 🔍 Kanal erkennen | L und R, mit VOX-Schwelle |
| 📡 **Funk → FRN** (digital) | −20 … +20 dB im Gateway | **MUTE** (FRN hört Stille, der Durchgang bleibt) · **0 dB** | nach dem Regler |
| 📻 **FRN → Funk** (digital) | −20 … +20 dB im Gateway | **MUTE** (PTT bleibt, der Ton ist still) · **0 dB** | vor der Karte |
| 🔈 **Zum Funkgerät** | Wiedergabe-Regler der Karte (Codec: Line Out, CM108: Speaker) | **MUTE** = Wiedergabe-Schalter der Karte aus | Ausgang |
| **MASTER** | – | LEDs SQL, PTT, KARTE, CLIP | groß: IN L, IN R, OUT mit Zahlen |

**REC** leuchtet rot, wenn die Karte aufnimmt, **MUTE** gelb, wenn der Weg stumm ist. Die **VU-Meter** laufen flüssig:
das Gateway schickt über eine eigene Verbindung (`/ws/sound`) 25 Pegel je Sekunde, der Browser zeichnet sie mit jeder
Bildschirmaktualisierung – schnell hoch, 24 dB/s zurück, Spitzenwert hält 1,5 s. Segmente grün bis −18 dBFS, gelb bis
−6, rot darüber; die **CLIP**-LED über dem Meter leuchtet 2 s nach einer Übersteuerung. Fader wirken schon beim Ziehen
und werden gespeichert; ein Doppelklick auf einen digitalen Fader stellt 0 dB.

![Mischpult](screenshots/admin-audio-mischpult.png)

![Kanalzug „Vom Funkgerät“](screenshots/admin-audio-kanalzug.png) ![MASTER](screenshots/admin-audio-pegel.png)

**🎛️ Spektrum vom Funkgerät** – 64 Bänder von 0 bis 4 kHz (Mel-Skala, unten feiner), etwa achtmal pro Sekunde, mit
Spitzenhaltung (1 s) und einem **Wasserfall** darunter, der die letzten Sekunden zeigt. Rot hinterlegt: unter 300 Hz
(CTCSS und Brummen), grün: Sprache 300–3000 Hz. Oben rechts die **Spitzenfrequenz** – beim Testton vom zweiten Funkgerät
auf wenige Hz genau. So sieht man beim Auspegeln sofort, ob CTCSS durchkommt, ob der Ton dumpf ist oder ob ein Brummen stört.

![Spektrum](screenshots/admin-audio-spektrum.png)

**🎛️ Kanalzüge der Karte** – darunter alle Regler der gewählten Karte als Kanalzüge, wie `alsamixer`, nur im Browser:
Regler mit Aufnahme- und Wiedergabe-Lautstärke bekommen zwei Fader (**REC** und **MON** = Mithören), der Aufnahme-Schalter
wird zum **REC**-Knopf, der Wiedergabe-Schalter zu **MUTE**, reine Schalter zu **AN/AUS**, Auswahlfelder (z. B.
*Line Out Source*) stehen oben im Zug. Die für den Funkbetrieb wichtigen Züge stehen vorne, alle anderen unter
*Alle Kanalzüge der Karte*. 💾 im Namen heißt: wird beim Start gesetzt.

![Kanalzüge der Karte](screenshots/admin-audio-kanalzuege.png)

- **⭐ Empfohlene Einstellung** setzt die bewährte Grundeinstellung der Kartenart, z. B. beim Orange-Pi-Codec Line Out
  81 % an, DAC 100 % an, Mic1 nimmt auf, **Mic1 als Wiedergabe aus**, Mic1 Boost niedrig, ADC Gain 57 %; bei der CM108
  Speaker 70 %, Mic Aufnahme 50 %, **Mic als Wiedergabe aus**, AGC der Karte aus.
- **💾 Alle Regler speichern** übernimmt den aktuellen Stand der ganzen Karte (auch was am Gerät mit `alsamixer` gestellt
  wurde), **↺ Gespeichertes verwerfen** vergisst ihn – dann setzt der Start wieder nur die einfachen Pegel in % aus
  📻 Funkgerät & Interface.
- **Warnungen** zeigen typische Fehler sofort an: Mithör-Weg an (der Empfang läuft direkt zurück zum Funkgerät), Mic
  nimmt nicht auf, Line Out/Speaker stumm, Karten-AGC an.

![Warnungen im Werkszustand](screenshots/admin-audio-warnungen.png)

**🎯 Einpegeln** – jemand spricht auf der Frequenz, **🎯 6 s messen** misst den Sprachpegel (RMS der Rahmen über −50 dBFS),
die Spitze und Übersteuerungen und vergleicht mit dem **Ziel** (Standard −20 dBFS). Ergebnis *passt*, *zu leise*,
*zu laut* oder *übersteuert* und ein **Vorschlag** für den Aufnahme-Regler der Karte (Codec: ADC Gain, CM108: Mic) in
echten Stufen, notfalls zusätzlich digital *Pegel Funk → FRN*. **✔ Übernehmen** stellt beides, danach zur Kontrolle
nochmal messen.

![Einpegeln](screenshots/admin-audio-einpegeln.png)

**🎧 Aufnahme-Test** nimmt 5 s direkt von der Soundkarte auf (vor AGC) und spielt sie im Browser ab, mit Hüllkurve
(gelb ab −6 dBFS, rot bei Übersteuerung). **🔊 Testton** (Hz, dBFS, Dauer) geht *ohne PTT* nur auf den Ausgang – zum
Messen mit Kopfhörer oder Oszilloskop – oder **mit PTT** übers Funkgerät (nur mit bestätigter Warntafel: nie ohne
Antenne!).

**🎙️ VOX** – ein/aus (**Standard: aus**), Schwelle, Ansprech- und Haltezeit; wirkt sofort. Die Schwelle steht als pinke
Linie in den VU-Metern L/R. Dieselben Werte stehen auch unter 🎙️ VOX & Kennung. Die digitalen Pegel *Funk → FRN* und
*FRN → Funk* sind jetzt Fader im Mischpult.

## 🎙️ VOX & Kennung

![VOX & Kennung](screenshots/admin-vox.png)

**VOX ist ab Werk aus.** Sie ist nur für Funkgeräte ohne Squelch-Leitung gedacht und wirkt nur, wenn unter 📻
Funkgerät & Interface *Squelch: keine – dann VOX* gewählt ist. Dann öffnet die Strecke Funk → FRN, sobald der Ton vom
Funkgerät lauter als die **VOX-Schwelle** (dBFS) ist, mit **Ansprechzeit** und **Haltezeit**.

**Kennung:** optional das Rufzeichen in Morse (CW) aufs Funkgerät, *Alle … Minuten* / *Nur nach Betrieb*, Tempo (WpM),
Tonhöhe, Pegel. Leer = FRN-Rufzeichen. **📢 Kennung jetzt senden** (mit Warntafel).

## 💡 Status-LEDs

![Status-LEDs](screenshots/admin-status-leds.png)

Bis zu **8 LEDs** an freien GPIO-Pins. Jede LED bekommt eine **Funktion**, eine **Leitung** (GPIO-Nummer wie bei
PTT/Squelch; −1 = nur in der Oberfläche) und die **Logik** (*aktiv low*, wenn die LED zwischen 3,3 V und Pin hängt).
LED immer mit Vorwiderstand (330 Ω–1 kΩ) anschließen, ein GPIO liefert höchstens wenige mA.

| Funktion | Leuchtet … |
|---|---|
| Betrieb / Betrieb (Herzschlag) | dauernd bzw. zweimal kurz pro Sekunde, solange das Gateway läuft |
| Senden (PTT) | während das Gateway das Funkgerät tastet |
| Empfang (Squelch offen) | solange der Squelch offen ist |
| FRN verbunden | an = verbunden, blinkt = verbindet gerade |
| Funkseite bereit | an = Soundkarte und Steuerleitungen bereit, blinkt = startet bzw. offline |
| SA818 in Ordnung | an = Modul geprüft, blinkt = Fehler, flackert = Prüfung läuft |
| **RS232-/Seriell-Interface** | an = Schnittstelle offen, flackert bei PTT/Squelch über RTS/DTR/CTS …, blinkt = Fehler |
| **CM108-Soundkarte** | an = CM108 bereit, flackert bei PTT/Squelch über die Soundkarte, blinkt = Fehler |
| GPIO-Interface | wie oben, für PTT/Squelch über GPIO |
| Fehler | eine Verbindung ist länger als *Fehler-LED nach … s* weg, Interface- oder Display-Fehler |
| Antenne nicht bestätigt | blinkt, bis die Warntafel bestätigt ist |

**💡 Test** lässt eine LED 3 s leuchten. Die Seite warnt, wenn eine Leitung schon für PTT, Squelch oder das Display belegt
ist oder zu UART/I2C/SPI gehört. Gespeicherte Änderungen wirken sofort, ohne Neustart.

Dieselben Zustände zeigt die **Live-Ansicht** oben rechts im Funkgerät (RS232, CM108, GPIO, ERR – nur die Interfaces, die
tatsächlich benutzt werden):

![LEDs in der Live-Ansicht](screenshots/live-leds.png)

## 🖥️ Display

### 🔌 Hardware

![Display Hardware](screenshots/admin-display-hardware.png)

Von **0,91″ bis 10,1″**: Zeichen-LCD (16×2, 20×4) und OLED an I2C, OLED und TFT an SPI, große Displays über HDMI, DSI oder
einen SPI-Kerneltreiber (Framebuffer). Am einfachsten oben eine **Vorlage (Modell)** wählen – Treiber, Anschluss, Größe
und Versatz werden passend gesetzt, links erscheinen ein **Beispielbild** und der **Anschlussplan**. Alles Weitere –
Anschlusspläne, Pegelwandler beim Zeichen-LCD, Framebuffer-Overlays, alle Vorlagen mit Beispielbildern – steht in
**[📗 Displays von 0,91″ bis 10,1″](DISPLAY.md)**.

| Treiber | Typ | Bus | Größen |
|---|---|---|---|
| HD44780 + PCF8574 | Zeichen-LCD („1602“, „2004“) | I2C | 8×2, 16×2, 20×2, 16×4, 20×4, 40×2, 16×1 Zeichen |
| SSD1306 | OLED 0,49″–0,96″ einfarbig | I2C, SPI | 128×64, 128×32, 96×16, 64×48, 64×32 |
| SH1106 · SSD1305 · SSD1309 · CH1115 | OLED 1,3″–2,42″ | I2C, SPI | 128×64, 128×32, 128×128 |
| SH1107 | OLED 1,5″ hochkant | I2C, SPI | 128×128, 64×128, 80×128 |
| SSD1327 · SSD1325 · SSD1322 · SSD1362 | OLED Graustufen 1,5″–3,12″ | I2C/SPI | 128×128, 128×64, 256×64, 256×48, 256×32 |
| SSD1331 / SSD1351 | OLED Farbe 0,95″–1,5″ | SPI | 96×64 / 128×128, 128×96, 96×96 |
| PCD8544 · ST7567 · UC1701X | Grafik-LCD einfarbig (Nokia 5110 …) | SPI | 84×48, 128×64 |
| ST7735 | TFT 0,96″–1,8″ | SPI | 160×128, 160×80, 128×128 |
| ST7789 | TFT 1,14″–2,0″ (mit Versatz) | SPI | 240×240, 320×240, 240×135, 280×240, 320×170 |
| ILI9341 · ILI9486 · ILI9488 | TFT 2,2″–3,5″ | SPI | 320×240 · 480×320 |
| Framebuffer `/dev/fbN` | HDMI, DSI, SPI mit Kerneltreiber (ST7796 …) | – | 320×240 bis 1920×1080 (5″, 7″, 10,1″ …) |

I2C: Bus (Raspberry Pi 1, Orange Pi Zero 0, Zero 3 3), Adresse (OLED meist 0x3C, Zeichen-LCD 0x27/0x3F –
**🔎 Suchen** scannt den Bus und sagt, was gefunden wurde). Zeichen-LCD: *Hintergrundlicht am Adapter* normal/umgekehrt.
SPI: Port/Gerät (CE), Takt, DC-, RST- und Hintergrundlicht-Leitung, Versatz, BGR, Farben invertieren, Drehen 0/90/180/270°.
Framebuffer: Gerät (`/dev/fb0` HDMI/DSI, `/dev/fb1` SPI-Panel, **🔎 Erkennen** listet alle mit Auflösung).
**🔄 Display neu starten** übernimmt Hardware-Änderungen ohne Neustart des Gateways.

![Zeichen-LCD einrichten](screenshots/admin-display-zeichen-lcd.png)

### 🎨 Stil & Optik

![Display Stil & Optik](screenshots/admin-display-stil.png)

Eigene Kategorie mit **Live-Vorschau** (echte Daten des Gateways, Umschalter *Live / Ruhe*). Was hier geändert wird,
übernimmt das Display beim Speichern **ohne Neustart**.

| Einstellung | Auswahl |
|---|---|
| Farbstil | N8 Nacht · OLED Schwarz · Bernstein-LCD · Grün-LCD · Arktis Weiß · Hoher Kontrast |
| Schrift | Rajdhani (N8) · Inter · JetBrains Mono · … |
| Aufteilung | Standard (Sprecher, Frequenz, Pegel) · Groß (Rufzeichen so groß wie möglich) · Pegel (große Pegelanzeige mit Verlauf) · Minimal |
| In Ruhe zeigen | Status (Frequenz, Raum, zuletzt gehört) · Uhr · N8-Logo |
| Kopfzeile, OLED-Farbe (Vorschau), Invertiert | |
| Anzeigen | Uhrzeit · Frequenz/Kanal · FRN-Raum · Pegel · IP-Adresse (nur angemeldet sichtbar) |
| Helligkeit / Kontrast, Abdunkeln nach … s, Ausschalten nach … s | schont OLEDs |
| Pixelversatz jede Minute | gegen Einbrennen |
| Bilder je Sekunde beim Sprechen | Standard 8 |

Ab 480×320 schaltet die Anzeige auf die **große Aufteilung** (Sprecherkarte, Pegel mit Verlauf, „Zuletzt gehört“).
Beim **Zeichen-LCD** gibt es statt Farbstil und Schrift die **Farbe des Moduls** (nur Vorschau/Live-Ansicht);
*Abdunkeln* schaltet dort das Hintergrundlicht aus. Die Vorschau hat zusätzlich *Beispiel Funk* und *Beispiel FRN*.

| | | |
|---|---|---|
| ![LCD 16×2](screenshots/display-lcd1602.png) | ![LCD 20×4](screenshots/display-lcd2004-gruen.png) | ![SSD1306 128×64](screenshots/display-ssd1306-128x64.png) |
| Zeichen-LCD 16×2 | Zeichen-LCD 20×4 (gelbgrün) | SSD1306 128×64 |
| ![ST7789 240×240](screenshots/display-st7789-240x240.png) | ![ILI9486 480×320](screenshots/display-ili9486-480x320.png) | ![HDMI 1280×800](screenshots/display-hdmi-1280x800.png) |
| ST7789 240×240 | 3,5″ 480×320 | 10,1″ HDMI 1280×800 |

### 🖼️ Beispiele & Größen

![Beispiele & Größen](screenshots/admin-display-beispiele-oben.png)

Alle Vorlagen von 0,91″ bis 10,1″ mit dem eingestellten Farbstil und Beispieldaten, umschaltbar *Funk → FRN*,
*FRN → Funk*, *Ruhe*. **Übernehmen** setzt die Vorlage (Pins bleiben). Übersicht als Bild:
[display-uebersicht.png](screenshots/display-uebersicht.png).

In der Live-Ansicht spiegelt die Karte **Display** das Gerätedisplay (`/api/display.png`, ohne IP-Adresse für nicht
angemeldete Besucher).

## 🎚️ Klang & AGC

![Klang & AGC](screenshots/admin-klang.png)

(Bis 0.6.0 hieß diese Seite *Audio & AGC*. Soundkarte, Mischpult und Pegel stehen jetzt unter [🔊 Audio](#-audio-soundkarte-mischpult-pegel).)

Klangaufbereitung – **wirkt sofort, ohne Neustart**:

```
FRN ─▶ Tiefen-Filter · Mitten · Höhen ─▶ Brumm-Filter 300 Hz ─▶ AGC ─▶ Limiter ─▶ Funkgerät (Mikrofon-Eingang)
Funk ─▶ Hochpass 300 Hz (CTCSS-Reste, Brummen) ─▶ AGC ─▶ Limiter ─▶ FRN (GSM)
```

Seit 1.10.0 regelt **nur eine AGC je Durchgang** (die des Ziels). Vorher regelten Eingang und Ausgang hintereinander –
leises Brummen in den Sprechpausen wurde so zweimal um bis zu 15 dB angehoben und war beim Senden deutlich zu hören.
Beide Hochpässe arbeiten mit 24 dB/Oktave: 100 Hz (Netzbrummen) ist rund 38 dB leiser, Sprache ab 300 Hz bleibt.

| Einstellung | Standard | Wirkung |
|---|---|---|
| AGC Eingang/Ausgang FRN und Funk | an | regelt auf den Zielpegel – leise und laute Stationen kommen gleich laut an |
| Zielpegel Eingang / Ausgang | −20 / −18 dBFS | |
| Höchste Verstärkung / Absenkung | 15 / 20 dB | Grenzen der Regelung |
| Angriff / Rückstellung | 10 / 300 ms | |
| Torschwelle | −42 dBFS | darunter werden Brummen und Rauschen nicht hochgezogen (bis 1.9.1: −50; wer den alten Wert nie geändert hat, bekommt den neuen beim Update) |
| Limiter-Decke | −1 dBFS | nichts übersteuert |
| FRN: Tiefen-Filter, Mitten, Höhen | 120 Hz, +3 dB, +2 dB | GSM klingt dumpf |
| Funk: Hochpass | 300 Hz | CTCSS und Brummen raus, bevor es nach FRN geht (24 dB/Oktave) |
| Senden: Brumm-Filter | 300 Hz | Hochpass vor dem Mikrofon-Eingang des SA818 bzw. Funkgeräts: Brummen und Gleichanteil raus (24 dB/Oktave), 0 = aus |

![Brumm-Filter und Torschwelle](screenshots/admin-klang-brummfilter.png)

**Brummschutz im Mischpult (🔊 Audio):** Bei jedem Öffnen der Soundkarte schaltet das Gateway die Mithör-Wege aus –
Codec *Mic1*, *Mic2*, *Line In* als Wiedergabe (sonst gehen sie mit *Mic1 Boost* verstärkt auf LINEOUT und damit an den
Mikrofon-Eingang des SA818), CM108 *Mic* als Wiedergabe und ihre *AGC*. Das gilt auch, wenn im Mischpult etwas anderes
gespeichert ist; im Ereignisprotokoll steht dann „… Mithören aus (Brummschutz)“.

## 🌐 FRN
Server, Backup-Server, Konto, Rufzeichen/Name (erscheint im FRN-Raum als „Rufzeichen, Name“), Raum. Client-Typ und Band/Kanal ergeben sich aus der Betriebsart (Gateway: Typ 1 mit Frequenz und Ton aus SA818 bzw. Funkgerät). *Ende-Erkennung RX* ist die Zeit ohne Sprachpaket, nach der ein Durchgang als beendet gilt. 

### 🏠 Raum aus dem Auswahlmenü
**Raum (Net)** ist ein Auswahlmenü mit den Räumen des eingetragenen FRN-Servers (mit Anzahl der Stationen, wenn bekannt).
Die Liste wird beim Öffnen von *FRN* und nach jeder Änderung von Server/Port ausgelesen, **🔄** liest sie neu. Quellen:

1. **aktuelle Verbindung** – ist das Gateway mit diesem Server verbunden, nimmt er die Raumliste, die der Server nach dem Login schickt;
2. **Dashboard** – hat der Server ein ADN-FRN-Server-Dashboard, kommt die Liste von dort (mit Stationszahl, ohne versteckte Räume);
3. **kurze FRN-Anmeldung** – sonst meldet sich das Gateway mit dem eingetragenen Konto kurz an, liest die Liste und meldet sich ab.
   Das passiert nicht, solange er mit demselben Konto schon online ist (der System Manager erlaubt jedes Konto nur einmal).

Ein versteckter oder neuer Raum, der nicht in der Liste steht: **✏️ Anderer Raum …** wählen und den Namen eintippen.

### 🔁 FRN Master & Backup – Master hat immer Vorrang

Mit **„Master & Backup erkennen, Master hat Vorrang“** (Standard an) fragt das Gateway das Dashboard des FRN-Servers
(ADN-FRN-Server ab 2.21, öffentliches `/api/info`), wer **Master** und wer **Backup** ist – z. B. Master
`frn.auf-der-nachtschicht.de`, Backup `frn-backup.auf-der-nachtschicht.de`. Dann gilt, egal welcher der beiden unter *Server* steht:

- **Master ist Priorität 1.** Beim Start und nach jeder Störung wird zuerst der Master versucht.
- **Fällt der Master aus**, geht es zum Backup (abwechselnd, Backoff 5 s → 2 min). Im Ereignisprotokoll und auf der FRN-Karte steht,
  auf welchem Server das Gateway gerade ist („· Master“ / „· Backup“).
- **Läuft das Gateway auf dem Backup**, prüft es **jede Minute**, ob der Master wieder wirklich bereit ist: FRN-Port erreichbar,
  Java-FRN-Server läuft (`/api/live`), keine Ablehnung durch den SystemManager, keine Wartung („An das Backup übergeben“). Nach
  **3 erfolgreichen Prüfungen hintereinander** wechselt es **zwischen zwei Durchgängen** (wartet höchstens 2 Minuten auf eine Pause)
  zurück zum Master: „FRN: Master … ist wieder bereit – wechsle vom Backup zurück zum Master“.
- Die Erkennung wird alle 10 Minuten und nach jeder Störung aufgefrischt; ändert sich die Rolle, folgt das Gateway.
- Tipp: Trag zusätzlich den **Backup-Server** ein. Dann findet das Gateway das Backup auch, wenn der Master samt Dashboard beim
  Start schon nicht erreichbar ist.
- Ohne ADN-Dashboard (anderer FRN-Server) oder mit ausgeschalteter Erkennung gilt wie bisher *Server* vor *Backup-Server*; die
  Rückkehr prüft dann nur, ob der FRN-Port des Servers erreichbar ist.

### 📋 FRN-Fehlerprotokoll – bei Problemen immer zuerst hier

Lehnt der FRN-Server die Anmeldung ab oder trennt er, nennt er den Grund meist nicht. Den schreibt der FRN System Manager in das
**öffentliche FRN-Fehlerprotokoll** von freeradionetwork.de (dort im Seitenmenü *Hilfe → Fehlerprotokoll*, direkt:
<http://log.freeradionetwork.de:60080/error_log.php>). N8 Gateway nutzt es an drei Stellen:

* **Admin → 📻 FRN → 📋 FRN-Fehlerprotokoll:** Einträge zu deinem **Rufzeichen** (Client) und deinen **FRN-Servern** (Server und
  Backup-Server) aus den letzten Einträgen des Protokolls – gleiche Meldungen zusammengefasst („7× seit 09:47“), mit deutscher Erklärung, was zu
  tun ist. Darunter **🔄 Neu laden** und **📋 Komplettes Fehlerprotokoll öffnen**.
* **Automatisch:** Nach jeder Ablehnung (`WRONG`/`BLOCK`), Trennung oder fehlgeschlagenen Verbindung schaut N8 Gateway nach ein paar Sekunden ins
  Protokoll (höchstens alle 2 Minuten) und schreibt den Grund ins **Ereignisprotokoll**, z. B.
  `FRN-Fehlerprotokoll (Login abgelehnt): Client N8GATE, N8 Gateway – wrong FRN password → Falsches FRN-Passwort – …`.
* **Diagnose:** `sudo /opt/n8gateway/install.sh --diagnose` gibt die Einträge zu Rufzeichen und Servern mit aus.

![FRN-Fehlerprotokoll](screenshots/admin-frn.png)

| Meldung im Protokoll | Bedeutung / was tun |
|---|---|
| `wrong FRN password` | Falsches FRN-Passwort – **📧 Passwort anfordern** und genau das zugeteilte Passwort mit derselben E-Mail und demselben Rufzeichen/Namen eintragen |
| `multiple connections at the same time with the same connection data are not permitted` | Mit denselben Zugangsdaten läuft schon eine Verbindung – zweite Instanz (alte Bridge, SvxLink, zweiter Server, Backup mit gleichen Daten) beenden |
| `not listening on specified port` | (Server) Port von außen nicht erreichbar – Firewall und Portweiterleitung (TCP) prüfen |

Das Protokoll zeigt nur die letzten etwa 100 Fehler des ganzen FRN-Netzes; ist es nicht erreichbar (Port 60080 ausgehend gesperrt), steht das als
Hinweis da.

### 📧 FRN-Passwort anfordern
Wer noch kein FRN-Konto hat: Rufzeichen, Name, E-Mail, Band/Kanal, Land und Ort („Ort - Ortsteil“) ausfüllen und **„📧 Passwort anfordern“** klicken. Die Werte aus dem Formular werden auch ohne Speichern genommen. Das Gateway registriert die Station beim **System Manager** (Standard `sysman.freeradionetwork.eu:10025`, einstellbar für eigene FRN-Netze), genauso wie das SvxLink-Skript `frn-register`. Ein Popup zeigt das Ergebnis:

| Popup | Bedeutung |
|---|---|
| ✅ Passwort angefordert | Registrierung angenommen – das Passwort kommt per E-Mail (auch Spam-Ordner prüfen), dann ins Feld „Passwort (FRN)“ eintragen und speichern |
| ⚠️ Bereits registriert | Rufzeichen/E-Mail ist schon vergeben – vorhandenes Passwort verwenden |
| ⚠️ Eingaben prüfen | z. B. ungültige E-Mail, Band/Kanal nicht im Format „PC Only“ / „Crosslink“ / „446.03125FM CTC131.8“, Ort ohne „ - “ – es wurde nichts gesendet |
| ⚠️ Keine Verbindung / Keine Antwort | System Manager nicht erreichbar |
| ⚠️ Abgelehnt | System Manager lehnt die Daten ab (Antwortcode wird angezeigt) |

Pro Minute ist eine Anforderung möglich.

## 🏠 Allgemein
| Feld | Bedeutung |
|---|---|
| Sperrzeit nach Aussendung | Nach dem Ende einer Durchsage nimmt das Gateway so lange nichts aus den Zielnetzen an (Ping-Pong-Schutz). Standard 600 ms |
| Time-Out-Timer | Maximale Dauer eines Durchgangs (Standard 180 s) |
| Hinweis-Banner / Links | erscheinen im Dashboard |
| Watchdog | Netz nach so vielen Sekunden offline komplett neu aufbauen (Standard 120 s) |
| Updateprüfung | stündlich zur vollen Stunde, Repository und Branch einstellbar |

Diese Werte wirken sofort; Web-Adresse und -Port erst nach *Dienst neu starten*.

### 🔊 Sprachansage des Rufzeichens (Standard: aus)
Am Anfang eines Durchgangs sagt eine Computerstimme (espeak-ng, offline, wird vom Installer mitinstalliert) das Rufzeichen der Station an; danach folgt der Ton. Das hören alle – egal mit welchem Programm sie zuhören.

| Feld | Bedeutung |
|---|---|
| Ansage nach FRN / Funk | wohin angesagt wird (Standard nur FRN) |
| Rufzeichen sprechen als | Buchstaben („De O Eins Te E Es Te“) oder NATO-Alphabet („Delta, Oscar, Eins …“) |
| Ansagetext | `{call}` = Rufzeichen, `{name}` = Name, z. B. `{call} {name}` |
| Je Station höchstens alle … Minuten | 0 = bei jedem Durchgang; z. B. 10 = nur beim ersten Durchgang nach 10 Minuten Pause |
| Auch ohne Rufzeichen | Stationen ohne Rufzeichen  mit dem Namen ansagen |
| Tempo, Lautstärke, Pause | Feinabstimmung; mit **▶ Ansage anhören** sofort im Browser probehören |

Wichtig: Der ganze Durchgang läuft um die Länge der Ansage verzögert (Buchstaben bei 7 Zeichen ≈ 2 s, NATO länger). Die Ansage wird im 20-ms-Takt vor den Ton gesetzt; folgt gleich der nächste Durchgang, wird der Rest sofort ausgegeben. Ohne bekanntes Rufzeichen (und ohne „Auch ohne Rufzeichen“) gibt es keine Ansage.

![Allgemein – Sprachansage](screenshots/admin-allgemein.png)

### 📰 Live-Daten für die Portal-Seite des ADN FRN Servers

Die Portal-Seite die Portal-Seite eines [adn-frn-server](https://github.com/dhartmann1979/adn-frn-server/blob/main/docs/de/portal.md#-widgets-am-rand-live-daten-der-anderen-n8-systeme) zeigt dieses Gateway als **Widget am Rand**: FRN und Funk online,
wer gerade spricht und wohin es geht, Durchgänge, Sprechzeit und Stationen heute, zuletzt gehört.

1. Im adn-frn-server: *📰 Portal → 🧩 Widgets → ＋ N8 Gateway*, Adresse dieses Webinterfaces, **🎲 Neuer Schlüssel**, kopieren.
2. Hier unter **🏠 Allgemein**: *📰 Live-Daten für die Portal-Seite* an, *Sync-Schlüssel für das Portal* einfügen, speichern (wirkt sofort).
3. Im Portal speichern – es ruft sofort ab.

Der Abruf (`POST /api/n8/feed`) ist mit dem Sync-Schlüssel verschlüsselt, jede Anfrage gilt nur einmal und höchstens 5 Minuten. Es geht nur
hinaus, was die öffentliche Seite zeigt – keine IP-Adressen, keine Ports, keine Konten. Standard: aus.

#### ⚡ Live per Push – das Widget im Portal ohne Verzögerung (seit 0.10.0)

Bisher hat das Portal alle 30 Sekunden gefragt. Jetzt **meldet sich N8 Gateway selbst**, sobald sich etwas ändert (jemand spricht, hört auf,
ein Netz fällt aus):

- Das Portal schickt bei jeder Feed-Anfrage sein **Push-Ziel** mit (`…/api/n8/feed/push`, Widget-Nummer, Takt). N8 Gateway prüft jede
  Sekunde die Zusammenfassung und schickt sie **nur bei einer echten Änderung** (höchstens 1× je Sekunde), sonst alle **5 Minuten ein
  Lebenszeichen**. Das Portal fragt dann nur noch **alle 15 Minuten** – unterm Strich deutlich weniger Verkehr und trotzdem live.
- Verschlüsselt wie der Abruf (**N8PF1** mit dem Sync-Schlüssel, jede Nachricht nur einmal, höchstens 5 min alt).
- Nichts einzustellen: Der Push startet, sobald ein Portal (adn-frn-server ab 2.66.0) fragt, und endet 30 Minuten nach der letzten
  Anfrage. Ist das Portal nicht erreichbar, wartet N8 Gateway länger (5 s bis 5 min); ältere Portale fragen einfach wie bisher.
- Die Zahlen von heute kommen höchstens alle 10 Sekunden aus der Datenbank – der Push belastet N8 Gateway kaum.
- **Nur im lokalen Netz:** Das Portal nimmt den Push eines Gateways nur von einer LAN-Adresse an – wie beim Abruf.

#### 📰 News-Ticker des Portals (seit 0.10.0)

<img src="screenshots/n8-ticker.png" alt="News-Ticker unter der Kopfzeile" width="100%">

Unter der Kopfzeile läuft eine schmale Leiste über die ganze Breite mit den **neuesten Schlagzeilen des N8-Portals** (N8 Kit 1.7.0,
`N8Kit.ticker`). Angeheftete News stehen vorn, wichtige sind orange. Ein Klick öffnet die News im Portal, **„Alle News →“** die
News-Übersicht. Unter der Maus oder mit der Tastatur hält der Ticker an; bei „Bewegung reduzieren“ steht er still.

<img src="screenshots/n8-ticker-mobil.png" alt="News-Ticker auf dem Handy" width="320">

- **Datenschutz und wenig Verkehr:** Der Browser der Besucher fragt **nicht** beim Portal an. N8 Gateway holt die Schlagzeilen selbst
  (`GET /api/n8/ticker`, Baustein `n8_ticker.py`) – **höchstens alle 2 Minuten**, egal wie viele Besucher zusehen, und bedingt
  (`If-None-Match`, ohne Änderung 304). Ist das Portal nicht erreichbar, bleibt die letzte Liste bis zu einer Stunde stehen.
- **Adresse:** dieselbe wie die Quelle von Impressum & Datenschutz (Standard `https://www.auf-der-nachtschicht.de`).
- **Aus:** Schaltet das Portal den Ticker ab (📰 Portal → Einstellungen → *News-Ticker unter der Kopfzeile*) oder gibt es keine News,
  verschwindet die Leiste.

#### 🔗 Die anderen N8-Systeme im Link-Menü

Wie Master und Backup beim FRN-Server stehen die verbundenen Systeme **über Kreuz oben im Link-Menü**, jeweils mit dem Logo aus dem
N8schicht-Logo-Set: das **Portal** (adn-frn-server ab 2.39.0, bei Master & Backup beide) und die anderen Systeme mit Widget auf diesem
Portal (HBlink4 DMR, N8 Crosslink, N8 Hotspot …). Ein Klick, und man ist im anderen System.

- Nichts einzustellen: Das Portal schickt die Liste bei jedem Abruf verschlüsselt mit; gespeichert in `data/n8net.json`, nach 24 h ohne
  Abruf wieder weg. Die eigenen Links (*Links-Menü*) folgen darunter, doppelte Adressen nur einmal.
- LAN-Adressen (N8 Hotspot, N8 Gateway) sehen nur Besucher aus dem lokalen Netz.
- Die Logos liegen unter `n8gateway/web/static/n8logos/` (gleiches Set in allen N8schicht-Projekten).

## ⚖️ Impressum & Datenschutz

Name, Anschrift und Kontakt des Betreibers sowie die Datenschutzerklärung (Vorlage oder eigener Text) – öffentlich unter `/impressum` und `/datenschutz`, in jeder Fußzeile verlinkt. Einzelheiten: [Impressum & Datenschutz](IMPRESSUM-DATENSCHUTZ.md).

## 🔐 DB-Crypt

![DB-Crypt](screenshots/admin-dbcrypt.png)

**N8 DB-Crypt** verschlüsselt die ganze SQLite-Datenbank mit **SQLCipher (AES-256, HMAC-SHA512 je Seite)** – gleich wie
in allen N8-Systemen. Der Schlüssel wird aus einem **Salt** abgeleitet (scrypt), das nur du kennst; gespeichert wird
nur der abgeleitete Schlüssel in `data/.dbkey` (nur für den Dienst lesbar).

1. Banner *„Die Datenbank ist noch nicht verschlüsselt“* → **🧭 Assistent starten** (oder *System → 🔐 DB-Crypt*).
2. **Salt erzeugen (empfohlen)** oder ein eigenes (mind. 16 Zeichen).
3. **Aufschreiben** – auf Papier oder im Passwortsafe – und zur Kontrolle noch einmal eingeben.
4. **Verschlüsseln**: der Dienst startet neu, verschlüsselt und läuft weiter. Danach steht der **Fingerabdruck** des
   Schlüssels da.

Ist die Schlüsseldatei weg (neue Speicherkarte), öffnet nur das Salt die Datenbank wieder:

```bash
sudo systemctl stop n8gateway
sudo -u n8gateway env N8G_DB=/opt/n8gateway/data/gateway.db /opt/n8gateway/venv/bin/python -m n8gateway.cli db-key-recover
sudo systemctl start n8gateway
```

Verschlüsseln geht auch schon im Installer (Schritt 7). *Später (7 Tage)* blendet den Hinweis aus.

## 📶 WLAN

**⚙️ Admin → 🌐 Netz, Ports & Domains → 📶 WLAN** verwaltet das WLAN des Gateways komplett im Browser: Netze suchen,
mit Passwort verbinden, mehrere **WLAN-Profile** verwalten, die IP-Adresse festlegen und den Ländercode setzen. Auf dem
Orange Pi Zero zeigt die Seite zusätzlich den **XR819-Treiber** und den **WLAN-Wächter**.

![WLAN-Seite](screenshots/admin-wlan-suche.png)

### Status

Oben steht das verbundene Netz mit **Signal** (Balken, dBm und %), **IP-Adresse** (DHCP oder fest), **Kanal und Band**,
**Router**, Zugangspunkt (BSSID), Übertragungsrate, MAC und Ländercode. Die Kachel **LAN** zeigt die LAN-Schnittstelle mit
IP – sie bleibt bei allen WLAN-Änderungen **unberührt**. **Internet über** nennt die Schnittstelle der Standardroute.

### 🔍 Netze suchen

**🔍 Netze suchen** listet alle Netze in Reichweite: je Netzname der stärkste Zugangspunkt, Signal, Anzahl der
Zugangspunkte, Band (2,4/5/6 GHz), Kanal und Verschlüsselung (WPA, WPA2, WPA2/WPA3, WPA3, offen). Enterprise (802.1X)
und WEP werden angezeigt, aber nicht unterstützt. Versteckte Netze ohne Namen werden nur gezählt – sie verbindest du mit
**➕ Verstecktes Netz** (Name von Hand).

![Netze in Reichweite](screenshots/admin-wlan-netze.png)

**📶 Verbinden** öffnet die Passwortabfrage (👁️ zeigt das Passwort). Das Netz wird als Profil gespeichert, ganz nach
oben gesetzt und sofort verbunden.

![Verbinden](screenshots/admin-wlan-verbinden.png)

### ⭐ WLAN-Profile (Manager)

Beliebig viele Profile lassen sich verwalten:

- **➕ Profil anlegen** – Netzname, Sicherheit, Passwort, „versteckt“, „automatisch verbinden“. **💾 Speichern** legt das
  Profil nur ab (das Gateway bleibt im aktuellen Netz, neue Profile kommen ans Ende), **📶 Speichern & umschalten**
  verbindet sofort.
- **✏️ Bearbeiten** – Name, Passwort (leer lassen = gespeichertes Passwort behalten), Sicherheit, versteckt, automatisch.
- **Automatisch** – Schalter je Profil. Aus = das Profil bleibt gespeichert, wird aber nur noch von Hand genutzt.
- **▲ ▼** und **💾 Reihenfolge speichern** – oben = bevorzugt. Das Gateway verbindet sich **von selbst mit dem obersten
  Profil, das in Reichweite ist** und auf „Automatisch“ steht; fällt das Netz weg, nimmt es das nächste.
- **📶 Umschalten** – sofort zu diesem Profil wechseln (es rückt dabei nach oben).
- **🗑️ Löschen** – entfernt Profil und Passwort.

Nach einer Suche steht bei jedem Profil **in Reichweite · %** oder **nicht in Reichweite**.

![WLAN-Profile](screenshots/admin-wlan-profile.png)

![Profil bearbeiten](screenshots/admin-wlan-profil-bearbeiten.png)

Passwörter werden nie angezeigt. Bei WPA/WPA2 speichert das Gateway nur den daraus berechneten Schlüssel (PSK, wie
`wpa_passphrase`), nicht das Passwort selbst; WPA3 (SAE) braucht das Passwort im Klartext. Die Dateien gehören root und
sind nur für root lesbar (`chmod 600`).

### ↩️ Schutz gegen Aussperren

Jede Änderung (verbinden, umschalten, Profil des verbundenen Netzes ändern, IP-Adresse, Ländercode) läuft so ab:

1. Die alten Dateien werden gesichert (`/var/lib/n8gateway/wifi/`, nur root).
2. Die neue Einstellung wird geschrieben und **nur die WLAN-Schnittstelle** neu verbunden – LAN (`eth0`) bleibt, wie es ist.
3. Das Gateway prüft bis zu 60 Sekunden: verbunden mit dem **richtigen** Netz und eine **IP-Adresse** bekommen?
4. Wenn nicht: alte Dateien zurück, neu verbinden – der Hinweis oben nennt den Grund (z. B. „Das Gateway blieb im
   bisherigen Netz – Passwort falsch?“).

![Prüfen](screenshots/admin-wlan-pruefen.png)

![Rückfall](screenshots/admin-wlan-rueckfall.png)

Weitere Sicherungen: Das letzte Profil lässt sich nicht löschen bzw. auf „nicht automatisch“ stellen, solange kein LAN
verbunden ist. Es läuft immer nur eine Änderung gleichzeitig. Kommt deine Anfrage **über dieses WLAN**, warnt die Seite
vorher: Nach einem Netz- oder IP-Wechsel ist das Webinterface unter der neuen Adresse erreichbar (steht im Router).

### 🌐 IP-Adresse und 🗺️ Land

**Automatisch (DHCP)** oder **Feste IP-Adresse** mit Präfix (24 = 255.255.255.0), Gateway (Router) und bis zu drei
DNS-Servern. Geprüft wird vorher: gültige Adresse, nicht Netz-/Broadcast-Adresse, Gateway im selben Netz. Ohne
`resolvconf` schreibt das Gateway die DNS-Server nach `/etc/resolv.conf` (wird beim Rückfall mit zurückgesetzt).

![IP-Adresse](screenshots/admin-wlan-ip.png)

Der **Ländercode** (Standard DE) legt die erlaubten Kanäle fest – in Deutschland 1–13; mit „US“ wären 12/13 unsichtbar.

### 🧩 XR819 (Orange Pi Zero)

Auf dem ersten Orange Pi Zero / Zero LTS zeigt die Seite den WLAN-Chip XR819: **Treiber** (N8-DKMS mit
Stabilitäts-Fixes oder aus dem Kernel), geladen/power_save, N8-Paketversion, **Firmware**, **WLAN-Wächter** (lädt den
Treiber bei Chip-Hängern neu, jede Minute), schwere Treiberfehler seit dem Start, letztes Neuladen und die letzten Zeilen des
Protokolls. Fehlt der N8-Treiber: `sudo /opt/n8gateway/install.sh --wlan`.

![XR819](screenshots/admin-wlan-xr819.png)

### Technik

- DietPi/Debian: **ifupdown + wpa_supplicant** – `/etc/wpa_supplicant/wpa_supplicant.conf` und nur der Block der
  WLAN-Schnittstelle in `/etc/network/interfaces` (bzw. `interfaces.d/*`). Ein abgeschaltetes WLAN (`#allow-hotplug wlan0`)
  wird beim Verbinden eingeschaltet. Läuft stattdessen **NetworkManager**, nutzt das Gateway `nmcli` und eigene
  Verbindungsdateien `n8g-*.nmconnection`.
- Root-Helfer **`/opt/n8gateway/n8g-wifi.sh`**: in `/etc/sudoers.d/n8gateway` stehen nur die festen Befehle
  `status`, `scan`, `connect`, `save`, `forget`, `priority`, `ip`, `country` – ohne Platzhalter. Eingaben (auch Passwörter)
  kommen als JSON über stdin, nie über die Befehlszeile. Python des Systems mit `-I`, nur Standardbibliothek.
- Änderungen laufen als eigener Dienst `n8gateway-wifi-apply` (auch wenn der Browser die Verbindung verliert);
  Ergebnis und Protokoll: `/var/lib/n8gateway/wifi/result.json`, `wifi.log`, Journal `n8g-wifi`.
- Ohne WLAN-Schnittstelle (z. B. RPi 1) meldet die Seite das; ist WLAN in DietPi abgeschaltet, steht der Weg über
  `dietpi-config` dabei. Pakete `iw` und `wpasupplicant` holt der Installer nur auf Platinen mit WLAN.

## 🔌 Ports

Alle Ports an einer Stelle. **⚙️ Admin → 🔌 Ports** zeigt je Port, ob er **eingehend**
(in Firewall/Router freigeben) oder **ausgehend** (Gegenstelle muss erreichbar sein) ist, und das Protokoll (TCP/UDP).

![Ports](screenshots/admin-ports.png)

| Bereich | Einstellung | Standard | Richtung | Gilt nach |
|---|---|---|---|---|
| 🌐 Webinterface | Web-Adresse (Bind): `0.0.0.0` alle, `::` alle inkl. IPv6, `127.0.0.1` nur lokal | `0.0.0.0` | ⬇ ein | Neustart Dienst |
| 🌐 Webinterface | Web-Port (TCP) | `80` | ⬇ ein | Neustart Dienst (nginx-Domains werden sofort umgestellt) |
| 🔒 nginx | HTTP-Port (TCP) – http:// und Let's-Encrypt-Prüfung | `80` | ⬇ ein | sofort |
| 🔒 nginx | HTTPS-Port (TCP) – https://, bei ≠ 443 als `https://domain:Port` | `443` | ⬇ ein | sofort |
| 📻 FRN | Server-, Backup-, System-Manager-Port (TCP) | `10024` / – / `10025` | ⬆ aus | Neustart Gateway |

**💾 Ports speichern** übernimmt alles mit einem Knopf und prüft vorher: Zahlen 1–65535, Web-, HTTP- und
HTTPS-Port verschieden, Web-Adresse eine IP-Adresse. Sind Domains angelegt, schreibt N8 Gateway deren nginx-Seiten sofort auf die neuen
Ports um (`nginx -t` vorher, sonst bleibt der alte Stand). Danach steht oben, was noch einen Neustart der Gateway oder des Dienstes braucht.
API: `GET/POST /api/admin/ports`, `POST /api/admin/ports/apply` (nur angemeldete Admins).


> Ab Werk liegt das Webinterface selbst auf Port **80**. Für eine Domain mit Let's Encrypt (nginx auf 80/443) vorher den Web-Port z. B. auf 8080 stellen.

## 🔒 Domains & HTTPS

Eigene Domains für das Webinterface mit kostenlosem **Let's-Encrypt-Zertifikat** – ohne Konsole.

![Domains & HTTPS](screenshots/admin-domains.png)

1. Fehlen nginx und certbot, steht oben **📦 Benötigte Pakete installieren** – ein Klick installiert `nginx` und `certbot` und
   schaltet die automatische Erneuerung (certbot-Timer) ein.
2. Unter **➕ Domain hinzufügen** die Domain (z. B. `gateway.example.org`) und die **E-Mail für Let's Encrypt** eintragen →
   **🔒 Domain anlegen & Zertifikat holen**. nginx nimmt die Domain auf dem **HTTP-** und **HTTPS-Port** aus
   [🔌 Ports](#-ports) an (Standard 80/443) und leitet zu N8 Gateway (`127.0.0.1:<Web-Port>`, mit WebSocket) weiter; certbot holt das
   Zertifikat über eine Prüfdatei (webroot) und http:// leitet danach auf https:// um. Die Zeile je Domain zeigt die Ports; passen sie nicht
   mehr zu den Einstellungen, erscheint **🔁 Ports auf alle Domains anwenden**.
3. Die Liste zeigt je Domain, wohin der DNS-Eintrag zeigt, ob HTTPS aktiv ist, das Zertifikat (Aussteller, Ablaufdatum, Resttage –
   rot unter 14 Tagen) und die Knöpfe **🔄 Erneuern**, **🔒 Zertifikat holen** (falls es beim ersten Mal nicht geklappt hat) und **Entfernen**
   (Weiterleitung und Zertifikat).
4. **Test-Zertifikat** nutzt die Staging-Umgebung von Let's Encrypt – zum Ausprobieren, ohne in die Limits zu laufen (Browser warnen bei
   diesen Zertifikaten).
5. **🛡️ Nur noch über HTTPS:** stellt die Web-Adresse auf `127.0.0.1` – dann ist `http://IP:Port` von außen zu und das Webinterface nur
   noch über die Domain erreichbar. Der Dienst startet dafür neu.

Voraussetzungen und Hinweise:

* Die Domain zeigt per DNS (A/AAAA) auf diesen Server, **Port 80** und der HTTPS-Port sind aus dem Internet erreichbar. Let's Encrypt prüft
  immer über Port 80 – ist der HTTP-Port ein anderer, braucht es eine Weiterleitung im Router (außen 80 → innen HTTP-Port).
* Lauscht N8 Gateway selbst auf dem HTTP- oder HTTPS-Port, warnt die Seite: unter *🔌 Ports* den Web-Port (z. B. 8070) oder die nginx-Ports ändern.
* Belegt ein anderes Programm den HTTP- oder HTTPS-Port, steht das als Hinweis da.
* Die Seite des alten Installers (`/etc/nginx/sites-available/n8gateway`) wird erkannt und lässt sich hier erneuern oder entfernen.
* Technisch: root-Helfer `/opt/n8gateway/n8g-certs.sh` (`status`, `deps`, `add`, `ports`, `renew`, `remove`) über sudo – er prüft Domain,
  E-Mail und alle Ports selbst, schreibt nur `/etc/nginx/sites-available/n8gateway-<domain>`, prüft mit `nginx -t` und stellt bei Fehlern den alten
  Stand wieder her. Siehe [SICHERHEIT.md](SICHERHEIT.md#reverse-proxy-davor-empfohlen).

## 🛡️ Sicherheit

Anmeldung, Sitzungen, Schutz vor Brute-Force, verschlüsselte Verbindungen zu den anderen N8-Systemen und die abgesicherten Root-Helfer
sind in [SICHERHEIT.md](SICHERHEIT.md) beschrieben. Kurz:

- Mit dem Standard-Login `n8schicht / n8schicht` geht nur eins: unter **🔑 Mein Konto** eigenen Benutzernamen und eigenes Passwort setzen (wie beim N8 Hotspot).
- Ein neues Passwort für einen anderen Benutzer beendet dessen Anmeldungen sofort (*👥 Benutzer & Zugang → 🔑 Sitzungen*).
- Portal-Feed, Push, Impressum-Abgleich, News-Ticker und Logos laufen verschlüsselt (Sync-Schlüssel bzw. `https://`).
- Die Root-Helfer (Keep-Alive, Absturz-Wächter, Update) fassen den Datenordner nur mit den Rechten des Dienstes an.

<img src="screenshots/admin-sitzungen.png" alt="Sitzungen" width="100%">

## 🎨 Aussehen
Dieselbe Farbtechnik (**N8 Theme 2**) wie HBlink4-FreeRadioID, adn-frn-server und N8-HotSpot: sieben Farbprofile (N8 Night, Ocean, Aurora, Ember, Violet, Graphite, Daylight), jede Farbe einzeln (Akzent, Akzent 2, Hintergrund, drei Leuchtfarben, Text, Kartentönung), dazu Hintergrundleuchten, Kartenhelligkeit, Rundung und Glasunschärfe. Die ganze Seite zeigt Änderungen sofort; **💾 Aussehen speichern** übernimmt sie (gespeichert in der Datenbank, Abschnitt `general.theme`), **↺ N8-Standard** setzt zurück. Wer in einem anderen N8-Dashboard schon ein Farbschema hat, stellt hier dieselben Werte ein – dann sehen alle Seiten gleich aus.

### 🔤 Schrift (N8 Theme 2.1)

Unter *Darstellung → 🎨 Aussehen* gibt es jetzt eine **Schriftauswahl mit Vorschau** – jede Karte zeigt Rufzeichen, TG, Frequenz,
Umlaute und Ziffern in ihrer Schrift; ein Klick wirkt sofort auf der ganzen Seite, gespeichert wird mit dem Aussehen.

| Schrift | Charakter |
|---|---|
| **IBM Plex Sans** (Standard) | technisch, sehr gut lesbar |
| Inter | neutral, am Bildschirm sehr gut lesbar |
| Barlow | wie DIN-Beschilderung, kompakt |
| Exo 2 | technisch mit futuristischem Einschlag |
| Rajdhani | schmal, wie ein Funkgeräte-Display |
| System | Schrift des Geräts (kein Download) |

Zahlen, Anzeigen und Code stehen immer in **JetBrains Mono** (CSS-Variable `--n8-mono`). Alle Schriften liegen im Projekt
(`fonts/` neben `n8-theme.js`, SIL Open Font License 1.1) – es gibt keine Anfrage an Google Fonts oder andere fremde Server.
Gleich in allen N8-Systemen.

## 🌐 Sprache
Oben rechts neben *Links* stellt das Sprachmenü **🌐 DE ▾** die Oberfläche auf eine von neun Sprachen um (Deutsch, English, Français, Français (Belgique), Magyar, Svenska, Nederlands, Italiano, Español) – beim ersten Besuch die Sprache des Browsers, sonst Deutsch. Die Wahl gilt sofort und per Cookie für alle N8schicht-Seiten auf demselben Server. Mehr in [SICHERHEIT.md](SICHERHEIT.md#sprache--neun-sprachen).

![Englisch](screenshots/en-live.png)

## Live-Ansicht

![Live – Funk spricht](screenshots/live-funk.png)

- **On Air** wie ein Funkgerät: Sprecher, Quelle → Ziel (FRN → Funk oder Funk → FRN), Laufzeit, Pegel, **Audio-Spektrum**.
- LEDs **RX** (Funk empfängt), **TX** (Funk sendet), **SQL** (Squelch offen), **FRN**, **IF** (Interface bereit), **SA818**.
- Karten **Funkmodul** (Kanal, Firmware, RSSI, Prüfung beim Start) und **Display** (Abbild des Gerätedisplays).
- Netzkarten FRN, Funk, SA818, Display; Last Heard, FRN-Raumliste, Ereignisse, Statistik.
