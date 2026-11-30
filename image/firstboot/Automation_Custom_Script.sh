#!/bin/bash
# =============================================================================
#  N8 Gateway – Ersteinrichtung beim ersten Start eines Images vom N8 Gateway Image-Builder
#
#  DietPi führt dieses Skript genau einmal als root aus – am Ende seiner eigenen,
#  unbeaufsichtigten Ersteinrichtung (AUTO_SETUP_AUTOMATED=1, AUTO_SETUP_CUSTOM_SCRIPT_EXEC=0).
#  Dann steht das Netz bereits (LAN oder WLAN aus dietpi.txt / dietpi-wifi.txt).
#
#  Ablauf: Git holen → N8-Gateway-Quelle klonen → install.sh --auto (Shell-Teil des Installers,
#  ohne Rückfragen) → bei Bedarf Neustart. Alles Weitere passiert im Webinterface
#  (Anmelden mit n8schicht / n8schicht, danach führt der Einrichtungsassistent).
#
#  Protokoll: /var/lib/n8gateway/firstboot.log  (DietPi hält /var/log im RAM)
#  Erneut von Hand ausführen:  sudo bash /boot/Automation_Custom_Script.sh
# =============================================================================
# >>> N8-CONFIG (Vorgaben – der Image-Builder ersetzt diesen Block)
N8G_REPO='https://github.com/dhartmann1979/N8-Gateway.git'
N8G_BRANCH='main'
N8G_BOARD=''
N8G_TITLE='N8 Gateway'
N8G_PORT='80'
N8G_PRESET=''
N8G_HOLD=''
N8G_BUILDER=''
# <<< N8-CONFIG

STATE=/var/lib/n8gateway
LOG=$STATE/firstboot.log
SRC=/opt/n8gateway-src
mkdir -p "$STATE"
exec > >(tee -a "$LOG") 2>&1
echo "=== N8 Gateway Ersteinrichtung $(date '+%d.%m.%Y %H:%M:%S') – Platine ${N8G_BOARD:-?}, Builder ${N8G_BUILDER:-?} ==="

status() {  # status ok|fehler "Text" – für die Anmeldemeldung und das Webinterface
  printf '{"ok": %s, "time": %s, "message": "%s"}\n' "$([[ $1 == ok ]] && echo true || echo false)" "$(date +%s)" "${2//\"/\'}" > "$STATE/firstboot.json"
  cat > /etc/motd <<MOTD

  N8 Gateway – Ersteinrichtung: $2
  Protokoll: $LOG
$([[ $1 == ok ]] && echo "  Weiter im Browser: http://$(hostname).local/ bzw. http://$(hostname -I 2>/dev/null | awk '{print $1}')/" || echo "  Erneut starten:   sudo bash /boot/Automation_Custom_Script.sh")

MOTD
}
retry() {   # retry N BEFEHL … – Netz- und Paketfehler gleich nach dem ersten Start sind häufig
  local n=$1 i; shift
  for ((i = 1; i <= n; i++)); do "$@" && return 0; echo "  … Versuch $i/$n fehlgeschlagen, neuer Versuch in $((i * 10)) s"; sleep $((i * 10)); done
  return 1
}

# 1) Pakete, die DietPi vom Board-Ersatz nicht wissen soll: z. B. NanoPi-NEO-U-Boot beim Orange Pi Zero
#    festhalten, damit ein Update nicht den falschen Bootloader zurückschreibt.
for p in $N8G_HOLD; do
  dpkg-query -W "$p" >/dev/null 2>&1 && apt-mark hold "$p" && echo "› $p festgehalten (passender U-Boot wurde vom Image-Builder geschrieben)"
done

# 2) Netz abwarten
for i in $(seq 1 60); do
  getent hosts github.com >/dev/null 2>&1 && break
  [[ $i == 1 ]] && echo "› warte auf Netzwerk/DNS …"
  sleep 5
done

# 3) Git und Quelle
export DEBIAN_FRONTEND=noninteractive
if ! command -v git >/dev/null; then
  retry 3 apt-get update -qq
  retry 3 apt-get install -y -qq git ca-certificates curl || { status fehler "git ließ sich nicht installieren (kein Internet?)"; exit 1; }
fi
if [[ -d $SRC/.git ]]; then
  retry 3 git -C "$SRC" pull --ff-only -q || true
else
  rm -rf "$SRC"
  retry 5 git clone -q -b "$N8G_BRANCH" "$N8G_REPO" "$SRC" || { status fehler "Quelle $N8G_REPO ließ sich nicht laden"; exit 1; }
fi
echo "› Quelle: $N8G_REPO ($N8G_BRANCH) @ $(git -C "$SRC" rev-parse --short HEAD)"

# 4) Installer ohne Rückfragen (Shell-Teil: Pakete, UART/I2C/SPI, WLAN-Treiber, Dienst)
cd "$SRC" || exit 1
if N8G_AUTO=1 N8G_TITLE="$N8G_TITLE" N8G_PORT="$N8G_PORT" N8G_PRESET="$N8G_PRESET" bash ./install.sh --auto </dev/null; then
  status ok "fertig – N8 Gateway läuft"
else
  status fehler "install.sh meldete einen Fehler (Rückgabe $?)"
  exit 1
fi

# 5) Neustart, wenn Overlays bzw. WLAN-Treiber neu sind – erst nachdem DietPi seine Ersteinrichtung beendet hat
if [[ -f $STATE/reboot.request ]]; then
  rm -f "$STATE/reboot.request"
  echo "› Neustart in 2 Minuten (UART/I2C/SPI bzw. WLAN-Treiber werden aktiv)"
  systemd-run --quiet --on-active=120 --unit=n8gateway-firstboot-reboot /bin/systemctl reboot 2>/dev/null \
    || (sleep 120; reboot) >/dev/null 2>&1 &
fi
echo "=== Ersteinrichtung beendet $(date '+%d.%m.%Y %H:%M:%S') ==="
exit 0
