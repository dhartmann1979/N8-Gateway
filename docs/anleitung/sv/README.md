# 📘 N8 Gateway – Steg för steg

<sub>Språk: [🇩🇪 Deutsch](../de/README.md) · [🇬🇧 English](../en/README.md) · [🇫🇷 Français](../fr/README.md) · [🇧🇪 Français (Belgique)](../fr-BE/README.md) · [🇭🇺 Magyar](../hu/README.md) · **🇸🇪 Svenska** · [🇳🇱 Nederlands](../nl/README.md) · [🇮🇹 Italiano](../it/README.md) · [🇪🇸 Español](../es/README.md)</sub>

N8 Gateway kopplar en radio eller en SA818-modul till ett FRN-rum. Den här guiden tar dig från ett tomt SD-kort till en gateway i drift.

> ⚠️ **Sänd aldrig utan antenn!** Anslut en antenn eller en 50 Ω konstlast innan gatewayen sänder första gången.

## Innehåll

1. [Installera](#1-installera)
2. [Logga in och sätt lösenord](#2-logga-in-och-sätt-lösenord)
3. [Bekräfta varningsskylten](#3-bekräfta-varningsskylten)
4. [Inställningsguide](#4-inställningsguide)
5. [SA818: kanal eller amatörfrekvens](#5-sa818-kanal-eller-amatörfrekvens)
6. [Ställ in displayen](#6-ställ-in-displayen)
7. [Livevy](#7-livevy)
8. [Uppdatera](#8-uppdatera)
9. [Säkerhetskopiera](#9-säkerhetskopiera)
10. [Stiftbeläggning och status-lysdioder](#10-stiftbeläggning-och-status-lysdioder)
11. [Ställ in ljudet](#11-ställ-in-ljudet)

## 1. Installera

**Enklast:** med **N8 Gateway Image-Builder** (Windows, macOS, Linux): välj kort, ange wifi och lösenord, bygg avbildningen, skriv den med Raspberry Pi Imager, anslut antennen, slå på och vänta 15–30 minuter. Detaljer med bilder (på tyska): [färdig avbildning](../../IMAGE.md).

<p align="center"><img src="../../screenshots/image-builder/en-platine.png" alt="N8 Gateway Image-Builder" width="80%"></p>

**Nytt i 1.0.0:** i steget **Wiring** (koppling) visar buildern ett kopplingsschema för varje kort – hur SA818, ljud och display ansluts – även som bild att skriva ut.

<p align="center"><img src="../../screenshots/image-builder/en-verdrahtung.png" alt="N8 Gateway Image-Builder – Verdrahtung" width="80%"></p>

**För hand:** Skriv DietPi till SD-kortet, slutför grundinställningen och installera `git`. Sedan:

```bash
apt-get install -y git
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

Installationsprogrammet kontrollerar först **nätverket** (med dietpi-config vid behov), slår på **UART, I2C och SPI**, skapar tjänsten och visar till sist adressen, t.ex. `http://192.168.1.50/`. Om gränssnitt slogs på, starta om en gång.

## 2. Logga in och sätt lösenord

<p align="center"><img src="../../screenshots/anmeldung.png" alt="Logga in och sätt lösenord" width="60%"></p>

Uppe till höger **🔐 Logga in** med **n8schicht / n8schicht**. Webbgränssnittet kräver direkt ett eget lösenord (minst 8 tecken).

## 3. Bekräfta varningsskylten

<p align="center"><img src="../../screenshots/banner-antenne-assistent.png" alt="Bekräfta varningsskylten" width="90%"></p>

Så länge ingen antenn är bekräftad visar sidan den röda **varningsskylten** och gatewayen sänder inte. Anslut först antenn eller konstlast, bekräfta sedan. Bredvid öppnar **🧭 Starta inställning** guiden.

Efter bekräftelsen krymper skylten till en **smal gul list** (”Sänd aldrig utan antenn! ✅ Antenn bekräftad”). Tar du tillbaka bekräftelsen under 📡 SA818 kommer den stora skylten tillbaka direkt.

<p align="center"><img src="../../screenshots/antenne-leiste-bestaetigt.png" alt="✅" width="90%"></p>

## 4. Inställningsguide

<p align="center"><img src="../../screenshots/assistent-2.png" alt="Inställningsguide" width="60%"></p>

Guiden frågar i sex steg: **radiomodul** (SA818 70 cm eller 2 m, 🔎 sök läser firmware), **kanal**, **gränssnitt** (PTT/brusspärr via GPIO, CM108 eller seriellt), **FRN**-konto och till sist en sammanfattning med **Spara och starta**.

<p align="center"><img src="../../screenshots/assistent-3.png" alt="Inställningsguide" width="60%"></p>

## 5. SA818: kanal eller amatörfrekvens

<p align="center"><img src="../../screenshots/admin-sa818.png" alt="SA818: kanal eller amatörfrekvens" width="90%"></p>

Under **⚙️ Admin → 📻 SA818** är **licensfritt** förvalt: kanallista **PMR446** (70 cm) eller **Freenet** (2 m). Läget **amatörradio** har ett frekvensreglage och direktinmatning (144–146 / 430–440 MHz). CTCSS/DCS, brusspärr, volym och filter ställs in var för sig. Vid varje start kontrollerar gatewayen modulen och skriver bara om den vid avvikelse.

**Nytt i 1.8.0 – SA868S:** Om modulen rapporterar en firmware som `SA868S_V1.0` visas **🧩 Identifierad: SA868S** överst. I amatörläget väljer du då **sändareffekt** (låg / hög ≈ 2 W; licensfritt alltid låg) i stället för kanalbredd (fast 12,5 kHz), filtren följer SA868S-databladet och **📶 Lyssna på kanaler** visar vilka kanaler som är upptagna (inget sänds). Alla SA868S-funktioner kommer från databladet NiceRF SA868S V1.7 och är märkta **”ej testat på hårdvara”**.

## 6. Ställ in displayen

<p align="center"><img src="../../screenshots/admin-display-stil.png" alt="Ställ in displayen" width="90%"></p>

Under **🖥️ Display → Hårdvara** väljer du drivrutin (t.ex. SSD1306, SH1107, ST7789, ILI9341), buss och storlek. Under **🎨 Stil & utseende** färger, typsnitt och layout – förhandsvisningen uppdateras direkt.

<p align="center"><img src="../../screenshots/display-ssd1306-128x64.png" width="30%"> <img src="../../screenshots/display-st7789-240x240.png" width="30%"></p>

## 7. Livevy

<p align="center"><img src="../../screenshots/live-funk.png" alt="Livevy" width="90%"></p>

Fliken **Live** visar vem som pratar (FRN eller radio), nivåer, ljudspektrum, signalstyrka och senast hörda.

## 8. Uppdatera

<p align="center"><img src="../../screenshots/admin-update.png" alt="Uppdatera" width="90%"></p>

**⚙️ Admin → 🖥️ System → ⬆️ Uppdatering**: gatewayen söker efter uppdateringar varje timme. **Uppdatera nu** installerar; startar inte den nya versionen återställs den förra automatiskt.

## 9. Säkerhetskopiera

<p align="center"><img src="../../screenshots/admin-backup.png" alt="Säkerhetskopiera" width="90%"></p>

**💾 Backup** laddar ner en `.n8gbak`-fil med alla inställningar. Vid nyinstallation erbjuder installationsprogrammet att läsa in den igen.

## 10. Stiftbeläggning och status-lysdioder

<p align="center"><img src="../../screenshots/admin-status-leds.png" alt="Stiftbeläggning och status-lysdioder" width="90%"></p>

Under **📻 Radio & gränssnitt** ställer **📌 Använd stiftbeläggning** in stiften: Orange Pi Zero med **VoltNode** (PTT stift 12, brusspärr stift 26, SA818 på `/dev/ttyS1`) eller Raspberry Pi. Alla stift går att ändra. Under **💡 Status-lysdioder** får var och en av upp till 8 lysdioder en funktion (drift, TX, RX, FRN, RS232, CM108, fel …), ett GPIO-stift och logik; **💡 Test** tänder den i 3 s. Livevyn visar samma lysdioder.

## 11. Ställ in ljudet

<p align="center"><img src="../../screenshots/admin-audio.png" alt="Ljud" width="90%"></p>

Under **🔊 Ljud** väljer du ljudkortet (🍊 Orange Pi-kodek eller 🎧 CM108) och trycker på **⭐ Rekommenderad inställning** – de viktiga reglagen ställs in och medhörningen stängs av. Låt sedan någon prata på frekvensen och tryck på **🎯 Mät 6 s**: gatewayen föreslår rätt inspelningsnivå, **✔ Använd** ställer in den. **⏺ Spela in 5 s och lyssna** spelar upp ljudet från radion i webbläsaren, **🔈 Testton utan PTT** kontrollerar utgången. Allt sparas och ställs in igen vid start. Står det fortfarande ”default” föreslår sidan rätt kort; in- och urkoppling känns av automatiskt. **🔍 Känn av kanal** tar reda på om radion sitter på vänster eller höger kanal. **Spektrumet** visar vid nivåinställningen om CTCSS (under 300 Hz) kommer igenom och var rösten ligger.

Sidan är ett **mixerbord**: dra i fadrarna, **REC** under *Från radion* ska lysa rött (kortet spelar in), **MUTE** (gult) tystar en väg och **VU-mätarna** visar in- och utgång live.

<p align="center"><img src="../../screenshots/admin-audio-spektrum.png" alt="Spektrum" width="90%"></p>

**Tickande varje sekund?** Åtgärdat i 1.13.0: vid mottagning frågar S-metern SA818 bara **en gång när brusspärren öppnar** (tyst under tiden) – tidigare varje sekund, och varje fråga klickade i ljudet. Inställning: 📡 SA818 → *S-Meter bei Empfang*.

## 12. Ställ in Wi-Fi (från 1.9.0)

<p align="center"><img src="../../screenshots/en-admin-wlan.png" alt="Wi-Fi" width="90%"></p>

Under **⚙️ Admin → 🌐 Nätverk, portar och domäner → 📶 Wi-Fi** trycker du på **🔍 Sök nätverk**, sedan **📶 Anslut** vid nätverket och anger lösenordet. **⭐ Wi-Fi-profiler** hanterar flera nätverk: lägg till, redigera, radera, ordning med ▲ ▼ och **Automatiskt** per profil. Gatewayen ansluter själv till den översta profilen inom räckhåll; **📶 Växla** byter direkt. Misslyckas en anslutning återställs den gamla inställningen inom ungefär 1½ minut – LAN rörs aldrig. På Orange Pi Zero visar sidan även XR819-drivrutinen och vakten.

## 13. CPS: licensfri ⇄ amatörradio, kanaler och profiler (från 1.12.0)

<p align="center"><img src="../../screenshots/en-admin-cps.png" alt="CPS" width="90%"></p>
<p align="center"><img src="../../screenshots/menue-betriebsart-baum.png" alt="Menu" width="220"></p>

Överst i **adminmenyn** växlar **Radioläge: 🆓 Licensfri | 🎓 Amatörradio** – licensfri = PMR446 (70 cm, högst 500 mW ERP) eller Freenet (2 m, högst 1 W ERP); amatörradio bara med licens. Under **⚙️ Admin → 🗂️ CPS – kanaler och profiler** visar sidan **modulens effektsteg** (SA868S: låg/hög via mjukvara, SA818: H/L-stift på kortet) och spärrar det som ligger över gränsen. **Kanalminnet** sparar aktuell inställning och importerar CHIRP-CSV, CSV eller JSON (RepeaterMap, med förhandsvisning; digitala repeatrar hoppas över, modulen kan bara FM). **Profiler** sparar grundinställningarna, **⭐** = förinställning, **⬇️** exporterar som fil. **Bandplaner**: inbyggd IARU-plan, egna som CSV/JSON.

---

Alla inställningar i detalj: [Handbok (tyska)](../../HANDBUCH.md) · Problem: [Felsökning (tyska)](../../FEHLERSUCHE.md)
