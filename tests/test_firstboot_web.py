#!/usr/bin/env python3
"""🚀 Webinterface nach dem ersten Start eines Images (1.5.0).

Fehlerbild: Image bootet, das Webinterface kommt nie online. Ursache: DietPi installiert keine „Empfohlenen“ Pakete,
also keinen C-Compiler – pip scheiterte an spidev (nur Quelltext), install.sh brach in Schritt 5 ab, der Dienst
n8gateway wurde nie angelegt. Dazu: Hänger ohne Internet an tty1, Keep-Alive-Abbruch, Wiederholung der Ersteinrichtung,
und der Hinweis auf die Werks-Zugangsdaten im Login-Fenster.

  python3 -m pytest tests/test_firstboot_web.py
"""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
INST = (ROOT / "install.sh").read_text(encoding="utf-8")
FB = (ROOT / "image" / "firstboot" / "Automation_Custom_Script.sh").read_text(encoding="utf-8")
ADMIN = (ROOT / "scripts" / "n8-admin.sh").read_text(encoding="utf-8")


def func(src: str, name: str) -> str:
    m = re.search(rf"^{re.escape(name)}\(\) \{{.*?^\}}\n", src, re.S | re.M)
    if not m:   # einzeilige Funktion
        m = re.search(rf"^{re.escape(name)}\(\) \{{.*\}}.*$", src, re.M)
    assert m, f"Funktion {name} fehlt"
    return m.group(0) + "\n"


def run(script: str, cwd: pathlib.Path, timeout: int = 20) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, cwd=cwd, timeout=timeout,
                          stdin=subprocess.DEVNULL)


# ------------------------------------------------------------ Ursache: Compiler und armhf-Pakete
def test_compiler_wird_installiert():
    step2 = INST[INST.index('step 2 "Systempakete installieren"'):INST.index('step 3 ')]
    assert re.search(r"apt-get install[^\n]*\bpython3-dev build-essential meson ninja-build\b", step2), "Build-Werkzeuge fehlen – spidev & Co. bauen sonst nicht"


def test_numpy_pillow_immer_aus_debian():
    # 1.5.1: auf JEDER Platine – numpy aus dem Quelltext wurde auf einem Gerät mit wenig RAM vom Kernel beendet (OOM)
    assert 'SYS_PY="python3-numpy python3-pil python3-cffi"' in INST
    assert '[[ "$ARCH" == armhf' not in INST
    assert 'python3 -m venv --system-site-packages "$APP_DIR/venv"' in INST
    # auch eine venv aus einem älteren Installer bekommt die Debian-Pakete
    assert "include-system-site-packages = true" in INST
    # nie aus dem Quelltext bauen
    assert "--only-binary=numpy,pillow" in INST
    # Debian Bookworm hat Pillow 9.4 – mehr verlangt das Programm nicht
    req = (ROOT / "requirements.txt").read_text()
    assert re.search(r"^pillow>=9\.4$", req, re.M) and re.search(r"^numpy>=1\.24$", req, re.M)


def test_cffi_aus_debian_und_header_vorhanden():
    # 1.5.3: armv7l + Python 3.13 – pip baute cffi und brach mit „ffi.h: Datei oder Verzeichnis nicht gefunden“ ab
    assert "python3-cffi" in INST
    apt = next(l for l in INST.splitlines() if l.startswith("apt-get install -y -qq python3 "))
    # Rückfallebene, falls pip doch etwas bauen muss: Header für libffi, OpenSSL und pkg-config
    for pkg in ("libffi-dev", "libssl-dev", "pkg-config", "python3-dev", "build-essential"):
        assert pkg in apt, pkg


def test_sqlcipher_auf_armhf_gegen_systembibliothek():
    # 1.5.3: sqlcipher3 ab 0.6 baut OpenSSL/SQLCipher per Conan – auf armhf scheitert das, DB-Crypt fehlte dann
    assert "libsqlcipher-dev" in INST
    assert '--only-binary=sqlcipher3 sqlcipher3' in INST
    assert '"sqlcipher3<0.6"' in INST
    i_bin, i_src = INST.index("--only-binary=sqlcipher3"), INST.index('"sqlcipher3<0.6"')
    assert i_bin < i_src   # erst fertiges Rad, dann erst bauen


def test_armv6_nimmt_piwheels():
    assert 'armv6l ]] && PIP_EXTRA=(--extra-index-url https://www.piwheels.org/simple)' in INST


