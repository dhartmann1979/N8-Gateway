#!/usr/bin/env python3
"""Root-Helfer (scripts/n8-admin.sh, install.sh, update.sh) folgen im Datenordner keinem Symlink des Dienstbenutzers.

Der Datenordner gehört dem Dienst. Legt der Dienst dort z. B. keepalive.log → /etc/shadow an, darf der Keep-Alive (läuft jede
Minute als root) die Zieldatei weder beschreiben noch ihre Rechte oder ihren Eigentümer ändern. Gleiches für den Absturz-Wächter.

Aufruf (als root, legt kurz den Benutzer n8symtest an):  python3 tests/test_admin_symlinks.py
"""
from __future__ import annotations

import os
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
USER = "n8symtest"
ok = True


def check(name: str, cond: bool, info: str = "") -> None:
    global ok
    print(("✓ " if cond else "✗ ") + name + (f"  ({info})" if info else ""))
    ok = ok and bool(cond)


def static_checks() -> None:
    """Ohne root: die gefährlichen Muster stehen nicht mehr in den Skripten."""
    adm = open(os.path.join(ROOT, "scripts", "n8-admin.sh"), encoding="utf-8").read()
    ins = open(os.path.join(ROOT, "install.sh"), encoding="utf-8").read()
    upd = open(os.path.join(ROOT, "update.sh"), encoding="utf-8").read()
    check("n8-admin.sh: kein chown ohne -h im Datenordner",
          not re.search(r'chown (?!-h|-R -P -h)[^\n]*\$STATE_DIR', adm))
    check("n8-admin.sh: Keep-Alive schreibt nicht direkt mit >/>> in den Datenordner",
          not re.search(r'>>? *"\$STATE_DIR/(keepalive|crash|update)', adm))
    check("n8-admin.sh: Zustand des Keep-Alive liegt nicht im Datenordner", 'local st="$KA_ST"' in adm)
    check("install.sh: chmod im Datenordner nur als Dienstbenutzer",
          not re.search(r'(?<!as_svc )chmod [0-9]+ "\$DATA_DIR/(update\.log|\.dbkey|system\.json)"', ins))
    check("update.sh: Log über den Dienstbenutzer", 'exec > >(as_svc tee "$LOG")' in upd and '> "$DATA/update.result"' not in upd)


def snap(p: str) -> tuple:
    st = os.lstat(p)
    data = open(p, "rb").read() if stat.S_ISREG(st.st_mode) else sorted(os.listdir(p))
    return st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode), data


