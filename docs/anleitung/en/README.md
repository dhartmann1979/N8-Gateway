# 📘 N8 Gateway – Step by step

<sub>Language: [🇩🇪 Deutsch](../de/README.md) · **🇬🇧 English** · [🇫🇷 Français](../fr/README.md) · [🇧🇪 Français (Belgique)](../fr-BE/README.md) · [🇭🇺 Magyar](../hu/README.md) · [🇸🇪 Svenska](../sv/README.md) · [🇳🇱 Nederlands](../nl/README.md) · [🇮🇹 Italiano](../it/README.md) · [🇪🇸 Español](../es/README.md)</sub>

N8 Gateway connects a radio or an SA818 module to an FRN room. This guide takes you from an empty SD card to a running gateway.

> ⚠️ **Never transmit without an antenna!** Connect an antenna or a 50 Ω dummy load before the gateway transmits for the first time.

## Contents

1. [Install](#1-install)
2. [Log in and set a password](#2-log-in-and-set-a-password)
3. [Confirm the warning sign](#3-confirm-the-warning-sign)
4. [Setup wizard](#4-setup-wizard)
5. [SA818: channel or amateur frequency](#5-sa818-channel-or-amateur-frequency)
6. [Set up the display](#6-set-up-the-display)
7. [Live view](#7-live-view)
8. [Update](#8-update)
9. [Back up](#9-back-up)
10. [Pin layout and status LEDs](#10-pin-layout-and-status-leds)
11. [Set up audio](#11-set-up-audio)

## 1. Install

**Easiest:** with the **N8 Gateway Image-Builder** (Windows, macOS, Linux): choose the board, enter Wi-Fi and password, build the image, write it to the card with Raspberry Pi Imager, connect the antenna, power on, wait 15–30 minutes – done. Details with pictures (German): [ready-made image](../../IMAGE.md).

<p align="center"><img src="../../screenshots/image-builder/en-platine.png" alt="N8 Gateway Image-Builder" width="80%"></p>

**New in 1.0.0:** in the **Wiring** step the builder shows a schematic for every board – how to connect the SA818, audio and display – also as an image to print.

<p align="center"><img src="../../screenshots/image-builder/en-verdrahtung.png" alt="N8 Gateway Image-Builder – Verdrahtung" width="80%"></p>

**By hand:** Write DietPi to the SD card, finish the first-run setup and install `git`. Then:

```bash
apt-get install -y git
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

The installer first checks the **network** (using dietpi-config if needed), enables **UART, I2C and SPI**, sets up the service and finally shows the address, e.g. `http://192.168.1.50/`. If interfaces were enabled, reboot once.

## 2. Log in and set a password

<p align="center"><img src="../../screenshots/mein-konto-erster-login.png" alt="Log in and set a password" width="60%"></p>

Top right **🔐 Log in** with **n8schicht / n8schicht** – on first login the box **🔑 First login** in the login window fills both in with one click.
Right after that **🔑 My account** opens (exactly like the N8 Hotspot): choose your own username, current password `n8schicht`,
new password (min. 8) twice, **Save** – then log in again.
Until then nothing else is possible in the admin area – not even other accounts. Add more admins afterwards under
*👥 Users & access*; *🔑 Sessions* lists every login and ends any of them at once.

## 3. Confirm the warning sign

<p align="center"><img src="../../screenshots/banner-antenne-assistent.png" alt="Confirm the warning sign" width="90%"></p>

Until an antenna is confirmed, the page shows the red **warning sign** and the gateway does not transmit. Connect the antenna or dummy load first, then confirm. Next to it, **🧭 Start setup** opens the wizard.

Once confirmed, the sign shrinks to a **slim yellow bar** (“Never transmit without an antenna! ✅ Antenna confirmed”) on 📡 SA818, 📻 Radio & interface and 🧭 Setup. If you withdraw the confirmation under 📡 SA818, the big sign is back at once.

<p align="center"><img src="../../screenshots/antenne-leiste-bestaetigt.png" alt="✅" width="90%"></p>

## 4. Setup wizard

<p align="center"><img src="../../screenshots/assistent-2.png" alt="Setup wizard" width="60%"></p>

The wizard asks in six steps: **radio module** (SA818 70 cm or 2 m, 🔎 search module reads the firmware), **channel**, **interface** (PTT/squelch via GPIO, CM108 or serial), **FRN** account and finally a summary with **Save and start**.

<p align="center"><img src="../../screenshots/assistent-3.png" alt="Setup wizard" width="60%"></p>

## 5. SA818: channel or amateur frequency

<p align="center"><img src="../../screenshots/en-admin-sa818.png" alt="SA818: channel or amateur frequency" width="90%"></p>

Under **⚙️ Admin → 📻 SA818**, **licence-free** is the default: channel list **PMR446** (70 cm) or **Freenet** (2 m). **Amateur radio** mode offers a frequency slider and direct entry (144–146 / 430–440 MHz). CTCSS/DCS, squelch, volume and filters can each be adjusted. On every start the gateway checks the module and only rewrites it if something differs.

**New in 1.8.0 – SA868S:** If the module reports firmware such as `SA868S_V1.0`, **🧩 Detected: SA868S** appears at the top. In amateur mode you then choose the **transmit power** (low / high ≈ 2 W; licence-free is always low) instead of the channel width (fixed 12.5 kHz), the filters follow the SA868S datasheet, and **📶 Listen to channels** shows which channels are busy (nothing is transmitted). All SA868S extras come from the NiceRF SA868S V1.7 datasheet and are marked **“untested on hardware”**.

<p align="center"><img src="../../screenshots/admin-sa868s.png" alt="SA868S detected" width="90%"></p>

**New in 1.8.1 – S-meter:** From the module's RSSI the gateway shows an S-meter (S1–S9, S9+20/+40/+60; IARU: S9 = −93 dBm, 6 dB per unit) in the live view and on the SA818 page. No datasheet gives the RSSI → dBm conversion: press **🎯 Quiet = S0** on a free channel; for exact values set zero point and slope with a signal generator.

## 6. Set up the display

<p align="center"><img src="../../screenshots/admin-display-stil.png" alt="Set up the display" width="90%"></p>

Under **🖥️ Display → 🔌 Hardware** pick a **template (model)** – from 0.91″ to 10.1″: 16×2 or 20×4 character LCD with I2C adapter, OLED (SSD1306, SH1106 …), TFT (ST7735, ST7789, ILI9341, ILI9486 …) or a large HDMI/DSI display. Driver, connection and size are set for you; an example image and the wiring appear on the left. Under **🎨 Style & look** choose colours, font and layout – the preview updates instantly. **🖼️ Examples & sizes** shows every display side by side.

> ⚠️ Character LCD with I2C adapter: VCC to 5 V, but connect SDA/SCL to the 3.3 V GPIOs only through a level shifter or with the adapter's pull-ups removed. Details (German): [DISPLAY.md](../../DISPLAY.md).

<p align="center"><img src="../../screenshots/display-ssd1306-128x64.png" width="30%"> <img src="../../screenshots/display-st7789-240x240.png" width="30%"></p>

## 7. Live view

<p align="center"><img src="../../screenshots/en-live.png" alt="Live view" width="90%"></p>

The **Live** tab shows who is talking (FRN or radio), levels, audio spectrum, signal strength and last heard.

## 8. Update

<p align="center"><img src="../../screenshots/admin-update.png" alt="Update" width="90%"></p>

**⚙️ Admin → 🖥️ System → ⬆️ Update**: the gateway checks for updates every hour. **Update now** installs it; if the new version does not start, the previous one is restored automatically.

## 9. Back up

<p align="center"><img src="../../screenshots/admin-backup.png" alt="Back up" width="90%"></p>

**💾 Backup** downloads an `.n8gbak` file with all settings. On a fresh install the installer offers to restore it.

## 10. Pin layout and status LEDs

<p align="center"><img src="../../screenshots/admin-status-leds.png" alt="Pin layout and status LEDs" width="90%"></p>

Under **📻 Radio & interface**, **📌 Apply pin layout** sets the matching pins: Orange Pi Zero with **VoltNode** (PTT pin 12, squelch pin 26, SA818 on `/dev/ttyS1`) or Raspberry Pi. Every pin stays freely adjustable. Under **💡 Status LEDs** each of up to 8 LEDs gets a function (running, TX, RX, FRN, RS232, CM108, error …), a GPIO pin and its logic; **💡 Test** lights it for 3 s. The live view shows the same LEDs.

## 11. Set up audio

<p align="center"><img src="../../screenshots/admin-audio.png" alt="Audio" width="90%"></p>

Under **🔊 Audio**, tap the sound card (🍊 Orange Pi codec or 🎧 CM108) and press **⭐ Recommended setting** – the key controls are set and the monitor path is off. Then let someone talk on the frequency and press **🎯 Measure 6 s**: the gateway suggests the right capture level, **✔ Apply** sets it. **⏺ Record 5 s & listen** plays the audio from the radio in your browser, **🔈 Test tone without PTT** checks the output. Everything is saved and applied again at start. If it still says “default”, the page suggests the right card (**✔ Use this card**); plugging and unplugging is detected automatically. **🔍 Detect channel** finds out whether the radio is on the left or right channel. The **spectrum** shows while levelling whether CTCSS (below 300 Hz) gets through and where the voice sits.

The page is a **mixing desk**: drag the faders, **REC** under *From radio* must light red (the card records), **MUTE** (yellow) silences a path, and the **VU meters** show input and output live.

<p align="center"><img src="../../screenshots/admin-audio-spektrum.png" alt="Spektrum" width="90%"></p>

**Ticking once per second?** Fixed in 1.13.0: while receiving, the S-meter now asks the SA818 only **once when the squelch opens** (muted for that moment) – before, it asked every second and every query clicked in the audio. Setting: 📡 SA818 → *S-meter while receiving*.

## 12. Set up Wi-Fi (from 1.9.0)

<p align="center"><img src="../../screenshots/en-admin-wlan.png" alt="Wi-Fi" width="90%"></p>

Under **⚙️ Admin → 🌐 Network, ports & domains → 📶 Wi-Fi** tap **🔍 Search networks**, then **📶 Connect** on the network and enter the password. **⭐ Wi-Fi profiles** manages several networks: **➕ Add profile**, **✏️ Edit**, **🗑️ Delete**, order with ▲ ▼ and **Automatic** per profile. The gateway connects by itself to the topmost profile in range; **📶 Switch** changes at once. If a connection fails (e.g. wrong password), the gateway restores the old setting within about 1½ minutes – the LAN is never touched. On the Orange Pi Zero the page also shows the XR819 driver and the Wi-Fi watchdog.

## 13. CPS: licence-free ⇄ ham radio, channels and profiles (from 1.12.0)

<p align="center"><img src="../../screenshots/en-admin-cps.png" alt="CPS" width="90%"></p>
<p align="center"><img src="../../screenshots/menue-betriebsart-baum.png" alt="Menu" width="220"></p>

At the top of the **admin menu**, **Radio mode: 🆓 Licence-free | 🎓 Ham radio** switches over – licence-free is PMR446 (70 cm, at most 500 mW ERP) or Freenet (2 m, at most 1 W ERP); ham radio only with a licence. Under **⚙️ Admin → 📡 Operation → 🗂️ CPS – channels & profiles** the page shows the **power levels of the module** (SA868S: low/high by software, SA818: H/L pin on the board) and locks what is above the limit. In the **📒 channel memory**, **➕ Save current setting** stores the channel, **📥 Import frequency list / RepeaterMap** takes CHIRP CSV, CSV or JSON (with preview; digital repeaters are skipped, the module only does FM), **▶** tunes an entry. Under **👤 Profiles**, **💾 Save basic settings as a profile** keeps everything, **⭐ Preset** marks the profile for **↩️ Reset to preset**, **⬇️** saves it as a file. **🗺️ Band plans**: built-in IARU plan, your own as CSV/JSON.

---

All settings in detail: [Manual (German)](../../HANDBUCH.md) · Problems: [Troubleshooting (German)](../../FEHLERSUCHE.md)