def test_swap_nur_bei_wenig_ram(tmp_path):
    fs = func(INST, "setup_swap") + func(INST, "drop_swap")
    stub = tmp_path / "bin"
    stub.mkdir()
    for c in ("fallocate", "mkswap", "swapon", "swapoff"):
        (stub / c).write_text(f'#!/bin/bash\necho "{c} $*" >> {tmp_path}/cmd.log\n[[ {c} == fallocate ]] && : > "${{@: -1}}"\nexit 0\n')
        (stub / c).chmod(0o755)

    def go(mem: int, swap: int) -> str:
        mi = tmp_path / "meminfo"
        mi.write_text(f"MemTotal: {mem * 1024} kB\nSwapTotal: {swap * 1024} kB\n")
        (tmp_path / "cmd.log").unlink(missing_ok=True)
        script = (f'PATH="{stub}:$PATH"\ninfo(){{ echo "INFO $*"; }}\nwarn(){{ echo "WARN $*"; }}\nN8G_SWAP="{tmp_path}/s.swap"\n'
                  + fs.replace("/proc/meminfo", str(mi)) + "setup_swap\nls s.swap 2>/dev/null && echo DA\ndrop_swap\nls s.swap 2>/dev/null || echo WEG\n")
        r = run(script, tmp_path)
        return r.stdout + (tmp_path / "cmd.log").read_text() if (tmp_path / "cmd.log").exists() else r.stdout
    out = go(480, 0)
    assert "swapon" in out and "DA" in out and "swapoff" in out and "WEG" in out
    assert "swapon" not in go(4000, 0)        # genug RAM
    assert "swapon" not in go(480, 1024)      # Swap schon da (DietPi legt meist welchen an)


def test_pip_fehler_bricht_mit_klarer_meldung_ab():
    assert "pip_req || { drop_swap; fail" in INST and "Python-Pakete ließen sich nicht installieren" in INST


# ------------------------------------------------------------ kein Hänger ohne Internet
def test_setup_network_fragt_im_autobetrieb_nicht(tmp_path):
    pre = 'B=""; D=""; R=""; M=""\nok(){ echo "OK $*"; }\nwarn(){ echo "WARN $*"; }\n'
    script = pre + func(INST, "setup_network") + 'inet_ok(){ return 1; }\nnet_ok(){ return 1; }\ninfo(){ echo "INFO $*"; }\nsleep(){ :; }\nnet_ip(){ :; }\nAUTO=1; N8G_NET_WAIT=10\nsetup_network </dev/null; echo "RC=$?"\n'
    # mit einem echten Terminal (wie tty1 unter DietPi) – script(1) stellt eins bereit, falls vorhanden
    cmd = ["script", "-qec", f"bash -c {subprocess.list2cmdline([script])}", "/dev/null"] if os.path.exists("/usr/bin/script") else None
    r = run(script, tmp_path, timeout=10)
    assert "RC=0" in r.stdout and "kein Internet nach 10 s" in r.stdout, r.stdout + r.stderr     # 1.10.0: wartet, fragt nie
    if cmd:
        r = subprocess.run(["script", "-qec", "bash /dev/stdin", "/dev/null"], input=script, capture_output=True, text=True, timeout=10)
        assert "RC=0" in r.stdout, r.stdout + r.stderr


def test_auto_meldet_stummes_webinterface():
    assert "(( AUTO )) && WAIT=240" in INST
    assert re.search(r"if \(\( AUTO \)\); then .*exit 4; fi", INST)



def _wait_block() -> str:
    a = INST.index("WEB_OK=0; WAIT=60")
    return INST[a:INST.index("done", a) + 4]


def _run_wait(env_update: str, ok_after: int, failed: bool = False) -> str:
    script = ("AUTO=0; MODE=update; N=0\ninfo() { :; }; sleep() { :; }\n"
              f"web_ok() {{ N=$((N+1)); (( N >= {ok_after} )); }}\n"
              f"systemctl() {{ {'return 0' if failed else 'return 1'}; }}\n"
              + _wait_block() + "\necho \"WEB_OK=$WEB_OK N=$N\"\n")
    return subprocess.run(["bash", "-c", script], env={**os.environ, "N8G_UPDATE": env_update},
                          capture_output=True, text=True, timeout=10).stdout


