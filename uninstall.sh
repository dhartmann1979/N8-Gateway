#!/usr/bin/env bash
# =============================================================================
#  N8 Gateway – Deinstallation / von vorn beginnen
#
#  sudo /opt/n8gateway/uninstall.sh            geführt (empfohlen)
#  Optionen:  --keep-data   Programm entfernen, Daten (Einstellungen, Benutzer, Last Heard) behalten
#             --purge       alles entfernen inkl. Daten und Dienstbenutzer
#             --yes         keine Rückfragen (mit --keep-data oder --purge)
#             --no-backup   kein Backup vorher anbieten
# =============================================================================
set -uo pipefail
APP_DIR=/opt/n8gateway; DATA_DIR=$APP_DIR/data; DB=$DATA_DIR/gateway.db; SVC_USER=n8gateway
STATE=/var/lib/n8gateway
if [[ -t 1 ]]; then B=$'\e[1m'; D=$'\e[2m'; R=$'\e[0m'; G=$'\e[38;5;77m'; Y=$'\e[38;5;221m'; E=$'\e[38;5;203m'; C=$'\e[38;5;81m'
else B=""; D=""; R=""; G=""; Y=""; E=""; C=""; fi
ok()   { echo "  ${G}✔${R} $*"; }
warn() { echo "  ${Y}⚠${R} $*"; }
info() { echo "  ${C}›${R} $*"; }
YES=0; MODE=""; BACKUP=1
for a in "$@"; do case "$a" in --yes) YES=1 ;; --keep-data) MODE=keep ;; --purge) MODE=purge ;; --no-backup) BACKUP=0 ;; esac; done
ask_yn() { local q="$1" def="${2:-n}" a hint="j/N"; [[ "$def" == "j" ]] && hint="J/n"
  if [[ $YES -eq 1 ]]; then [[ "$def" == "j" ]]; return; fi
  read -r -p "  ${B}?${R} $q ${D}[$hint]${R}: " a </dev/tty || true; a="${a:-$def}"; [[ "$a" =~ ^[jJyY] ]]; }

[[ $EUID -eq 0 ]] || { echo "Bitte als root starten: sudo $0"; exit 1; }
echo; echo "${B}N8 Gateway – Deinstallation${R}"; echo
[[ -d "$APP_DIR" ]] || warn "$APP_DIR existiert nicht (bereits entfernt?) – räume Reste auf."

# ---------------------------------------------------------------- 1 Modus
if [[ -z "$MODE" ]]; then
  echo "     ${B}1)${R} Programm entfernen, ${B}Daten behalten${R} (für eine saubere Neuinstallation)"
  echo "     ${B}2)${R} ${E}Alles entfernen${R} inkl. Einstellungen, Benutzer, Last Heard (komplett von vorn)"
  echo "     ${B}3)${R} Abbrechen"
  read -r -p "  ${B}?${R} Auswahl ${D}[1]${R}: " m </dev/tty || true
  case "${m:-1}" in 1) MODE=keep ;; 2) MODE=purge ;; *) echo "Abgebrochen."; exit 0 ;; esac
fi

# ---------------------------------------------------------------- 2 Backup
if [[ $BACKUP -eq 1 && -f "$DB" && -x "$APP_DIR/venv/bin/python" ]]; then
  if ask_yn "Vorher ein verschlüsseltes Backup erstellen (empfohlen)?" j; then
    echo "  ${Y}WICHTIG:${R} Das Backup wird mit dem ${B}Superadmin-Passwort${R} verschlüsselt."
    echo "           Ohne dieses Passwort ist keine Wiederherstellung möglich – im Passwortsafe aufbewahren!"
    mkdir -p /root/n8gateway-backups; chmod 700 /root/n8gateway-backups
    for t in 1 2 3; do
      read -r -s -p "  ${B}?${R} Superadmin-Passwort: " pw </dev/tty || true; echo
      if out=$(cd "$APP_DIR" && printf '%s\n' "$pw" | N8G_DB="$DB" "$APP_DIR/venv/bin/python" -m n8gateway.cli backup --out /root/n8gateway-backups 2>&1); then
        ok "$out"; break
      else warn "$out"; fi
    done
    unset pw
  fi
fi
if [[ "$MODE" == "purge" && $YES -eq 0 ]]; then
  ask_yn "${E}Wirklich ALLES löschen?${R} Das kann nicht rückgängig gemacht werden" n || { echo "Abgebrochen."; exit 0; }
fi

# ---------------------------------------------------------------- 3 Dienste & Dateien
info "Dienste stoppen …"
systemctl disable --now n8gateway n8gateway-update.path n8gateway-update.service >/dev/null 2>&1 || true
rm -f /etc/systemd/system/n8gateway.service /etc/systemd/system/n8gateway-update.path /etc/systemd/system/n8gateway-update.service
rm -f /etc/sudoers.d/n8gateway
rm -f /etc/modules-load.d/n8gateway-audio.conf   # Kernelmodule des analogen Codecs (1.6.1)
rm -f /etc/apt/apt.conf.d/90n8gateway-noninteractive   # apt/dpkg ohne Rückfragen (1.10.0)
ok "Dienste, Update-Auslöser und sudo-Freigaben entfernt"
# nginx-Seiten aus „Domains & HTTPS“ (n8gateway-<domain>) und die des alten Installers (n8gateway)
DOMAINS=""
for f in /etc/nginx/sites-available/n8gateway /etc/nginx/sites-available/n8gateway-*; do
  [[ -f "$f" ]] || continue
  DOMAINS+=" $(awk '/server_name/{for(i=2;i<=NF;i++){gsub(";","",$i); print $i}}' "$f" | grep -v '^_$' | sort -u | tr '\n' ' ')"
  rm -f "/etc/nginx/sites-enabled/$(basename "$f")" "$f" "$f.bak"
