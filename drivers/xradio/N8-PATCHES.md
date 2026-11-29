# XR819-WLAN-Treiber (xradio) – N8-Gateway-Fassung

WLAN-Treiber für den **Allwinner/XRadio XR819**, verbaut auf dem **Orange Pi Zero** und **Orange Pi Zero LTS**
(H2+/H3). Der Treiber ist nicht im offiziellen Linux-Kernel und wird nur noch gelegentlich angepasst;
die bekannten Stabilitätsprobleme sind upstream offen.

Orange Pi Zero 2 / Zero 3 haben einen anderen Chip (Unisoc UWE5622 bzw. dessen Allwinner-Fassung AW859A) – für die gilt dieses Paket nicht.
Der Raspberry Pi braucht es ebenfalls nicht.

| | |
|---|---|
| Quelle | [fifteenhex/xradio](https://github.com/fifteenhex/xradio), Stand `3ce657a` (01.09.2026) |
| Lizenz | GPL-2.0 (siehe `LICENSE`) |
| DKMS-Paket | `n8-xradio`, Version in `dkms.conf` (`<Upstream-Datum>.n8.<Revision>`) |
| Modul | `xradio_wlan` → `/lib/modules/<kernel>/updates/dkms/` (hat Vorrang vor einem Kernel-Treiber, z. B. aus Armbian) |
| Getestet (Build) | Linux 6.12, 6.18, 6.19, 7.0, 7.1, 7.2, 7.3, 7.4-rc4 – armhf, `sunxi_defconfig` |

Der unveränderte Upstream-Stand liegt als eigener Commit im Repo, die Änderungen unten als Diff darauf.

## Änderungen gegenüber Upstream

1. **Kein Absturz mehr beim Entladen / Neustart nach einem Chip-Fehler** (`bh.c`)
   Bei einem Bus- oder Firmwarefehler beendet sich der BH-Thread. Upstream hielt keine Referenz auf den Thread –
   das spätere `kthread_stop()` (rmmod, Neustart, fehlgeschlagene Initialisierung) griff auf freigegebenen Speicher zu.
   Das ist der bekannte „hängt beim Reboot“-Fehler. Jetzt `get_task_struct()` / `put_task_struct()`.
2. **Fehler werden sichtbar** (`bh.c`, `sdio.c`, `main.c`)
   Endet der BH-Thread wegen eines Fehlers, setzt er `bh_error` (wartende Befehle brechen sofort ab statt in
   Zeitüberschreitungen zu laufen) und schreibt eine feste Kennung `xradio fatal:` ins Kernel-Log.
   Die Startfehler (Firmware lädt nicht, „Firmware Startup Timeout“ …) waren nur `dev_dbg` und sind jetzt `dev_err`.
3. **Chip-Start mit Wiederholung** (`sdio.c`, Parameter `init_retries`, Standard 3)
   Der XR819 scheitert nach einem Kaltstart öfter beim ersten Firmware-Start. Upstream gab dann auf – WLAN blieb bis
   zum manuellen Neuladen weg. Jetzt bis zu 3 Versuche mit vollem SDIO-Reset (`mmc_hw_reset`) dazwischen.
4. **Feste MAC-Adresse** (`main.c`, Parameter `macaddr`)
   Ohne `local-mac-address` im Device Tree nahm der Treiber bei jedem Start eine **zufällige** MAC – neue DHCP-Adresse,
   Router-Freigaben weg. Reihenfolge jetzt: `macaddr=` → Device Tree → aus der SoC-Seriennummer abgeleitet
   (`/serial-number`, lokal verwaltete Adresse `02:…`, bleibt über Neustarts gleich) → zufällig.
5. **Stromsparen abschaltbar** (`ap.c`, `module.c`, Parameter `power_save`)
   Mit Stromsparen verzögert bzw. verliert der XR819 eingehende Pakete – schlecht für den FRN-Audiostrom.
   `power_save=0` hält den Funkteil wach (ca. 0,5 W mehr). N8 Gateway setzt das in `/etc/modprobe.d/n8-xradio.conf`.
6. **Linux 7.4** (`wsm.c`): `ieee80211_sta_ps_transition_ni()` liefert seit 7.4 nichts mehr zurück (`void`) –
   Upstream baut dort nicht mehr.
7. **`mac_pton()`** liegt ab Linux 7.x in `<linux/hex.h>`; wird eingebunden, wenn vorhanden.

Modul-Parameter: `modinfo xradio_wlan` bzw. `/sys/module/xradio_wlan/parameters/`.

## Was der Treiber weiterhin nicht kann

Die Firmware des XR819 verwirft viele Pakete mit Prüfsummenfehlern; der Durchsatz bleibt mäßig (wenige Mbit/s).
Für FRN (GSM, ca. 13 kbit/s) reicht das. Hängt der Chip trotzdem, lädt der **WLAN-Wächter**
(`scripts/n8g-wlan.sh watch`, Timer `n8gateway-wlanwatch.timer`) den Treiber neu – das setzt den Chip über SDIO zurück.
Wenn möglich: Orange Pi Zero per **LAN-Kabel** anschließen.

## Selbst bauen / testen

```bash
# auf dem Gerät (über den Installer automatisch):
sudo /opt/n8gateway/scripts/n8g-wlan.sh install
# Build-Test gegen vorbereitete Kernel-Bäume (Kreuzkompilierung):
tools/xradio-buildtest.sh ~/kernel/b-v7.3 ~/kernel/b-v7.4-rc4
```
