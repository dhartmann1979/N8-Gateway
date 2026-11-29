#!/usr/bin/env bash
# =============================================================================
#  N8 Gateway – WLAN-Treiber XR819 (Orange Pi Zero / Zero LTS, H2+/H3)
#
#  Der XR819 läuft mit dem Treiber xradio_wlan, der nicht im offiziellen Kernel ist.
#  N8 Gateway bringt eine gepflegte Fassung als DKMS-Paket mit (drivers/xradio):
#  baut auf Kernel 6.18 … 7.4, mit Stabilitäts-Fixes (siehe drivers/xradio/N8-PATCHES.md).
#
#    n8g-wlan.sh detect             gibt „xr819“ aus, wenn der Chip verbaut ist (sonst Rückgabe 1)
#    n8g-wlan.sh status [--json]    Chip, Treiber (DKMS oder Kernel), Firmware, Schnittstelle, Wächter
#    n8g-wlan.sh install [--now]    DKMS-Treiber bauen und installieren (Kernel-Header werden geholt)
#                                   --now: sofort laden, auch wenn das Netz gerade über WLAN läuft
#    n8g-wlan.sh remove             DKMS-Treiber entfernen (der Kernel-Treiber gilt dann wieder)
#    n8g-wlan.sh reload             Treiber neu laden (setzt den Chip über SDIO zurück)
#    n8g-wlan.sh watch              eine Runde WLAN-Wächter (läuft jede Minute per Timer)
#    n8g-wlan.sh setup-watch        WLAN-Wächter (n8gateway-wlanwatch.timer) einrichten
#    n8g-wlan.sh remove-watch       WLAN-Wächter entfernen
#
#  Einstellungen (optional): /etc/default/n8g-wlan – Zeilen SCHLUESSEL=wert, wird nur gelesen, nie ausgeführt
#    WATCH=1            Wächter an (0 = nur beobachten und protokollieren, nichts neu laden)
#    PING_FAILS=3       so viele Runden ohne Antwort vom Router (Netz über WLAN), dann neu laden
#    MAX_RELOADS=3      höchstens so oft pro Stunde neu laden
# =============================================================================
set -uo pipefail

SELF="$(readlink -f "${BASH_SOURCE[0]}")"
SRC_DRV="${N8G_WLAN_SRC:-$(cd "$(dirname "$SELF")/.." && pwd)/drivers/xradio}"
SYSFS="${N8G_WLAN_SYSFS:-/sys}"
DT="${N8G_WLAN_DT:-/proc/device-tree}"
STATE="${N8G_WLAN_STATE:-/var/lib/n8gateway}"
CONF="${N8G_WLAN_CONF:-/etc/default/n8g-wlan}"
MODPROBE_CONF="${N8G_WLAN_MODPROBE:-/etc/modprobe.d/n8-xradio.conf}"
UNIT_DIR="${N8G_WLAN_UNITS:-/etc/systemd/system}"
FW_DIR="${N8G_WLAN_FW:-/lib/firmware}"
MOD=xradio_wlan
PKG=n8-xradio
MARKER="xradio fatal:"
TIMER=n8gateway-wlanwatch.timer; SVC=n8gateway-wlanwatch.service
FW_FILES="xr819/boot_xr819.bin xr819/fw_xr819.bin xr819/sdd_xr819.bin"

if [[ -t 1 ]]; then B=$'\e[1m'; R=$'\e[0m'; G=$'\e[38;5;77m'; Y=$'\e[38;5;221m'; E=$'\e[38;5;203m'; C=$'\e[38;5;81m'
else B=""; R=""; G=""; Y=""; E=""; C=""; fi
ok()   { echo "  ${G}✔${R} $*"; }
warn() { echo "  ${Y}⚠${R} $*"; }
info() { echo "  ${C}›${R} $*"; }
err()  { echo "  ${E}✖ $*${R}" >&2; }
is_root() { [[ $EUID -eq 0 || -n "${N8G_WLAN_TEST:-}" ]]; }   # N8G_WLAN_TEST: nur für die Tests (Attrappen statt System)

