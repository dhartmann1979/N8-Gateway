"""WLAN-Treiber XR819 (Orange Pi Zero): DKMS-Quelle mit N8-Fixes, n8g-wlan.sh (Erkennung, Status, Wächter), Installer.

Die Shell-Tests laufen gegen ein nachgebautes /sys und Attrappen für dmesg, modprobe, ip, ping – am System wird nichts geändert.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DRV = ROOT / "drivers" / "xradio"
SH = ROOT / "scripts" / "n8g-wlan.sh"


# ---------------------------------------------------------------- Treiberquelle
def test_driver_source_and_dkms():
    conf = (DRV / "dkms.conf").read_text()
    assert 'PACKAGE_NAME="n8-xradio"' in conf and 'BUILT_MODULE_NAME[0]="xradio_wlan"' in conf
    assert re.search(r'PACKAGE_VERSION="\d{8}\.n8\.\d+"', conf)
    assert 'DEST_MODULE_LOCATION[0]="/updates/dkms"' in conf      # hat Vorrang vor dem Armbian-Kernel-Treiber
    assert "options xradio_wlan power_save=0" in (DRV / "n8-xradio.conf").read_text()
    mk = (DRV / "Makefile").read_text()
    objs = set(re.findall(r"(\w+)\.o", mk.split("obj-")[0]))
    for o in objs:                                                 # jede Objektdatei hat ihre Quelle
        assert (DRV / f"{o}.c").exists(), o
    assert (DRV / "LICENSE").exists() and "GNU GENERAL PUBLIC LICENSE" in (DRV / "LICENSE").read_text()
    assert (DRV / "N8-PATCHES.md").exists()


def test_driver_n8_fixes_present():
    bh = (DRV / "bh.c").read_text()
    # kthread_stop() nach Fehlerende des BH-Threads war ein Use-after-free (rmmod/Neustart hängt)
    assert "get_task_struct(hw_priv->bh_thread)" in bh and "put_task_struct(thread)" in bh
    assert "#ifdef HAS_PUT_TASK_STRUCT" not in bh
    assert "XRADIO_FATAL_MARKER" in bh
    assert '#define XRADIO_FATAL_MARKER "xradio fatal:"' in (DRV / "xradio.h").read_text()
    mod = (DRV / "module.c").read_text()
    for p in ("power_save", "macaddr", "init_retries"):
        assert f"module_param_named({p}," in mod
    assert "!xradio_power_save" in (DRV / "ap.c").read_text()
    sdio = (DRV / "sdio.c").read_text()
    assert "xradio_init_retries" in sdio and "mmc_hw_reset(func->card)" in sdio
    main = (DRV / "main.c").read_text()
    assert "xradio_mac_from_serial" in main and "mac_pton(xradio_macaddr" in main
    assert "addr[0] = 0x02;" in main                               # lokal verwaltete Unicast-Adresse
    assert 'dev_err(hw_priv->pdev, "Firmware Startup Timeout!' in main
    wsm = (DRV / "wsm.c").read_text()
    assert "KERNEL_VERSION(7, 4, 0)" in wsm                        # ieee80211_sta_ps_transition_ni() ist ab 7.4 void


def test_buildtest_script():
    assert subprocess.run(["bash", "-n", str(ROOT / "tools" / "xradio-buildtest.sh")]).returncode == 0


# ---------------------------------------------------------------- n8g-wlan.sh mit Attrappen
def fake_env(tmp: Path, *, chip=True, bound=True, dmesg="", uplink=True, ping_ok=True):
    sysfs = tmp / "sys"
    (sysfs / "bus" / "sdio" / "devices").mkdir(parents=True)
    (sysfs / "class" / "net").mkdir(parents=True)
    if chip:
        d = sysfs / "bus" / "sdio" / "devices" / "mmc1:0001:1"
        d.mkdir()
        (d / "vendor").write_text("0x0020\n")
        (d / "device").write_text("0x2281\n")
    if bound:
        drv = sysfs / "bus" / "sdio" / "drivers" / "xradio_wlan"
        drv.mkdir(parents=True)
        (sysfs / "module" / "xradio_wlan" / "parameters").mkdir(parents=True)
        (sysfs / "module" / "xradio_wlan" / "parameters" / "power_save").write_text("N\n")
        (sysfs / "module" / "xradio_wlan" / "version").write_text("n8-1\n")
        w = sysfs / "class" / "net" / "wlan0"
        (w / "device").mkdir(parents=True)
        (w / "address").write_text("02:aa:bb:cc:dd:ee\n")
        os.symlink(drv, w / "device" / "driver")
    bin_ = tmp / "bin"
    bin_.mkdir()
    calls = tmp / "calls.log"
    (tmp / "dmesg.txt").write_text(dmesg)

    def tool(name, body):
        p = bin_ / name
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(0o755)

    tool("dmesg", f'cat "{tmp}/dmesg.txt"')
    for t in ("modprobe", "rmmod", "logger", "systemctl", "ifup", "ifdown", "depmod", "dkms", "apt-get"):
        tool(t, f'echo "{t} $*" >> "{calls}"')
    tool("modinfo", 'case "$1" in -n) echo /lib/modules/x/updates/dkms/xradio_wlan.ko ;; *) echo n8-1 ;; esac')
    tool("ip", 'echo "default via 192.168.1.1 dev wlan0 proto dhcp"' if uplink else "true")
    tool("ping", "exit 0" if ping_ok else "exit 1")
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", N8G_WLAN_TEST="1", N8G_WLAN_SYSFS=str(sysfs),
               N8G_WLAN_DT=str(tmp / "dt"), N8G_WLAN_STATE=str(tmp / "state"), N8G_WLAN_CONF=str(tmp / "n8g-wlan"),
               N8G_WLAN_FW=str(tmp / "fw"), N8G_WLAN_UNITS=str(tmp / "units"), N8G_WLAN_MODPROBE=str(tmp / "modprobe.conf"))
    return env, calls


def text(p: Path) -> str:
    return p.read_text() if p.exists() else ""


def run(env, *args):
    return subprocess.run(["bash", str(SH), *args], env=env, capture_output=True, text=True, timeout=60)


def test_syntax():
    assert subprocess.run(["bash", "-n", str(SH)]).returncode == 0


def test_detect(tmp_path):
    env, _ = fake_env(tmp_path)
    r = run(env, "detect")
    assert r.returncode == 0 and r.stdout.strip() == "xr819"
    env, _ = fake_env(tmp_path / "ohne", chip=False, bound=False)
    assert run(env, "detect").returncode == 1
    # Chip hängt (nicht am SDIO-Bus), steht aber im Device Tree
    dt = tmp_path / "ohne" / "dt" / "soc" / "mmc@1c10000" / "sdio-wifi@1"
    dt.mkdir(parents=True)
    (dt / "compatible").write_bytes(b"xradio,xr819\0")
    assert run(env, "detect").stdout.strip() == "xr819"


def test_status_json(tmp_path):
    env, _ = fake_env(tmp_path, dmesg="[  12.3] xradio_wlan mmc1:0001:1: xradio fatal: bh stopped\n")
    d = json.loads(run(env, "status", "--json").stdout)
    assert d["chip"] == "xr819" and d["driver_loaded"] is True and d["driver_origin"] == "dkms"
    assert d["interface"] == "wlan0" and d["mac"] == "02:aa:bb:cc:dd:ee" and d["uplink"] is True
    assert d["power_save"] == "N" and d["fatal_errors"] == 1
    assert d["firmware_missing"].count("xr819/") == 3
    assert re.fullmatch(r"\d{8}\.n8\.\d+", d["n8_package"])


def test_watch_reloads_on_fatal_marker_once(tmp_path):
    env, calls = fake_env(tmp_path, dmesg="xradio fatal: bh stopped, reload the driver to recover\n")
    assert run(env, "watch").returncode == 0
    log = calls.read_text()
    assert "modprobe -r xradio_wlan" in log and "modprobe xradio_wlan" in log
    assert "neu geladen" in (tmp_path / "state" / "wlan.log").read_text()
    calls.write_text("")
    run(env, "watch")                                    # derselbe Fehler zählt nur einmal
    assert "modprobe" not in text(calls)


def test_watch_ping_and_rate_limit(tmp_path):
    env, calls = fake_env(tmp_path, ping_ok=False)
    for _ in range(2):
        run(env, "watch")
    assert "modprobe" not in text(calls)           # erst nach PING_FAILS=3 Runden
    run(env, "watch")
    assert text(calls).count("modprobe xradio_wlan") == 1
    # höchstens MAX_RELOADS pro Stunde
    (tmp_path / "n8g-wlan").write_text("MAX_RELOADS=1\nPING_FAILS=1\n")
    calls.write_text("")
    run(env, "watch")
    assert "modprobe" not in text(calls)
    assert "warte" in (tmp_path / "state" / "wlan.log").read_text()


def test_watch_observe_only_and_no_chip(tmp_path):
    env, calls = fake_env(tmp_path, dmesg="xradio fatal: x\n")
    (tmp_path / "n8g-wlan").write_text("WATCH=0\n")
    run(env, "watch")
    assert "modprobe" not in text(calls) and "nur beobachten" in (tmp_path / "state" / "wlan.log").read_text()
    env, calls = fake_env(tmp_path / "rpi", chip=False, bound=False, dmesg="xradio fatal: x\n")
    assert run(env, "watch").returncode == 0 and not calls.exists()


def test_conf_is_never_executed(tmp_path):
    env, _ = fake_env(tmp_path)
    (tmp_path / "n8g-wlan").write_text(f"PING_FAILS=$(touch {tmp_path}/pwned)\nWATCH=1\n")
    run(env, "watch")
    assert not (tmp_path / "pwned").exists()


def test_setup_watch_units(tmp_path):
    env, _ = fake_env(tmp_path)
    (tmp_path / "units").mkdir()
    run(env, "setup-watch")
    svc = (tmp_path / "units" / "n8gateway-wlanwatch.service").read_text()
    assert f"ExecStart={SH.resolve()} watch" in svc
    assert "OnUnitActiveSec=1min" in (tmp_path / "units" / "n8gateway-wlanwatch.timer").read_text()


# ---------------------------------------------------------------- Installer / Deinstallation
def test_installer_integration():
    inst = (ROOT / "install.sh").read_text()
    assert "setup_wlan" in inst and "--wlan" in inst
    assert 'cp -r "$SRC_DIR/drivers"' in inst and "n8g-wlan.sh" in inst
    assert "n8gateway-wlanwatch.timer" in inst                     # Berechtigungsprüfung kennt den Wächter
    un = (ROOT / "uninstall.sh").read_text()
    assert "n8g-wlan.sh" in un and "n8gateway-wlanwatch" in un
