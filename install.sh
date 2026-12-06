#!/usr/bin/env bash
# =============================================================================
#  N8 Gateway – Installer (läuft ohne Rückfragen bis zum erreichbaren Webinterface)
#  FRN-Gateway mit SA818 / CM108 / Serial-Interface im Die-N8schicht-Design
#  DietPi (empfohlen), Raspberry Pi OS, Armbian, Debian 12/13 –
#  Orange Pi Zero / Zero 3, Raspberry Pi mit 40-Pin-Header (armhf / arm64 / amd64)
#
#  Ablauf: in der Shell nur das Nötigste (Netzwerk, Pakete, Schnittstellen, Dienst,
#  Superadmin, optional DB-Crypt) – alles Weitere im Webinterface (Einrichtungsassistent).
#
#    sudo ./install.sh                  Installation / Update – autonom, ohne Rückfragen (seit 1.10.0)
#    sudo ./install.sh --fragen         geführt mit Rückfragen in der Shell (Port, Titel, Passwort, DB-Crypt, Backup …)
#    sudo ./install.sh --check-perms    Berechtigungen prüfen (ändert nichts)
#    sudo ./install.sh --fix-perms      Berechtigungen prüfen und korrigieren
#    sudo ./install.sh --hw             UART, I2C und SPI (erneut) einschalten
#    sudo ./install.sh --wlan           WLAN-Treiber XR819 (Orange Pi Zero) bauen/aktualisieren + Wächter
#    sudo ./install.sh --diagnose       Fehlerbericht für den Entwickler
#    sudo ./install.sh --auto           wie ohne Schalter, aber Neustart nur anfordern (erster Start eines Images vom N8 Image-Builder)
#
#  Autonom (Standard): keine Rückfragen, alle Vorgaben, wartet auf das Netzwerk, prüft am Ende, dass das Webinterface
#  antwortet, und startet – falls UART/I2C/SPI/Ton/WLAN-Treiber neu eingerichtet wurden – nach 15 s selbst neu.
#  Optional:  N8G_TITLE="Name"  N8G_PORT=80  N8G_PRESET=voltnode  N8G_NO_REBOOT=1  N8G_NET_WAIT=180 (Sekunden)
#  Rückfragen wie früher:  --fragen  bzw.  N8G_AUTO=0
# =============================================================================
set -euo pipefail

APP_DIR="/opt/n8gateway"
DATA_DIR="$APP_DIR/data"
DB="$DATA_DIR/gateway.db"
SVC_USER="n8gateway"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AUTO="${N8G_AUTO:-1}"          # 1.10.0: Standard ist autonom – Daniel: „Der Installer soll bis hin zur Weboberfläche autonom laufen“
FIRSTBOOT=0                     # --auto: Ersteinrichtung eines Images – dort startet Automation_Custom_Script.sh neu
case "${1:-}" in
  --auto) AUTO=1; FIRSTBOOT=1; shift ;;
  --fragen|--interaktiv|--interactive) AUTO=0; shift ;;
esac
UDEV_RULES=/etc/udev/rules.d/99-n8gateway.rules
STEPS=8
# Der Datenordner gehört dem Dienstbenutzer. Dort schreibt und ändert root nichts selbst: ein vom Dienst angelegter
# Symlink (z. B. update.log → /etc/shadow) würde sonst die Rechte einer Systemdatei ändern. Darum laufen Schreiben,
# chmod und find im Datenordner mit den Rechten des Dienstbenutzers (setpriv ohne PAM, sonst runuser).
as_svc() {
  if [[ $EUID -eq 0 ]] && id "$SVC_USER" &>/dev/null; then
    if command -v setpriv >/dev/null 2>&1; then setpriv --reuid="$SVC_USER" --regid="$SVC_USER" --init-groups -- "$@"
    else runuser -u "$SVC_USER" -- "$@"; fi
  else "$@"; fi
}
# Gruppen für die Funk-Hardware (werden angelegt, falls das System sie nicht kennt)
HW_GROUPS="dialout audio gpio i2c spi plugdev video"
declare -A HW_WHY=([dialout]="SA818 / Serial-PTT" [audio]="Soundkarte / CM108" [gpio]="PTT/Squelch über GPIO"
                   [i2c]="I2C-OLED / Zeichen-LCD" [spi]="SPI-Display" [plugdev]="CM108-Taster (hidraw)" [video]="Framebuffer-Display (HDMI/DSI/SPI)")

# ---------------------------------------------------------------- Ausgabe
if [[ -t 1 ]]; then
  B=$'\e[1m'; D=$'\e[2m'; R=$'\e[0m'; C=$'\e[38;5;81m'; G=$'\e[38;5;77m'; Y=$'\e[38;5;221m'; E=$'\e[38;5;203m'; M=$'\e[38;5;141m'
else B=""; D=""; R=""; C=""; G=""; Y=""; E=""; M=""; fi
step()  { echo; echo "${C}${B}━━ [$1/$STEPS] $2 ${R}"; }
info()  { echo "  ${C}›${R} $*"; }
ok()    { echo "  ${G}✔${R} $*"; }
warn()  { echo "  ${Y}⚠${R} $*"; }
fail()  { echo "  ${E}✖ $*${R}"; exit 1; }

auto_answer() { echo "  ${B}?${R} $1 ${D}→ $2 (automatisch)${R}"; }
# tty_read VAR "Eingabeaufforderung" [-s] – liest vom Terminal. Die Aufforderung geht ausdrücklich ans Terminal:
# „read -p“ schreibt sie nach stderr, und die war hier früher nach /dev/null umgeleitet – die Frage war unsichtbar und
# der Installer schien bei Schritt 3/8 zu hängen, bis man Enter drückte.
tty_read() {
  local __v="$1" __p="$2" __s="${3:-}" __a=""
  if { : </dev/tty; } 2>/dev/null; then
    printf '%s' "$__p" >/dev/tty
    IFS= read -r $__s __a </dev/tty || true
    [[ -n "$__s" ]] && echo >/dev/tty
  fi
  printf -v "$__v" '%s' "$__a"
}
ask() {        # ask VAR "Frage" "Vorgabe"
  local __v="$1" q="$2" def="${3:-}" a
  if (( AUTO )); then auto_answer "$q" "${def:-leer}"; printf -v "$__v" '%s' "$def"; return 0; fi
  tty_read a "  ${B}?${R} $q ${D}[${def}]${R}: "
  printf -v "$__v" '%s' "${a:-$def}"
}
ask_secret() { # ask_secret VAR "Frage" (leer erlaubt, wenn $3=optional)
  local __v="$1" q="$2" opt="${3:-}" a
  if (( AUTO )); then printf -v "$__v" '%s' ""; return 0; fi
  while true; do
    tty_read a "  ${B}?${R} $q: " -s
    [[ -n "$a" || "$opt" == "optional" ]] && break
    warn "Bitte einen Wert eingeben."
  done
  printf -v "$__v" '%s' "$a"
}
ask_yn() {     # ask_yn "Frage" j|n  -> Rückgabe 0 = ja
  local q="$1" def="${2:-j}" a hint="J/n"
  if (( AUTO )); then auto_answer "$q" "$([[ "$def" == n ]] && echo nein || echo ja)"; [[ "$def" =~ ^[jJyY] ]]; return; fi
  [[ "$def" == "n" ]] && hint="j/N"
  tty_read a "  ${B}?${R} $q ${D}[$hint]${R}: "
  a="${a:-$def}"; [[ "$a" =~ ^[jJyY] ]]
}
ask_choice() { # ask_choice VAR "Frage" "Vorgabe" opt1 opt2 ...
  local __v="$1" q="$2" def="$3"; shift 3
  if (( AUTO )); then auto_answer "$q" "$def"; printf -v "$__v" '%s' "$def"; return 0; fi
  local i=1 o; for o in "$@"; do echo "     ${M}$i)${R} $o"; i=$((i+1)); done
  local a; tty_read a "  ${B}?${R} $q ${D}[$def]${R}: "
  printf -v "$__v" '%s' "${a:-$def}"
}
# ---------------------------------------------------------------- Berechtigungen
# Programm, Skripte und venv gehören root (schreibgeschützt für den Dienst), nur data/ gehört dem Dienst.
# Wichtig: update.sh läuft über n8gateway-update.service als root und darf deshalb NICHT
# vom Dienstbenutzer veränderbar sein.
fix_perms() {
  local n=0 f
  [[ -d "$APP_DIR" ]] || return 0
  n=$(find "$APP_DIR" -path "$DATA_DIR" -prune -o ! -type l \( ! -user root -o ! -group root -o -perm /022 \) -print 2>/dev/null | wc -l)
  rm -rf "$APP_DIR/.cache"
  find "$APP_DIR" -path "$DATA_DIR" -prune -o -exec chown -h root:root {} +
  find "$APP_DIR" -path "$DATA_DIR" -prune -o -type d -exec chmod 755 {} +
  find "$APP_DIR" -path "$DATA_DIR" -prune -o -path "$APP_DIR/venv/bin" -prune -o -type f \
       ! -name '*.key' ! -name '*.pem' ! -name '*.p12' -exec chmod 644 {} +
  # Zertifikatslisten in der venv (z. B. pip/_vendor/certifi/cacert.pem) sind keine Schlüssel – nur Schreibrecht weg (1.10.0)
  [[ -d "$APP_DIR/venv" ]] && find "$APP_DIR/venv" -type f -name '*.pem' -perm /022 -exec chmod go-w {} + 2>/dev/null || true
  [[ -d "$APP_DIR/venv/bin" ]] && chmod -R go-w "$APP_DIR/venv/bin" && find "$APP_DIR/venv/bin" -type f -exec chmod 755 {} + 2>/dev/null || true
  for f in install.sh update.sh uninstall.sh n8g-certs.sh n8g-wifi.sh; do [[ -f "$APP_DIR/$f" ]] && chmod 755 "$APP_DIR/$f"; done
  [[ -f "$APP_DIR/scripts/n8-admin.sh" ]] && chmod 755 "$APP_DIR/scripts/n8-admin.sh"
  [[ -f "$APP_DIR/scripts/n8g-wlan.sh" ]] && chmod 755 "$APP_DIR/scripts/n8g-wlan.sh"
  mkdir -p "$DATA_DIR"
  local m; m=$(find "$DATA_DIR" \( ! -user "$SVC_USER" ! -name update.log \) -print 2>/dev/null | wc -l)
  # chown -R -P -h: folgt keinem Symlink (auch nicht dem obersten); chmod danach als Dienstbenutzer (siehe as_svc)
  id "$SVC_USER" &>/dev/null && chown -R -P -h "$SVC_USER:$SVC_USER" "$DATA_DIR"
  chmod 750 "$DATA_DIR"
  as_svc find "$DATA_DIR" -type f -name '*.db*' -exec chmod 640 {} + 2>/dev/null || true
  [[ -f "$DATA_DIR/.dbkey" && ! -L "$DATA_DIR/.dbkey" ]] && { as_svc chmod 600 "$DATA_DIR/.dbkey" 2>/dev/null || true; }
  [[ -f "$DATA_DIR/update.log" && ! -L "$DATA_DIR/update.log" ]] && { as_svc chmod 644 "$DATA_DIR/update.log" 2>/dev/null || true; }
  for f in n8gateway.service n8gateway-update.path n8gateway-update.service; do
    [[ -f "/etc/systemd/system/$f" ]] && chown root:root "/etc/systemd/system/$f" && chmod 644 "/etc/systemd/system/$f"
  done
  [[ -f "$APP_DIR/.source" ]] && { local src; src=$(cat "$APP_DIR/.source"); [[ -d "$src" ]] && chown -R root:root "$src" 2>/dev/null; } || true
  if (( n + m > 0 )); then ok "Berechtigungen geprüft – $((n + m)) Einträge korrigiert"; else ok "Berechtigungen geprüft – alles in Ordnung"; fi
}