conf() {   # conf SCHLUESSEL VORGABE – nur Ziffern werden übernommen
  local v; v="$(sed -n "s/^$1=//p" "$CONF" 2>/dev/null | tail -1 | tr -d '\r" ')"
  [[ "$v" =~ ^[0-9]+$ ]] && echo "$v" || echo "$2"
}
pkg_version() { sed -n 's/^PACKAGE_VERSION="\(.*\)"/\1/p' "$SRC_DRV/dkms.conf" 2>/dev/null | head -1; }
wlan_log() {
  local l; l="$(date '+%Y-%m-%d %H:%M:%S') $*"; echo "$l"
  mkdir -p "$STATE" 2>/dev/null && echo "$l" >> "$STATE/wlan.log" 2>/dev/null
  # Protokoll klein halten (RAM-Log auf DietPi)
  [[ -f "$STATE/wlan.log" ]] && (( $(wc -l < "$STATE/wlan.log") > 500 )) && { tail -n 300 "$STATE/wlan.log" > "$STATE/wlan.log.tmp" && mv "$STATE/wlan.log.tmp" "$STATE/wlan.log"; }
  logger -t n8g-wlan -- "$*" 2>/dev/null || true
}

# ---------------------------------------------------------------- Erkennung
# XR819: SDIO-Kennung 0020:2281 bzw. Device-Tree-Knoten „xradio,xr819“ (auch wenn der Chip gerade hängt)
detect() {
  local d v p
  for d in "$SYSFS"/bus/sdio/devices/*; do
    [[ -r "$d/vendor" && -r "$d/device" ]] || continue
    v=$(tr -d '\n' < "$d/vendor"); p=$(tr -d '\n' < "$d/device")
    [[ "${v,,}" == 0x0020 && "${p,,}" == 0x2281 ]] && { echo xr819; return 0; }
  done
  if [[ -d "$DT" ]] && grep -rlqs --include=compatible 'xradio,xr819' "$DT" 2>/dev/null; then echo xr819; return 0; fi
  return 1
}
wlan_if() {   # Netzwerkschnittstelle des XR819 (meist wlan0)
  local n drv
  for n in "$SYSFS"/class/net/*; do
    drv=$(readlink "$n/device/driver" 2>/dev/null) || continue
    [[ "${drv##*/}" == "$MOD" ]] && { echo "${n##*/}"; return 0; }
  done
  return 1
}
mod_loaded() { [[ -d "$SYSFS/module/$MOD" ]]; }
mod_origin() {   # dkms | kernel | fehlt
  local f; f=$(modinfo -n "$MOD" 2>/dev/null) || { echo fehlt; return; }
  [[ "$f" == */updates/* || "$f" == */extra/* ]] && echo dkms || echo kernel
}
dkms_state() { command -v dkms >/dev/null && dkms status -m "$PKG" 2>/dev/null | head -3; }
fw_missing() { local f m=""; for f in $FW_FILES; do [[ -f "$FW_DIR/$f" ]] || m+=" $f"; done; echo "${m# }"; }
uplink_if() { ip route show default 2>/dev/null | awk '/default/{for(i=1;i<=NF;i++) if($i=="dev"){print $(i+1); exit}}'; }
fatal_count() { dmesg 2>/dev/null | grep -cF "$MARKER" || true; }

# ---------------------------------------------------------------- Status
json_esc() { local s="${1//\\/\\\\}"; s="${s//\"/\\\"}"; printf '%s' "${s//$'\n'/ }"; }
do_status() {
  local chip ifn mac ps origin ver loaded fw dk watch last
  chip=$(detect || true); ifn=$(wlan_if || true); origin=$(mod_origin); fw=$(fw_missing)
  loaded=false; mod_loaded && loaded=true
  ver=$(cat "$SYSFS/module/$MOD/version" 2>/dev/null || modinfo -F version "$MOD" 2>/dev/null || true)
  ps=$(cat "$SYSFS/module/$MOD/parameters/power_save" 2>/dev/null || true)
  [[ -n "$ifn" ]] && mac=$(cat "$SYSFS/class/net/$ifn/address" 2>/dev/null || true) || mac=""
  dk=$(dkms_state || true)
  watch=false; systemctl is-active -q "$TIMER" 2>/dev/null && watch=true
  last=$(grep -E 'neu geladen|Reload' "$STATE/wlan.log" 2>/dev/null | tail -1 || true)
  if [[ "${1:-}" == "--json" ]]; then
    printf '{"chip": "%s", "driver_loaded": %s, "driver_origin": "%s", "driver_version": "%s", "n8_package": "%s", "dkms": "%s", ' \
      "$chip" "$loaded" "$origin" "$(json_esc "$ver")" "$(pkg_version)" "$(json_esc "$dk")"
    printf '"firmware_missing": "%s", "interface": "%s", "mac": "%s", "power_save": "%s", "uplink": %s, "watch": %s, "fatal_errors": %s, "last_reload": "%s"}\n' \
      "$fw" "$ifn" "$mac" "$ps" "$([[ -n "$ifn" && "$(uplink_if)" == "$ifn" ]] && echo true || echo false)" "$watch" "$(fatal_count)" "$(json_esc "$last")"
    return 0
  fi
  echo "${B}WLAN XR819 (Orange Pi Zero)${R}"
  [[ -n "$chip" ]] && ok "Chip XR819 erkannt" || { info "kein XR819 verbaut – nichts zu tun"; return 0; }
  case "$origin" in
    dkms)   ok "Treiber: N8-DKMS-Paket ${ver:+($ver)}" ;;
    kernel) warn "Treiber: aus dem Kernel ${ver:+($ver)} – ohne N8-Stabilitäts-Fixes (sudo $SELF install)" ;;
    *)      warn "Treiber $MOD fehlt – sudo $SELF install" ;;
  esac
  [[ -n "$dk" ]] && info "DKMS: $dk"
  $loaded && ok "Treiber geladen${ps:+, power_save=$ps}" || warn "Treiber nicht geladen"
  [[ -z "$fw" ]] && ok "Firmware vorhanden ($FW_DIR/xr819)" || warn "Firmware fehlt: $fw (Paket armbian-firmware)"
  [[ -n "$ifn" ]] && ok "Schnittstelle $ifn${mac:+, MAC $mac}$([[ "$(uplink_if)" == "$ifn" ]] && echo ' – Netz läuft darüber')" || warn "keine WLAN-Schnittstelle"
  $watch && ok "WLAN-Wächter aktiv ($TIMER)" || info "WLAN-Wächter aus (sudo $SELF setup-watch)"
  info "Schwere Treiberfehler seit dem Start: $(fatal_count)${last:+ · zuletzt: $last}"
}

# ---------------------------------------------------------------- Installation (DKMS)
headers_pkg() {   # passendes Header-Paket zum laufenden Kernel (Armbian/DietPi: linux-image-X → linux-headers-X)
  local k img; k=$(uname -r)
  img=$(dpkg -S "/boot/vmlinuz-$k" 2>/dev/null | head -1 | cut -d: -f1)
  if [[ "$img" == linux-image-* ]]; then echo "linux-headers-${img#linux-image-}"; else echo "linux-headers-$k"; fi
}
do_install() {
  local now="${1:-}" ver k hp ifn
  is_root || { err "Bitte als root starten"; return 1; }
  detect >/dev/null || { info "kein XR819 verbaut – Treiber wird nicht gebraucht"; return 0; }
  ver=$(pkg_version); k=$(uname -r)
  [[ -n "$ver" && -f "$SRC_DRV/Makefile" ]] || { err "Treiberquelle fehlt ($SRC_DRV)"; return 1; }
  export DEBIAN_FRONTEND=noninteractive
  if [[ ! -e "/lib/modules/$k/build" ]]; then
    hp=$(headers_pkg); info "Kernel-Header für $k fehlen – installiere $hp …"
    apt-get install -y -qq "$hp" >/dev/null 2>&1 || { apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq "$hp" >/dev/null 2>&1; } \
      || { err "Kernel-Header ($hp) nicht installierbar – unter DietPi: dietpi-software bzw. „apt install $hp“; ohne Header kein Treiberbau"; return 1; }
  fi
  command -v dkms >/dev/null || apt-get install -y -qq dkms >/dev/null 2>&1 || { err "dkms nicht installierbar"; return 1; }
  # alte N8-Versionen entfernen, neue Quelle nach /usr/src
  local old; for old in $(dkms status -m "$PKG" 2>/dev/null | sed -n "s|^$PKG/\([^,:]*\).*|\1|p" | sort -u); do
    [[ "$old" == "$ver" ]] && continue
    dkms remove -m "$PKG" -v "$old" --all >/dev/null 2>&1 && info "alte Treiberversion $old entfernt"
  done
  rm -rf "/usr/src/$PKG-$ver"; mkdir -p "/usr/src/$PKG-$ver"
  cp "$SRC_DRV"/*.[ch] "$SRC_DRV/Makefile" "$SRC_DRV/dkms.conf" "$SRC_DRV/LICENSE" "/usr/src/$PKG-$ver/"
  dkms status -m "$PKG" -v "$ver" 2>/dev/null | grep -q . || dkms add -m "$PKG" -v "$ver" >/dev/null
  info "baue $PKG $ver für Kernel $k – auf dem Orange Pi Zero dauert das einige Minuten …"
  if ! dkms build -m "$PKG" -v "$ver" -k "$k" >/tmp/n8g-wlan-build.log 2>&1 && ! dkms status -m "$PKG" -v "$ver" -k "$k" 2>/dev/null | grep -q built; then
    err "Treiberbau fehlgeschlagen – Protokoll: /tmp/n8g-wlan-build.log"; tail -15 /tmp/n8g-wlan-build.log | sed 's/^/      /'; return 1
  fi
  dkms install -m "$PKG" -v "$ver" -k "$k" --force >/dev/null 2>&1 || { err "dkms install fehlgeschlagen"; return 1; }
  install -m 644 "$SRC_DRV/n8-xradio.conf" "$MODPROBE_CONF"
  depmod -a "$k" 2>/dev/null || true
  ok "XR819-Treiber $ver installiert (DKMS, wird bei Kernel-Updates automatisch neu gebaut)"
  local fw; fw=$(fw_missing)
  if [[ -n "$fw" ]]; then
    apt-get install -y -qq armbian-firmware >/dev/null 2>&1 || true
    fw=$(fw_missing); [[ -z "$fw" ]] && ok "Firmware (armbian-firmware) installiert" || warn "Firmware fehlt weiterhin: $fw – ohne sie startet der XR819 nicht"
  fi
  ifn=$(wlan_if || true)
  if [[ "$now" != "--now" && -n "$ifn" && "$(uplink_if)" == "$ifn" ]]; then
    warn "Das Netz läuft gerade über $ifn – der neue Treiber wird beim nächsten Neustart aktiv (oder: sudo $SELF reload)"
    mkdir -p "$STATE"; : > "$STATE/wlan.reboot"
  else
    do_reload "nach Installation" && rm -f "$STATE/wlan.reboot"
  fi
  return 0
}
do_remove() {
  is_root || { err "Bitte als root starten"; return 1; }
  local v; for v in $(dkms status -m "$PKG" 2>/dev/null | sed -n "s|^$PKG/\([^,:]*\).*|\1|p" | sort -u); do
    dkms remove -m "$PKG" -v "$v" --all >/dev/null 2>&1; rm -rf "/usr/src/$PKG-$v"
  done
  rm -f "$MODPROBE_CONF"; depmod -a 2>/dev/null || true
  ok "N8-XR819-Treiber entfernt – nach dem nächsten Neustart gilt wieder der Treiber des Kernels (falls vorhanden)"
}

# ---------------------------------------------------------------- Neu laden
do_reload() {   # do_reload GRUND
  local why="${1:-von Hand}" ifn i
  is_root || { err "Bitte als root starten"; return 1; }
  ifn=$(wlan_if || echo wlan0)
  wlan_log "Treiber $MOD wird neu geladen ($why)"
  if mod_loaded; then modprobe -r "$MOD" 2>/dev/null || rmmod "$MOD" 2>/dev/null || { wlan_log "Entladen fehlgeschlagen – Neustart nötig"; return 1; }; fi
  [[ -n "${N8G_WLAN_TEST:-}" ]] || sleep 1
  modprobe "$MOD" 2>/dev/null || { wlan_log "Laden fehlgeschlagen"; return 1; }
  for i in $(seq 1 20); do [[ -e "$SYSFS/class/net/$ifn" ]] && break; sleep 1; done
  if [[ ! -e "$SYSFS/class/net/$ifn" ]]; then wlan_log "$ifn ist nach dem Laden nicht da"; return 1; fi
  # ifupdown (DietPi/Debian): Schnittstelle wieder hochbringen; NetworkManager macht das selbst
  if command -v ifup >/dev/null && grep -qsE "^(auto|allow-hotplug)[[:space:]].*\b$ifn\b" /etc/network/interfaces /etc/network/interfaces.d/* 2>/dev/null; then
    ifdown --force "$ifn" >/dev/null 2>&1 || true; ifup "$ifn" >/dev/null 2>&1 || true
  fi
  wlan_log "Treiber neu geladen, $ifn ist wieder da"
  return 0
}

# ---------------------------------------------------------------- Wächter
# Lädt den Treiber neu, wenn er einen schweren Fehler meldet (Chip/Firmware hängt; Kennung „xradio fatal:“
# im Kernel-Log) oder – wenn das Netz über WLAN läuft – der Router mehrere Runden nicht antwortet.
do_watch() {
  is_root || { err "Bitte als root starten"; return 1; }
  detect >/dev/null || return 0
  mkdir -p "$STATE"
  local st="$STATE/wlan.state" now seen=0 fails=0 reloads="" cnt ifn gw why="" n max act
  now=$(date +%s); act=$(conf WATCH 1); max=$(conf MAX_RELOADS 3)
  # Zustand: seen=<Fehlerzähler> fails=<Runden ohne Router> reloads=<Zeitpunkte>
  [[ -f "$st" ]] && { seen=$(sed -n 's/^seen=//p' "$st"); fails=$(sed -n 's/^fails=//p' "$st"); reloads=$(sed -n 's/^reloads=//p' "$st"); }
  [[ "$seen" =~ ^[0-9]+$ ]] || seen=0; [[ "$fails" =~ ^[0-9]+$ ]] || fails=0
  cnt=$(fatal_count); [[ "$cnt" =~ ^[0-9]+$ ]] || cnt=0
  (( cnt < seen )) && seen=0                       # Kernel-Log übergelaufen bzw. Neustart
  (( cnt > seen )) && why="Treiber meldet schweren Fehler ($(dmesg 2>/dev/null | grep -F "$MARKER" | tail -1 | sed 's/^\[[^]]*\] //' | cut -c1-120))"
  seen=$cnt
  ifn=$(wlan_if || true)
  if [[ -z "$why" && -n "$ifn" && "$(uplink_if)" == "$ifn" ]]; then
    gw=$(ip route show default dev "$ifn" 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="via"){print $(i+1); exit}}')
    if [[ -n "$gw" ]] && ! ping -c 3 -W 2 -I "$ifn" "$gw" >/dev/null 2>&1; then
      fails=$((fails + 1)); (( fails >= $(conf PING_FAILS 3) )) && why="Router $gw antwortet seit $fails Runden nicht über $ifn"
    else fails=0; fi
  fi
  # nur Zeitpunkte der letzten Stunde behalten
  local r keep=""; for r in $reloads; do (( now - r < 3600 )) && keep+=" $r"; done; reloads="${keep# }"
  if [[ -n "$why" ]]; then
    n=$(wc -w <<<"$reloads")
    if (( act == 0 )); then wlan_log "Wächter (nur beobachten): $why"
    elif (( n >= max )); then wlan_log "Wächter: $why – schon $n× in der letzten Stunde neu geladen, warte"
    else do_reload "$why" || true; reloads="${reloads:+$reloads }$now"; fails=0; seen=$(fatal_count); fi
  fi
  printf 'seen=%s\nfails=%s\nreloads=%s\n' "$seen" "$fails" "$reloads" > "$st"
  return 0
}
do_setup_watch() {
  is_root || { err "Bitte als root starten"; return 1; }
  cat > "$UNIT_DIR/$SVC" <<EOF
[Unit]
Description=N8 Gateway – WLAN-Wächter XR819 (eine Runde)
After=network.target

[Service]
Type=oneshot
ExecStart=$SELF watch
EOF
  cat > "$UNIT_DIR/$TIMER" <<EOF
[Unit]
Description=N8 Gateway – WLAN-Wächter XR819 (jede Minute)

[Timer]
OnBootSec=2min
OnUnitActiveSec=1min
AccuracySec=10s

[Install]
WantedBy=timers.target
EOF
  chmod 644 "$UNIT_DIR/$SVC" "$UNIT_DIR/$TIMER"
  systemctl daemon-reload 2>/dev/null || true
  systemctl enable --now "$TIMER" >/dev/null 2>&1 && ok "WLAN-Wächter eingerichtet ($TIMER, jede Minute)" || warn "WLAN-Wächter nicht aktivierbar"
}
do_remove_watch() {
  systemctl disable --now "$TIMER" "$SVC" >/dev/null 2>&1 || true
  rm -f "$UNIT_DIR/$TIMER" "$UNIT_DIR/$SVC"; systemctl daemon-reload 2>/dev/null || true
}

case "${1:-}" in
  detect)       detect ;;
  status)       do_status "${2:-}" ;;
  install)      do_install "${2:-}" ;;
  remove)       do_remove ;;
  reload)       do_reload "von Hand" ;;
  watch)        do_watch ;;
  setup-watch)  do_setup_watch ;;
  remove-watch) do_remove_watch ;;
  *) sed -n '3,22p' "$SELF"; exit 2 ;;
esac