def test_update_wartet_auf_langsame_platine():
    # 1.7.3: Orange Pi Zero brauchte beim Update 1.6.3 → 1.7.1 länger als 60 s – Update wurde zurückgenommen
    assert "WEB_OK=1 N=150" in _run_wait("1", 150)


def test_update_bricht_ab_wenn_dienst_failed():
    out = _run_wait("1", 10_000, failed=True)
    assert "WEB_OK=0 N=16" in out, out


# ------------------------------------------------------------ Keep-Alive brach bei Neuinstallation ab
def test_svc_own_bricht_bei_fehlender_datei_nicht_ab(tmp_path):
    script = "set -euo pipefail\nSVC_USER=root\n" + func(ADMIN, "svc_own") + f'svc_own "{tmp_path}/gibt-es-nicht.json"\necho WEITER\n'
    r = run(script, tmp_path)
    assert r.returncode == 0 and "WEITER" in r.stdout, r.stdout + r.stderr


# ------------------------------------------------------------ Dienst + App
def test_dienst_hat_zeit_fuer_kleine_platinen():
    unit = (ROOT / "systemd" / "n8gateway.service").read_text()
    assert int(re.search(r"^TimeoutStartSec=(\d+)", unit, re.M).group(1)) >= 300


def test_hardwarefehler_reisst_webinterface_nicht_mit():
    import asyncio
    from unittest import mock

    from n8gateway import app as appmod
    src = (ROOT / "n8gateway" / "app.py").read_text()
    assert "await asyncio.wait_for(bridge.start(), 120)" in src
    i = src.index("await asyncio.wait_for(bridge.start(), 120)")
    assert src.rfind("try:", 0, i) > src.rfind("async def runner", 0, i)
    # echter Lauf: bridge.start wirft – der Server startet trotzdem
    started = {}

    class FakeServer:
        def __init__(self, config):
            self.started, self.should_exit = True, False

        async def serve(self):
            started["ok"] = True

    d = tempfile.mkdtemp()

    async def boom(self):
        raise RuntimeError("SA818 weg")
    with mock.patch.object(appmod.Gateway, "start", boom), mock.patch("uvicorn.Server", FakeServer), \
            mock.patch.object(appmod.Gateway, "start_background", lambda self: None), \
            mock.patch.object(appmod.Gateway, "stop", mock.AsyncMock()), \
            mock.patch.object(sys, "argv", ["n8gateway", "--db", os.path.join(d, "g.db"), "--port", "18999"]):
        try:
            appmod.main()
        finally:
            asyncio.set_event_loop(asyncio.new_event_loop())
    assert started.get("ok")


# ------------------------------------------------------------ Ersteinrichtung: Wiederholung
def _fb_env(tmp: pathlib.Path) -> str:
    stub = tmp / "bin"
    stub.mkdir()
    (stub / "systemctl").write_text(f'#!/bin/bash\necho "$*" >> {tmp}/systemctl.log\n')
    (stub / "systemctl").chmod(0o755)
    fs = "".join(func(FB, n) for n in ("retry_later", "done_ok"))
    return f'PATH="{stub}:$PATH"\nSTATE="{tmp}"\nUNIT="{tmp}/n8gateway-firstboot.service"\nTRIES_MAX=5\n' + fs


def test_retry_dienst_wird_eingerichtet_und_entfernt(tmp_path):
    env = _fb_env(tmp_path)
    r = run(env + "retry_later\n", tmp_path)
    unit = tmp_path / "n8gateway-firstboot.service"
    assert unit.exists(), r.stdout + r.stderr
    u = unit.read_text()
    assert "ExecStart=/bin/bash /boot/Automation_Custom_Script.sh" in u and "N8G_FIRSTBOOT_RETRY=1" in u
    assert "WantedBy=multi-user.target" in u and "After=network-online.target" in u
    assert "enable n8gateway-firstboot.service" in (tmp_path / "systemctl.log").read_text()
    assert (tmp_path / "firstboot.tries").read_text().strip() == "1"
    run(env + "done_ok\n", tmp_path)
    assert not unit.exists() and not (tmp_path / "firstboot.tries").exists()
    assert "disable n8gateway-firstboot.service" in (tmp_path / "systemctl.log").read_text()


def test_retry_hoert_nach_fuenf_versuchen_auf(tmp_path):
    env = _fb_env(tmp_path)
    (tmp_path / "firstboot.tries").write_text("4\n")
    r = run(env + "retry_later\n", tmp_path)
    assert not (tmp_path / "n8gateway-firstboot.service").exists()
    assert "keine automatische Wiederholung mehr" in r.stdout


