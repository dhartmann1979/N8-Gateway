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
#  Schlägt etwas fehl (z. B. kein Internet), richtet das Skript den Dienst n8gateway-firstboot ein: er wiederholt die
#  Ersteinrichtung bei jedem Start (höchstens 5-mal) und entfernt sich nach Erfolg selbst.
#
#  Protokoll: /var/lib/n8gateway/firstboot.log  (DietPi hält /var/log im RAM)
#  Erneut von Hand ausführen:  sudo bash /boot/Automation_Custom_Script.sh
#  Prüfen:  systemctl status n8gateway · journalctl -u n8gateway -n 50 · sudo /opt/n8gateway/install.sh --diagnose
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

umask 022     # Quelle und Programm gehören root und sind nur für root beschreibbar (Rechteprüfung des Installers)
STATE=/var/lib/n8gateway
LOG=$STATE/firstboot.log
SRC=/opt/n8gateway-src
mkdir -p "$STATE"
exec > >(tee -a "$LOG") 2>&1
echo "=== N8 Gateway Ersteinrichtung $(date '+%d.%m.%Y %H:%M:%S') – Platine ${N8G_BOARD:-?}, Builder ${N8G_BUILDER:-?} ==="

UNIT=/etc/systemd/system/n8gateway-firstboot.service
TRIES_MAX=5
web_url() {  # Adresse des Webinterfaces (Port aus der Datenbank, sonst N8G_PORT)
  local ip port
  ip=$(hostname -I 2>/dev/null | tr ' ' '\n' | grep -E '^[0-9]+\.' | grep -v '^127\.' | head -1)
  port=$(cd /opt/n8gateway 2>/dev/null && runuser -u n8gateway -- env N8G_DB=/opt/n8gateway/data/gateway.db \
         /opt/n8gateway/venv/bin/python -m n8gateway.cli show general 2>/dev/null | grep -oP '"web_port": \K[0-9]+')
  port=${port:-$N8G_PORT}
  echo "http://${ip:-$(hostname).local}$([[ $port == 80 ]] || echo ":$port")/"
}
status() {  # status ok|fehler "Text" – für die Anmeldemeldung und das Webinterface
  printf '{"ok": %s, "time": %s, "message": "%s"}\n' "$([[ $1 == ok ]] && echo true || echo false)" "$(date +%s)" "${2//\"/\'}" > "$STATE/firstboot.json"
  if [[ $1 == ok ]]; then
    cat > /etc/motd <<MOTD

  N8 Gateway – Ersteinrichtung: $2
  Weiter im Browser: $(web_url)  (Anmelden: n8schicht / n8schicht)
  Prüfen: systemctl status n8gateway · journalctl -u n8gateway -n 50

MOTD
  else
    cat > /etc/motd <<MOTD

  N8 Gateway – Ersteinrichtung FEHLGESCHLAGEN: $2
  Protokoll:        less $LOG
  Dienst prüfen:    systemctl status n8gateway · journalctl -u n8gateway -n 50
  Erneut starten:   sudo bash /boot/Automation_Custom_Script.sh
  $( [[ -f $UNIT ]] && echo "Automatisch:      wird beim nächsten Start erneut versucht (Versuch $(cat "$STATE/firstboot.tries" 2>/dev/null || echo 1)/$TRIES_MAX)")

MOTD
  fi
}
retry_later() {  # Ersteinrichtung beim nächsten Start wiederholen (Dienst n8gateway-firstboot), höchstens TRIES_MAX-mal
  local n; n=$(( $(cat "$STATE/firstboot.tries" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$STATE/firstboot.tries"
  if (( n >= TRIES_MAX )); then
    echo "› $n Versuche fehlgeschlagen – keine automatische Wiederholung mehr (von Hand: sudo bash /boot/Automation_Custom_Script.sh)"
    systemctl disable n8gateway-firstboot.service >/dev/null 2>&1; rm -f "$UNIT"; return 0
  fi
  cat > "$UNIT" <<UNITFILE
[Unit]
Description=N8 Gateway – Ersteinrichtung wiederholen (entfernt sich nach Erfolg selbst)
After=network-online.target
Wants=network-online.target
ConditionPathExists=/boot/Automation_Custom_Script.sh

[Service]
Type=oneshot
Environment=N8G_FIRSTBOOT_RETRY=1
ExecStart=/bin/bash /boot/Automation_Custom_Script.sh
TimeoutStartSec=0
StandardOutput=journal+console

[Install]
WantedBy=multi-user.target
UNITFILE
  systemctl daemon-reload >/dev/null 2>&1; systemctl enable n8gateway-firstboot.service >/dev/null 2>&1
  echo "› neuer Versuch beim nächsten Start (Dienst n8gateway-firstboot, Versuch $n/$TRIES_MAX)"
}
done_ok() {  # Erfolg: Wiederholungsdienst entfernen
  rm -f "$STATE/firstboot.tries"
  [[ -f $UNIT ]] && { systemctl disable n8gateway-firstboot.service >/dev/null 2>&1; rm -f "$UNIT"; systemctl daemon-reload >/dev/null 2>&1; }
  return 0
}
fail_exit() {  # fail_exit "Text" – Fehler melden, Wiederholung einrichten, ggf. trotzdem neu starten
  retry_later; status fehler "$1"; reboot_if_requested; exit 1
}
reboot_if_requested() {  # Neustart, wenn Overlays bzw. WLAN-Treiber neu sind – erst nachdem DietPi seine Ersteinrichtung beendet hat
  [[ -f $STATE/reboot.request ]] || return 0
  rm -f "$STATE/reboot.request"
  echo "› Neustart in 2 Minuten (UART/I2C/SPI bzw. WLAN-Treiber werden aktiv)"
  systemd-run --quiet --on-active=120 --unit=n8gateway-firstboot-reboot /bin/systemctl reboot 2>/dev/null \
    || (sleep 120; reboot) >/dev/null 2>&1 &
}

# Vom Wiederholungsdienst gestartet, aber schon erledigt (z. B. von Hand): nur aufräumen
if [[ -n ${N8G_FIRSTBOOT_RETRY:-} ]] && grep -q '"ok": true' "$STATE/firstboot.json" 2>/dev/null; then done_ok; exit 0; fi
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
  retry 3 apt-get install -y -qq git ca-certificates curl || fail_exit "git ließ sich nicht installieren (kein Internet?)"
fi
if [[ -d $SRC/.git ]]; then
  retry 3 git -C "$SRC" pull --ff-only -q || true
else
  rm -rf "$SRC"
  retry 5 git clone -q -b "$N8G_BRANCH" "$N8G_REPO" "$SRC" || fail_exit "Quelle $N8G_REPO ließ sich nicht laden (kein Internet?)"
fi
echo "› Quelle: $N8G_REPO ($N8G_BRANCH) @ $(git -C "$SRC" rev-parse --short HEAD)"

# 4) Installer ohne Rückfragen (Shell-Teil: Pakete, UART/I2C/SPI, WLAN-Treiber, Dienst)
cd "$SRC" || fail_exit "Quellordner $SRC fehlt"
N8G_AUTO=1 N8G_TITLE="$N8G_TITLE" N8G_PORT="$N8G_PORT" N8G_PRESET="$N8G_PRESET" bash ./install.sh --auto </dev/null
rc=$?
case $rc in
  0) done_ok; status ok "fertig – N8 Gateway läuft" ;;
  4) fail_exit "Dienst n8gateway ist installiert, aber das Webinterface antwortet nicht – siehe journalctl -u n8gateway" ;;
  *) fail_exit "install.sh brach ab (Rückgabe $rc) – Ursache steht im Protokoll kurz vor dem Ende" ;;
esac

# 5) Neustart, wenn Overlays bzw. WLAN-Treiber neu sind
reboot_if_requested
echo "=== Ersteinrichtung beendet $(date '+%d.%m.%Y %H:%M:%S') ==="
exit 0