# ---------------------------------------------------------------- Funk-Hardware: Gruppen und udev
setup_groups() {   # Dienstbenutzer in alle Hardware-Gruppen (fehlende Gruppen werden als Systemgruppe angelegt)
  local g added=""
  for g in $HW_GROUPS; do
    getent group "$g" >/dev/null || groupadd --system "$g"
    id -nG "$SVC_USER" | grep -qw "$g" || { usermod -a -G "$g" "$SVC_USER"; added+=" $g"; }
  done
  [[ -n "$added" ]] && ok "Dienstbenutzer in die Gruppen${added} aufgenommen" || true
}
setup_udev() {     # Gerätedateien den Gruppen zuordnen – nicht jedes Image macht das von selbst (z. B. DietPi auf Orange Pi)
  local T; T=$(mktemp)
  cat > "$T" <<'UDEV'
# N8 Gateway – vom Installer erzeugt. Zugriff ohne root auf GPIO (PTT/Squelch), I2C-/SPI-Display und CM108-Taster.
SUBSYSTEM=="gpio", KERNEL=="gpiochip*", GROUP="gpio", MODE="0660"
SUBSYSTEM=="i2c-dev", KERNEL=="i2c-[0-9]*", GROUP="i2c", MODE="0660"
SUBSYSTEM=="spidev", KERNEL=="spidev*", GROUP="spi", MODE="0660"
# CM108 / CM119 und baugleiche C-Media-Soundchips (USB-ID 0d8c): PTT über HID-GPIO, Squelch über Lautstärketasten
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="0d8c", GROUP="plugdev", MODE="0660"
SUBSYSTEM=="usb", ATTRS{idVendor}=="0d8c", GROUP="plugdev", MODE="0660"
# Serielle Schnittstellen (SA818, Serial-PTT über RTS/DTR)
KERNEL=="ttyS[0-9]*|ttyAMA[0-9]*|ttyUSB[0-9]*|ttyACM[0-9]*", GROUP="dialout", MODE="0660"
UDEV
  if ! cmp -s "$T" "$UDEV_RULES" 2>/dev/null; then
    install -o root -g root -m 644 "$T" "$UDEV_RULES"
    udevadm control --reload-rules 2>/dev/null || true
    udevadm trigger 2>/dev/null || true
    ok "udev-Regeln für GPIO, I2C, SPI, CM108 und Serial eingerichtet"
  fi
  rm -f "$T"
}

# ---------------------------------------------------------------- Schnittstellen UART / I2C / SPI
# Raspberry Pi: config.txt (dtparam) und cmdline.txt (keine Konsole auf der UART des SA818).
# Orange Pi / DietPi / Armbian: Overlays in dietpiEnv.txt bzw. armbianEnv.txt.
BOARD=""; BOARD_MODEL=""; REBOOT_NEEDED=0
detect_board() {
  BOARD_MODEL=$(tr -d '\0' 2>/dev/null </proc/device-tree/model || uname -m)
  case "${BOARD_MODEL,,}" in
    *raspberry*) BOARD=rpi ;;
    *tinker*|*rk3288*) BOARD=tinker ;;
    *"rock pi s"*|*rockpis*|*rock-pi-s*|*rk3308*) BOARD=rockpi-s ;;
    *"nanopi neo2"*|*nanopi-neo2*|*"neo 2"*) BOARD=nanopi-neo2 ;;
    *"nanopi neo"*|*nanopi-neo*) BOARD=nanopi-neo ;;
    *"zero 3"*|*zero3*|*"zero 2"*|*zero2*|*h616*|*h618*) BOARD=opi-zero3 ;;
    *orange*|*xunlong*) BOARD=opi-zero ;;
    *) BOARD=other ;;
  esac
}
cfg_line() {   # cfg_line DATEI "schluessel=wert"  – setzt/ersetzt eine Zeile (ohne Duplikate)
  local f="$1" kv="$2" k="${2%%=*}"
  if grep -Eq "^[#[:space:]]*${k}=" "$f"; then
    grep -qx "$kv" "$f" && return 1
    sed --follow-symlinks -i -E "s|^[#[:space:]]*${k}=.*|${kv}|" "$f"
  else echo "$kv" >> "$f"; fi
  return 0
}
hw_rpi() {
  local cfg cmd
  cfg=/boot/firmware/config.txt; [[ -f $cfg ]] || cfg=/boot/config.txt
  cmd=/boot/firmware/cmdline.txt; [[ -f $cmd ]] || cmd=/boot/cmdline.txt
  [[ -f $cfg ]] || { warn "config.txt nicht gefunden – UART/I2C/SPI bitte mit raspi-config bzw. dietpi-config einschalten"; return 0; }
  cp -n "$cfg" "$cfg.n8g-orig" 2>/dev/null || true
  cfg_line "$cfg" "dtparam=i2c_arm=on" && REBOOT_NEEDED=1 || true
  cfg_line "$cfg" "dtparam=spi=on" && REBOOT_NEEDED=1 || true
  cfg_line "$cfg" "enable_uart=1" && REBOOT_NEEDED=1 || true
  if [[ -f $cmd ]] && grep -Eq 'console=(serial0|ttyAMA0|ttyS0),[0-9]+' "$cmd"; then
    cp -n "$cmd" "$cmd.n8g-orig" 2>/dev/null || true
    sed --follow-symlinks -i -E 's/console=(serial0|ttyAMA0|ttyS0),[0-9]+ ?//' "$cmd"; REBOOT_NEEDED=1
    ok "Serielle Konsole von der UART genommen (dort hängt das SA818)"
  fi
  systemctl disable --now serial-getty@ttyS0.service serial-getty@ttyAMA0.service >/dev/null 2>&1 || true
  grep -qx i2c-dev /etc/modules 2>/dev/null || echo i2c-dev >> /etc/modules
  modprobe i2c-dev 2>/dev/null || true
  ok "Raspberry Pi: UART (/dev/serial0), I2C-1 und SPI-0 eingeschaltet ($cfg)"
}
overlay_dir() {   # Verzeichnis mit den Overlays des Kernels (DietPi: /boot/dtb/[allwinner/]overlay)
  local d
  for d in /boot/dtb/allwinner/overlay /boot/dtb/overlay /boot/dtb/rockchip/overlay; do [[ -d $d ]] && { echo "$d"; return; }; done
}
pick_overlay() {  # pick_overlay PREFIX KANDIDAT… – erstes Overlay, das es im Kernel gibt (sonst der erste Name)
  local pre="$1" dir o; shift; dir=$(overlay_dir)
  for o in "$@"; do [[ -n $dir && -e "$dir/$pre-$o.dtbo" ]] && { echo "$o"; return; }; done
  echo "$1"
}
hw_env_overlays() {   # hw_env_overlays PREFIX "overlay …" [param=wert …] – trägt Overlays in dietpiEnv/armbianEnv ein
  local prefix="$1" overlays="$2" env="" o cur kv; shift 2
  for f in /boot/dietpiEnv.txt /boot/armbianEnv.txt /boot/orangepiEnv.txt; do [[ -f $f ]] && { env=$f; break; }; done
  if [[ -z $env ]]; then
    warn "Keine dietpiEnv.txt/armbianEnv.txt – bitte UART, I2C und SPI mit dietpi-config bzw. armbian-config einschalten ($overlays)"
    return 1
  fi
  cp -n "$env" "$env.n8g-orig" 2>/dev/null || true
  cur=$(sed -n 's/^overlay_prefix=//p' "$env" | head -1)
  if [[ " $cur " != *" $prefix "* ]]; then
    if grep -q '^overlay_prefix=' "$env"; then sed --follow-symlinks -i "s|^overlay_prefix=.*|overlay_prefix=${cur:+$cur }$prefix|" "$env"; else echo "overlay_prefix=$prefix" >> "$env"; fi
    REBOOT_NEEDED=1
  fi
  cur=$(sed -n 's/^overlays=//p' "$env" | head -1)
  for o in $overlays; do
    [[ " $cur " == *" $o "* ]] || { cur="${cur:+$cur }$o"; REBOOT_NEEDED=1; }
  done
  if grep -q '^overlays=' "$env"; then sed --follow-symlinks -i "s|^overlays=.*|overlays=$cur|" "$env"; else echo "overlays=$cur" >> "$env"; fi
  for kv in "$@"; do cfg_line "$env" "$kv" && REBOOT_NEEDED=1 || true; done
  grep -qx i2c-dev /etc/modules 2>/dev/null || echo i2c-dev >> /etc/modules
  modprobe i2c-dev 2>/dev/null || true
  HW_ENV=$env
}
# 🔊 Analoger Ton des H2+/H3/H5 (Codec: LINEOUT/MIC1 an der Stiftleiste bzw. Erweiterungsplatine). Im Device-Tree des
# Orange Pi Zero und des NanoPi NEO ist der Codec aus – ohne das Overlay „analog-codec“ gibt es keine Soundkarte
# (aplay -l: „keine Soundkarten gefunden“). Dann heißt die Karte „Codec“ (H3 Audio Codec) → plughw:CARD=Codec,DEV=0.
# Ein Overlay, das es im Kernel nicht gibt, lässt U-Boot ALLE Overlays verwerfen – darum nur eintragen, wenn die
# .dtbo-Datei da ist (bzw. beim H3, wo es sie im Armbian-/DietPi-Kernel immer gibt).
# Kernelmodule des analogen Codecs beim Start immer laden (Daniel, 05.12.2026) – sonst hängt der Ton am udev-Autoload.
# Nur Module eintragen, die es im Kernel gibt: ein fehlender Name ließe systemd-modules-load.service fehlschlagen.
CODEC_MODULES_CONF=/etc/modules-load.d/n8gateway-audio.conf
codec_modules() {
  local m mods=()
  for m in sun4i_codec sun8i_codec_analog sun8i_adda_pr_regmap; do
    modinfo "$m" &>/dev/null && mods+=("$m")
  done
  (( ${#mods[@]} )) || return 0
  mkdir -p "$(dirname "$CODEC_MODULES_CONF")"
  { echo "# N8 Gateway: analoger Ton (H2+/H3/H5-Codec) – eingetragen von install.sh"; printf '%s\n' "${mods[@]}"; } > "$CODEC_MODULES_CONF.tmp"
  if ! cmp -s "$CODEC_MODULES_CONF.tmp" "$CODEC_MODULES_CONF"; then
    mv "$CODEC_MODULES_CONF.tmp" "$CODEC_MODULES_CONF"; chmod 644 "$CODEC_MODULES_CONF"
    ok "Analoger Ton: Kernelmodule ${mods[*]} werden beim Start geladen ($CODEC_MODULES_CONF)"
  else rm -f "$CODEC_MODULES_CONF.tmp"; fi
  for m in "${mods[@]}"; do modprobe "$m" 2>/dev/null || true; done
}
hw_codec() {
  local prefix=sun8i-h3 dir
  [[ "$BOARD" == nanopi-neo2 ]] && prefix=sun50i-h5
  dir=$(overlay_dir)
  if [[ -n $dir && ! -e "$dir/$prefix-analog-codec.dtbo" ]] || [[ -z $dir && $prefix != sun8i-h3 ]]; then
    info "Analoger Ton: Overlay $prefix-analog-codec gibt es in diesem Kernel nicht – übersprungen"
    return 0
  fi
  codec_modules
  local env=""; for f in /boot/dietpiEnv.txt /boot/armbianEnv.txt /boot/orangepiEnv.txt; do [[ -f $f ]] && { env=$f; break; }; done
  if [[ -n $env ]] && sed -n 's/^overlays=//p' "$env" | grep -qw analog-codec; then return 0; fi
  hw_env_overlays "$prefix" "analog-codec" || return 0
  # wie dietpi-config → Audio-Optionen → Soundkarte „h3-analogue“: auch in dietpi.txt eintragen, damit DietPi-Werkzeuge
  # den Ton nicht wieder abschalten. Eine andere, bewusst gewählte Soundkarte (z. B. usb-dac) bleibt unangetastet.
  local cur_sc
  if [[ -f /boot/dietpi.txt ]]; then
    cur_sc=$(sed -n 's/^[[:blank:]]*CONFIG_SOUNDCARD=//p' /boot/dietpi.txt | head -1)
    [[ -z $cur_sc || $cur_sc == none || $cur_sc == default ]] && cfg_line /boot/dietpi.txt "CONFIG_SOUNDCARD=h3-analogue" || true
  fi
  ok "Analoger Ton: Overlay analog-codec in $HW_ENV eingetragen (Soundkarte „Codec“, LINEOUT/MIC1) – wirkt nach dem Neustart"
}
hw_sunxi() {
  local overlays
  if [[ "$BOARD" == opi-zero3 ]]; then
    # Zero 2 / Zero 3 (H616/H618): Namen unterscheiden sich je nach Kernel – vorhandenes Overlay nehmen
    overlays="$(pick_overlay sun50i-h616 uart5) $(pick_overlay sun50i-h616 i2c3-ph i2c3) $(pick_overlay sun50i-h616 spidev1_1 spi1-cs1-spidev spidev1_0 spi-spidev)"
    hw_env_overlays sun50i-h616 "$overlays" || return 0
    grep -q '^overlay_path=' "$HW_ENV" || echo "overlay_path=allwinner" >> "$HW_ENV"
    ok "Orange Pi Zero 2/3: Overlays ${overlays} in $HW_ENV eingetragen (UART5 Pin 8/10, I2C3 Pin 3/5, SPI1 Pin 19/21/23/24)"
  else
    overlays="uart1 i2c0 spi-spidev"
    hw_env_overlays sun8i-h3 "$overlays" "param_spidev_spi_bus=1" || return 0
    ok "Orange Pi Zero: Overlays ${overlays} in $HW_ENV eingetragen (UART1 Pin 8/10, I2C0 Pin 3/5, SPI1 Pin 19/21/23/24)"
    hw_codec
  fi
  return 0
}
hw_nanopi() {   # NanoPi NEO (H3) / NEO2 (H5): UART1 Pin 8/10, I2C0 Pin 3/5, SPI0 Pin 19/21/23/24
  local prefix=sun8i-h3
  [[ "$BOARD" == nanopi-neo2 ]] && prefix=sun50i-h5
  hw_env_overlays "$prefix" "uart1 i2c0 spi-spidev" "param_spidev_spi_bus=0" || return 0
  ok "NanoPi NEO${BOARD#nanopi-neo}: Overlays uart1 i2c0 spi-spidev in $HW_ENV eingetragen (UART1 Pin 8/10, I2C0 Pin 3/5, SPI0 Pin 19/21/23/24)"
  hw_codec
  return 0
}
hw_rockpis() {   # ROCK Pi S (RK3308): SA818 an UART3 (Header 2, Pin 39/40), I2C1 Pin 3/5, SPI2 Pin 19/21/23/24 – Konsole bleibt UART0
  # DietPi bringt für den RK3308 nur UART-Overlays mit. I2C1 und SPI2 (mit spidev) schaltet ein eigenes User-Overlay ein,
  # das hier aus dem Quelltext übersetzt wird (device-tree-compiler).
  hw_env_overlays rk3308 "uart3" || return 0
  local dir=/boot/overlay-user name=n8-rk3308-i2c1-spi2 cur
  mkdir -p "$dir"
  if [[ ! -f $dir/$name.dtbo ]]; then
    command -v dtc >/dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y -qq device-tree-compiler >/dev/null 2>&1 || true
    cat > "$dir/$name.dts" <<'DTS'
/dts-v1/;
/plugin/;
/ {
	compatible = "radxa,rockpis", "rockchip,rk3308";
	fragment@0 {
		target = <&i2c1>;
		__overlay__ { status = "okay"; };
	};
	fragment@1 {
		target = <&spi2>;
		__overlay__ {
			status = "okay";
			#address-cells = <1>;
			#size-cells = <0>;
			spidev@0 { compatible = "rockchip,spidev"; reg = <0>; spi-max-frequency = <10000000>; };
		};
	};
};
DTS
    if command -v dtc >/dev/null && dtc -q -@ -I dts -O dtb -o "$dir/$name.dtbo" "$dir/$name.dts"; then REBOOT_NEEDED=1
    else warn "ROCK Pi S: Overlay für I2C1/SPI2 nicht übersetzt (dtc fehlt) – Display später: sudo $APP_DIR/install.sh --hw"; fi
  fi
  if [[ -f $dir/$name.dtbo ]]; then
    cur=$(sed -n 's/^user_overlays=//p' "$HW_ENV" | head -1)
    if [[ " $cur " != *" $name "* ]]; then
      if grep -q '^user_overlays=' "$HW_ENV"; then sed -i "s|^user_overlays=.*|user_overlays=${cur:+$cur }$name|" "$HW_ENV"; else echo "user_overlays=$name" >> "$HW_ENV"; fi
      REBOOT_NEEDED=1
    fi
  fi
  ok "ROCK Pi S: UART3 (SA818 an /dev/ttyS3) und User-Overlay $name (I2C1 Pin 3/5, SPI2 Pin 19/21/23/24) in $HW_ENV eingetragen"
  return 0
}
hw_rockchip() {   # ASUS Tinker Board / S (RK3288): UART1 Pin 8/10, I2C1 Pin 3/5, SPI2 Pin 19/21/23/24 – Konsole bleibt auf UART2
  hw_env_overlays rockchip "uart1 i2c1 spi2 spidev2" || return 0
  ok "Tinker Board: Overlays uart1 i2c1 spi2 spidev2 in $HW_ENV eingetragen (SA818 an /dev/ttyS1)"
  return 0
}
setup_hw() {
  detect_board
  info "Platine: ${B}${BOARD_MODEL}${R} → ${BOARD}"
  case "$BOARD" in
    rpi) hw_rpi ;;
    opi-zero|opi-zero3) hw_sunxi ;;
    tinker) hw_rockchip ;;
    nanopi-neo|nanopi-neo2) hw_nanopi ;;
    rockpi-s) hw_rockpis ;;
    *) info "Unbekannte Platine – UART, I2C und SPI bitte selbst einschalten (z. B. dietpi-config → Advanced Options)" ;;
  esac
  return 0
}