def test_firstboot_wertet_rueckgabe_aus():
    assert "bash -n" not in FB
    assert re.search(r"case \$rc in\s+0\) done_ok; status ok", FB)
    assert "4) fail_exit" in FB and "*) fail_exit" in FB
    # Diagnose-Hinweise in der Anmeldemeldung
    assert "systemctl status n8gateway" in FB and "journalctl -u n8gateway" in FB
    r = subprocess.run(["bash", "-n", str(ROOT / "image" / "firstboot" / "Automation_Custom_Script.sh")])
    assert r.returncode == 0


def test_eingebettetes_skript_ist_aktuell():
    import base64
    emb = (ROOT / "builder" / "lib" / "core" / "embedded.dart").read_text()
    part = emb[emb.index("embeddedFirstbootScript = _d("):]
    b64 = "".join(re.findall(r"'([A-Za-z0-9+/=]+)'", part))
    assert base64.b64decode(b64).decode() == FB, "builder/lib/core/embedded.dart neu erzeugen (dart run tool/embed.dart)"


# ------------------------------------------------------------ Login-Hinweis mit Werks-Zugangsdaten
def test_login_hinweis_bis_zur_passwortaenderung():
    from fastapi.testclient import TestClient

    from n8gateway.app import Gateway
    from n8gateway.db import Database
    from n8gateway.web.server import create_app
    db = Database(os.path.join(tempfile.mkdtemp(), "t.db"))
    app = create_app(Gateway(db))
    c = TestClient(app, headers={"X-N8": "1"})
    assert c.get("/api/me").json()["factory_login"] is True
    assert c.post("/api/login", json={"username": "n8schicht", "password": "n8schicht"}).status_code == 200
    me = c.get("/api/me").json()
    assert me["default_password"] is True and me["factory_login"] is False     # angemeldet: Banner statt Login-Hinweis
    r = c.patch("/api/admin/users/n8schicht", json={"password": "ganz-neu-123", "password2": "ganz-neu-123",
                                                    "current_password": "n8schicht"})
    assert r.status_code == 200, r.text
    c.post("/api/logout")
    c2 = TestClient(create_app(Gateway(db)), headers={"X-N8": "1"})          # frischer Cache wie nach 20 s
    assert c2.get("/api/me").json()["factory_login"] is False


def test_login_fenster_zeigt_benutzer_und_passwort():
    """1.7.0: Werks-Hinweis wie beim N8 Hotspot – gestrichelter Kasten, Klick trägt n8schicht/n8schicht ein."""
    js = (ROOT / "n8gateway" / "web" / "static" / "gateway.js").read_text()
    assert "S.me?.factory_login" in js and "n8-login-factory" in js and "<code>n8schicht</code>" in js
    assert "f.username.value = 'n8schicht'; f.password.value = 'n8schicht'" in js
    css = (ROOT / "n8gateway" / "web" / "static" / "gateway.css").read_text()
    assert ".n8-login-factory { display: flex;" in css and "border: 1px dashed rgba(255, 200, 80, .55)" in css


# ------------------------------------------------------------ 1.5.2: Fragen sind im Terminal sichtbar
def test_fragen_sind_sichtbar(tmp_path):
    """Früher: read -p … 2>/dev/null – die Aufforderung landete im Nichts, der Installer schien bei 3/8 zu hängen."""
    assert "2>/dev/null </dev/tty" not in INST and "read -r -p" not in INST
    fs = "".join(func(INST, n) for n in ("tty_read", "ask_yn", "ask"))
    script = ('B=""; D=""; R=""\nAUTO=0\n' + fs + 'ask_yn "UART jetzt einschalten?" j && echo ERG=JA\n'
              'ask TITLE "Name" "N8 Gateway"; echo "T=$TITLE"\n')
    # über ein echtes Terminal: Skript als Datei, Eingaben über die Tastatur des Pseudo-Terminals
    f = tmp_path / "t.sh"
    f.write_text(script)
    r = subprocess.run(["script", "-qec", f"bash {f}", "/dev/null"], input="\nFunkbude\n", capture_output=True, text=True, timeout=10)
    out = r.stdout
    assert "UART jetzt einschalten? [J/n]:" in out, out
    assert "ERG=JA" in out and "Name [N8 Gateway]:" in out and "T=Funkbude" in out, out
