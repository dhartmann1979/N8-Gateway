# 📘 N8 Gateway – Lépésről lépésre

<sub>Nyelv: [🇩🇪 Deutsch](../de/README.md) · [🇬🇧 English](../en/README.md) · [🇫🇷 Français](../fr/README.md) · [🇧🇪 Français (Belgique)](../fr-BE/README.md) · **🇭🇺 Magyar** · [🇸🇪 Svenska](../sv/README.md) · [🇳🇱 Nederlands](../nl/README.md) · [🇮🇹 Italiano](../it/README.md) · [🇪🇸 Español](../es/README.md)</sub>

Az N8 Gateway egy rádiót vagy SA818 modult köt össze egy FRN szobával. Ez az útmutató az üres SD-kártyától a működő átjáróig vezet.

> ⚠️ **Soha ne adj antenna nélkül!** Az első adás előtt csatlakoztass antennát vagy 50 Ω-os műterhelést.

## Tartalom

1. [Telepítés](#1-telepítés)
2. [Bejelentkezés és jelszó](#2-bejelentkezés-és-jelszó)
3. [Figyelmeztető tábla nyugtázása](#3-figyelmeztető-tábla-nyugtázása)
4. [Beállító varázsló](#4-beállító-varázsló)
5. [SA818: csatorna vagy rádióamatőr frekvencia](#5-sa818-csatorna-vagy-rádióamatőr-frekvencia)
6. [Kijelző beállítása](#6-kijelző-beállítása)
7. [Élő nézet](#7-élő-nézet)
8. [Frissítés](#8-frissítés)
9. [Mentés](#9-mentés)
10. [Lábkiosztás és állapot-LED-ek](#10-lábkiosztás-és-állapot-led-ek)
11. [Hang beállítása](#11-hang-beállítása)

## 1. Telepítés

**Legegyszerűbb:** az **N8 Gateway Image-Builder** alkalmazással (Windows, macOS, Linux): panel kiválasztása, Wi-Fi és jelszó megadása, image készítése, kiírás Raspberry Pi Imagerrel, antenna csatlakoztatása, bekapcsolás, 15–30 perc várakozás. Részletek képekkel (németül): [kész image](../../IMAGE.md).

<p align="center"><img src="../../screenshots/image-builder/en-platine.png" alt="N8 Gateway Image-Builder" width="80%"></p>

**Újdonság az 1.0.0-ban:** a **Wiring** (bekötés) lépésben a builder minden panelhez kapcsolási rajzot mutat az SA818, a hang és a kijelző bekötéséről – nyomtatható képként is.

<p align="center"><img src="../../screenshots/image-builder/en-verdrahtung.png" alt="N8 Gateway Image-Builder – Verdrahtung" width="80%"></p>

**Kézzel:** Írd a DietPi-t az SD-kártyára, fejezd be az alapbeállítást és telepítsd a `git`-et. Utána:

```bash
apt-get install -y git
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

A telepítő először a **hálózatot** ellenőrzi (szükség esetén dietpi-config), bekapcsolja az **UART, I2C és SPI** felületet, létrehozza a szolgáltatást, végül kiírja a címet, pl. `http://192.168.1.50/`. Ha felületeket kapcsolt be, egyszer indítsd újra.

## 2. Bejelentkezés és jelszó

<p align="center"><img src="../../screenshots/anmeldung.png" alt="Bejelentkezés és jelszó" width="60%"></p>

Jobb fent **🔐 Bejelentkezés**: **n8schicht / n8schicht**. A webfelület azonnal saját jelszót kér (legalább 8 karakter).

## 3. Figyelmeztető tábla nyugtázása

<p align="center"><img src="../../screenshots/banner-antenne-assistent.png" alt="Figyelmeztető tábla nyugtázása" width="90%"></p>

Amíg nincs antenna nyugtázva, az oldal a piros **figyelmeztető táblát** mutatja, és az átjáró nem ad. Előbb csatlakoztasd az antennát vagy a műterhelést, aztán nyugtázd. Mellette a **🧭 Beállítás indítása** nyitja a varázslót.

Nyugtázás után a tábla **keskeny sárga sávvá** zsugorodik („Soha ne adj antenna nélkül! ✅ Antenna megerősítve”). Ha a 📡 SA818 alatt visszavonod a nyugtázást, azonnal visszajön a nagy tábla.

<p align="center"><img src="../../screenshots/antenne-leiste-bestaetigt.png" alt="✅" width="90%"></p>

## 4. Beállító varázsló

<p align="center"><img src="../../screenshots/assistent-2.png" alt="Beállító varázsló" width="60%"></p>

A varázsló hat lépésben kérdez: **rádiómodul** (SA818 70 cm vagy 2 m, a 🔎 keresés kiolvassa a firmware-t), **csatorna**, **interfész** (PTT/zajzár GPIO, CM108 vagy soros), **FRN** fiók, végül összegzés **Mentés és indítás** gombbal.

<p align="center"><img src="../../screenshots/assistent-3.png" alt="Beállító varázsló" width="60%"></p>

## 5. SA818: csatorna vagy rádióamatőr frekvencia

<p align="center"><img src="../../screenshots/admin-sa818.png" alt="SA818: csatorna vagy rádióamatőr frekvencia" width="90%"></p>

A **⚙️ Admin → 📻 SA818** alatt alapból **engedélymentes** mód: **PMR446** (70 cm) vagy **Freenet** (2 m) csatornalista. A **rádióamatőr** módban frekvencia-csúszka és közvetlen bevitel (144–146 / 430–440 MHz) van. CTCSS/DCS, zajzár, hangerő és szűrők külön állíthatók. Minden indításkor az átjáró ellenőrzi a modult, és csak eltérés esetén írja újra.

**Új az 1.8.0-ban – SA868S:** Ha a modul `SA868S_V1.0`-hoz hasonló firmware-t jelez, felül megjelenik a **🧩 Felismerve: SA868S**. Rádióamatőr módban ekkor a csatornaszélesség (fix 12,5 kHz) helyett az **adóteljesítmény** választható (alacsony / magas ≈ 2 W; engedélymentesen mindig alacsony), a szűrők az SA868S adatlapját követik, a **📶 Csatornák lehallgatása** pedig megmutatja, mely csatornák foglaltak (nincs adás). Minden SA868S-funkció a NiceRF SA868S V1.7 adatlapból származik, és **„hardveren nem tesztelt”** jelölést kapott.

## 6. Kijelző beállítása

<p align="center"><img src="../../screenshots/admin-display-stil.png" alt="Kijelző beállítása" width="90%"></p>

A **🖥️ Kijelző → Hardver** alatt válaszd ki a meghajtót (pl. SSD1306, SH1107, ST7789, ILI9341), a buszt és a méretet. A **🎨 Stílus és megjelenés** alatt színek, betű és elrendezés – az előnézet azonnal frissül.

<p align="center"><img src="../../screenshots/display-ssd1306-128x64.png" width="30%"> <img src="../../screenshots/display-st7789-240x240.png" width="30%"></p>

## 7. Élő nézet

<p align="center"><img src="../../screenshots/live-funk.png" alt="Élő nézet" width="90%"></p>

Az **Élő** fül mutatja, ki beszél (FRN vagy rádió), a szinteket, a hangspektrumot, a térerőt és a legutóbb hallottakat.

## 8. Frissítés

<p align="center"><img src="../../screenshots/admin-update.png" alt="Frissítés" width="90%"></p>

**⚙️ Admin → 🖥️ Rendszer → ⬆️ Frissítés**: az átjáró óránként keres frissítést. A **Frissítés most** telepíti; ha az új verzió nem indul, az előző automatikusan visszaáll.

## 9. Mentés

<p align="center"><img src="../../screenshots/admin-backup.png" alt="Mentés" width="90%"></p>

A **💾 Mentés** letölt egy `.n8gbak` fájlt minden beállítással. Új telepítéskor a telepítő felajánlja a visszaállítását.

## 10. Lábkiosztás és állapot-LED-ek

<p align="center"><img src="../../screenshots/admin-status-leds.png" alt="Lábkiosztás és állapot-LED-ek" width="90%"></p>

A **📻 Rádió és interfész** alatt a **📌 Lábkiosztás átvétele** beállítja a lábakat: Orange Pi Zero **VoltNode**-dal (PTT 12-es láb, zajzár 26-os láb, SA818 a `/dev/ttyS1`-en) vagy Raspberry Pi. Minden láb szabadon módosítható. A **💡 Állapot-LED-ek** alatt mind a 8 LED kap funkciót (üzem, TX, RX, FRN, RS232, CM108, hiba …), GPIO-lábat és logikát; a **💡 Teszt** 3 mp-re felkapcsolja. Az élő nézet ugyanezeket a LED-eket mutatja.

## 11. Hang beállítása

<p align="center"><img src="../../screenshots/admin-audio.png" alt="Hang" width="90%"></p>

A **🔊 Hang** oldalon válaszd ki a hangkártyát (🍊 Orange Pi kodek vagy 🎧 CM108), és nyomd meg a **⭐ Ajánlott beállítás** gombot – a fontos szabályzók beállnak, a visszahallgatás kikapcsol. Ezután beszéljen valaki a frekvencián, és nyomd meg a **🎯 6 s mérés** gombot: az átjáró javasolja a megfelelő felvételi szintet, a **✔ Átvétel** beállítja. A **⏺ 5 s felvétel és meghallgatás** lejátssza a rádió hangját a böngészőben, a **🔈 Teszthang PTT nélkül** a kimenetet ellenőrzi. Minden elmentődik, és induláskor újra beáll. Ha még „default” áll ott, az oldal javasolja a megfelelő kártyát; a be- és kihúzást az átjáró magától észleli. A **🔍 Csatorna felismerése** kideríti, hogy a rádió a bal vagy a jobb csatornán van. A **spektrum** szintbeállításkor mutatja, átjön-e a CTCSS (300 Hz alatt), és hol van a beszéd.

Az oldal egy **keverőpult**: húzd a fadereket, a *Rádióból* alatti **REC** pirosan világítson (a kártya felvesz), a **MUTE** (sárga) elnémít egy utat, a **VU-mérők** élőben mutatják a be- és kimenetet.

<p align="center"><img src="../../screenshots/admin-audio-spektrum.png" alt="Spektrum" width="90%"></p>

**Másodpercenkénti kattogás?** 1.13.0-ban javítva: vételkor az S-méter csak **egyszer, a zajzár nyitásakor** kérdezi le az SA818-at (közben némít) – korábban másodpercenként, és minden lekérdezés kattant a hangban. Beállítás: 📡 SA818 → *S-Meter bei Empfang*.

## 12. Wi-Fi beállítása (1.9.0-tól)

<p align="center"><img src="../../screenshots/en-admin-wlan.png" alt="Wi-Fi" width="90%"></p>

Az **⚙️ Admin → 🌐 Hálózat, portok és domainek → 📶 Wi-Fi** alatt koppints a **🔍 Hálózatok keresése** gombra, majd a hálózatnál a **📶 Kapcsolódás** gombra, és add meg a jelszót. A **⭐ Wi-Fi profilok** több hálózatot kezel: létrehozás, szerkesztés, törlés, sorrend ▲ ▼ és profilonként **Automatikus**. Az átjáró magától a legfelső elérhető profilhoz kapcsolódik; az **📶 Átváltás** azonnal vált. Ha a kapcsolat nem jön létre, kb. 1½ percen belül visszaáll a régi beállítás – a LAN-hoz soha nem nyúl. Orange Pi Zerón az XR819 illesztőprogram és az őr is látszik.

## 13. CPS: engedélymentes ⇄ rádióamatőr, csatornák és profilok (1.12.0-tól)

<p align="center"><img src="../../screenshots/en-admin-cps.png" alt="CPS" width="90%"></p>
<p align="center"><img src="../../screenshots/menue-betriebsart-baum.png" alt="Menu" width="220"></p>

Az **admin menü** tetején a **Rádió üzemmód: 🆓 Engedélymentes | 🎓 Rádióamatőr** kapcsoló vált – engedélymentes = PMR446 (70 cm, legfeljebb 500 mW ERP) vagy Freenet (2 m, legfeljebb 1 W ERP); rádióamatőr csak engedéllyel. Az **⚙️ Admin → 🗂️ CPS – csatornák és profilok** oldal a **modul teljesítményfokozatait** mutatja (SA868S: alacsony/magas szoftverből, SA818: H/L láb a panelen), és tiltja, ami a határ fölött van. A **csatornamemória** elmenti az aktuális beállítást, és CHIRP-CSV, CSV vagy JSON (RepeaterMap) fájlt importál előnézettel; a digitális átjátszókat kihagyja, a modul csak FM-et tud. A **profilok** az alapbeállításokat mentik, **⭐** = előbeállítás, **⬇️** fájlba exportál. **Sávtervek**: beépített IARU-terv, saját CSV/JSON-ból.

---

Minden beállítás részletesen: [Kézikönyv (német)](../../HANDBUCH.md) · Hibák: [Hibakeresés (német)](../../FEHLERSUCHE.md)