# ---------------------------------------------------------------- WLAN XR819 (Orange Pi Zero / Zero LTS)
# Der Treiber xradio wird nicht mehr weiterentwickelt und ist im Kernel nicht enthalten. N8 Gateway bringt
# eine gepflegte Fassung als DKMS-Paket mit (drivers/xradio, Kernel 6.18 … 7.4, Stabilitäts-Fixes) und
# einen WLAN-Wächter, der den Treiber nach einem Chip-/Firmware-Hänger neu lädt. Andere Platinen: nichts zu tun.
WLAN_SH="$APP_DIR/scripts/n8g-wlan.sh"
wlan_present() { [[ -x "$WLAN_SH" ]] && bash "$WLAN_SH" detect >/dev/null 2>&1; }
setup_wlan() {
  local ver
  wlan_present || return 0
  ver=$(sed -n 's/^PACKAGE_VERSION="\(.*\)"/\1/p' "$APP_DIR/drivers/xradio/dkms.conf" 2>/dev/null)
  if command -v dkms >/dev/null && dkms status -m n8-xradio -v "$ver" -k "$(uname -r)" 2>/dev/null | grep -q installed; then
    ok "WLAN XR819: N8-Treiber $ver ist installiert"
  else
    info "WLAN-Chip XR819 erkannt – baue den gepflegten N8-Treiber (DKMS) …"
    bash "$WLAN_SH" install || warn "N8-WLAN-Treiber nicht installiert – später: sudo $WLAN_SH install"
  fi
  bash "$WLAN_SH" setup-watch
  local f=/var/lib/n8gateway/wlan.reboot boot
  boot=$(( $(date +%s) - $(cut -d. -f1 /proc/uptime 2>/dev/null || echo 0) ))
  if [[ -f $f ]]; then (( $(stat -c %Y "$f") > boot )) && REBOOT_NEEDED=1 || rm -f "$f"; fi   # nach dem Neustart erledigt
  return 0
}

# ---------------------------------------------------------------- Auslagerung während der Installation
# Platinen mit wenig RAM (Orange Pi Zero 256/512 MB, RPi Zero/3): ohne Swap beendet der Kernel den Compiler.
# Fehlt Swap, legt der Installer vorübergehend 1 GB an und entfernt ihn nach den Python-Paketen wieder.
N8G_SWAP=/var/tmp/n8gateway-install.swap
setup_swap() {
  local mem swap
  mem=$(awk '/^MemTotal:/ {print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 0)
  swap=$(awk '/^SwapTotal:/ {print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 0)
  (( mem > 0 && mem < 2000 && swap < 512 )) || return 0
  { fallocate -l 1G "$N8G_SWAP" 2>/dev/null || dd if=/dev/zero of="$N8G_SWAP" bs=1M count=1024 status=none; } \
    && chmod 600 "$N8G_SWAP" && mkswap -q "$N8G_SWAP" >/dev/null 2>&1 && swapon "$N8G_SWAP" 2>/dev/null \
    && info "wenig Arbeitsspeicher (${mem} MB, Swap ${swap} MB) – 1 GB Auslagerung für die Installation eingeschaltet" \
    || { rm -f "$N8G_SWAP"; warn "Auslagerung ließ sich nicht einschalten – weiter ohne"; }
  return 0
}
drop_swap() { [[ -f "$N8G_SWAP" ]] || return 0; swapoff "$N8G_SWAP" 2>/dev/null || true; rm -f "$N8G_SWAP"; return 0; }
trap 'drop_swap' EXIT

# ---------------------------------------------------------------- Netzwerk (kommt zuerst – ohne Netz kein Webinterface)
net_ip()  { hostname -I 2>/dev/null | tr ' ' '\n' | grep -E '^[0-9]+\.' | grep -v '^127\.' | head -1; }
net_ok()  { [[ -n "$(net_ip)" ]] && ip route 2>/dev/null | grep -q '^default'; }
inet_ok() { curl -fsS -m 6 -o /dev/null https://github.com 2>/dev/null || getent hosts deb.debian.org >/dev/null 2>&1; }
setup_network() {
  local a
  while true; do
    if inet_ok; then
      ok "Netzwerk steht – IP $(net_ip || true), Internet erreichbar"
      return 0
    fi
    # ohne Terminal bzw. unbeaufsichtigt (Update, erster Start eines Images – dort hängt zwar tty1 dran, aber niemand
    # sitzt davor) nicht fragen, sonst wartet die Ersteinrichtung ewig auf eine Eingabe
    if (( AUTO )); then
      # autonom: warten, bis DHCP/WLAN steht (Kabel gerade eingesteckt, WLAN verbindet noch) – fragen kann niemand
      local max="${N8G_NET_WAIT:-180}" t0=$SECONDS n=0
      info "noch kein Internet – warte bis zu ${max} s auf das Netzwerk …"
      # Zeit über $SECONDS: jede Prüfung kann selbst bis zu 6 s (curl) plus DNS-Zeitüberschreitung dauern
      while (( SECONDS - t0 < max && n * 5 < max )); do
        sleep 5; n=$((n + 1))
        if inet_ok; then ok "Netzwerk steht – IP $(net_ip || true), Internet erreichbar (nach $((SECONDS - t0)) s)"; return 0; fi
      done
      warn "kein Internet nach ${max} s – weiter (Pakete müssen schon da sein; Netzwerk: dietpi-config bzw. später im Webinterface)"
      return 0
    fi
    if ! { : </dev/tty; } 2>/dev/null; then warn "kein Internet erkannt und niemand für Rückfragen da – weiter"; return 0; fi
    if net_ok; then warn "IP $(net_ip) vorhanden, aber kein Internet (DNS/Gateway prüfen)"
    else warn "Kein Netzwerk – noch keine IP-Adresse bzw. kein Standard-Gateway"; fi
    echo "     ${M}1)${R} Netzwerk jetzt einrichten (LAN/WLAN)$(command -v dietpi-config >/dev/null && echo ' – dietpi-config' || { command -v nmtui >/dev/null && echo ' – nmtui'; })"
    echo "     ${M}2)${R} Erneut prüfen"
    echo "     ${M}3)${R} Trotzdem weiter (Pakete müssen schon da sein)"
    tty_read a "  ${B}?${R} Auswahl ${D}[1]${R}: "
    case "${a:-1}" in
      1) if command -v dietpi-config >/dev/null; then dietpi-config 8 </dev/tty >/dev/tty || true
         elif command -v nmtui >/dev/null; then nmtui </dev/tty >/dev/tty || true
         elif command -v raspi-config >/dev/null; then raspi-config </dev/tty >/dev/tty || true
         else warn "Kein Netzwerk-Werkzeug gefunden – bitte /etc/network/interfaces bzw. wpa_supplicant einrichten"; sleep 3; fi ;;
      2) sleep 2 ;;
      3) warn "weiter ohne Internet"; return 0 ;;
    esac
  done
}