done
if [[ -n "${DOMAINS// /}" ]]; then
  nginx -t >/dev/null 2>&1 && systemctl reload nginx
  ok "nginx-Konfiguration entfernt (${DOMAINS# })"
  if command -v certbot >/dev/null && ask_yn "Let's-Encrypt-Zertifikate für ${DOMAINS# } löschen?" n; then
    for d in $DOMAINS; do certbot delete --cert-name "$d" --non-interactive >/dev/null 2>&1 && ok "Zertifikat $d gelöscht"; done
  fi
fi
if [[ "$MODE" == "keep" ]]; then
  find "$APP_DIR" -mindepth 1 -maxdepth 1 ! -name data -exec rm -rf {} + 2>/dev/null
  ok "Programm entfernt – Daten liegen weiter in $DATA_DIR (Neuinstallation übernimmt sie)"
else
  rm -rf "$APP_DIR"
  userdel "$SVC_USER" 2>/dev/null || true
  ok "Programm, Daten und Dienstbenutzer entfernt"
  if [[ -d /usr/local/src/N8-Gateway ]] && ask_yn "Quellcode in /usr/local/src/N8-Gateway löschen?" j; then rm -rf /usr/local/src/N8-Gateway; fi
fi

# ---------------------------------------------------------------- 4 Keep-Alive, WLAN-Wächter, udev
# WLAN-Treiber XR819 (Orange Pi Zero): Wächter entfernen; den Treiber selbst nur auf Wunsch –
# läuft das Netz über WLAN, wäre das Gerät nach dem nächsten Neustart sonst evtl. nicht mehr erreichbar.
for u in n8gateway-wlanwatch.timer n8gateway-wlanwatch.service; do systemctl disable --now "$u" >/dev/null 2>&1 || true; rm -f "/etc/systemd/system/$u"; done
if command -v dkms >/dev/null && dkms status -m n8-xradio 2>/dev/null | grep -q .; then
  if ask_yn "N8-WLAN-Treiber XR819 (DKMS) ebenfalls entfernen? Nur wenn das Netz nicht über WLAN läuft" n; then
    for v in $(dkms status -m n8-xradio 2>/dev/null | sed -n 's|^n8-xradio/\([^,:]*\).*|\1|p' | sort -u); do
      dkms remove -m n8-xradio -v "$v" --all >/dev/null 2>&1; rm -rf "/usr/src/n8-xradio-$v"
    done
    rm -f /etc/modprobe.d/n8-xradio.conf; depmod -a 2>/dev/null || true
    ok "N8-WLAN-Treiber entfernt (nach dem Neustart gilt wieder der Kernel-Treiber)"
  else
    info "N8-WLAN-Treiber bleibt installiert (entfernen später: dkms remove n8-xradio/<version> --all) – n8g-wlan.sh liegt nicht mehr vor"
  fi
fi
for u in n8gateway-keepalive.timer n8gateway-keepalive.service; do systemctl disable --now "$u" >/dev/null 2>&1 || true; rm -f "/etc/systemd/system/$u"; done
rm -rf /etc/systemd/system/n8gateway.service.d
if [[ -f /etc/udev/rules.d/99-n8gateway.rules ]]; then
  rm -f /etc/udev/rules.d/99-n8gateway.rules; udevadm control --reload-rules 2>/dev/null || true
  ok "Keep-Alive und udev-Regeln (GPIO, I2C, SPI, CM108) entfernt"
fi
info "UART, I2C und SPI bleiben eingeschaltet (Bootkonfiguration) – bei Bedarf mit dietpi-config bzw. raspi-config abschalten."
systemctl daemon-reload 2>/dev/null || true

# ---------------------------------------------------------------- 5 alte Dienste
if [[ -s "$STATE/disabled-services" ]]; then
  echo "  Diese Dienste hatte der Installer abgeschaltet:"; sed 's/^/       • /' "$STATE/disabled-services"
  if ask_yn "Wieder einschalten (z. B. SvxLink)?" n; then
    while read -r s; do systemctl enable --now "$s" >/dev/null 2>&1 && ok "$s wieder aktiv"; done < "$STATE/disabled-services"
  fi
fi
[[ "$MODE" == "purge" ]] && rm -rf "$STATE"

echo
echo "${G}${B}  ✔ N8 Gateway wurde entfernt.${R}"
[[ -d /root/n8gateway-backups ]] && echo "    Backups:  /root/n8gateway-backups (verschlüsselt mit dem Superadmin-Passwort)"
echo "    Neu installieren: git clone https://github.com/dhartmann1979/N8-Gateway.git && cd N8-Gateway && sudo ./install.sh"
echo
