#!/usr/bin/env bash
# =============================================================================
#  N8 Gateway – Build-Test des XR819-Treibers (drivers/xradio) gegen mehrere Kernel
#
#    tools/xradio-buildtest.sh <kernel-build-dir> [<kernel-build-dir> …]
#
#  Jedes Verzeichnis ist ein vorbereiteter Kernel-Baum (make modules_prepare),
#  z. B. für den Orange Pi Zero (armhf, sunxi):
#    git -C linux worktree add ../src-v7.3 v7.3
#    make -C src-v7.3 O=../b-v7.3 ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- sunxi_defconfig
#    src-v7.3/scripts/config --file b-v7.3/.config -m CFG80211 -m MAC80211 -e MMC_SUNXI
#    make -C src-v7.3 O=../b-v7.3 ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- olddefconfig modules_prepare
#
#  Ausgabe je Kernel: ok / FEHLER mit den Fehlerzeilen. Rückgabe 1, wenn einer scheitert.
#  Ohne vollständigen Kernel-Build fehlt Module.symvers – deshalb KBUILD_MODPOST_WARN=1.
# =============================================================================
set -uo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/../drivers/xradio" && pwd)"
ARCH="${ARCH:-arm}"; CROSS_COMPILE="${CROSS_COMPILE:-arm-linux-gnueabihf-}"
(( $# )) || { sed -n '3,16p' "$0"; exit 2; }
rc=0
for kb in "$@"; do
  w=$(mktemp -d); cp "$SRC"/*.[ch] "$SRC/Makefile" "$w/"
  ver=$(make -s -C "$kb" kernelversion 2>/dev/null || basename "$kb")
  if make ARCH="$ARCH" CROSS_COMPILE="$CROSS_COMPILE" -C "$kb" M="$w" KBUILD_MODPOST_WARN=1 modules -j"$(nproc)" >"$w/build.log" 2>&1 \
     && [[ -f "$w/xradio_wlan.ko" ]]; then
    echo "ok      $ver  ($(stat -c %s "$w/xradio_wlan.ko") Bytes)"
  else
    echo "FEHLER  $ver"; grep -E "error:" "$w/build.log" | sed 's/^/        /' | head -20; rc=1
  fi
  rm -rf "$w"
done
exit $rc