# ---------------------------------------------------------------- sudo fürs Webinterface
# Nur exakt aufgezählte Befehle, geprüft mit visudo. Das Gateway selbst bleibt ohne root-Rechte.
SUDOERS=/etc/sudoers.d/n8gateway
reboot_pref() { grep -q '"reboot": false' "$DATA_DIR/system.json" 2>/dev/null && echo false || echo true; }
sudo_rules() {   # sudo_rules DATEI [reboot] – schreibt die Freigaben nach DATEI, setzt SUDO_JSON (Dienste fürs Webinterface)
  local out="$1" allow_reboot="${2:-true}" u SC sep=""
  SC=$(type -P systemctl || echo /usr/bin/systemctl); SUDO_SC="$SC"; SUDO_JSON=""
  add_unit() {  # add_unit unit "label" "aktionen…"
    local unit="$1" label="$2" a al; shift 2
    for a in "$@"; do
      case "$a" in start|restart) echo "$SVC_USER ALL=(root) NOPASSWD: $SC --no-block $a $unit" >> "$out" ;;
                   *)             echo "$SVC_USER ALL=(root) NOPASSWD: $SC $a $unit" >> "$out" ;; esac
    done
    al=$(printf '"%s",' "$@"); al="[${al%,}]"
    local hidden=false; [[ "$unit" == *-update.service ]] && hidden=true     # wird über „Updates“ gestartet, nicht in der Liste
    SUDO_JSON+="${sep}{\"unit\": \"$unit\", \"label\": \"$label\", \"actions\": $al, \"hidden\": $hidden}"; sep=", "
  }
  echo "# N8 Gateway – vom Installer erzeugt, nicht von Hand ändern (wird bei jedem Update neu geschrieben)" > "$out"
  echo "Defaults:$SVC_USER !requiretty" >> "$out"
  # eigene Dienste: aktivieren, deaktivieren, starten, stoppen, neu starten (Adminportal → System → Dienste)
  add_unit n8gateway.service "N8 Gateway" start stop restart enable disable
  add_unit n8gateway-update.path "Update-Auslöser („Update jetzt“)" start stop restart enable disable
  add_unit n8gateway-update.service "Update-Dienst" start
  for u in $(systemctl list-unit-files --type=service --no-legend 2>/dev/null | awk '{print $1}' | grep -Ei '^(svxlink|remotetrx)\.service$' | sort -u); do
    add_unit "$u" "${u%.service} (alt)" start stop restart enable disable
  done
  [[ "$allow_reboot" == "true" ]] && echo "$SVC_USER ALL=(root) NOPASSWD: $SC reboot" >> "$out"
  echo "$SVC_USER ALL=(root) NOPASSWD: $APP_DIR/install.sh --fix-perms" >> "$out"
  echo "$SVC_USER ALL=(root) NOPASSWD: $APP_DIR/install.sh --check-perms --json" >> "$out"
  # Domains & HTTPS (Let's Encrypt) im Webinterface – das Skript prüft jede Eingabe selbst
  echo "$SVC_USER ALL=(root) NOPASSWD: $APP_DIR/n8g-certs.sh" >> "$out"
  echo "$SVC_USER ALL=(root) NOPASSWD: $APP_DIR/n8g-certs.sh *" >> "$out"
  # WLAN-Verwaltung (Admin → Netz, Ports & Domains → WLAN) – das Skript nimmt nur feste Befehle an, Eingaben als JSON auf stdin
  echo "$SVC_USER ALL=(root) NOPASSWD: $APP_DIR/n8g-wifi.sh status" >> "$out"
  echo "$SVC_USER ALL=(root) NOPASSWD: $APP_DIR/n8g-wifi.sh scan" >> "$out"
  local w; for w in connect save forget priority ip country; do echo "$SVC_USER ALL=(root) NOPASSWD: $APP_DIR/n8g-wifi.sh $w" >> "$out"; done
  return 0
}
system_json() {  # Inhalt von data/system.json (was das Webinterface darf)
  printf '{"sudo": true, "systemctl": "%s", "reboot": %s, "fix_perms": true, "check_perms": true, "certs": true, "wifi": true, "units": [%s]}\n' \
    "$SUDO_SC" "$1" "$SUDO_JSON"
}
sudo_includedir() {   # /etc/sudoers muss /etc/sudoers.d einbinden (fehlt auf manchen Minimal-Images)
  grep -Eq '^[[:space:]]*[@#]includedir[[:space:]]+/etc/sudoers\.d[[:space:]]*$' /etc/sudoers 2>/dev/null && return 0
  local T; T=$(mktemp); cat /etc/sudoers > "$T" 2>/dev/null || true; echo "@includedir /etc/sudoers.d" >> "$T"
  if visudo -cf "$T" >/dev/null 2>&1; then install -o root -g root -m 0440 "$T" /etc/sudoers; warn "/etc/sudoers band /etc/sudoers.d nicht ein – ergänzt"
  else warn "/etc/sudoers ließ sich nicht ergänzen (visudo) – bitte von Hand „@includedir /etc/sudoers.d“ eintragen"; fi
  rm -f "$T"
}
setup_sudo() {
  local allow_reboot="${1:-true}" TMP; TMP=$(mktemp)
  command -v sudo >/dev/null || { info "sudo fehlt – wird installiert"; apt-get install -y -qq sudo >/dev/null 2>&1 || warn "sudo nicht installierbar"; }
  command -v sudo >/dev/null || { rm -f "$TMP"; return 0; }
  [[ -f /etc/sudoers ]] && sudo_includedir
  install -d -o root -g root -m 0750 /etc/sudoers.d
  sudo_rules "$TMP" "$allow_reboot"
  if visudo -cf "$TMP" >/dev/null 2>&1; then
    install -o root -g root -m 0440 "$TMP" "$SUDOERS"
    mkdir -p "$DATA_DIR"; [[ -L "$DATA_DIR/system.json" ]] && rm -f "$DATA_DIR/system.json"
    id "$SVC_USER" &>/dev/null && { chown -h "$SVC_USER:$SVC_USER" "$DATA_DIR" "$DATA_DIR/system.json" 2>/dev/null || true; }
    system_json "$allow_reboot" | as_svc tee "$DATA_DIR/system.json" >/dev/null; as_svc chmod 640 "$DATA_DIR/system.json"
    ok "sudo fürs Webinterface eingerichtet ($(grep -c NOPASSWD "$SUDOERS") freigegebene Befehle, mit visudo geprüft)"
  else
    warn "sudoers-Datei ungültig – nicht übernommen"; visudo -cf "$TMP" || true
  fi
  rm -f "$TMP"
}

