#!/usr/bin/env bash
# N8 Gateway – Update: holt die neueste Version und behält alle Einstellungen.
#   sudo /opt/n8gateway/update.sh          (von Hand)
#   update.sh --auto                         (vom Adminportal über n8gateway-update.path)
set -euo pipefail
DATA=/opt/n8gateway/data
LOG="$DATA/update.log"
# data/ gehört dem Dienstbenutzer: root schreibt dort nur mit dessen Rechten (ein Symlink wie update.log → /etc/shadow
# trifft so nichts, was dem Dienst nicht ohnehin gehört)
as_svc() {
  if [[ $EUID -eq 0 ]] && id n8gateway &>/dev/null && [[ -d "$DATA" ]]; then
    if command -v setpriv >/dev/null 2>&1; then setpriv --reuid=n8gateway --regid=n8gateway --init-groups -- "$@"
    else runuser -u n8gateway -- "$@"; fi
  else "$@"; fi
}
put() { as_svc tee "$1" >/dev/null; }          # put DATEI < inhalt
# Dateien älterer Versionen (von root angelegt) übernehmen – chown -h folgt keinem Symlink
{ [[ -d "$DATA" ]] && id n8gateway &>/dev/null && chown -h n8gateway:n8gateway "$DATA/update.log" "$DATA/update.result" "$DATA/update.rollback"; } 2>/dev/null || true
if [[ "${1:-}" == "--auto" ]]; then
  rm -f "$DATA/update.request"
  [[ -L "$LOG" ]] && rm -f "$LOG"
  exec > >(as_svc tee "$LOG") 2>&1
  echo "=== Update gestartet $(date '+%d.%m.%Y %H:%M:%S') ==="
fi
[[ $EUID -eq 0 ]] || { echo "Bitte als root starten: sudo $0"; exit 1; }
SRC="$(cat /opt/n8gateway/.source 2>/dev/null || true)"
if [[ -z "$SRC" || ! -d "$SRC/.git" ]]; then
  SRC=/usr/local/src/N8-Gateway
  [[ -d "$SRC/.git" ]] || git clone https://github.com/dhartmann1979/N8-Gateway.git "$SRC"
fi
git config --global --add safe.directory "$SRC" 2>/dev/null || true
# Quellverzeichnis darf nur root gehören (daraus wird als root installiert)
chown -R root:root "$SRC"; chmod -R go-w "$SRC"
OLD_REV=$(git -C "$SRC" rev-parse HEAD 2>/dev/null || true)
OLD_VER=$(grep -oP '__version__ = "\K[^"]+' /opt/n8gateway/n8gateway/__init__.py 2>/dev/null || echo "?")
echo "› Hole Updates in $SRC …"
git -C "$SRC" fetch --quiet origin
git -C "$SRC" reset --hard --quiet "origin/$(git -C "$SRC" rev-parse --abbrev-ref HEAD)"
NEW_VER=$(grep -oP '__version__ = "\K[^"]+' "$SRC/n8gateway/__init__.py")
echo "› Version: $OLD_VER → $NEW_VER"
set +e
N8G_UPDATE=1 bash "$SRC/install.sh" </dev/null
RC=$?
set -e
if [[ $RC -eq 3 && -n "$OLD_REV" && "$OLD_REV" != "$(git -C "$SRC" rev-parse HEAD)" ]]; then
  # Neue Version startet nicht -> vorige Version wiederherstellen, damit das Dashboard erreichbar bleibt
  echo "⚠ Version $NEW_VER startet nicht – stelle $OLD_VER wieder her (${OLD_REV:0:7}) …"
  git -C "$SRC" reset --hard --quiet "$OLD_REV"
  set +e; N8G_UPDATE=1 bash "$SRC/install.sh" </dev/null; RC2=$?; set -e
  mkdir -p "$DATA"; printf '%s\n%s\n' "$(date '+%s')" "$NEW_VER" | put "$DATA/update.rollback"
  # gleiches Ergebnis-Format wie der N8 update guard der anderen N8schicht-Projekte (Admin → Updates → Letztes Update)
  printf '{"ok": false, "from": "%s", "to": "%s", "time": %s, "message": "zurückgesetzt auf %s"}\n' "$OLD_VER" "$NEW_VER" "$(date +%s)" "$OLD_VER" | put "$DATA/update.result"
  as_svc chmod 644 "$LOG" 2>/dev/null || true
  echo "=== Update auf $NEW_VER fehlgeschlagen – $OLD_VER wiederhergestellt (Rückgabe $RC2) $(date '+%d.%m.%Y %H:%M:%S') ==="
  echo "    Bitte die Ausgabe oben bzw. sudo /opt/n8gateway/install.sh --diagnose an den Entwickler schicken."
  exit 1
elif [[ $RC -ne 0 ]]; then
  as_svc chmod 644 "$LOG" 2>/dev/null || true
  echo "=== Update mit Fehler beendet (Rückgabe $RC) $(date '+%d.%m.%Y %H:%M:%S') ==="
  exit "$RC"
fi
rm -f "$DATA/update.rollback"
if [[ "$OLD_VER" != "$NEW_VER" || "$OLD_REV" != "$(git -C "$SRC" rev-parse HEAD)" ]]; then
  mkdir -p "$DATA"
  printf '{"ok": true, "from": "%s", "to": "%s", "time": %s, "message": ""}\n' "$OLD_VER" "$NEW_VER" "$(date +%s)" | put "$DATA/update.result"
  as_svc chmod 644 "$DATA/update.result" 2>/dev/null || true
fi
as_svc chmod 644 "$LOG" 2>/dev/null || true
echo "=== Update fertig $(date '+%d.%m.%Y %H:%M:%S') ==="
