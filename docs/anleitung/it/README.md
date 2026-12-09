# 📘 N8 Gateway – Passo dopo passo

<sub>Lingua: [🇩🇪 Deutsch](../de/README.md) · [🇬🇧 English](../en/README.md) · [🇫🇷 Français](../fr/README.md) · [🇧🇪 Français (Belgique)](../fr-BE/README.md) · [🇭🇺 Magyar](../hu/README.md) · [🇸🇪 Svenska](../sv/README.md) · [🇳🇱 Nederlands](../nl/README.md) · **🇮🇹 Italiano** · [🇪🇸 Español](../es/README.md)</sub>

N8 Gateway collega una radio o un modulo SA818 a una stanza FRN. Questa guida ti accompagna dalla scheda SD vuota al gateway in funzione.

> ⚠️ **Mai trasmettere senza antenna!** Collega un’antenna o un carico fittizio da 50 Ω prima della prima trasmissione.

## Indice

1. [Installare](#1-installare)
2. [Accedere e impostare la password](#2-accedere-e-impostare-la-password)
3. [Confermare il cartello di avviso](#3-confermare-il-cartello-di-avviso)
4. [Procedura guidata](#4-procedura-guidata)
5. [SA818: canale o frequenza radioamatoriale](#5-sa818-canale-o-frequenza-radioamatoriale)
6. [Configurare il display](#6-configurare-il-display)
7. [Vista live](#7-vista-live)
8. [Aggiornare](#8-aggiornare)
9. [Backup](#9-backup)
10. [Piedinatura e LED di stato](#10-piedinatura-e-led-di-stato)
11. [Regolare l’audio](#11-regolare-laudio)

## 1. Installare

**Il modo più semplice:** con **N8 Gateway Image-Builder** (Windows, macOS, Linux): scegliere la scheda, inserire Wi-Fi e password, creare l'immagine, scriverla con Raspberry Pi Imager, collegare l'antenna, accendere e attendere 15–30 minuti. Dettagli con immagini (in tedesco): [immagine pronta](../../IMAGE.md).

<p align="center"><img src="../../screenshots/image-builder/en-platine.png" alt="N8 Gateway Image-Builder" width="80%"></p>

**Novità della 1.0.0:** nel passo **Wiring** (cablaggio) il builder mostra per ogni scheda lo schema di collegamento di SA818, audio e display – anche come immagine da stampare.

<p align="center"><img src="../../screenshots/image-builder/en-verdrahtung.png" alt="N8 Gateway Image-Builder – Verdrahtung" width="80%"></p>

**A mano:** Scrivi DietPi sulla scheda SD, completa la configurazione iniziale e installa `git`. Poi:

```bash
apt-get install -y git
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

L’installer controlla prima la **rete** (con dietpi-config se serve), attiva **UART, I2C e SPI**, crea il servizio e infine mostra l’indirizzo, ad es. `http://192.168.1.50/`. Se sono state attivate interfacce, riavvia una volta.

## 2. Accedere e impostare la password

<p align="center"><img src="../../screenshots/anmeldung.png" alt="Accedere e impostare la password" width="60%"></p>

In alto a destra **🔐 Accedi** con **n8schicht / n8schicht**. L’interfaccia web chiede subito una password propria (almeno 8 caratteri).

## 3. Confermare il cartello di avviso

<p align="center"><img src="../../screenshots/banner-antenne-assistent.png" alt="Confermare il cartello di avviso" width="90%"></p>

Finché nessuna antenna è confermata, la pagina mostra il **cartello di avviso** rosso e il gateway non trasmette. Collega prima l’antenna o il carico fittizio, poi conferma. Accanto, **🧭 Avvia configurazione** apre la procedura guidata.

Dopo la conferma il cartello diventa una **sottile barra gialla** («Mai trasmettere senza antenna! ✅ Antenna confermata»). Se la conferma viene ritirata in 📡 SA818, torna subito il cartello grande.

<p align="center"><img src="../../screenshots/antenne-leiste-bestaetigt.png" alt="✅" width="90%"></p>

## 4. Procedura guidata

<p align="center"><img src="../../screenshots/assistent-2.png" alt="Procedura guidata" width="60%"></p>

La procedura chiede in sei passi: **modulo radio** (SA818 70 cm o 2 m, 🔎 la ricerca legge il firmware), **canale**, **interfaccia** (PTT/squelch tramite GPIO, CM108 o seriale), account **FRN** e infine un riepilogo con **Salva e avvia**.

<p align="center"><img src="../../screenshots/assistent-3.png" alt="Procedura guidata" width="60%"></p>

## 5. SA818: canale o frequenza radioamatoriale

<p align="center"><img src="../../screenshots/admin-sa818.png" alt="SA818: canale o frequenza radioamatoriale" width="90%"></p>

In **⚙️ Admin → 📻 SA818** è preimpostato **senza licenza**: elenco canali **PMR446** (70 cm) o **Freenet** (2 m). La modalità **radioamatore** offre un cursore di frequenza e l’inserimento diretto (144–146 / 430–440 MHz). CTCSS/DCS, squelch, volume e filtri si regolano singolarmente. A ogni avvio il gateway controlla il modulo e lo riscrive solo in caso di differenze.

**Novità in 1.8.0 – SA868S:** se il modulo riporta un firmware come `SA868S_V1.0`, in alto compare **🧩 Rilevato: SA868S**. In modalità radioamatore si sceglie la **potenza di trasmissione** (bassa / alta ≈ 2 W; senza licenza sempre bassa) al posto della larghezza di canale (fissa 12,5 kHz), i filtri seguono il datasheet dell’SA868S e **📶 Ascolta canali** mostra quali canali sono occupati (non si trasmette). Tutte le funzioni SA868S provengono dal datasheet NiceRF SA868S V1.7 e sono contrassegnate **«non testato su hardware»**.

## 6. Configurare il display

<p align="center"><img src="../../screenshots/admin-display-stil.png" alt="Configurare il display" width="90%"></p>

In **🖥️ Display → Hardware** scegli driver (ad es. SSD1306, SH1107, ST7789, ILI9341), bus e dimensione. In **🎨 Stile e aspetto** colori, carattere e layout – l’anteprima si aggiorna subito.

<p align="center"><img src="../../screenshots/display-ssd1306-128x64.png" width="30%"> <img src="../../screenshots/display-st7789-240x240.png" width="30%"></p>

## 7. Vista live

<p align="center"><img src="../../screenshots/live-funk.png" alt="Vista live" width="90%"></p>

La scheda **Live** mostra chi sta parlando (FRN o radio), livelli, spettro audio, intensità del segnale e ultimi ascoltati.

## 8. Aggiornare

<p align="center"><img src="../../screenshots/admin-update.png" alt="Aggiornare" width="90%"></p>

**⚙️ Admin → 🖥️ Sistema → ⬆️ Aggiornamento**: il gateway cerca aggiornamenti ogni ora. **Aggiorna ora** lo installa; se la nuova versione non parte, quella precedente viene ripristinata automaticamente.

## 9. Backup

<p align="center"><img src="../../screenshots/admin-backup.png" alt="Backup" width="90%"></p>

**💾 Backup** scarica un file `.n8gbak` con tutte le impostazioni. In una nuova installazione l’installer propone di ripristinarlo.

## 10. Piedinatura e LED di stato

<p align="center"><img src="../../screenshots/admin-status-leds.png" alt="Piedinatura e LED di stato" width="90%"></p>

In **📻 Radio e interfaccia**, **📌 Applica piedinatura** imposta i pin: Orange Pi Zero con **VoltNode** (PTT pin 12, squelch pin 26, SA818 su `/dev/ttyS1`) o Raspberry Pi. Ogni pin resta modificabile. In **💡 LED di stato** ciascuno degli 8 LED riceve una funzione (funzionamento, TX, RX, FRN, RS232, CM108, errore …), un pin GPIO e la logica; **💡 Test** lo accende per 3 s. La vista live mostra gli stessi LED.

## 11. Regolare l’audio

<p align="center"><img src="../../screenshots/admin-audio.png" alt="Audio" width="90%"></p>

In **🔊 Audio** scegli la scheda audio (🍊 codec dell’Orange Pi o 🎧 CM108) e premi **⭐ Impostazione consigliata**: i controlli principali sono a posto e l’ascolto di ritorno è spento. Poi fai parlare qualcuno sulla frequenza e premi **🎯 Misura 6 s**: il gateway propone il livello di registrazione giusto, **✔ Applica** lo imposta. **⏺ Registra 5 s e ascolta** riproduce l’audio della radio nel browser, **🔈 Tono di prova senza PTT** controlla l’uscita. Tutto viene salvato e riapplicato all’avvio. Se c’è ancora “default”, la pagina propone la scheda giusta; inserimento e rimozione vengono riconosciuti da soli. **🔍 Riconosci canale** scopre se la radio è sul canale sinistro o destro. Lo **spettro** mostra durante la taratura se passa il CTCSS (sotto 300 Hz) e dove si trova la voce.

La pagina è un **mixer**: muovi i fader, **REC** sotto *Dalla radio* deve accendersi in rosso (la scheda registra), **MUTE** (giallo) silenzia un percorso e i **VU-meter** mostrano ingresso e uscita in tempo reale.

<p align="center"><img src="../../screenshots/admin-audio-spektrum.png" alt="Spektrum" width="90%"></p>

**Tic ogni secondo?** Corretto nella 1.13.0: in ricezione l’S-meter interroga l’SA818 solo **una volta all’apertura dello squelch** (muto in quel momento) – prima ogni secondo, e ogni richiesta faceva clic nell’audio. Impostazione: 📡 SA818 → *S-Meter bei Empfang*.

## 12. Configurare il Wi-Fi (dalla 1.9.0)

<p align="center"><img src="../../screenshots/en-admin-wlan.png" alt="Wi-Fi" width="90%"></p>

In **⚙️ Admin → 🌐 Rete, porte e domini → 📶 Wi-Fi** tocca **🔍 Cerca reti**, poi **📶 Connetti** sulla rete e inserisci la password. **⭐ Profili Wi-Fi** gestisce più reti: crea, modifica, elimina, ordine con ▲ ▼ e **Automatico** per profilo. Il gateway si connette da solo al primo profilo nel raggio; **📶 Passa a** cambia subito. Se una connessione non riesce, entro circa 1½ minuti torna l’impostazione precedente – la LAN non viene mai toccata. Sull’Orange Pi Zero la pagina mostra anche il driver XR819 e il watchdog.

## 13. CPS: senza licenza ⇄ radioamatore, canali e profili (dalla 1.12.0)

<p align="center"><img src="../../screenshots/en-admin-cps.png" alt="CPS" width="90%"></p>
<p align="center"><img src="../../screenshots/menue-betriebsart-baum.png" alt="Menu" width="220"></p>

In cima al **menu admin**, **Modalità radio: 🆓 Senza licenza | 🎓 Radioamatore** commuta – senza licenza = PMR446 (70 cm, max. 500 mW ERP) o Freenet (2 m, max. 1 W ERP); radioamatore solo con licenza. In **⚙️ Admin → 🗂️ CPS – canali e profili** la pagina mostra i **livelli di potenza del modulo** (SA868S: basso/alto via software, SA818: pin H/L sulla scheda) e blocca ciò che supera il limite. La **memoria canali** salva l’impostazione attuale e importa CHIRP-CSV, CSV o JSON (RepeaterMap, con anteprima; i ripetitori digitali vengono saltati, il modulo fa solo FM). I **profili** salvano le impostazioni di base, **⭐** = preimpostazione, **⬇️** esporta come file. **Piani di banda**: piano IARU integrato, i propri in CSV/JSON.

---

Tutte le impostazioni in dettaglio: [Manuale (tedesco)](../../HANDBUCH.md) · Problemi: [Risoluzione problemi (tedesco)](../../FEHLERSUCHE.md)
