#!/bin/sh
# N8 Gateway Image-Builder – Eintrag im Startmenü und hochauflösende Icons (GNOME, KDE, XFCE …) für den eigenen Benutzer,
# ohne root. Aufruf im entpackten Ordner:  ./menue-eintrag.sh     Entfernen:  ./menue-eintrag.sh --entfernen
# Bequemer: DEB/RPM/Arch-Paket oder die N8-Paketquelle – siehe N8-Portal → N8-Software → N8-Gateway.
set -e
DIR=$(cd "$(dirname "$0")" && pwd)
ID=de.n8schicht.n8_image_builder
SHARE="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS="$SHARE/applications"; ICONS="$SHARE/icons/hicolor"; BIN="$HOME/.local/bin"
refresh() {
  command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t -f "$ICONS" 2>/dev/null || true
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$APPS" 2>/dev/null || true
  for k in kbuildsycoca6 kbuildsycoca5; do command -v $k >/dev/null 2>&1 && { $k --noincremental >/dev/null 2>&1 || true; break; }; done
  return 0
}
remove() {
  rm -f "$APPS/N8-Gateway-Image-Builder.desktop" "$APPS/$ID.desktop" "$BIN/n8-gateway-imagebuilder"
  find "$ICONS" \( -name "N8-Gateway-Image-Builder.png" -o -name "$ID.png" \) -delete 2>/dev/null || true
}
if [ "${1:-}" = "--entfernen" ] || [ "${1:-}" = "--remove" ]; then
  remove; refresh; echo "Startmenü-Eintrag entfernt. Den Ordner $DIR kannst du löschen."; exit 0
fi
remove                                   # auch den alten Eintrag N8-Gateway-Image-Builder.desktop (bis 1.2) entfernen
mkdir -p "$APPS" "$ICONS" "$BIN"
cp -r "$DIR/icons/hicolor/." "$ICONS/"
sed -e "s#^Exec=.*#Exec=\"$DIR/N8-Gateway-Image-Builder\"#" -e "s#^TryExec=.*#TryExec=$DIR/N8-Gateway-Image-Builder#" \
  "$DIR/$ID.desktop" > "$APPS/$ID.desktop"
ln -sf "$DIR/N8-Gateway-Image-Builder" "$BIN/n8-gateway-imagebuilder"
chmod 644 "$APPS/$ID.desktop"
refresh
echo "Fertig: „N8 Gateway Image-Builder“ steht jetzt im Startmenü, Icons in $(find "$ICONS" -name "$ID.png" | wc -l) Größen."