# ---------------------------------------------------------------- Berechtigungsprüfung (ändert nichts)
# Jede Prüfung ergibt eine Zeile „ok|warn|bad · Bereich · Text“. bad = Fehler, den --fix-perms korrigiert.
CK=()
ck() { CK+=("$1|$2|$3"); }
ck_mode() {   # ck_mode Bereich Datei besitzer:gruppe modus Beschreibung
  local is; is=$(stat -c '%U:%G %a' "$2" 2>/dev/null) || { ck bad "$1" "$5 fehlt ($2)"; return; }
  if [[ "$is" == "$3 $4" ]]; then ck ok "$1" "$5 ($3, $4)"; else ck bad "$1" "$5: $is statt $3 $4 ($2)"; fi
}
first_of() { head -1 | sed "s|^$APP_DIR/||"; }
check_perms() {
  local -; set +e +o pipefail      # nur prüfen: einzelne fehlgeschlagene Befehle sind Befunde, kein Abbruch
  CK=()
  local f n x mode="" dev=""
  # Dienstbenutzer
  if id "$SVC_USER" &>/dev/null; then
    ck ok user "Dienstbenutzer $SVC_USER vorhanden"
    for x in $HW_GROUPS; do
      getent group "$x" >/dev/null || { ck bad user "Gruppe $x fehlt (${HW_WHY[$x]})"; continue; }
      if id -nG "$SVC_USER" | grep -qw "$x"; then ck ok user "$SVC_USER ist in der Gruppe $x (${HW_WHY[$x]})"
      else ck bad user "$SVC_USER ist nicht in der Gruppe $x (${HW_WHY[$x]})"; fi
    done
    [[ "$(getent passwd "$SVC_USER" | cut -d: -f7)" == */nologin || "$(getent passwd "$SVC_USER" | cut -d: -f7)" == /bin/false ]] \
      && ck ok user "$SVC_USER hat keine Login-Shell" || ck warn user "$SVC_USER hat eine Login-Shell ($(getent passwd "$SVC_USER" | cut -d: -f7))"
  else ck bad user "Dienstbenutzer $SVC_USER fehlt – bitte den Installer neu starten"; fi
  [[ -d "$APP_DIR" ]] || { ck bad prog "$APP_DIR fehlt – N8 Gateway ist nicht installiert"; return 0; }
  # Programm: root:root, für den Dienst nicht beschreibbar
  n=$(find "$APP_DIR" -path "$DATA_DIR" -prune -o ! -type l \( ! -user root -o ! -group root -o -perm /022 \) -print 2>/dev/null | wc -l)
  if (( n == 0 )); then ck ok prog "Programmdateien gehören root und sind für den Dienst schreibgeschützt"
  else ck bad prog "$n Programmdateien gehören nicht root:root oder sind für Gruppe/andere beschreibbar (z. B. $(find "$APP_DIR" -path "$DATA_DIR" -prune -o ! -type l \( ! -user root -o ! -group root -o -perm /022 \) -print 2>/dev/null | first_of))"; fi
  n=$(find "$APP_DIR" -path "$DATA_DIR" -prune -o -type d ! -perm 755 -print 2>/dev/null | wc -l)
  (( n == 0 )) && ck ok prog "Ordner 755" || ck bad prog "$n Ordner nicht 755 (z. B. $(find "$APP_DIR" -path "$DATA_DIR" -prune -o -type d ! -perm 755 -print 2>/dev/null | first_of))"
  for f in install.sh update.sh uninstall.sh n8g-certs.sh n8g-wifi.sh; do [[ -f "$APP_DIR/$f" ]] && ck_mode prog "$APP_DIR/$f" root:root 755 "$f"; done
  if [[ -x "$APP_DIR/venv/bin/python" ]]; then ck ok prog "Python-Umgebung (venv) ausführbar"; else ck bad prog "venv/bin/python fehlt oder ist nicht ausführbar"; fi
  n=$(find "$APP_DIR/venv/bin" -maxdepth 1 -type f ! -perm 755 2>/dev/null | wc -l)
  (( n == 0 )) || ck bad prog "$n Programme in venv/bin nicht 755"
  [[ -e "$APP_DIR/.cache" ]] && ck bad prog "Zwischenspeicher $APP_DIR/.cache gehört nicht ins Programmverzeichnis"
  n=$(find "$APP_DIR" -path "$DATA_DIR" -prune -o -path "$APP_DIR/venv" -prune -o -type f \( -name '*.key' -o -name '*.pem' -o -name '*.p12' \) -perm /044 -print 2>/dev/null | wc -l)
  (( n == 0 )) && ck ok prog "keine lesbaren Schlüsseldateien" || ck bad prog "$n Schlüsseldateien (*.key/*.pem) für andere lesbar"
  # Daten: gehören dem Dienst
  if [[ -d "$DATA_DIR" ]]; then
    ck_mode data "$DATA_DIR" "$SVC_USER:$SVC_USER" 750 "Datenordner"
    n=$(find "$DATA_DIR" \( ! -user "$SVC_USER" ! -name update.log \) -print 2>/dev/null | wc -l)
    (( n == 0 )) && ck ok data "alle Daten gehören $SVC_USER" || ck bad data "$n Dateien im Datenordner gehören nicht $SVC_USER (z. B. $(find "$DATA_DIR" \( ! -user "$SVC_USER" ! -name update.log \) -print 2>/dev/null | first_of))"
    if [[ -f "$DB" ]]; then
      n=$(find "$DATA_DIR" -type f -name '*.db*' ! -perm 640 2>/dev/null | wc -l)
      (( n == 0 )) && ck ok data "Datenbank nur für $SVC_USER lesbar (640)" || ck bad data "$n Datenbankdateien nicht 640 (Passwörter und Schlüssel liegen darin)"
    else ck warn data "Datenbank $DB fehlt noch (wird beim ersten Start angelegt)"; fi
    [[ -f "$DATA_DIR/update.log" ]] && { [[ "$(stat -c %a "$DATA_DIR/update.log")" == 644 ]] && ck ok data "update.log lesbar (644)" || ck bad data "update.log nicht 644"; }
  else ck bad data "Datenordner $DATA_DIR fehlt"; fi
  # systemd
  for f in n8gateway.service n8gateway-update.path n8gateway-update.service; do
    [[ -f "/etc/systemd/system/$f" ]] && ck_mode systemd "/etc/systemd/system/$f" root:root 644 "$f" || ck bad systemd "$f fehlt in /etc/systemd/system"
  done
  x=$(sed -n 's/^User=//p' /etc/systemd/system/n8gateway.service 2>/dev/null | head -1)
  [[ -f /etc/systemd/system/n8gateway.service ]] && { [[ "$x" == "$SVC_USER" ]] && ck ok systemd "Dienst läuft als $SVC_USER (ohne root)" || ck bad systemd "Dienst läuft als ${x:-root} statt $SVC_USER"; }
  systemctl is-enabled n8gateway-update.path >/dev/null 2>&1 && ck ok systemd "„Update jetzt“ (n8gateway-update.path) aktiv" || ck bad systemd "n8gateway-update.path ist nicht aktiv – „Update jetzt“ im Adminportal geht nicht"
  if [[ -x "$APP_DIR/scripts/n8-admin.sh" ]]; then
    systemctl is-enabled n8gateway-keepalive.timer >/dev/null 2>&1 && grep -qF "ExecStart=$APP_DIR/scripts/n8-admin.sh keepalive" /etc/systemd/system/n8gateway-keepalive.service 2>/dev/null \
      && ck ok systemd "Keep-Alive (n8gateway-keepalive.timer) aktiv" || ck bad systemd "Keep-Alive (n8gateway-keepalive.timer) fehlt oder ist nicht aktiv"
    grep -qF "ExecStopPost=+$APP_DIR/scripts/n8-admin.sh crash-hook n8gateway.service" /etc/systemd/system/n8gateway.service.d/n8-crashwatch-n8gateway.conf 2>/dev/null \
      && ck ok systemd "Absturz-Wächter (n8-crashwatch-n8gateway.conf) eingerichtet" || ck bad systemd "Absturz-Wächter (n8gateway.service.d/n8-crashwatch-n8gateway.conf) fehlt oder ist veraltet"
  fi
  if wlan_present; then   # nur Orange Pi Zero mit XR819
    systemctl is-enabled n8gateway-wlanwatch.timer >/dev/null 2>&1 && grep -qF "ExecStart=$WLAN_SH watch" /etc/systemd/system/n8gateway-wlanwatch.service 2>/dev/null \
      && ck ok systemd "WLAN-Wächter XR819 (n8gateway-wlanwatch.timer) aktiv" || ck bad systemd "WLAN-Wächter XR819 (n8gateway-wlanwatch.timer) fehlt oder ist nicht aktiv"
  fi
  # Quelle (daraus installiert update.sh als root)
  if [[ -f "$APP_DIR/.source" ]]; then
    x=$(cat "$APP_DIR/.source")
    if [[ -d "$x" ]]; then
      n=$(find "$x" ! -type l \( ! -user root -o -perm /022 \) -print 2>/dev/null | wc -l)
      (( n == 0 )) && ck ok source "Quellordner $x gehört root" || ck bad source "$n Dateien im Quellordner $x gehören nicht root oder sind beschreibbar (daraus wird als root installiert)"
    fi
  fi
  # Funk-Hardware: Gerätedateien müssen den Gruppen gehören, in denen der Dienst ist
  [[ -f "$UDEV_RULES" ]] && ck_mode hw "$UDEV_RULES" root:root 644 "udev-Regeln (GPIO, I2C, SPI, CM108)" || ck bad hw "udev-Regeln $UDEV_RULES fehlen"
  local sa=""
  [[ -f "$DB" && -x "$APP_DIR/venv/bin/python" ]] && sa=$(cli show sa818 2>/dev/null | grep -oP '"port": "\K[^"]+' || true)
  for x in /dev/gpiochip* /dev/i2c-* /dev/spidev* ${sa:+$sa}; do
    [[ -e "$x" ]] || continue
    f=$(readlink -f "$x")
    if runuser -u "$SVC_USER" -- test -r "$f" -a -w "$f" 2>/dev/null; then ck ok hw "$x les- und schreibbar für $SVC_USER"
    else ck bad hw "$x: kein Zugriff für $SVC_USER (Gruppe $(stat -c %G "$f"))"; fi
  done
  # Domains & HTTPS
  [[ -d /var/www/n8gateway-acme ]] && ck_mode https /var/www/n8gateway-acme root:root 755 "Let's-Encrypt-Prüfordner"
  for f in /etc/nginx/sites-available/n8gateway /etc/nginx/sites-available/n8gateway-*; do
    [[ -f "$f" && "$f" != *.bak && "$f" != *.tmp ]] && ck_mode https "$f" root:root 644 "nginx-Seite ${f##*/}"
  done
  check_sudo
  return 0
}
check_sudo() {
  local -; set +e +o pipefail
  local T x
  if ! command -v sudo >/dev/null; then ck bad sudo "sudo ist nicht installiert – Dienste, Updates und HTTPS im Webinterface gehen nicht"; return 0; fi
  ck ok sudo "sudo installiert"
  if grep -Eq '^[[:space:]]*[@#]includedir[[:space:]]+/etc/sudoers\.d[[:space:]]*$' /etc/sudoers 2>/dev/null; then ck ok sudo "/etc/sudoers bindet /etc/sudoers.d ein"
  else ck bad sudo "/etc/sudoers bindet /etc/sudoers.d nicht ein – die Freigaben wirken nicht"; fi
  if command -v systemd-run >/dev/null; then ck ok sudo "systemd-run vorhanden (Root-Aufgaben aus dem Webinterface laufen außerhalb der Dienst-Sandbox)"
  else ck bad sudo "systemd-run fehlt – Root-Aufgaben aus dem Webinterface scheitern an der Dienst-Sandbox (/etc schreibgeschützt)"; fi
  [[ -w /etc ]] && ck ok sudo "/etc beschreibbar (Prüfung läuft außerhalb der Sandbox)" || ck bad sudo "/etc ist hier schreibgeschützt – Prüfung läuft noch in der Dienst-Sandbox"
  if [[ ! -f "$SUDOERS" ]]; then ck bad sudo "Freigaben $SUDOERS fehlen"; return 0; fi
  ck_mode sudo "$SUDOERS" root:root 440 "Freigaben $SUDOERS"
  if visudo -cf "$SUDOERS" >/dev/null 2>&1; then ck ok sudo "Freigaben gültig (visudo)"; else ck bad sudo "Freigaben ungültig (visudo meldet Fehler)"; fi
  T=$(mktemp); sudo_rules "$T" "$(reboot_pref)"
  x=$(diff <(grep -v '^#' "$T" | sort) <(grep -v '^#' "$SUDOERS" | sort) | grep -c '^[<>]' || true); rm -f "$T"
  [[ "$x" == 0 ]] && ck ok sudo "Freigaben aktuell ($(grep -c NOPASSWD "$SUDOERS") Befehle)" || ck bad sudo "Freigaben veraltet oder von Hand geändert ($x Zeilen weichen ab)"
  if id "$SVC_USER" &>/dev/null && sudo -l -U "$SVC_USER" 2>/dev/null | grep -qF "$APP_DIR/install.sh --fix-perms"; then ck ok sudo "Freigaben wirksam für $SVC_USER (sudo -l)"
  else ck bad sudo "Freigaben wirken nicht für $SVC_USER (sudo -l zeigt sie nicht)"; fi
  if [[ -f "$DATA_DIR/system.json" ]]; then
    ck_mode sudo "$DATA_DIR/system.json" "$SVC_USER:$SVC_USER" 640 "system.json (was das Webinterface darf)"
    grep -q '"check_perms": true' "$DATA_DIR/system.json" && grep -q '"certs": true' "$DATA_DIR/system.json" \
      && ck ok sudo "system.json vollständig" || ck bad sudo "system.json veraltet – Webinterface kennt nicht alle Freigaben"
  else ck bad sudo "system.json fehlt – das Webinterface weiß nicht, was es darf"; fi
  return 0
}
perm_bad() { local l n=0; for l in "${CK[@]}"; do [[ "$l" == bad\|* ]] && n=$((n + 1)); done; echo "$n"; }
perm_bad_in() { local l; for l in "${CK[@]}"; do [[ "$l" == "bad|$1|"* ]] && return 0; done; return 1; }
perm_report() {   # perm_report [alle|fehler]
  local l st ar tx last="" icon
  declare -A NAME=([user]="Dienstbenutzer" [prog]="Programm $APP_DIR" [data]="Daten $DATA_DIR" [systemd]="systemd" [source]="Quellordner"
                   [hw]="Funk-Hardware" [https]="Domains & HTTPS" [sudo]="sudo")
  for l in "${CK[@]}"; do
    IFS='|' read -r st ar tx <<<"$l"
    [[ "${1:-alle}" == fehler && "$st" == ok ]] && continue
    [[ "$ar" != "$last" ]] && { echo "  ${B}${NAME[$ar]:-$ar}${R}"; last="$ar"; }
    case "$st" in ok) icon="${G}✔${R}" ;; warn) icon="${Y}⚠${R}" ;; *) icon="${E}✖${R}" ;; esac
    echo "    $icon $tx"
  done
}
perm_json() {
  printf '%s\n' "${CK[@]}" | python3 -c 'import json,sys
rows = [dict(zip(("status", "area", "text"), l.rstrip("\n").split("|", 2))) for l in sys.stdin if l.strip()]
print(json.dumps({"ok": not any(r["status"] == "bad" for r in rows), "bad": sum(r["status"] == "bad" for r in rows),
                  "warn": sum(r["status"] == "warn" for r in rows), "checks": rows}, ensure_ascii=False))'
}
repair_perms() {   # prüfen → gezielt korrigieren → erneut prüfen; Rückgabe 0 = alles in Ordnung
  local before after f
  check_perms; before=$(perm_bad)
  if (( before == 0 )); then ok "Berechtigungen und sudo geprüft – $((${#CK[@]})) Prüfungen, alles in Ordnung"; perm_report fehler; return 0; fi
  warn "$before Fehler gefunden:"; perm_report fehler
  info "korrigiere …"
  if id "$SVC_USER" &>/dev/null && perm_bad_in user; then setup_groups; fi
  perm_bad_in hw && setup_udev
  fix_perms
  if perm_bad_in systemd; then
    for f in n8gateway.service n8gateway-update.path n8gateway-update.service; do
      local src="$APP_DIR/systemd/$f"; [[ -f "$src" ]] || src="$SRC_DIR/systemd/$f"
      [[ -f "/etc/systemd/system/$f" || ! -f "$src" ]] || install -o root -g root -m 644 "$src" "/etc/systemd/system/$f"
    done
    systemctl daemon-reload >/dev/null 2>&1 || true; systemctl enable --now n8gateway-update.path >/dev/null 2>&1 || true
    [[ -x "$APP_DIR/scripts/n8-admin.sh" ]] && "$APP_DIR/scripts/n8-admin.sh" setup-keepalive >/dev/null 2>&1 || true
    wlan_present && bash "$WLAN_SH" setup-watch >/dev/null 2>&1 || true
  fi
  perm_bad_in https && { [[ -d /var/www/n8gateway-acme ]] && chown root:root /var/www/n8gateway-acme && chmod 755 /var/www/n8gateway-acme
    for f in /etc/nginx/sites-available/n8gateway /etc/nginx/sites-available/n8gateway-*; do [[ -f "$f" ]] && chown root:root "$f" && chmod 644 "$f"; done; }
  perm_bad_in sudo && setup_sudo "$(reboot_pref)"
  check_perms; after=$(perm_bad)
  if (( after == 0 )); then ok "alle $before Fehler korrigiert – erneut geprüft, alles in Ordnung"; return 0; fi
  warn "$after Fehler ließen sich nicht automatisch korrigieren:"; perm_report fehler; return 1
}

