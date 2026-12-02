#!/bin/bash
# =============================================================================
#  N8 Gateway – fertiges Image vom Image-Builder prüfen (CI, braucht root für losetup/mount)
#  Aufruf: sudo bash image/ci-verify.sh IMAGE BOARD-ID
#  Prüft: Konfig-Partition sauber (fsck), dietpi.txt/dietpiEnv.txt/Skript eingetragen,
#         Device Tree und Overlays im Root-Dateisystem vorhanden, Bootloader an der richtigen Stelle.
# =============================================================================
set -euo pipefail
IMG=$1 BOARD=$2
BOARDS="$(dirname "$0")/boards.json"
jqb() { jq -r --arg b "$BOARD" ".boards[] | select(.id==\$b) | $1" "$BOARDS"; }
fail() { echo "FEHLER: $*"; exit 1; }

echo "=== Partitionen"; sfdisk -d "$IMG"
L=$(losetup -Pf --show "$IMG"); trap 'umount -q /mnt/n8r 2>/dev/null || true; umount -q /mnt/n8c 2>/dev/null || true; losetup -d "$L"' EXIT
sleep 1
mkdir -p /mnt/n8r /mnt/n8c
CFG="" ROOT=""
for p in "${L}"p*; do
  t=$(blkid -o value -s TYPE "$p" || true); l=$(blkid -o value -s LABEL "$p" || true)
  echo "  $p: $t ${l:-}"
  [[ $t == vfat && -z $CFG ]] && { mount -o ro "$p" /mnt/n8c; [[ -f /mnt/n8c/dietpi.txt ]] && CFG=$p; umount /mnt/n8c; }
  [[ $t == ext4 && -z $ROOT ]] && ROOT=$p
done
[[ -n $CFG ]] || fail "keine FAT-Partition mit dietpi.txt"
echo "=== fsck $CFG"; fsck.fat -n "$CFG"
mount -o ro "$CFG" /mnt/n8c
ls -l --time-style=full-iso /mnt/n8c
grep -E '^(AUTO_SETUP_(AUTOMATED|NET_HOSTNAME|NET_WIFI_ENABLED|APT_INSTALLS|CUSTOM_SCRIPT_EXEC)|CONFIG_SERIAL_CONSOLE_ENABLE)=' /mnt/n8c/dietpi.txt
grep -q '^AUTO_SETUP_AUTOMATED=1' /mnt/n8c/dietpi.txt || fail "AUTO_SETUP_AUTOMATED nicht gesetzt"
grep -q "^N8G_BOARD='$(jqb .gateway_board)'" /mnt/n8c/Automation_Custom_Script.sh || fail "Ersteinrichtungs-Skript falsch"
bash -n /mnt/n8c/Automation_Custom_Script.sh
# Neuer als die Originale (DietPi kopiert mit cp -u)?
[[ $(stat -c %Y /mnt/n8c/dietpi.txt) -gt $(date -d 2025-01-01 +%s) ]] || fail "Zeitstempel von dietpi.txt zu alt"

[[ -n $ROOT ]] || fail "keine ext4-Root-Partition"
mount -o ro "$ROOT" /mnt/n8r
BOOT=/mnt/n8r/boot
if [[ $(jqb .config) == rpi ]]; then
  BOOT=/mnt/n8c
  echo "=== config.txt (Ende)"; tail -8 /mnt/n8c/config.txt; cat /mnt/n8c/cmdline.txt
  grep -q '^enable_uart=1' /mnt/n8c/config.txt || fail "enable_uart fehlt"
  grep -q 'console=serial0' /mnt/n8c/cmdline.txt && fail "serielle Konsole noch in cmdline.txt"
else
  echo "=== dietpiEnv.txt"; cat /mnt/n8c/dietpiEnv.txt
  fdt=$(jqb '.env.fdtfile // empty')
  if [[ -n $fdt ]]; then
    [[ -f $BOOT/dtb/$fdt ]] && echo "ok  Device Tree $fdt vorhanden" || fail "Device Tree $fdt fehlt in /boot/dtb"
  fi
  prefix=$(jqb '.env.overlay_prefix')
  opath=$(grep -oP '^overlay_path=\K.*' /mnt/n8c/dietpiEnv.txt || true)
  for o in $(jqb '.env.overlays[]'); do
    f=$(find "$BOOT/dtb/${opath:+$opath/}overlay" -name "$prefix-$o.dtbo" 2>/dev/null | head -1)
    if [[ -n $f ]]; then echo "ok  Overlay $prefix-$o"; else
      echo "Vorhandene Overlays in $BOOT/dtb/${opath:+$opath/}overlay:"; ls "$BOOT/dtb/${opath:+$opath/}overlay" 2>&1 | grep -E "^$prefix-" | tr '\n' ' ' || true; echo
      fail "Overlay $prefix-$o.dtbo fehlt"
    fi
  done
fi
if [[ -n $(jqb '.uboot // empty') ]]; then
  off=$(jqb .uboot.offset)
  head -c $((off + 16)) "$IMG" | tail -c 16 | od -c | head -1
  dd if="$IMG" bs=1 skip=$((off + 4)) count=8 2>/dev/null | grep -q 'eGON.BT0' || fail "kein Allwinner-SPL bei $off"
  echo "U-Boot-Kennung: $(dd if="$IMG" bs=1024 skip=$((off / 1024)) count=1024 2>/dev/null | strings | grep -m1 -E '^U-Boot (SPL )?20' || echo '?')"
  echo "Board im U-Boot: $(dd if="$IMG" bs=1024 skip=$((off / 1024)) count=1024 2>/dev/null | strings | grep -m3 -iE 'orangepi|orange pi' | tr '\n' ' ')"
fi
echo "=== Image für $BOARD in Ordnung"
