#!/bin/sh
# N8 Gateway Image-Builder – Eintrag im Startmenü anlegen (nur für den eigenen Benutzer, ohne root).
set -e
DIR=$(cd "$(dirname "$0")" && pwd)
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/512x512/apps"
mkdir -p "$APPS" "$ICONS"
cp "$DIR/N8-Gateway-Image-Builder.png" "$ICONS/N8-Gateway-Image-Builder.png"
sed "s#^Exec=.*#Exec=\"$DIR/N8-Gateway-Image-Builder\"#" "$DIR/N8-Gateway-Image-Builder.desktop" > "$APPS/N8-Gateway-Image-Builder.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
echo "Fertig: „N8 Gateway Image-Builder“ steht jetzt im Startmenü."