def live_checks() -> None:
    if subprocess.run(["id", USER], capture_output=True).returncode != 0:
        subprocess.run(["useradd", "-r", "-M", "-s", "/usr/sbin/nologin", USER], check=True)
    pw = pwd.getpwnam(USER)
    base = tempfile.mkdtemp()
    os.chmod(base, 0o755)
    try:
        app, data, victim = os.path.join(base, "app"), os.path.join(base, "app", "data"), os.path.join(base, "victim")
        os.makedirs(os.path.join(app, "scripts")); os.makedirs(data); os.makedirs(victim)
        shutil.copy(os.path.join(ROOT, "scripts", "n8-admin.sh"), os.path.join(app, "scripts", "n8-admin.sh"))
        with open(os.path.join(app, "scripts", "n8-admin.conf"), "w") as f:
            f.write(f'N8_ID=n8symtest\nN8_NAME="Symlink-Test"\nN8_MAIN_UNIT=n8symtest.service\nAPP={app}\nSVC_USER={USER}\n'
                    f'KA_PRIV={base}/priv\nN8_KA_NET_HOSTS="127.0.0.1:1"\n'
                    f'n8_layout() {{ STATE_DIR="{data}"; N8_DATA_DIRS=("{data}"); N8_KA_CHECKS=(); N8_KA_NET_UNITS=(); }}\n')
        os.chmod(os.path.join(app, "scripts", "n8-admin.sh"), 0o755)
        # Opfer: root-eigene Dateien außerhalb des Datenordners
        secret = os.path.join(victim, "shadow"); vdir = os.path.join(victim, "etc")
        with open(secret, "w") as f:
            f.write("root:$6$geheim:20000:0:99999:7:::\n")
        os.chmod(secret, 0o600); os.makedirs(vdir); os.chmod(vdir, 0o755)
        before = {p: snap(p) for p in (secret, vdir)}
        os.chown(data, pw.pw_uid, pw.pw_gid); os.chmod(data, 0o750)
        # der „kompromittierte“ Dienst legt Links an
        for name, target in (("keepalive.log", secret), ("keepalive.json", secret), ("keepalive.hold", vdir),
                             ("keepalive.state", secret), ("crashes.jsonl", secret), ("crash", vdir), ("keepalive.conf", secret)):
            os.symlink(target, os.path.join(data, name))
            os.lchown(os.path.join(data, name), pw.pw_uid, pw.pw_gid)
        sh = os.path.join(app, "scripts", "n8-admin.sh")
        r1 = subprocess.run([sh, "keepalive"], capture_output=True, text=True, timeout=120)
        env = dict(os.environ, SERVICE_RESULT="exit-code", EXIT_CODE="exited", EXIT_STATUS="1")
        r2 = subprocess.run([sh, "crash-hook", "n8symtest.service"], capture_output=True, text=True, timeout=120, env=env)
        r3 = subprocess.run([sh, "crashes-clear"], capture_output=True, text=True, timeout=60)
        check("Keep-Alive läuft trotz Links durch", r1.returncode == 0, (r1.stdout + r1.stderr)[-300:])
        check("crash-hook und crashes-clear laufen durch", r2.returncode == 0 and r3.returncode == 0, (r2.stderr + r3.stderr)[-300:])
        after = {p: snap(p) for p in (secret, vdir)}
        check("Opferdatei unverändert (Inhalt, Rechte, Eigentümer)", after[secret] == before[secret], f"{before[secret][:3]} → {after[secret][:3]}")
        check("Opferordner unverändert", after[vdir] == before[vdir], f"{before[vdir]} → {after[vdir]}")
        check("Zustand des Keep-Alive liegt bei root", os.path.exists(os.path.join(base, "priv", "keepalive.state"))
              and os.stat(os.path.join(base, "priv")).st_uid == 0)
        # ohne Links: Dateien entstehen und gehören dem Dienst
        for n in ("keepalive.log", "keepalive.json", "keepalive.hold", "crashes.jsonl", "crash", "keepalive.conf"):
            os.unlink(os.path.join(data, n))
        subprocess.run([sh, "keepalive"], capture_output=True, timeout=120)
        subprocess.run([sh, "crash-hook", "n8symtest.service"], capture_output=True, timeout=120, env=env)
        js = os.path.join(data, "keepalive.json")
        check("keepalive.json geschrieben, gehört dem Dienst", os.path.isfile(js) and os.stat(js).st_uid == pw.pw_uid)
        cj = os.path.join(data, "crashes.jsonl")
        check("Befund in crashes.jsonl, gehört dem Dienst", os.path.isfile(cj) and "n8symtest.service" in open(cj).read()
              and os.stat(cj).st_uid == pw.pw_uid)
        logs = [x for x in os.listdir(os.path.join(data, "crash")) if x.endswith(".log")]
        check("Protokoll crash/<id>.log angelegt", len(logs) == 1)
    finally:
        shutil.rmtree(base, ignore_errors=True)


static_checks()
if os.geteuid() == 0 and (shutil.which("setpriv") or shutil.which("runuser")):
    live_checks()
else:
    print("– Live-Prüfung übersprungen (nicht root oder ohne setpriv/runuser)")
print("ALLES OK" if ok else "FEHLER")
sys.exit(0 if ok else 1)
