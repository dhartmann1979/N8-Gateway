#!/usr/bin/env bash
# N8 Gateway – WLAN-Verwaltung für das Webinterface (Netze suchen, verbinden, gespeicherte Netze, IP-Adresse, Ländercode).
#
# Läuft als root über sudo (/etc/sudoers.d/n8gateway erlaubt nur dieses Skript). Die eigentliche Arbeit macht
# n8gateway/wifi.py mit dem Python des Systems (-I: keine Umgebung, kein Suchpfad aus dem Arbeitsordner), nur Standardbibliothek.
#   n8g-wifi.sh status | scan                         Zustand bzw. Netze in Reichweite (JSON)
#   n8g-wifi.sh connect | save | forget | priority | ip | country    Eingaben als JSON auf stdin (Passwörter nie in der Befehlszeile)
#
# Jede Änderung wird mit Rückfall angewandt: alte Dateien sichern, neu verbinden, prüfen – kommt keine Verbindung,
# gilt wieder die alte Einstellung. Nur die WLAN-Schnittstelle wird angefasst, LAN bleibt unberührt.
set -euo pipefail
export LC_ALL=C
HERE="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
PY=/usr/bin/python3; [[ -x "$PY" ]] || PY="$(command -v python3)"
die() { printf '{"ok": false, "message": "%s"}\n' "$1"; exit 1; }
[[ $EUID -eq 0 ]] || die "nur als root (über sudo)"
case "${1:-}" in
  status|scan) ;;
  connect|save|forget|priority|ip|country)
    # Aus dem Webinterface kommt der Aufruf aus der Sandbox des Dienstes (ProtectSystem=full: /etc schreibgeschützt).
    # Dann als kurzlebiger systemd-Dienst außerhalb der Sandbox neu starten; stdin/stdout laufen über --pipe.
    if [[ -z "${N8G_UNSANDBOXED:-}" && ! -w /etc ]]; then
      command -v systemd-run >/dev/null 2>&1 || die "/etc ist schreibgeschützt (Dienst-Sandbox) und systemd-run fehlt"
      exec systemd-run --quiet --wait --pipe --collect --service-type=exec -p "Description=N8 Gateway – WLAN ($1)" \
        --setenv=N8G_UNSANDBOXED=1 -- "$(readlink -f "${BASH_SOURCE[0]}")" "$@"
    fi ;;
  *) die "Aufruf: n8g-wifi.sh status|scan|connect|save|forget|priority|ip|country" ;;
esac
[[ $# -eq 1 ]] || die "zu viele Argumente"
exec "$PY" -I "$HERE/n8gateway/wifi.py" "$1"