cli() { (cd "$APP_DIR" && runuser -u "$SVC_USER" -- env N8G_DB="$DB" ${N8G_DBSALT:+N8G_DBSALT="$N8G_DBSALT"} "$APP_DIR/venv/bin/python" -m n8gateway.cli "$@"); }
setcfg() { cli set "$1" "$2" "$3" >/dev/null; }
# Vorgaben für bekannte Platinen-Aufsätze (nur bei der Neueinrichtung; alles bleibt im Webinterface änderbar)
apply_preset() {
  case "${1:-}" in
    "") return 0 ;;
    voltnode)   # VoltNode (SA818-Aufsatz für den Orange Pi Zero, github.com/dhartmann1979/VoltNode)
      cli board-preset opi-zero >/dev/null || true                                                     # inkl. Status-LEDs
      setcfg radio board opi-zero
      setcfg sa818 port /dev/ttyS1
      setcfg radio ptt_mode gpio;  setcfg radio gpio_ptt_line 7;  setcfg radio gpio_ptt_invert false   # Pin 12 = PA7, aktiv high
      setcfg radio cos_mode gpio;  setcfg radio gpio_cos_line 10; setcfg radio gpio_cos_invert false   # Pin 26 = PA10, aktiv high
      setcfg radio gpio_cos_pull none
      setcfg radio audio_in "plughw:CARD=Codec,DEV=0"; setcfg radio audio_out "plughw:CARD=Codec,DEV=0"   # analoger Codec (MIC1 / LINEOUT)
      ok "Vorgabe VoltNode: SA818 an /dev/ttyS1, PTT Pin 12 (PA7), Squelch Pin 26 (PA10), Ton über den analogen Codec" ;;
    *) warn "Unbekannte Vorgabe „$1“ – ignoriert" ;;
  esac
}

# Aus dem Webinterface (sudo) läuft das in der Sandbox des Dienstes: ProtectSystem=full macht /etc und /usr schreibgeschützt,
# das erbt auch sudo. Root-Aufgaben deshalb als eigener kurzlebiger systemd-Dienst außerhalb der Sandbox neu starten
# (Ausgabe und Rückgabewert kommen über --pipe/--wait zurück).
case "${1:-}" in
  --check-perms|--fix-perms)
    if [[ $EUID -eq 0 && -z "${N8G_UNSANDBOXED:-}" && ! -w /etc ]]; then
      command -v systemd-run >/dev/null 2>&1 || fail "/etc ist schreibgeschützt (Dienst-Sandbox) und systemd-run fehlt – bitte auf der Konsole ausführen"
      exec systemd-run --quiet --wait --pipe --collect --service-type=exec -p "Description=N8 Gateway – install.sh $1" \
        --setenv=N8G_UNSANDBOXED=1 -- "$(readlink -f "${BASH_SOURCE[0]}")" "$@"
    fi ;;
esac
if [[ "${1:-}" == "--check-perms" ]]; then   # nur prüfen, nichts ändern (Rückgabe 1 = Fehler gefunden)
  [[ $EUID -eq 0 ]] || fail "Bitte als root starten"
  check_perms
  if [[ "${2:-}" == "--json" ]]; then perm_json; else echo "Berechtigungen und sudo prüfen (N8 Gateway) …"; perm_report alle
    n=$(perm_bad); (( n == 0 )) && ok "alles in Ordnung" || warn "$n Fehler – korrigieren: sudo $APP_DIR/install.sh --fix-perms"; fi
  (( $(perm_bad) == 0 )); exit $?
fi
if [[ "${1:-}" == "--fix-perms" ]]; then   # prüfen, Fehler korrigieren (auch sudo), erneut prüfen
  [[ $EUID -eq 0 ]] || fail "Bitte als root starten"
  echo "Berechtigungen und sudo prüfen & korrigieren (N8 Gateway) …"; repair_perms; exit $?
fi
if [[ "${1:-}" == "--hw" ]]; then
  [[ $EUID -eq 0 ]] || fail "Bitte als root starten"
  setup_hw; setup_udev; id "$SVC_USER" &>/dev/null && setup_groups
  (( REBOOT_NEEDED )) && warn "Neustart nötig, damit UART/I2C/SPI aktiv werden: sudo reboot"
  exit 0
fi
if [[ "${1:-}" == "--wlan" ]]; then   # WLAN-Treiber XR819 (Orange Pi Zero) bauen/aktualisieren, Wächter einrichten
  [[ $EUID -eq 0 ]] || fail "Bitte als root starten"
  [[ -x "$WLAN_SH" ]] || WLAN_SH="$SRC_DIR/scripts/n8g-wlan.sh"
  bash "$WLAN_SH" detect >/dev/null 2>&1 || { info "kein WLAN-Chip XR819 verbaut – nichts zu tun"; exit 0; }
  bash "$WLAN_SH" install "${2:-}"; rc=$?
  [[ "$WLAN_SH" == "$APP_DIR/"* ]] && bash "$WLAN_SH" setup-watch
  bash "$WLAN_SH" status; exit $rc
