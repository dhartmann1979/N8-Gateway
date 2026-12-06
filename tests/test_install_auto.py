"""install.sh: unbeaufsichtigter Modus (--auto / N8G_AUTO) für Images vom N8 Image-Builder,
Overlay-Auswahl (Zero 2/3, Tinker Board) und die VoltNode-Vorgabe.

Die Funktionen werden aus install.sh herausgelöst und mit Stubs in der Bash ausgeführt – ohne root."""
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
INST = (ROOT / "install.sh").read_text(encoding="utf-8")


def func(name: str) -> str:
    m = re.search(rf"^{re.escape(name)}\(\) \{{.*?^\}}\n", INST, re.S | re.M)
    assert m, f"Funktion {name} fehlt in install.sh"
    return m.group(0)


def bash(script: str, tmp: pathlib.Path) -> str:
    pre = 'B=""; D=""; R=""; C=""; G=""; Y=""; E=""; M=""\nok(){ echo "OK $*"; }\nwarn(){ echo "WARN $*"; }\ninfo(){ :; }\n'
    r = subprocess.run(["bash", "-c", pre + script], capture_output=True, text=True, cwd=tmp, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def test_auto_modus_beantwortet_alle_fragen(tmp_path):
    fs = "".join(func(n) for n in ["auto_answer", "ask", "ask_secret", "ask_yn", "ask_choice"])
    out = bash(fs + """
AUTO=1
ask TITLE "Titel" "N8 Gateway"; echo "T=$TITLE"
ask_secret PW "Passwort"; echo "PW=[$PW]"
ask_yn "Frage ja" j && echo JA
ask_yn "Frage nein" n || echo NEIN
ask_choice CH "Auswahl" 2 a b c; echo "CH=$CH"
""", tmp_path)
    assert "T=N8 Gateway" in out and "PW=[]" in out and "JA" in out and "NEIN" in out and "CH=2" in out
    assert "(automatisch)" in out


def test_auto_schalter_und_umgebung():
    assert re.search(r'^AUTO="\$\{N8G_AUTO:-1\}"', INST, re.M)
    # Titel, Port und Vorgabe kommen aus der Umgebung des Ersteinrichtungs-Skripts
    for v in ("N8G_TITLE", "N8G_PORT", "N8G_PRESET"):
        assert v in INST
    # Neustart wird im Auto-Modus nur angefordert (das Skript startet nach DietPis Einrichtung neu)
    assert "reboot.request" in INST


def test_pick_overlay_nimmt_vorhandenes(tmp_path):
    d = tmp_path / "overlay"
    d.mkdir()
    (d / "sun50i-h616-i2c3.dtbo").write_bytes(b"")
    (d / "sun50i-h616-spidev1_0.dtbo").write_bytes(b"")
    out = bash(func("pick_overlay") + f"""
overlay_dir() {{ echo "{d}"; }}
echo "A=$(pick_overlay sun50i-h616 i2c3-ph i2c3)"
echo "B=$(pick_overlay sun50i-h616 spidev1_1 spi1-cs1-spidev spidev1_0 spi-spidev)"
echo "C=$(pick_overlay sun50i-h616 uart5)"
""", tmp_path)
    assert "A=i2c3" in out and "B=spidev1_0" in out and "C=uart5" in out


def test_hw_env_overlays_ergaenzt_dietpienv(tmp_path):
    boot = tmp_path / "boot"
    boot.mkdir()
    env = boot / "dietpiEnv.txt"
    env.write_text("rootdev=UUID=1\noverlay_prefix=sun8i-h3\noverlays=usbhost1 usbhost2\n")
    f = (func("cfg_line") + func("hw_env_overlays")).replace("/boot/", f"{boot}/").replace("/etc/modules", f"{tmp_path}/modules")
    out = bash(f + """
modprobe(){ :; }
REBOOT_NEEDED=0
hw_env_overlays sun8i-h3 "uart1 i2c0 spi-spidev" "param_spidev_spi_bus=1"
echo "R=$REBOOT_NEEDED ENV=$HW_ENV"
REBOOT_NEEDED=0
hw_env_overlays sun8i-h3 "uart1 i2c0 spi-spidev" "param_spidev_spi_bus=1"
echo "R2=$REBOOT_NEEDED"
""", tmp_path)
    t = env.read_text()
    assert "overlays=usbhost1 usbhost2 uart1 i2c0 spi-spidev\n" in t
    assert "overlay_prefix=sun8i-h3\n" in t and t.count("overlay_prefix=") == 1
    assert "param_spidev_spi_bus=1" in t
    assert "R=1" in out and "R2=0" in out, "zweiter Lauf ändert nichts mehr"
    assert (boot / "dietpiEnv.txt.n8g-orig").exists()


def test_tinker_und_zero3_erkannt():
    det = func("detect_board")
    assert "*tinker*|*rk3288*) BOARD=tinker" in det
    assert "h616" in det and "h618" in det
    assert "hw_env_overlays rockchip \"uart1 i2c1 spi2 spidev2\"" in func("hw_rockchip")
    sun = func("hw_sunxi")
    assert "overlay_path=allwinner" in sun and "pick_overlay sun50i-h616 uart5" in sun


def test_voltnode_vorgabe(tmp_path):
    out = bash(func("apply_preset") + """
setcfg(){ echo "SET $1.$2=$3"; }
apply_preset voltnode
apply_preset ""
apply_preset gibtsnicht
""", tmp_path)
    for line in ["SET radio.board=opi-zero", "SET sa818.port=/dev/ttyS1", "SET radio.ptt_mode=gpio", "SET radio.gpio_ptt_line=7",
                 "SET radio.gpio_ptt_invert=false", "SET radio.cos_mode=gpio", "SET radio.gpio_cos_line=10",
                 "SET radio.audio_in=plughw:CARD=Codec,DEV=0"]:
        assert line in out, line
    assert "WARN Unbekannte Vorgabe" in out


def test_ersteinrichtungsskript_passt_zum_installer():
    s = (ROOT / "image" / "firstboot" / "Automation_Custom_Script.sh").read_text(encoding="utf-8")
    assert "bash ./install.sh --auto" in s and "N8G_AUTO=1" in s
    assert "# >>> N8-CONFIG" in s and "# <<< N8-CONFIG" in s
    r = subprocess.run(["bash", "-n", str(ROOT / "image" / "firstboot" / "Automation_Custom_Script.sh")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


# ------------------------------------------------------------ 1.6.1: analoger Ton (Overlay analog-codec)
def _codec_env(tmp_path, overlays="usbhost1 usbhost2 uart1 i2c0 spi-spidev", dtbo=("sun8i-h3-analog-codec",)):
    boot = tmp_path / "boot"
    boot.mkdir()
    env = boot / "dietpiEnv.txt"
    env.write_text(f"overlay_prefix=sun8i-h3\noverlays={overlays}\nfdtfile=sun8i-h2-plus-orangepi-zero.dtb\n")
    (boot / "dietpi.txt").write_text("AUTO_SETUP_AUTOMATED=1\nCONFIG_SOUNDCARD=none\n")
    d = tmp_path / "overlay"
    d.mkdir()
    for n in dtbo:
        (d / f"{n}.dtbo").write_bytes(b"")
    f = (func("cfg_line") + func("hw_env_overlays") + func("codec_modules") + func("hw_codec")).replace("/boot/", f"{boot}/") \
        .replace("/etc/modules", f"{tmp_path}/modules")
    return env, f + (f'\noverlay_dir() {{ echo "{d}"; }}\nmodprobe(){{ :; }}\n'
                     f'modinfo(){{ case "$1" in sun4i_codec|sun8i_codec_analog) return 0;; *) return 1;; esac; }}\n'
                     f'CODEC_MODULES_CONF="{tmp_path}/mlo/n8gateway-audio.conf"\n')


def test_codec_overlay_orange_pi_zero(tmp_path):
    # Daniels Gerät: dietpiEnv.txt ohne analog-codec → aplay -l „keine Soundkarten gefunden“
    env, f = _codec_env(tmp_path)
    out = bash(f + "BOARD=opi-zero; REBOOT_NEEDED=0; hw_codec; echo R=$REBOOT_NEEDED; REBOOT_NEEDED=0; hw_codec; echo R2=$REBOOT_NEEDED", tmp_path)
    assert "overlays=usbhost1 usbhost2 uart1 i2c0 spi-spidev analog-codec\n" in env.read_text()
    assert "R=1" in out and "R2=0" in out and "Soundkarte „Codec“" in out
    # wie dietpi-config → Soundkarte h3-analogue
    assert "CONFIG_SOUNDCARD=h3-analogue\n" in (tmp_path / "boot" / "dietpi.txt").read_text()
    # Kernelmodule werden beim Start geladen – nur die, die es im Kernel gibt (sun8i_adda_pr_regmap fehlt hier)
    conf = (tmp_path / "mlo" / "n8gateway-audio.conf").read_text().splitlines()
    assert conf[1:] == ["sun4i_codec", "sun8i_codec_analog"] and conf[0].startswith("#")


def test_codec_module_auch_wenn_overlay_schon_da(tmp_path):
    # Update auf einem Gerät, auf dem dietpi-config das Overlay schon gesetzt hat: Module trotzdem eintragen
    env, f = _codec_env(tmp_path, overlays="usbhost1 usbhost2 uart1 i2c0 spi-spidev analog-codec")
    bash(f + "BOARD=opi-zero; REBOOT_NEEDED=0; hw_codec", tmp_path)
    assert (tmp_path / "mlo" / "n8gateway-audio.conf").exists()
    assert "/etc/modules-load.d/n8gateway-audio.conf" in (ROOT / "uninstall.sh").read_text()


def test_codec_laesst_gewaehlte_soundkarte(tmp_path):
    env, f = _codec_env(tmp_path)
    (tmp_path / "boot" / "dietpi.txt").write_text("CONFIG_SOUNDCARD=usb-dac\n")
    bash(f + "BOARD=opi-zero; REBOOT_NEEDED=0; hw_codec", tmp_path)
    assert "analog-codec" in env.read_text()
    assert (tmp_path / "boot" / "dietpi.txt").read_text() == "CONFIG_SOUNDCARD=usb-dac\n"


def test_symlinks_bleiben_erhalten(tmp_path):
    # DietPi: /boot/dietpiEnv.txt kann ein Link sein – sed -i würde ihn durch eine Datei ersetzen
    real = tmp_path / "real.txt"
    real.write_text("overlay_prefix=sun8i-h3\noverlays=uart1\n")
    env, f = _codec_env(tmp_path)
    env.unlink()
    env.symlink_to(real)
    bash(f + "BOARD=opi-zero; REBOOT_NEEDED=0; hw_codec", tmp_path)
    assert env.is_symlink() and "overlays=uart1 analog-codec" in real.read_text()


def test_codec_overlay_nur_wenn_im_kernel(tmp_path):
    # fehlt die .dtbo, verwirft U-Boot sonst ALLE Overlays (UART/I2C/SPI wären weg)
    env, f = _codec_env(tmp_path, dtbo=())
    bash(f + "BOARD=opi-zero; REBOOT_NEEDED=0; hw_codec", tmp_path)
    assert "analog-codec" not in env.read_text()


def test_codec_in_einrichtung_und_update():
    assert "hw_codec" in func("hw_sunxi") and "hw_codec" in func("hw_nanopi")
    # bestehende Geräte bekommen das Overlay beim Update
    assert 'case "$BOARD" in opi-zero|nanopi-neo|nanopi-neo2) hw_codec ;; esac' in INST


def test_codec_im_image_katalog():
    import json
    boards = {b["id"]: b for b in json.loads((ROOT / "image" / "boards.json").read_text())["boards"]}
    for bid in ("opi-zero", "nanopi-neo"):
        assert "analog-codec" in boards[bid]["env"]["overlays"], bid


def test_autonom_ist_standard():
    """1.10.0: install.sh läuft ohne Schalter autonom bis zum Webinterface; Rückfragen nur mit --fragen / N8G_AUTO=0."""
    assert re.search(r'^AUTO="\$\{N8G_AUTO:-1\}"', INST, re.M)
    assert "--fragen|--interaktiv|--interactive) AUTO=0" in INST
    assert "--auto) AUTO=1; FIRSTBOOT=1" in INST
    # dpkg/apt fragen nie nach
    assert "--force-confold" in INST and "DEBIAN_FRONTEND=noninteractive" in INST
    # Neustart: Image-Ersteinrichtung fordert nur an, sonst selbst nach 15 s (abschaltbar), nie beim Update
    assert "N8G_NO_REBOOT" in INST and 'sleep 15 && reboot' in INST
    assert "(( REBOOT_NEEDED && FIRSTBOOT ))" in INST


def test_autonom_wartet_auf_netz(tmp_path):
    fs = "".join(func(n) for n in ["setup_network"])
    out = bash(fs + """
AUTO=1; N8G_NET_WAIT=10; k=0
sleep(){ :; }
inet_ok(){ k=$((k+1)); [[ $k -ge 2 ]]; }
net_ip(){ echo 192.0.2.5; }
setup_network; echo "k=$k"
""", tmp_path)
    assert "Netzwerk steht" in out and "k=2" in out
    out = bash(fs + """
AUTO=1; N8G_NET_WAIT=10
sleep(){ :; }
inet_ok(){ false; }
net_ip(){ :; }
setup_network; echo FERTIG
""", tmp_path)
    assert "kein Internet nach 10 s" in out and "FERTIG" in out
