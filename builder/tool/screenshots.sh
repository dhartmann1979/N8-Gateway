#!/bin/bash
# Screenshots der Anleitung (Linux, braucht xvfb, ImageMagick): erst `flutter build linux --release`, dann
#   bash tool/screenshots.sh ZIEL NAME [VAR=WERT …]
# z. B. bash tool/screenshots.sh ../docs/screenshots/image-builder 3-verdrahtung N8_PAGE=2 N8_BOARD=opi-zero N8_TAB=0 N8_WINDOW_HEIGHT=1500
set -euo pipefail
out=$1 name=$2; shift 2
app=build/linux/x64/release/bundle/N8-Gateway-Image-Builder
mkdir -p "$out"
env "$@" xvfb-run -a -s "-screen 0 1320x2600x24" bash -c "
  '$app' >/dev/null 2>&1 & pid=\$!
  sleep \${N8_WAIT:-6}
  wid=\$(xwininfo -root -tree | awk '/N8 Gateway Image-Builder/ {print \$1; exit}')
  import -window \"\$wid\" '$out/$name.png'
  kill \$pid
"
echo "$out/$name.png"
