# 📘 N8 Gateway – Stap voor stap

<sub>Taal: [🇩🇪 Deutsch](../de/README.md) · [🇬🇧 English](../en/README.md) · [🇫🇷 Français](../fr/README.md) · [🇧🇪 Français (Belgique)](../fr-BE/README.md) · [🇭🇺 Magyar](../hu/README.md) · [🇸🇪 Svenska](../sv/README.md) · **🇳🇱 Nederlands** · [🇮🇹 Italiano](../it/README.md) · [🇪🇸 Español](../es/README.md)</sub>

N8 Gateway verbindt een portofoon of een SA818-module met een FRN-kamer. Deze handleiding brengt je van een lege SD-kaart naar een werkende gateway.

> ⚠️ **Nooit zenden zonder antenne!** Sluit een antenne of een 50 Ω dummyload aan voordat de gateway voor het eerst zendt.

## Inhoud

1. [Installeren](#1-installeren)
2. [Inloggen en wachtwoord instellen](#2-inloggen-en-wachtwoord-instellen)
3. [Waarschuwingsbord bevestigen](#3-waarschuwingsbord-bevestigen)
4. [Installatieassistent](#4-installatieassistent)
5. [SA818: kanaal of amateurfrequentie](#5-sa818-kanaal-of-amateurfrequentie)
6. [Display instellen](#6-display-instellen)
7. [Live-weergave](#7-live-weergave)
8. [Bijwerken](#8-bijwerken)
9. [Back-up maken](#9-back-up-maken)
10. [Pinindeling en status-leds](#10-pinindeling-en-status-leds)
11. [Audio instellen](#11-audio-instellen)

## 1. Installeren

**Het makkelijkst:** met de **N8 Gateway Image-Builder** (Windows, macOS, Linux): bord kiezen, wifi en wachtwoord invullen, image bouwen, met Raspberry Pi Imager op de kaart zetten, antenne aansluiten, inschakelen en 15–30 minuten wachten. Details met afbeeldingen (Duits): [kant-en-klaar image](../../IMAGE.md).

<p align="center"><img src="../../screenshots/image-builder/en-platine.png" alt="N8 Gateway Image-Builder" width="80%"></p>

**Nieuw in 1.0.0:** in de stap **Wiring** (bedrading) toont de builder voor elk bord een schema voor het aansluiten van de SA818, audio en display – ook als afbeelding om af te drukken.

<p align="center"><img src="../../screenshots/image-builder/en-verdrahtung.png" alt="N8 Gateway Image-Builder – Verdrahtung" width="80%"></p>

**Met de hand:** Schrijf DietPi naar de SD-kaart, rond de basisinstelling af en installeer `git`. Daarna:

```bash
apt-get install -y git
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

Het installatieprogramma controleert eerst het **netwerk** (zo nodig met dietpi-config), schakelt **UART, I2C en SPI** in, maakt de dienst aan en toont tot slot het adres, bijv. `http://192.168.1.50/`. Zijn er interfaces ingeschakeld, herstart dan één keer.

## 2. Inloggen en wachtwoord instellen

<p align="center"><img src="../../screenshots/anmeldung.png" alt="Inloggen en wachtwoord instellen" width="60%"></p>

Rechtsboven **🔐 Inloggen** met **n8schicht / n8schicht**. De webinterface vraagt meteen om een eigen wachtwoord (minstens 8 tekens).

## 3. Waarschuwingsbord bevestigen

<p align="center"><img src="../../screenshots/banner-antenne-assistent.png" alt="Waarschuwingsbord bevestigen" width="90%"></p>

Zolang er geen antenne is bevestigd, toont de pagina het rode **waarschuwingsbord** en zendt de gateway niet. Sluit eerst antenne of dummyload aan en bevestig dan. Ernaast opent **🧭 Instelling starten** de assistent.

Na het bevestigen krimpt het bord tot een **smalle gele balk** („Nooit zenden zonder antenne! ✅ Antenne bevestigd”). Trek je de bevestiging in onder 📡 SA818, dan is het grote bord meteen terug.

<p align="center"><img src="../../screenshots/antenne-leiste-bestaetigt.png" alt="✅" width="90%"></p>

## 4. Installatieassistent

<p align="center"><img src="../../screenshots/assistent-2.png" alt="Installatieassistent" width="60%"></p>

De assistent vraagt in zes stappen: **radiomodule** (SA818 70 cm of 2 m, 🔎 zoeken leest de firmware), **kanaal**, **interface** (PTT/squelch via GPIO, CM108 of serieel), **FRN**-account en tot slot een samenvatting met **Opslaan en starten**.

<p align="center"><img src="../../screenshots/assistent-3.png" alt="Installatieassistent" width="60%"></p>

## 5. SA818: kanaal of amateurfrequentie

<p align="center"><img src="../../screenshots/admin-sa818.png" alt="SA818: kanaal of amateurfrequentie" width="90%"></p>

Onder **⚙️ Admin → 📻 SA818** is **licentievrij** voorgeselecteerd: kanaallijst **PMR446** (70 cm) of **Freenet** (2 m). De modus **zendamateur** biedt een frequentieschuif en directe invoer (144–146 / 430–440 MHz). CTCSS/DCS, squelch, volume en filters zijn apart instelbaar. Bij elke start controleert de gateway de module en schrijft hem alleen bij afwijking opnieuw.

**Nieuw in 1.8.0 – SA868S:** meldt de module een firmware zoals `SA868S_V1.0`, dan verschijnt bovenaan **🧩 Herkend: SA868S**. In de amateurmodus kies je dan het **zendvermogen** (laag / hoog ≈ 2 W; licentievrij altijd laag) in plaats van de kanaalbreedte (vast 12,5 kHz), de filters volgen het SA868S-datablad en **📶 Kanalen beluisteren** toont welke kanalen bezet zijn (er wordt niet gezonden). Alle SA868S-functies komen uit het datablad NiceRF SA868S V1.7 en zijn gemarkeerd als **„niet getest op hardware”**.

## 6. Display instellen

<p align="center"><img src="../../screenshots/admin-display-stil.png" alt="Display instellen" width="90%"></p>

Onder **🖥️ Display → Hardware** kies je driver (bijv. SSD1306, SH1107, ST7789, ILI9341), bus en formaat. Onder **🎨 Stijl & uiterlijk** kleuren, lettertype en indeling – het voorbeeld werkt meteen bij.

<p align="center"><img src="../../screenshots/display-ssd1306-128x64.png" width="30%"> <img src="../../screenshots/display-st7789-240x240.png" width="30%"></p>

## 7. Live-weergave

<p align="center"><img src="../../screenshots/live-funk.png" alt="Live-weergave" width="90%"></p>

Het tabblad **Live** toont wie er spreekt (FRN of radio), niveaus, audiospectrum, signaalsterkte en laatst gehoord.

## 8. Bijwerken

<p align="center"><img src="../../screenshots/admin-update.png" alt="Bijwerken" width="90%"></p>

**⚙️ Admin → 🖥️ Systeem → ⬆️ Update**: de gateway zoekt elk uur naar updates. **Nu bijwerken** installeert; start de nieuwe versie niet, dan wordt de vorige automatisch hersteld.

## 9. Back-up maken

<p align="center"><img src="../../screenshots/admin-backup.png" alt="Back-up maken" width="90%"></p>

**💾 Back-up** downloadt een `.n8gbak`-bestand met alle instellingen. Bij een nieuwe installatie biedt het installatieprogramma aan het terug te zetten.

## 10. Pinindeling en status-leds

<p align="center"><img src="../../screenshots/admin-status-leds.png" alt="Pinindeling en status-leds" width="90%"></p>

Onder **📻 Radio & interface** zet **📌 Pinindeling overnemen** de juiste pinnen: Orange Pi Zero met **VoltNode** (PTT pin 12, squelch pin 26, SA818 op `/dev/ttyS1`) of Raspberry Pi. Elke pin blijft vrij instelbaar. Onder **💡 Status-leds** krijgt elk van de 8 leds een functie (in bedrijf, TX, RX, FRN, RS232, CM108, fout …), een GPIO-pin en de logica; **💡 Test** laat hem 3 s branden. De live-weergave toont dezelfde leds.

## 11. Audio instellen

<p align="center"><img src="../../screenshots/admin-audio.png" alt="Audio" width="90%"></p>

Kies onder **🔊 Audio** de geluidskaart (🍊 Orange Pi-codec of 🎧 CM108) en druk op **⭐ Aanbevolen instelling** – de belangrijkste regelaars staan goed en meeluisteren staat uit. Laat dan iemand op de frequentie praten en druk op **🎯 6 s meten**: de gateway stelt het juiste opnameniveau voor, **✔ Overnemen** stelt het in. **⏺ 5 s opnemen & beluisteren** speelt het geluid van de radio af in de browser, **🔈 Testtoon zonder PTT** controleert de uitgang. Alles wordt opgeslagen en bij het starten opnieuw ingesteld. Staat er nog “default”, dan stelt de pagina de juiste kaart voor; in- en uitpluggen wordt vanzelf herkend. **🔍 Kanaal herkennen** zoekt uit of de radio op het linker- of rechterkanaal zit. Het **spectrum** laat bij het inregelen zien of CTCSS (onder 300 Hz) doorkomt en waar de spraak zit.

De pagina is een **mengpaneel**: schuif de faders, **REC** onder *Van de radio* moet rood branden (de kaart neemt op), **MUTE** (geel) zet een weg stil en de **VU-meters** tonen in- en uitgang live.

<p align="center"><img src="../../screenshots/admin-audio-spektrum.png" alt="Spektrum" width="90%"></p>

**Tikken elke seconde?** Opgelost in 1.13.0: bij ontvangst vraagt de S-meter de SA818 nog maar **één keer bij het openen van de squelch** (dan even stil) – eerder elke seconde, en elke vraag tikte in het geluid. Instelling: 📡 SA818 → *S-Meter bei Empfang*.

## 12. Wifi instellen (vanaf 1.9.0)

<p align="center"><img src="../../screenshots/en-admin-wlan.png" alt="Wifi" width="90%"></p>

Onder **⚙️ Admin → 🌐 Netwerk, poorten en domeinen → 📶 Wifi** tik je op **🔍 Netwerken zoeken**, dan bij het netwerk op **📶 Verbinden** en voer je het wachtwoord in. **⭐ Wifi-profielen** beheert meerdere netwerken: toevoegen, bewerken, verwijderen, volgorde met ▲ ▼ en **Automatisch** per profiel. De gateway verbindt zelf met het bovenste profiel binnen bereik; **📶 Overschakelen** wisselt meteen. Lukt een verbinding niet, dan zet de gateway binnen ongeveer 1½ minuut de oude instelling terug – het LAN blijft altijd ongemoeid. Op de Orange Pi Zero toont de pagina ook het XR819-stuurprogramma en de bewaker.

## 13. CPS: licentievrij ⇄ zendamateur, kanalen en profielen (vanaf 1.12.0)

<p align="center"><img src="../../screenshots/en-admin-cps.png" alt="CPS" width="90%"></p>
<p align="center"><img src="../../screenshots/menue-betriebsart-baum.png" alt="Menu" width="220"></p>

Bovenaan het **adminmenu** schakelt **Radiomodus: 🆓 Licentievrij | 🎓 Zendamateur** om – licentievrij = PMR446 (70 cm, max. 500 mW ERP) of Freenet (2 m, max. 1 W ERP); zendamateur alleen met machtiging. Onder **⚙️ Admin → 🗂️ CPS – kanalen en profielen** toont de pagina de **vermogensstanden van de module** (SA868S: laag/hoog via software, SA818: H/L-pin op de print) en blokkeert wat boven de grens ligt. Het **kanaalgeheugen** bewaart de huidige instelling en importeert CHIRP-CSV, CSV of JSON (RepeaterMap, met voorbeeld; digitale repeaters worden overgeslagen, de module kan alleen FM). **Profielen** bewaren de basisinstellingen, **⭐** = voorinstelling, **⬇️** exporteert als bestand. **Bandplannen**: ingebouwd IARU-plan, eigen als CSV/JSON.

---

Alle instellingen in detail: [Handboek (Duits)](../../HANDBUCH.md) · Problemen: [Probleemoplossing (Duits)](../../FEHLERSUCHE.md)