fi
if [[ "${1:-}" == "--diagnose" ]]; then
  [[ $EUID -eq 0 ]] || fail "Bitte als root starten"
  {
  . /etc/os-release 2>/dev/null
  detect_board
  echo "== System:  $PRETTY_NAME ($(dpkg --print-architecture)), $(python3 --version 2>&1)"
  echo "== Platine: $BOARD_MODEL ($BOARD)"
  echo "== Version: $(grep -oP '__version__ = "\K[^"]+' "$APP_DIR/n8gateway/__init__.py" 2>/dev/null)"
  PORT=$(cli show general 2>/dev/null | grep -oP '"web_port": \K[0-9]+'); echo "== Web-Port: ${PORT:-?}"
  for u in n8gateway n8gateway-update.path n8gateway-keepalive.timer; do
    echo "== Dienst $u: $(systemctl is-active $u 2>&1) / $(systemctl is-enabled $u 2>&1)"
  done
  echo "== Weboberfläche antwortet: $(curl -fsS -m 3 -o /dev/null -w '%{http_code}' "http://127.0.0.1:${PORT:-0}/api/info" 2>&1 || echo 'nein')"
  echo "== systemctl status n8gateway:"; systemctl status n8gateway --no-pager -l 2>/dev/null | head -12
  echo "== Dienst-Rechte: $(systemctl show n8gateway -p User -p AmbientCapabilities --value 2>/dev/null | tr '\n' ' ')"
  echo "== Gruppen $SVC_USER: $(id -nG "$SVC_USER" 2>/dev/null)"
  echo "== Schnittstellen:"; ls -l /dev/serial0 /dev/ttyS* /dev/ttyAMA* /dev/ttyUSB* /dev/i2c-* /dev/spidev* /dev/gpiochip* /dev/hidraw* 2>/dev/null | sed 's/^/   /'
  echo "== Soundkarten:"; aplay -l 2>/dev/null | grep -E '^card' | sed 's/^/   /' || echo "   (aplay fehlt)"
  echo "== I2C-Bus (Display):"; for b in /dev/i2c-*; do [[ -e $b ]] && { echo "   ${b}:"; i2cdetect -y "${b##*-}" 2>/dev/null | sed 's/^/     /'; }; done
  echo "== WLAN XR819:"; [[ -x "$WLAN_SH" ]] && bash "$WLAN_SH" status 2>&1 | sed 's/^/   /'
  echo "== SA818 (gespeichert): $(cli show sa818 2>/dev/null | grep -oP '"(port|band|firmware)": "\K[^"]*' | tr '\n' ' ')"
  echo "== Lauscht auf Port ${PORT:-?}:"; ss -ltnp "( sport = :${PORT:-0} )" 2>/dev/null | tail -n +2 || true
  echo "== DB-Crypt: $(cli db-status 2>/dev/null | grep -oP '"encrypted": \K\w+' || echo '?')"
  echo "== sudo-Freigaben: $(grep -c NOPASSWD /etc/sudoers.d/n8gateway 2>/dev/null || echo 0)"
  echo "== Log n8gateway (letzte 40):"; journalctl -u n8gateway -n 40 --no-pager -o cat 2>/dev/null
  } 2>&1 | tee /tmp/n8gateway-diagnose.txt
  echo; echo "(gespeichert in /tmp/n8gateway-diagnose.txt – enthält keine Passwörter)"; exit 0
fi

[[ "${N8G_UPDATE:-0}" == "1" || "$AUTO" == "1" ]] || clear || true
cat <<BANNER
${C}${B}
     _   _  ___      ____       _
    | \\ | |( _ )    / ___| __ _| |_ _____      ____ _ _   _
    |  \\| |/ _ \\   | |  _ / _\` | __/ _ \\ \\ /\\ / / _\` | | | |
    | |\\  | (_) |  | |_| | (_| | ||  __/\\ V  V / (_| | |_| |
    |_| \\_|\\___/    \\____|\\__,_|\\__\\___| \\_/\\_/ \\__,_|\\__, |
                                                      |___/
${R}
    ${B}FRN-Gateway mit SA818 · CM108 · Serial · Display${R}  ${D}– Die N8schicht${R}
    ${D}In der Shell nur das Nötigste – eingerichtet wird im Webinterface.${R}
BANNER

[[ $EUID -eq 0 ]] || fail "Bitte als root starten:  sudo ./install.sh"
[[ -f "$SRC_DIR/n8gateway/__init__.py" ]] || fail "Installer bitte aus dem geklonten Repository starten."
APP_VERSION=$(grep -oP '__version__ = "\K[^"]+' "$SRC_DIR/n8gateway/__init__.py")
. /etc/os-release 2>/dev/null || true
ARCH=$(dpkg --print-architecture 2>/dev/null || uname -m)
IS_DIETPI=0; [[ -f /boot/dietpi/.version || -d /boot/dietpi ]] && IS_DIETPI=1
info "System: ${PRETTY_NAME:-unbekannt}$( (( IS_DIETPI )) && echo ' · DietPi') (${ARCH}) · N8 Gateway ${APP_VERSION}"

MODE="neu"
if [[ -f "$DB" && "${N8G_UPDATE:-0}" == "1" ]]; then
  MODE="update"
elif [[ -f "$DB" ]]; then
  echo
  warn "Es gibt bereits eine Installation in $APP_DIR."
  ask_choice M "Was soll passieren?" 1 "Aktualisieren – alle Einstellungen behalten" "Neu einrichten – Grundeinstellungen erneut abfragen (Daten bleiben)"
  [[ "$M" == "2" ]] && MODE="neu" || MODE="update"
fi

# ---------------------------------------------------------------- 1 Netzwerk
step 1 "Netzwerk"
if [[ "$MODE" == "update" ]]; then net_ok && ok "Netzwerk steht – IP $(net_ip)" || warn "kein Netzwerk erkannt"
else setup_network; fi

# ---------------------------------------------------------------- 2 Pakete
step 2 "Systempakete installieren"
export DEBIAN_FRONTEND=noninteractive APT_LISTCHANGES_FRONTEND=none NEEDRESTART_MODE=a
# autonom: dpkg fragt bei geänderten Konfigurationsdateien nie nach (vorhandene behalten), apt-get wartet nie auf Enter
mkdir -p /etc/apt/apt.conf.d
printf 'Dpkg::Options { "--force-confdef"; "--force-confold"; };\n' > /etc/apt/apt.conf.d/90n8gateway-noninteractive
apt-get update -qq || warn "apt-get update fehlgeschlagen (kein Internet?)"
# build-essential, meson, ninja-build, python3-dev: DietPi installiert keine „Empfohlenen“ Pakete – ohne Compiler scheitert pip an spidev (gibt es nur als
# Quelltext) und das Webinterface kommt nie online.
# numpy und Pillow kommen auf JEDER Platine fertig aus Debian (venv mit --system-site-packages): auf armhf gibt es sie auf
# PyPI nicht fertig, und auch sonst darf pip sie nie aus dem Quelltext bauen – numpy kompiliert stundenlang, und auf
# Platinen mit 512 MB–1 GB RAM beendet der Kernel den Compiler (OOM: „cc1 … Getötet“).
# cffi (für cryptography) hat auf armhf kein fertiges Paket auf PyPI. python3-cffi aus Debian reicht für ältere
# cryptography-Versionen; neuere verlangen cffi>=2 – das baut pip dann selbst (klein, wenig RAM), braucht aber
# ffi.h (libffi-dev). libssl-dev/pkg-config als Rückfallebene für weitere C-Erweiterungen.
SYS_PY="python3-numpy python3-pil python3-cffi"
apt-get install -y -qq python3 python3-venv python3-pip python3-dev build-essential meson ninja-build pkg-config libffi-dev libssl-dev libgsm1 sqlite3 curl git ca-certificates iproute2 sudo \
  espeak-ng alsa-utils i2c-tools gpiod libjpeg-dev zlib1g-dev libfreetype6-dev fonts-dejavu-core $SYS_PY >/dev/null \
  || fail "Pakete ließen sich nicht installieren – Netzwerk prüfen und den Installer erneut starten"
apt-get install -y -qq libsqlcipher-dev >/dev/null 2>&1 || true      # nur falls sqlcipher3-binary für diese Plattform fehlt
# WLAN-Verwaltung im Webinterface (Suchen, Verbinden): iw + wpa_supplicant – nur auf Platinen mit WLAN-Schnittstelle
if compgen -G "/sys/class/net/*/wireless" >/dev/null || compgen -G "/sys/class/net/*/phy80211" >/dev/null; then
  for p in iw wpasupplicant; do dpkg -s "$p" >/dev/null 2>&1 || apt-get install -y -qq "$p" >/dev/null 2>&1 || warn "$p nicht installierbar – WLAN-Suche im Webinterface eingeschränkt"; done
fi
ok "python3, Build-Werkzeuge (build-essential, meson, ninja), numpy/Pillow aus Debian, Header für cffi/OpenSSL, libgsm (FRN), sqlite3, espeak-ng (Ansage), alsa-utils (CM108), i2c-tools und gpiod (Hardware)"
[[ "$MODE" == "update" ]] && fix_perms
# Neustart nur, wenn sich für den Dienst etwas geändert hat – sonst bleibt FRN beim Update einfach verbunden
prog_sum() {
  { find "$APP_DIR/n8gateway" -type f ! -path '*/__pycache__/*' ! -name '*.pyc' -print0 2>/dev/null | sort -z | xargs -0 -r md5sum
    md5sum "$APP_DIR/requirements.txt" /etc/systemd/system/n8gateway.service "$UDEV_RULES" 2>/dev/null
    [[ -x "$APP_DIR/venv/bin/pip" ]] && "$APP_DIR/venv/bin/pip" freeze 2>/dev/null
    ls /etc/systemd/system/n8gateway.service.d/ 2>/dev/null; cat /etc/systemd/system/n8gateway.service.d/*.conf 2>/dev/null
  } | md5sum | cut -c1-32
}
PROG_BEFORE=""
[[ "$MODE" == "update" ]] && PROG_BEFORE="$(prog_sum)"

# ---------------------------------------------------------------- 3 Schnittstellen
step 3 "Schnittstellen für Funkmodul und Display (UART, I2C, SPI)"
if [[ "$MODE" == "update" ]]; then detect_board; ok "Platine: $BOARD_MODEL – Schnittstellen bleiben wie eingerichtet (neu: sudo $APP_DIR/install.sh --hw)"
  # 1.6.1: Geräte bis 1.6.0 hatten kein analog-codec-Overlay → keine Soundkarte. Wird beim Update nachgetragen.
  case "$BOARD" in opi-zero|nanopi-neo|nanopi-neo2) hw_codec ;; esac
elif ask_yn "UART (SA818), I2C (OLED) und SPI (LCD) jetzt einschalten?" j; then setup_hw
else detect_board; info "übersprungen – später: sudo $APP_DIR/install.sh --hw"; fi

# ---------------------------------------------------------------- 4 Benutzer + Dateien
step 4 "Dienstbenutzer und Programmdateien"
if ! id "$SVC_USER" &>/dev/null; then
  useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$SVC_USER"
  ok "Benutzer $SVC_USER angelegt"
fi
setup_groups
setup_udev
mkdir -p "$APP_DIR" "$DATA_DIR"
rm -rf "$APP_DIR/n8gateway"
cp -r "$SRC_DIR/n8gateway" "$SRC_DIR/requirements.txt" "$APP_DIR/"
cp "$SRC_DIR/install.sh" "$SRC_DIR/update.sh" "$SRC_DIR/uninstall.sh" "$SRC_DIR/n8g-certs.sh" "$SRC_DIR/n8g-wifi.sh" "$APP_DIR/" 2>/dev/null || true
mkdir -p "$APP_DIR/scripts"; cp "$SRC_DIR/scripts/n8-admin.sh" "$SRC_DIR/scripts/n8-admin.conf" "$APP_DIR/scripts/" 2>/dev/null || true   # Keep-Alive (N8 Admin-Kit)
cp "$SRC_DIR/scripts/n8g-wlan.sh" "$APP_DIR/scripts/" 2>/dev/null || true        # WLAN-Treiber XR819 + Wächter
rm -rf "$APP_DIR/drivers"; cp -r "$SRC_DIR/drivers" "$APP_DIR/" 2>/dev/null || true   # DKMS-Quelle (Orange Pi Zero)
mkdir -p "$APP_DIR/systemd"; cp "$SRC_DIR"/systemd/*.service "$SRC_DIR"/systemd/*.path "$APP_DIR/systemd/" 2>/dev/null || true   # für die Reparatur
[[ -d "$SRC_DIR/.git" ]] && echo "$SRC_DIR" > "$APP_DIR/.source"
rm -rf "$APP_DIR/n8gateway/__pycache__"
ok "Dateien nach $APP_DIR kopiert"
fix_perms
setup_wlan     # nur Orange Pi Zero / Zero LTS (XR819) – baut bzw. aktualisiert den N8-WLAN-Treiber

# ---------------------------------------------------------------- 5 Python-Umgebung
step 5 "Python-Umgebung (venv) – auf kleinen Platinen dauert das einige Minuten"
[[ -x "$APP_DIR/venv/bin/pip" ]] || { rm -rf "$APP_DIR/venv"; python3 -m venv --system-site-packages "$APP_DIR/venv"; }
# auch eine vorhandene venv (älterer Installer, abgebrochener Versuch) nimmt numpy/Pillow aus Debian
[[ -f "$APP_DIR/venv/pyvenv.cfg" ]] && sed -i 's/^include-system-site-packages = false/include-system-site-packages = true/' "$APP_DIR/venv/pyvenv.cfg"
# Raspberry Pi 1 / Zero (ARMv6): PyPI hat dafür keine fertigen Pakete – piwheels hat sie
PIP_EXTRA=()
[[ "$(uname -m)" == armv6l ]] && PIP_EXTRA=(--extra-index-url https://www.piwheels.org/simple)
setup_swap      # wenig RAM: vorübergehend Auslagerung, damit kleine Quelltext-Pakete (spidev) sicher bauen
"$APP_DIR/venv/bin/pip" install -q --upgrade pip || warn "pip ließ sich nicht aktualisieren – weiter mit der vorhandenen Version"
# numpy/Pillow nie aus dem Quelltext: passt die Debian-Version nicht, lieber eine klare Meldung als ein OOM nach einer Stunde
pip_req() { "$APP_DIR/venv/bin/pip" install -q --prefer-binary --only-binary=numpy,pillow "${PIP_EXTRA[@]}" -r "$APP_DIR/requirements.txt"; }
if ! pip_req; then
  warn "Python-Pakete: erster Versuch fehlgeschlagen – neuer Versuch in 15 s"; sleep 15
  pip_req || { drop_swap; fail "Python-Pakete ließen sich nicht installieren (Meldung oben). Netzwerk prüfen und erneut starten: sudo $SRC_DIR/install.sh"; }
fi
# N8 DB-Crypt: SQLCipher – fertiges Rad (x86_64: sqlcipher3-binary, ARM64: sqlcipher3), sonst gegen die System-Bibliothek
# libsqlcipher bauen. sqlcipher3 ab 0.6 baut OpenSSL+SQLCipher per Conan selbst (auf armhf scheitert das) – 0.5.x
# nimmt libsqlcipher-dev aus Debian und ist auf der Platine in einer Minute fertig.
"$APP_DIR/venv/bin/pip" install -q --prefer-binary sqlcipher3-binary 2>/dev/null \
  || "$APP_DIR/venv/bin/pip" install -q --only-binary=sqlcipher3 sqlcipher3 2>/dev/null \
  || "$APP_DIR/venv/bin/pip" install -q "sqlcipher3<0.6" 2>/dev/null \
  || warn "SQLCipher nicht installierbar – Datenbank-Verschlüsselung (DB-Crypt) steht nicht zur Verfügung"
drop_swap
"$APP_DIR/venv/bin/python" -m compileall -q "$APP_DIR/n8gateway" >/dev/null || true
fix_perms
runuser -u "$SVC_USER" -- "$APP_DIR/venv/bin/python" -c "import sys; sys.path.insert(0, '$APP_DIR'); from n8gateway.audio import gsm; gsm.GsmEncoder()" \
  || fail "libgsm konnte nicht geladen werden"
ok "Abhängigkeiten installiert, GSM-Codec geprüft"

if [[ "$MODE" == "neu" ]]; then
  echo
  ask BK_FILE "Verschlüsseltes Backup (.n8gbak) einspielen? Pfad angeben, leer = nein" ""
  if [[ -n "$BK_FILE" ]]; then
    if [[ -f "$BK_FILE" ]]; then
      rm -f "$DATA_DIR/restore.n8gbak"; as_svc tee "$DATA_DIR/restore.n8gbak" < "$BK_FILE" >/dev/null
      for try in 1 2 3; do
        ask_secret BK_PW "Superadmin-Passwort, mit dem das Backup erstellt wurde"
        if printf '%s\n' "$BK_PW" | cli restore "$DATA_DIR/restore.n8gbak"; then MODE="restored"; break; fi
      done
      rm -f "$DATA_DIR/restore.n8gbak"; unset BK_PW
      [[ "$MODE" == "restored" ]] && ok "Backup eingespielt – alle Einstellungen, Benutzer und Daten übernommen" || warn "Backup nicht eingespielt – weiter mit Neueinrichtung"
    else
      warn "Datei nicht gefunden – weiter mit Neueinrichtung"
    fi
  fi
fi

if [[ "$MODE" == "neu" ]]; then
# ---------------------------------------------------------------- 6 Grundeinstellungen + Superadmin
step 6 "Webinterface und Superadmin"
FREE=80; while ss -ltn "( sport = :$FREE )" 2>/dev/null | grep -q LISTEN; do [[ $FREE == 80 ]] && FREE=8080 || FREE=$((FREE+1)); done
[[ $FREE -ne 80 ]] && warn "Port 80 ist belegt (z. B. lighttpd/nginx von DietPi) – Vorschlag: $FREE"
if [[ -n "${N8G_PORT:-}" ]] && ! ss -ltn "( sport = :$N8G_PORT )" 2>/dev/null | grep -q LISTEN; then FREE=$N8G_PORT; fi
ask WEB_PORT "Web-Port für das Webinterface" "$FREE"
if (( WEB_PORT < 1024 )) && ss -ltn "( sport = :$WEB_PORT )" 2>/dev/null | grep -q LISTEN; then
  warn "Port $WEB_PORT ist bereits belegt – nehme $FREE"; WEB_PORT=$FREE
fi
(( WEB_PORT < 1024 )) && info "Port $WEB_PORT < 1024: der Dienst erhält dafür nur das Recht CAP_NET_BIND_SERVICE (kein root)"
ask TITLE "Name des Gateways (Titel im Webinterface)" "${N8G_TITLE:-N8 Gateway}"
setcfg general web_port "$WEB_PORT"; setcfg general title "$TITLE"; setcfg general server_name "$(hostname -f 2>/dev/null || hostname)"
setcfg general setup_done false
[[ -n "$BOARD" ]] && setcfg radio board "$BOARD"
apply_preset "${N8G_PRESET:-}"
# Neuinstallation: PTT, Squelch, SA818-UART und Status-LEDs für die Platine vorbelegen (Orange Pi Zero = VoltNode-Belegung)
if [[ "$MODE" == "neu" && -z "${N8G_PRESET:-}" && ( "$BOARD" == "opi-zero" || "$BOARD" == "rpi" ) ]]; then
  cli board-preset "$BOARD" >/dev/null && ok "Pinbelegung für $BOARD vorbelegt (PTT, Squelch, SA818, Status-LEDs) – änderbar unter ⚙️ Admin" || true
fi
echo
info "${B}Adminportal${R}: Standard-Login ist ${B}n8schicht / n8schicht${R} (Superadmin) – beim ersten Login muss es geändert werden."
if ask_yn "Jetzt schon ein eigenes Passwort für n8schicht setzen?" n; then
  while true; do
    ask_secret P1 "Neues Passwort (min. 8 Zeichen)"; ask_secret P2 "Passwort wiederholen"
    [[ "$P1" == "$P2" && ${#P1} -ge 8 ]] && break; warn "Passwörter ungleich oder zu kurz."
  done
  printf '%s\n' "$P1" | cli admin n8schicht >/dev/null && ok "Passwort für n8schicht gesetzt"
  unset P1 P2
else
  cli users >/dev/null; ok "Standard-Login n8schicht / n8schicht aktiv – das Webinterface verlangt die Änderung"
fi

# ---------------------------------------------------------------- 7 DB-Crypt
step 7 "Datenbank verschlüsseln (N8 DB-Crypt, optional)"
echo "    In der Datenbank liegen FRN-Zugang, Benutzer und Schlüssel. Mit DB-Crypt wird sie mit SQLCipher verschlüsselt."
echo "    Der Schlüssel entsteht aus einem ${B}Salt${R} – ${Y}ohne Salt keine Wiederherstellung${R} (z. B. nach Verlust der SD-Karte)."
echo "    Geht auch später im Webinterface: System → 🔐 DB-Crypt."
if cli db-status 2>/dev/null | grep -q '"available": true' && ask_yn "Jetzt verschlüsseln?" n; then
  SALT=$(cli db-salt)
  echo
  echo "    Dein Salt:   ${B}${Y}${SALT}${R}"
  echo "    ${B}Jetzt aufschreiben bzw. im Passwortsafe speichern!${R} Er wird nirgends gespeichert."
  echo
  while true; do
    ask_secret S2 "Salt zur Bestätigung eingeben (eigener Salt ab 16 Zeichen geht auch)"
    [[ -n "$S2" ]] && break
  done
  if N8G_DBSALT="$S2" cli db-encrypt; then ok "Datenbank verschlüsselt"
  else warn "Verschlüsselung fehlgeschlagen – später im Webinterface erneut"; fi
  unset SALT S2
else
  info "unverschlüsselt – das Webinterface erinnert daran (System → 🔐 DB-Crypt)"
fi
else
  step 6 "Einstellungen bleiben erhalten"; ok "$([[ "$MODE" == restored ]] && echo "aus dem Backup übernommen" || echo "Update-Modus")"
  step 7 "–"
fi

# ---------------------------------------------------------------- 8 Dienst
step 8 "Dienst, sudo und Keep-Alive"
if [[ ! -d /run/systemd/system ]]; then
  fix_perms
  warn "Kein systemd gefunden (Container?). Start von Hand:"
  echo "       runuser -u $SVC_USER -- env N8G_DB=$DB $APP_DIR/venv/bin/python -m n8gateway"
  exit 0
fi
OLD=$(systemctl list-units --type=service --all --no-legend 2>/dev/null | awk '{print $1}' | grep -Ei '^(svxlink|remotetrx)\.service$' || true)
if [[ -n "$OLD" && "$MODE" != "update" ]]; then
  warn "Gefundene Dienste, die dasselbe Funkgerät bzw. denselben FRN-Zugang nutzen könnten:"
  echo "$OLD" | sed 's/^/       • /'
  if ask_yn "Diese Dienste stoppen und deaktivieren? (später mit systemctl enable --now wieder einschaltbar)" j; then
    mkdir -p /var/lib/n8gateway
    for s in $OLD; do
      systemctl disable --now "$s" >/dev/null 2>&1 && ok "$s gestoppt und deaktiviert" && echo "$s" >> /var/lib/n8gateway/disabled-services
    done
    sort -u -o /var/lib/n8gateway/disabled-services /var/lib/n8gateway/disabled-services
  fi
fi
cp "$SRC_DIR/systemd/n8gateway.service" "$SRC_DIR/systemd/n8gateway-update.path" \
   "$SRC_DIR/systemd/n8gateway-update.service" /etc/systemd/system/
REBOOT=true
if [[ -f "$DATA_DIR/system.json" ]]; then grep -q '"reboot": false' "$DATA_DIR/system.json" && REBOOT=false
elif ! ask_yn "Neustart des Geräts (Reboot) über das Webinterface erlauben?" j; then REBOOT=false; fi
systemctl daemon-reload
setup_sudo "$REBOOT"
fix_perms
systemctl enable n8gateway >/dev/null 2>&1
systemctl enable --now n8gateway-update.path >/dev/null 2>&1 && ok "„Update jetzt“ aus dem Adminportal eingerichtet"
[[ -x "$APP_DIR/scripts/n8-admin.sh" ]] && "$APP_DIR/scripts/n8-admin.sh" setup-keepalive || warn "Keep-Alive nicht eingerichtet"
info "Berechtigungen und sudo prüfen …"; repair_perms || warn "Berechtigungen: siehe oben – Prüfung später: sudo $APP_DIR/install.sh --check-perms"
if [[ "$MODE" == "update" && -n "$PROG_BEFORE" && "$PROG_BEFORE" == "$(prog_sum)" ]] && systemctl is-active -q n8gateway; then
  ok "Programm unverändert – n8gateway läuft weiter (kein Neustart, FRN bleibt verbunden)"
else
  systemctl restart n8gateway
fi
PORT=$(cli show general | grep -oP '"web_port": \K[0-9]+' || echo 80)
# Echte Prüfung: antwortet die Weboberfläche (nicht nur „Port offen“)?
web_ok() { curl -fsS -m 3 -o /dev/null "http://127.0.0.1:$PORT/api/info" 2>/dev/null; }
WEB_OK=0; WAIT=60
(( AUTO )) && WAIT=240      # erster Start auf kleinen Platinen (Orange Pi Zero): Python braucht dort deutlich länger
# Update (1.7.3): auch hier 240 s – auf dem Orange Pi Zero reichten 60 s nicht, das Update 1.6.3 → 1.7.1 wurde
# zurückgenommen, obwohl die neue Version startete. Schläft der Dienst endgültig (failed), nicht weiter warten.
[[ "${N8G_UPDATE:-0}" == "1" || "$MODE" == "update" ]] && WAIT=240
for i in $(seq 1 $WAIT); do
  web_ok && { WEB_OK=1; break; }
  (( i > 15 )) && systemctl is-failed -q n8gateway 2>/dev/null && break
  (( i % 30 == 0 )) && info "Warte auf die Weboberfläche … (${i} s von ${WAIT} s)"
  sleep 1
done
if (( WEB_OK )); then
  ok "Dienst n8gateway läuft – Webinterface antwortet auf Port $PORT"
else
  warn "Webinterface antwortet nicht auf Port $PORT – Dienststatus und Log:"
  systemctl status n8gateway --no-pager -l 2>/dev/null | head -15 || true
  journalctl -u n8gateway -n 40 --no-pager -o cat
  info "Ausführliche Prüfung: sudo $APP_DIR/install.sh --diagnose"
  # Beim Update meldet der Installer das an update.sh – das stellt dann die vorige Version wieder her
  [[ "${N8G_UPDATE:-0}" == "1" ]] && exit 3
  # Unbeaufsichtigt: Rückgabe 4 – die Ersteinrichtung meldet das und versucht es beim nächsten Start erneut
  if (( AUTO )); then (( REBOOT_NEEDED && FIRSTBOOT )) && { mkdir -p /var/lib/n8gateway; touch /var/lib/n8gateway/reboot.request; }; exit 4; fi
fi
IP=$(net_ip)
URL="http://${IP:-<ip>}$([[ "$PORT" == 80 ]] || echo ":$PORT")/"

echo
echo "${G}${B}  ✔ N8 Gateway ${APP_VERSION} ist installiert.${R}"
echo
if [[ "$MODE" == "neu" ]]; then
  echo "    ${B}Weiter im Webinterface:${R}  ${B}${C}${URL}${R}"
  echo "    Anmelden mit n8schicht / n8schicht → der Einrichtungsassistent führt durch"
  echo "    Funkmodul (SA818 70 cm / 2 m, PMR/Freenet), FRN-Zugang, PTT/Squelch und Display."
  echo
  echo "    ${Y}${B}⚠  Niemals ohne Antenne senden!${R}${Y}  Erst Antenne bzw. Dummy-Load anschließen, dann einschalten.${R}"
else
  echo "    Webinterface: ${B}${URL}${R}"
fi
echo
echo "    Updates:     stündlich geprüft, Installation per Knopf im Adminportal (sonst: sudo $APP_DIR/update.sh)"
echo "    Logs:        journalctl -u n8gateway -f"
echo "    Hilfe:       sudo $APP_DIR/install.sh --diagnose"
echo "    Doku:        https://github.com/dhartmann1979/N8-Gateway"
if (( REBOOT_NEEDED )); then
  echo
  warn "UART/I2C/SPI, der analoge Ton bzw. der WLAN-Treiber wurden eingerichtet – damit das wirkt, ist ein ${B}Neustart${R} nötig."
  if (( FIRSTBOOT )); then
    mkdir -p /var/lib/n8gateway; touch /var/lib/n8gateway/reboot.request   # Ersteinrichtung startet selbst neu, wenn DietPi fertig ist
  elif (( AUTO )) && [[ "${N8G_UPDATE:-0}" != "1" && "${N8G_NO_REBOOT:-0}" != "1" ]]; then
    # autonom: Webinterface antwortet schon – nach dem Neustart kommt es mit UART/I2C/SPI und Ton von selbst wieder
    echo "    ${B}Neustart in 15 s${R} ${D}(Strg+C bricht ab – dann später: sudo reboot)${R}"
    sleep 15 && reboot
  elif (( ! AUTO )) && [[ "${N8G_UPDATE:-0}" != "1" ]] && ask_yn "Jetzt neu starten?" j; then reboot; fi
fi
echo
