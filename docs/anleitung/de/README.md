# 📘 N8 Gateway – Schritt für Schritt

<sub>Sprache: **🇩🇪 Deutsch** · [🇬🇧 English](../en/README.md) · [🇫🇷 Français](../fr/README.md) · [🇧🇪 Français (Belgique)](../fr-BE/README.md) · [🇭🇺 Magyar](../hu/README.md) · [🇸🇪 Svenska](../sv/README.md) · [🇳🇱 Nederlands](../nl/README.md) · [🇮🇹 Italiano](../it/README.md) · [🇪🇸 Español](../es/README.md)</sub>

N8 Gateway verbindet ein Funkgerät oder ein SA818-Modul mit einem FRN-Raum. Diese Anleitung führt von der leeren Speicherkarte bis zum laufenden Gateway.

> ⚠️ **Nie ohne Antenne senden!** Antenne oder 50-Ω-Dummy-Load anschließen, bevor das Gateway zum ersten Mal sendet.

## Inhalt

1. [Installieren](#1-installieren)
2. [Anmelden und Passwort setzen](#2-anmelden-und-passwort-setzen)
3. [Warntafel bestätigen](#3-warntafel-bestätigen)
4. [Einrichtungsassistent](#4-einrichtungsassistent)
5. [SA818: Kanal oder AFU-Frequenz](#5-sa818-kanal-oder-afu-frequenz)
6. [Display einrichten](#6-display-einrichten)
7. [Live-Ansicht](#7-live-ansicht)
8. [Aktualisieren](#8-aktualisieren)
9. [Sichern](#9-sichern)
10. [Pinbelegung und Status-LEDs](#10-pinbelegung-und-status-leds)
11. [Audio einstellen](#11-audio-einstellen)

## 1. Installieren

**Am einfachsten** mit dem **N8 Gateway Image-Builder** (Windows, macOS, Linux): Platine wählen, WLAN und Passwort eintragen,
Image bauen, direkt in der App auf die SD-Karte schreiben (oder mit dem Raspberry Pi Imager), Antenne dran, einschalten, 15–30 Minuten warten –
fertig. Ausführlich mit Bildern: [Fertiges Image](../../IMAGE.md).

<p align="center"><img src="../../screenshots/image-builder/5-bauen.png" alt="N8 Gateway Image-Builder – Image bauen" width="80%"></p>

**Neu in 1.0.0:** Der Builder zeigt im Schritt **Verdrahtung** für jede Platine als Schaltplan, wie SA818, Ton und Display angeschlossen werden – auch als Bild zum Ausdrucken.

<p align="center"><img src="../../screenshots/image-builder/3-verdrahtung.png" alt="N8 Gateway Image-Builder – Verdrahtung" width="80%"></p>

**Von Hand:** DietPi auf die Speicherkarte schreiben, Grundeinrichtung abschließen und `git` installieren. Dann:

```bash
apt-get install -y git
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

Der Installer läuft **ohne eine einzige Rückfrage** durch (ab 1.10.0): er wartet aufs **Netzwerk**, schaltet **UART, I2C, SPI** und den Ton ein, legt den Dienst an, prüft, dass das Webinterface antwortet, und nennt die Adresse, z. B. `http://192.168.1.50/`. Wurden Schnittstellen eingeschaltet, startet er nach 15 s selbst neu. Mit Rückfragen wie früher: `sudo ./install.sh --fragen`.

<p align="center"><img src="../../screenshots/installer-autonom.png" alt="Installer läuft autonom bis zum Webinterface" width="80%"></p>

## 2. Anmelden und Passwort setzen

<p align="center"><img src="../../screenshots/mein-konto-erster-login.png" alt="Anmelden und Passwort setzen" width="60%"></p>

Oben rechts **🔐 Anmelden** mit **n8schicht / n8schicht** – beim ersten Login steht der Kasten **🔑 Erste Anmeldung** im
Login-Fenster, ein Klick trägt beides ein. Danach geht sofort **🔑 Mein Konto** auf (genau wie beim N8 Hotspot): eigenen
Benutzernamen wählen, aktuelles Passwort `n8schicht`, neues Passwort (mind. 8) zweimal, **Speichern** – dann neu anmelden.
Bis dahin ist im Adminbereich nichts anderes möglich – auch keine anderen Konten. Weitere Admins legst du danach unter
*👥 Benutzer & Zugang* an; unter *🔑 Sitzungen* siehst du alle Anmeldungen und kannst jede sofort beenden.

## 3. Warntafel bestätigen

<p align="center"><img src="../../screenshots/banner-antenne-assistent.png" alt="Warntafel bestätigen" width="90%"></p>

Solange keine Antenne bestätigt ist, zeigt die Seite die rote **Warntafel** und das Gateway sendet nicht. Erst Antenne bzw. Dummy-Load anschließen, dann bestätigen. Daneben startet **🧭 Einrichtung starten** den Assistenten.

Nach dem Bestätigen schrumpft die Tafel auf den Seiten 📡 SA818, 📻 Funkgerät & Interface und 🧭 Einrichtung zu einer **schmalen gelben Leiste** („Nie ohne Antenne senden! ✅ Antenne bestätigt“). Wird die Bestätigung unter 📡 SA818 zurückgenommen, ist sofort wieder die große Tafel da.

<p align="center"><img src="../../screenshots/antenne-leiste-bestaetigt.png" alt="✅" width="90%"></p>

## 4. Einrichtungsassistent

<p align="center"><img src="../../screenshots/assistent-2.png" alt="Einrichtungsassistent" width="60%"></p>

Der Assistent fragt in sechs Schritten: **Funkmodul** (SA818 70 cm oder 2 m, 🔎 Modul suchen liest die Firmware), **Kanal**, **Interface** (PTT/Squelch über GPIO, CM108 oder seriell), **FRN**-Zugang und zum Schluss eine Zusammenfassung mit **Speichern und starten**.

<p align="center"><img src="../../screenshots/assistent-3.png" alt="Einrichtungsassistent" width="60%"></p>

## 5. SA818: Kanal oder AFU-Frequenz

<p align="center"><img src="../../screenshots/admin-sa818.png" alt="SA818: Kanal oder AFU-Frequenz" width="90%"></p>

Unter **⚙️ Admin → 📻 SA818** ist **Lizenzfrei** voreingestellt: Kanalliste **PMR446** (70 cm) bzw. **Freenet** (2 m). Im **Amateurfunk**-Modus gibt es einen Frequenzregler und die direkte Eingabe (144–146 / 430–440 MHz). CTCSS/DCS, Squelch, Lautstärke und Filter sind einzeln einstellbar. Bei jedem Start prüft das Gateway das Modul und schreibt es nur bei Abweichung neu.

**Neu in 1.8.0 – SA868S:** Meldet das Modul eine Firmware wie `SA868S_V1.0`, erscheint oben **🧩 Erkannt: SA868S**. Dann gibt es im AFU-Modus die **Sendeleistung** (niedrig / hoch ≈ 2 W; lizenzfrei immer niedrig) statt der Kanalbreite (fest 12,5 kHz), die Filter folgen dem SA868S-Datenblatt, und **📶 Kanäle abhören** zeigt, welche Kanäle gerade belegt sind (es wird nicht gesendet). Alle SA868S-Zusatzfunktionen stammen aus dem Datenblatt NiceRF SA868S V1.7 und sind als **„an Hardware ungetestet“** markiert.

<p align="center"><img src="../../screenshots/admin-sa868s.png" alt="SA868S erkannt" width="90%"></p>

**Neu in 1.8.1 – S-Meter:** Aus dem RSSI des Moduls zeigt das Gateway ein S-Meter (S1–S9, S9+20/+40/+60; IARU: S9 = −93 dBm, 6 dB je Stufe) in der Live-Ansicht und auf der SA818-Seite. Die Umrechnung RSSI → dBm steht in keinem Datenblatt: bei freiem Kanal **🎯 Ruhe = S0** drücken, für genaue Werte mit einem Messsender Nullpunkt und Steigung einstellen.

## 6. Display einrichten

<p align="center"><img src="../../screenshots/admin-display-stil.png" alt="Display einrichten" width="90%"></p>

Unter **🖥️ Display → 🔌 Hardware** oben die **Vorlage (Modell)** wählen – von 0,91″ bis 10,1″: Zeichen-LCD 16×2 oder 20×4 mit I2C-Adapter, OLED (SSD1306, SH1106 …), TFT (ST7735, ST7789, ILI9341, ILI9486 …) oder ein großes HDMI-/DSI-Display. Treiber, Anschluss und Größe stehen dann richtig, links erscheinen ein Beispielbild und der Anschlussplan. *Display verwenden* an, **💾 Speichern**. Unter **🎨 Stil & Optik** Farben, Schrift und Aufteilung – die Vorschau zeigt das Bild sofort. Unter **🖼️ Beispiele & Größen** siehst du alle Displays nebeneinander.

<p align="center"><img src="../../screenshots/display-lcd1602.png" width="30%"> <img src="../../screenshots/display-ssd1306-128x64.png" width="22%"> <img src="../../screenshots/display-st7789-240x240.png" width="22%"></p>
<p align="center"><img src="../../screenshots/display-hdmi-1280x800.png" width="60%"></p>

> ⚠️ Zeichen-LCD mit I2C-Adapter: VCC an 5 V, aber SDA/SCL nur mit Pegelwandler oder ohne die Pull-ups des Adapters an die 3,3-V-GPIOs. Alles dazu: [Displays von 0,91″ bis 10,1″](../../DISPLAY.md).

## 7. Live-Ansicht

<p align="center"><img src="../../screenshots/live-funk.png" alt="Live-Ansicht" width="90%"></p>

Der Reiter **Live** zeigt, wer gerade spricht (FRN oder Funk), Pegel, Audio-Spektrum, Feldstärke und Last Heard.

## 8. Aktualisieren

<p align="center"><img src="../../screenshots/admin-update.png" alt="Aktualisieren" width="90%"></p>

**⚙️ Admin → 🖥️ System → ⬆️ Update**: Das Gateway sucht stündlich nach Updates. **Update jetzt** spielt es ein; startet die neue Version nicht, wird die vorige automatisch wiederhergestellt.

## 9. Sichern

<p align="center"><img src="../../screenshots/admin-backup.png" alt="Sichern" width="90%"></p>

**💾 Backup** lädt eine `.n8gbak`-Datei mit allen Einstellungen herunter. Bei einer Neuinstallation bietet der Installer an, sie wieder einzuspielen.

## 10. Pinbelegung und Status-LEDs

<p align="center"><img src="../../screenshots/admin-status-leds.png" alt="Pinbelegung und Status-LEDs" width="90%"></p>

Unter **📻 Funkgerät & Interface** übernimmt **📌 Belegung übernehmen** die passende Pinbelegung: Orange Pi Zero mit **VoltNode** (PTT Pin 12, Squelch Pin 26, SA818 an `/dev/ttyS1`) oder Raspberry Pi. Danach ist jeder Pin frei änderbar. Unter **💡 Status-LEDs** bekommt jede der bis zu 8 LEDs eine Funktion (Betrieb, TX, RX, FRN, RS232, CM108, Fehler …), einen GPIO-Pin und die Logik; **💡 Test** lässt sie 3 s leuchten. Dieselben LEDs zeigt die Live-Ansicht.

## 11. Audio einstellen

<p align="center"><img src="../../screenshots/admin-audio.png" alt="Audio" width="90%"></p>

Unter **🔊 Audio** die Soundkarte antippen (🍊 Orange-Pi-Codec oder 🎧 CM108) und **⭐ Empfohlene Einstellung** drücken – damit stimmen die wichtigsten Regler und der Mithör-Weg ist aus. Dann jemanden auf der Frequenz sprechen lassen und **🎯 6 s messen**: das Gateway schlägt den passenden Aufnahme-Pegel vor, **✔ Übernehmen** stellt ihn. **⏺ 5 s aufnehmen & anhören** spielt den Ton vom Funkgerät im Browser ab, **🔈 Testton ohne PTT** prüft den Ausgang. Alles wird gespeichert und beim Start wieder gesetzt. Steht noch „default“, schlägt die Seite die passende Karte vor (**✔ Diese Karte verwenden**); Ein- und Ausstecken erkennt das Gateway von selbst. **🔍 Kanal erkennen** findet heraus, ob das Funkgerät links oder rechts hängt. Das **Spektrum** zeigt beim Auspegeln, ob CTCSS (unter 300 Hz) durchkommt und wo die Sprache liegt.

Die Seite ist ein **Mischpult**: Fader ziehen, **REC** unter *Vom Funkgerät* muss rot leuchten (Karte nimmt auf), **MUTE** (gelb) schaltet einen Weg stumm, die **VU-Meter** zeigen Ein- und Ausgang live.

<p align="center"><img src="../../screenshots/admin-audio-spektrum.png" alt="Spektrum" width="90%"></p>

**Brummen beim Senden?** Seit 1.10.0 erledigt das Gateway das selbst (**Brummschutz**): Mithör-Wege im Mischpult bleiben aus, nur eine AGC regelt, vor dem Sender sitzt ein Brumm-Filter (300 Hz), und der Hochpass im SA818 ist wirklich an. Brummt es trotzdem, unter 🔊 Audio *Mic1 Boost* senken und *ADC Gain* anheben; den Brumm-Filter findest du unter 🎚️ Klang & AGC.

<p align="center"><img src="../../screenshots/admin-klang-brummfilter.png" alt="Brumm-Filter unter Klang & AGC" width="80%"></p>

**Ticken im Sekundentakt?** Ab 1.13.0 behoben: Das S-Meter fragt den SA818 bei Empfang nur noch **einmal beim Öffnen des Squelch** ab (dabei kurz stumm) – vorher jede Sekunde, und jede Abfrage knackte im Ton. Einstellung: 📡 SA818 → *S-Meter bei Empfang*.

![S-Meter bei Empfang](../../screenshots/admin-smeter-empfang.png)

## 12. WLAN einrichten (ab 1.9.0)

<p align="center"><img src="../../screenshots/admin-wlan-suche.png" alt="WLAN" width="90%"></p>

Unter **⚙️ Admin → 🌐 Netz, Ports & Domains → 📶 WLAN** auf **🔍 Netze suchen** tippen, beim gewünschten Netz **📶 Verbinden** und das Passwort eingeben. Unter **⭐ WLAN-Profile** lassen sich mehrere Netze verwalten: **➕ Profil anlegen**, **✏️ Bearbeiten**, **🗑️ Löschen**, mit ▲ ▼ die Reihenfolge und je Profil **Automatisch**. Das Gateway verbindet sich selbst mit dem obersten Profil in Reichweite, **📶 Umschalten** wechselt sofort. Klappt eine Verbindung nicht (z. B. falsches Passwort), stellt das Gateway nach spätestens etwa 1½ Minuten die alte Einstellung wieder her – das LAN bleibt immer unberührt. Auf dem Orange Pi Zero zeigt die Seite auch den XR819-Treiber und den WLAN-Wächter.

## 13. CPS: Freifunk ⇄ AFU, Kanäle und Profile (ab 1.12.0)

<p align="center"><img src="../../screenshots/admin-cps.png" alt="CPS" width="90%"></p>
<p align="center"><img src="../../screenshots/menue-betriebsart-baum.png" alt="Menu" width="220"></p>

Oben im **Admin-Menü** schaltet **Funkbetrieb: 🆓 Freifunk | 🎓 AFU** um – Freifunk ist PMR446 (70 cm, höchstens 500 mW ERP) bzw. Freenet (2 m, höchstens 1 W ERP), AFU nur mit Zulassung. Unter **⚙️ Admin → 📡 Betrieb → 🗂️ CPS – Kanäle & Profile** zeigt die Seite die **Leistungsstufen des Moduls** (SA868S: niedrig/hoch per Software, SA818: H/L-Pin auf der Platine) und sperrt, was über der Grenze liegt. Im **📒 Kanalspeicher** sichert **➕ Aktuelle Einstellung speichern** den Kanal, **📥 Frequenzliste / RepeaterMap importieren** nimmt CHIRP-CSV, CSV oder JSON (mit Vorschau; digitale Relais werden übersprungen, das Modul kann nur FM), **▶** stellt einen Eintrag ein. Unter **👤 Profile** sichert **💾 Grundeinstellung als Profil sichern** alles, **⭐ Voreinstellung** markiert das Profil für **↩️ Auf Voreinstellung zurücksetzen**, **⬇️** speichert es als Datei. **🗺️ Bandpläne**: eingebauter IARU-Plan, eigene per CSV/JSON.

---

Alle Einstellungen im Detail: [Handbuch](../../HANDBUCH.md) · Probleme: [Fehlersuche](../../FEHLERSUCHE.md)
