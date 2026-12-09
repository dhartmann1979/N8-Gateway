"""SQLite-Speicher: Einstellungen, Benutzer, Sitzungen, Last Heard, Ereignisse.

Verschlüsselung (N8 DB-Crypt, ``n8_dbcrypt.py`` – gleiche Datei in allen N8-Systemen): liegt neben der Datenbank ein
Schlüssel (``.dbkey``), ist die Datei eine SQLCipher-Datenbank (AES-256). Bei einer Neuinstallation ist das Standard – der
Installer bzw. der Assistent im Webinterface leitet den Schlüssel aus einem Salz ab, das nur der Betreiber kennt."""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time

DEFAULTS: dict = {
    "https": {"email": "", "staging": False, "http_port": 80, "https_port": 443},   # Domains & HTTPS (Let's Encrypt) – Werte des letzten Antrags
    "general": {
        "title": "N8 Gateway",
        "theme": {},
        "server_name": "n8-gateway.local",
        "web_host": "0.0.0.0",
        "web_port": 80,
        "setup_done": False,         # 🧭 Ersteinrichtung im Webinterface abgeschlossen
        "op_mode": "gateway",        # gateway (Funkgerät/SA818 am Gateway) | crosslink (FRN-Client-Typ Crosslink)
        "hang_time_ms": 600,         # Sperrzeit nach einer Durchsage (Ping-Pong-Schutz)
        "tot_s": 300,                # Time-Out-Timer pro Durchgang
        "announcement": "",
        # Sprachansage des Rufzeichens am Anfang eines Durchgangs (espeak-ng) – Standard: aufs Funkgerät
        "announce_enabled": False,
        "announce_frn": False, "announce_radio": True,
        "announce_spell": "letters",     # letters | nato
        "announce_text": "{call}",
        "announce_repeat_min": 0,
        "announce_without_call": False,
        "announce_voice": "de", "announce_speed": 165,
        "announce_level_db": -6.0, "announce_pause_ms": 250,
        "keep_days": 90,
        "watchdog_offline_s": 120,
        "update_check": True,        # stündlich zur vollen Stunde auf GitHub prüfen
        "update_repo": "dhartmann1979/N8-Gateway",
        "update_branch": "main",
        "portal_feed": False,        # 📰 Live-Daten für die Portal-Seite des adn-frn-server (n8feed.py, nur LAN)
        "portal_feed_key": "",       # Sync-Schlüssel dafür – kommt aus dem Portal (🎲 Neuer Schlüssel)
        "links": [
            {"name": "Auf der Nachtschicht FRN", "url": "https://frn.auf-der-nachtschicht.de"},
            {"name": "DMR Die N8schicht", "url": "https://dmr.die-n8schicht.de"},
        ],
    },
    "routes": {"frn_radio": True, "radio_frn": True},
    "frn": {
        "enabled": True,
        "server": "frn.auf-der-nachtschicht.de", "port": 10024,
        "backup_server": "", "backup_port": 10024,
        "cluster_auto": True,
        "email": "", "password": "",
        "callsign": "N0CALL", "op_name": "N8 Gateway",
        "band": "Crosslink",         # nur Betriebsart Crosslink – im Gateway-Betrieb aus Frequenz und Ton (z. B. 446.00625FM CTC88.5)
        "description": "N8 Gateway",
        "country": "Germany", "city": "Minden - JO42",
        "net": "Test",
        "version": "2014003",
        "rx_timeout_ms": 1000,
        "text_messages": False,
        "text_targets": "",
        "sysman_server": "sysman.freeradionetwork.eu",
        "sysman_port": 10025,
        "rx_gain_db": 0.0, "tx_gain_db": 0.0,
    },
    # Funkseite: Soundkarte, PTT und Squelch (radio/port.py, radio/control.py)
    "radio": {
        "enabled": True,
        "simulate": False,           # Vorführung/Tests: ohne Soundkarte und Interface
        "audio_in": "default", "audio_out": "default", "audio_buffer_ms": 80, "audio_rate": "auto",
        "mixer_hum_guard": True,     # Brummschutz: Mithör-Wege und Karten-AGC bei jedem Start aus (1.10.0)
        "set_mixer": True, "mixer_capture_pct": 50, "mixer_playback_pct": 70,
        "mixer_saved": {},           # 🔊 Audio-Seite: {karte: {"Regler,0": {pvol, cvol, pswitch, cswitch, enum}}} – beim Start gesetzt
        "level_target_dbfs": -20.0,  # Einpegeln: Ziel für die Sprache vom Funkgerät (RMS)
        "capture_channel": "mix",    # Aufnahme-Kanal: mix (Mono-Mix) | left | right – am Orange-Pi-Codec hängt das Funkgerät oft nur links
        "rx_gain_db": 0.0, "tx_gain_db": 0.0,
        "rx_mute": False, "tx_mute": False,   # 🎚️ Mischpult: Stumm Funk → FRN / FRN → Funk (Squelch und PTT laufen weiter, nur der Ton ist still)
        "rx_name": "Funk",           # Name des Durchgangs, wenn eine Station über Funk kommt
        "freq": "446.00625", "modulation": "FM", "tone_type": "ctcss", "tone": "88.5",   # ohne SA818: Angaben zum Funkgerät (FRN-Band)
        "ptt_mode": "cm108",         # cm108 | serial | gpio | none
        "cos_mode": "cm108",         # cm108 | serial | gpio | none (dann nur mit VOX)
        "serial_port": "/dev/ttyUSB0", "ptt_line": "rts", "ptt_invert": False, "cos_line": "cts", "cos_invert": False,
        "cm108_device": "", "cm108_gpio": 3, "cm108_ptt_invert": False, "cm108_cos": "voldn", "cm108_cos_invert": False,
        "board": "auto",             # rpi | opi-zero | opi-zero3 | nanopi-neo | nanopi-neo2 | rockpi-s | tinker | other | auto
        "gpio_chip": "auto", "gpio_ptt_line": 12, "gpio_ptt_invert": False,
        "gpio_cos_line": 16, "gpio_cos_invert": True, "gpio_cos_pull": "up",     # SA818: SQ ist bei Empfang LOW
        "vox": False,                # VOX (Standard: aus) – nur ohne Squelch-Leitung
        "vox_db": -38.0, "vox_attack_ms": 80, "vox_hang_ms": 1200,
        "sql_hang_ms": 250, "tail_ms": 400, "tx_delay_ms": 150, "lockout_ms": 600, "radio_timeout_s": 300,
        "courtesy_tone": False, "courtesy_hz": 1000, "courtesy_ms": 120, "courtesy_db": -14.0,
        "ident_enabled": False, "ident_text": "", "ident_interval_min": 10, "ident_after_activity": True,
        "ident_wpm": 20, "ident_hz": 800, "ident_db": -16.0,
    },
    # Funkmodul SA818/SA868 direkt steuern (radio/sa818.py)
    "sa818": {
        "enabled": False,
        "port": "/dev/ttyS1", "baud": 9600,
        "band": "70cm",              # 70cm (SA818-U) | 2m (SA818-V)
        "model": "SA818-U",
        "op": "free",                # free = lizenzfrei (PMR446 / Freenet, Kanalliste) | afu = Amateurfunk (Frequenz frei)
        "channel": 1,
        "tx_freq": "446.00625", "rx_freq": "446.00625",
        "bandwidth": 0,              # 0 = 12,5 kHz, 1 = 25 kHz (nur AFU, nicht beim SA868S)
        "tx_power": "low",           # SA868S: low | high (≈ 2 W, nur AFU) – lizenzfrei immer low
        "tx_tone_type": "none", "tx_tone": "88.5", "rx_tone_type": "none", "rx_tone": "88.5",
        "squelch": 4, "volume": 6,
        "emphasis": True, "highpass": True, "lowpass": True, "close_tail": True,
        "program_on_start": True,    # bei jedem Start prüfen und bei Abweichung neu schreiben
        "rssi_poll": True,
        "rssi_rx": "start",          # RSSI bei offenem Squelch: start = einmal beim Öffnen (stumm) | off | live (tickt, 1.13.0)
        "rssi_dbm_offset": -200.0,   # S-Meter: dBm = Nullpunkt + RSSI × Steigung (kein Datenblattwert – kalibrieren)
        "rssi_dbm_slope": 1.0,
        "firmware": "",              # zuletzt gelesene Firmware (Anzeige)
        "antenna_ack": False,        # Warnhinweis „nie ohne Antenne senden“ bestätigt
        "afu_last": {},              # zuletzt benutzte AFU-Frequenz – für die Umschaltung Freifunk ⇄ AFU im Menü (1.12.0)
    },
    # 🗂️ CPS: Kanalspeicher, Profile (Grundeinstellungen), Bandpläne (radio/cps.py) – nur analog FM, was das Modul kann
    "cps": {
        "channels": [],              # Kanalspeicher (Freifunk-Kanäle mit Ton/Namen, AFU-Frequenzen, Relais aus der RepeaterMap)
        "profiles": {},              # {Name: Profil im Dateiformat n8-gateway-cps}
        "default_profile": "",       # Voreinstellung: dieses Profil lädt „Auf Voreinstellung zurücksetzen“
        "bandplans": [],             # importierte Bandpläne (zusätzlich zum eingebauten IARU-R1-Plan)
        "locator": "",               # eigener Locator für Entfernungen in der RepeaterMap (leer = aus FRN-Ort)
    },
    # Status-LEDs an GPIO (n8gateway/leds.py): bis zu 8 LEDs, Funktion, Leitung und Logik frei wählbar
    "leds": {
        "enabled": False, "gpio_chip": "auto", "error_after_s": 30,
        "led1_func": "power", "led1_line": -1, "led1_invert": False, "led1_name": "",
        "led2_func": "tx", "led2_line": -1, "led2_invert": False, "led2_name": "",
        "led3_func": "rx", "led3_line": -1, "led3_invert": False, "led3_name": "",
        "led4_func": "frn", "led4_line": -1, "led4_invert": False, "led4_name": "",
        "led5_func": "error", "led5_line": -1, "led5_invert": False, "led5_name": "",
        "led6_func": "serial", "led6_line": -1, "led6_invert": False, "led6_name": "",
        "led7_func": "cm108", "led7_line": -1, "led7_invert": False, "led7_name": "",
        "led8_func": "antenna", "led8_line": -1, "led8_invert": False, "led8_name": "",
    },
    # Gerätedisplay (display/): I2C-Zeichen-LCD, I2C-/SPI-OLED, SPI-TFT oder Framebuffer (HDMI/DSI) – 0,91″ bis 10,1″
    "display": {
        "enabled": False,
        "profile": "oled096",        # Vorlage aus display/profiles.py (nur Anzeige/Vorauswahl)
        "driver": "ssd1306", "bus": "i2c", "width": 128, "height": 64, "rotate": 0,
        "i2c_port": 1, "i2c_address": "0x3C",
        "fb_device": "/dev/fb0",     # große Displays: Framebuffer (HDMI/DSI/SPI mit Kerneltreiber)
        "spi_port": 0, "spi_device": 0, "spi_speed_hz": 8000000, "gpio_chip": "auto",
        "gpio_dc": 24, "gpio_rst": 25, "gpio_backlight": -1, "backlight_active": "high",
        "h_offset": 0, "v_offset": 0, "bgr": False, "invert_lcd": False,
        # 🎨 Stil & Optik
        "style": "n8nacht", "font": "rajdhani", "layout": "standard", "idle_screen": "status",
        "header_text": "N8 GATEWAY", "oled_color": "weiss", "invert": False,
        "lcd_color": "n8",           # Zeichen-LCD: Farbe des Moduls (nur Vorschau/Live-Ansicht)
        "show_clock": True, "show_freq": True, "show_room": True, "show_level": True, "show_ip": False,
        "contrast": 200, "dim_after_s": 120, "dim_contrast": 20, "off_after_s": 0, "pixel_shift": True, "fps": 8,
    },
    # Klangaufbereitung (audio/agc.py) – wirkt sofort, ohne Neustart
    "audio": {
        "agc_in_frn": True, "agc_in_radio": True,
        "agc_out_frn": True, "agc_out_radio": True,
        "in_target_dbfs": -20.0, "out_target_dbfs": -18.0,
        "agc_max_gain_db": 15.0, "agc_max_cut_db": 20.0,
        "agc_attack_ms": 10.0, "agc_release_ms": 300.0, "agc_gate_dbfs": -42.0,   # 1.10.0: −50 hob Brummen in Pausen an
        "limiter_dbfs": -1.0,
        "frn_hpf_hz": 120.0, "frn_presence_db": 3.0, "frn_treble_db": 2.0,
        "radio_hpf_hz": 300.0,       # CTCSS-Reste und Brummen vom Funkgerät, bevor es nach FRN geht
        "radio_out_hpf_hz": 300.0,   # zum Sender: Brummen/Gleichanteil unter 300 Hz raus, 24 dB/Oktave (1.10.0)
    },
}

DEFAULT_USER = "n8schicht"
DEFAULT_PASSWORD = "n8schicht"

SECRET_KEYS = {("frn", "password"), ("general", "portal_feed_key")}
DB_NAME = "gateway.db"
DBCRYPT_APP = "n8-gateway"


def hash_password(pw: str) -> str:
    salt = secrets.token_hex(16)
    it = 200_000
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), it).hex()
    return f"pbkdf2_sha256${it}${salt}${h}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, it, salt, h = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), int(it)).hex()
        return hmac.compare_digest(calc, h)
    except Exception:  # noqa: BLE001
        return False


class Database:
    def __init__(self, path: str, key: str | None = None) -> None:
        from pathlib import Path

        from . import n8_dbcrypt
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.path = path
        self.key = key if key is not None else n8_dbcrypt.load_key(Path(os.path.dirname(os.path.abspath(path))))
        self.lock = threading.RLock()
        self.conn, mod = n8_dbcrypt.connect(Path(path), self.key, check_same_thread=False)
        self.encrypted = mod is not sqlite3
        self.conn.row_factory = mod.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS settings (section TEXT, key TEXT, value TEXT, PRIMARY KEY(section, key));
        CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, pw_hash TEXT, role TEXT DEFAULT 'admin', created REAL);
        CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, username TEXT, expires REAL);
        DROP TABLE IF EXISTS api_tokens;   -- bis 1.10: alte API-Tokens, nicht mehr verwendet
        CREATE TABLE IF NOT EXISTS lastheard (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts_start REAL, ts_end REAL, duration REAL,
            source TEXT, name TEXT, callsign TEXT, detail TEXT, dmr_id INTEGER,
            targets TEXT, status TEXT);
        CREATE INDEX IF NOT EXISTS lh_ts ON lastheard(ts_start);
        CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, level TEXT, text TEXT);
        CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
        """)
        self.conn.commit()
        self._migrate_access()
        self._migrate_hum()
        self._hash_old_sessions()
        if not self.has_users():
            # Standard-Login beim ersten Start – im Adminportal ändern!
            self.set_user(DEFAULT_USER, DEFAULT_PASSWORD, "superadmin")

    # ------------------------------------------------------------ Einstellungen
    def load_config(self) -> dict:
        cfg = copy.deepcopy(DEFAULTS)
        with self.lock:
            for row in self.conn.execute("SELECT section, key, value FROM settings"):
                if row["section"] in cfg:
                    try:
                        cfg[row["section"]][row["key"]] = json.loads(row["value"])
                    except json.JSONDecodeError:
                        pass
        return cfg

    def save_section(self, section: str, values: dict) -> None:
        if section not in DEFAULTS:
            raise KeyError(section)
        with self.lock:
            for key, val in values.items():
                if key not in DEFAULTS[section]:
                    continue
                if (section, key) in SECRET_KEYS and val in ("", None, "********"):
                    continue  # leeres Feld = Passwort unverändert lassen
                self.conn.execute("INSERT OR REPLACE INTO settings VALUES (?,?,?)",
                                  (section, key, json.dumps(val)))
            self.conn.commit()

    @staticmethod
    def public_config(cfg: dict) -> dict:
        out = copy.deepcopy(cfg)
        for sec, key in SECRET_KEYS:
            if out.get(sec, {}).get(key):
                out[sec][key] = "********"
        return out

    # ------------------------------------------------------------ Benutzer
    def _migrate_access(self) -> None:
        """1.20: Benutzer & Zugang wie in HBlink4 – Anzeigename, gesperrt, letzte Anmeldung; Sitzungen mit IP, Browser, zuletzt aktiv."""
        with self.lock:
            have = lambda t: {r[1] for r in self.conn.execute(f"PRAGMA table_info({t})")}  # noqa: E731
            for col, sql in (("display_name", "TEXT DEFAULT ''"), ("disabled", "INTEGER DEFAULT 0"), ("last_login", "REAL")):
                if col not in have("users"):
                    self.conn.execute(f"ALTER TABLE users ADD COLUMN {col} {sql}")
            for col, sql in (("ip", "TEXT DEFAULT ''"), ("user_agent", "TEXT DEFAULT ''"), ("created", "REAL"), ("last_seen", "REAL")):
                if col not in have("sessions"):
                    self.conn.execute(f"ALTER TABLE sessions ADD COLUMN {col} {sql}")
            self.conn.commit()

    def _migrate_hum(self) -> None:
        """1.10.0 Brummschutz: die alte AGC-Torschwelle −50 dBFS hob Brummen und Rauschen in den Sprechpausen an. Wer sie
        nie selbst geändert hat (gespeichert ist noch −50), bekommt einmalig die neue Vorgabe −42 dBFS."""
        with self.lock:
            if self.conn.execute("SELECT 1 FROM meta WHERE key='hum_guard_1_10'").fetchone():
                return
            self.conn.execute("UPDATE settings SET value='-42.0' WHERE section='audio' AND key='agc_gate_dbfs' "
                              "AND CAST(value AS REAL) = -50")
            self.conn.execute("INSERT OR REPLACE INTO meta VALUES ('hum_guard_1_10', '1')")
            self.conn.commit()

    def has_users(self) -> bool:
        with self.lock:
            return self.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0

    def set_user(self, username: str, password: str, role: str = "admin") -> None:
        with self.lock:
            if self.conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                self.conn.execute("UPDATE users SET pw_hash=?, role=? WHERE username=?", (hash_password(password), role, username))
            else:
                self.conn.execute("INSERT INTO users (username, pw_hash, role, created) VALUES (?,?,?,?)",
                                  (username, hash_password(password), role, time.time()))
            self.conn.commit()

    def update_user(self, username: str, display_name: str | None = None, role: str | None = None,
                    disabled: bool | None = None, password: str | None = None) -> None:
        with self.lock:
            if not self.conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                raise KeyError(username)
            if display_name is not None:
                self.conn.execute("UPDATE users SET display_name=? WHERE username=?", (display_name[:60], username))
            if role is not None:
                self.conn.execute("UPDATE users SET role=? WHERE username=?", (role, username))
            if disabled is not None:
                self.conn.execute("UPDATE users SET disabled=? WHERE username=?", (1 if disabled else 0, username))
                if disabled:
                    self.conn.execute("DELETE FROM sessions WHERE username=?", (username,))
            if password:
                self.conn.execute("UPDATE users SET pw_hash=? WHERE username=?", (hash_password(password), username))
            self.conn.commit()

    def rename_user(self, old: str, new: str) -> None:
        """Benutzernamen ändern (wie beim N8 Hotspot: der Werks-Login darf einen eigenen Namen bekommen)."""
        with self.lock:
            if self.conn.execute("SELECT 1 FROM users WHERE username=?", (new,)).fetchone():
                raise ValueError(new)
            self.conn.execute("UPDATE users SET username=? WHERE username=?", (new, old))
            self.conn.execute("UPDATE sessions SET username=? WHERE username=?", (new, old))
            self.conn.commit()

    def end_sessions(self, username: str) -> int:
        """Alle Anmeldungen eines Benutzers beenden (nach „Mein Konto“: neu anmelden wie beim N8 Hotspot)."""
        with self.lock:
            n = self.conn.execute("DELETE FROM sessions WHERE username=?", (username,)).rowcount
            self.conn.commit()
        return n

    def delete_user(self, username: str) -> None:
        with self.lock:
            self.conn.execute("DELETE FROM users WHERE username=?", (username,))
            self.conn.execute("DELETE FROM sessions WHERE username=?", (username,))
            self.conn.commit()

    def list_users(self) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.conn.execute(
                "SELECT username, role, created, COALESCE(display_name, '') AS display_name, COALESCE(disabled, 0) AS disabled, last_login "
                "FROM users ORDER BY CASE role WHEN 'superadmin' THEN 0 ELSE 1 END, username COLLATE NOCASE")]

    def user_role(self, username: str) -> str | None:
        with self.lock:
            r = self.conn.execute("SELECT role FROM users WHERE username=?", (username,)).fetchone()
        return r[0] if r else None

    def reset(self, scope: str) -> None:
        """Zurücksetzen: 'history' (Last Heard, Statistik, Ereignisse), 'settings' (alle Einstellungen
        auf Standard), 'all' (alles inkl. Benutzer -> Standard-Login n8schicht/n8schicht)."""
        with self.lock:
            c = self.conn
            if scope in ("history", "all"):
                c.execute("DELETE FROM lastheard")
                c.execute("DELETE FROM events")
            if scope in ("settings", "all"):
                c.execute("DELETE FROM settings")
            if scope == "all":
                for t in ("users", "sessions", "meta"):
                    c.execute(f"DELETE FROM {t}")
            c.commit()
            if scope == "all":
                c.execute("VACUUM")
        if scope == "all":
            self.set_user(DEFAULT_USER, DEFAULT_PASSWORD, "superadmin")

    def verify_user(self, username: str, password: str) -> bool:
        """Passwort prüfen, ohne „letzte Anmeldung“ zu ändern (z. B. vor dem eigenen Passwortwechsel)."""
        with self.lock:
            row = self.conn.execute("SELECT pw_hash FROM users WHERE username=?", (username,)).fetchone()
        return bool(row) and verify_password(password, row["pw_hash"])

    def check_login(self, username: str, password: str) -> bool:
        with self.lock:
            row = self.conn.execute("SELECT pw_hash, COALESCE(disabled, 0) AS disabled FROM users WHERE username=?", (username,)).fetchone()
        ok = bool(row) and not row["disabled"] and verify_password(password, row["pw_hash"])
        if ok:
            with self.lock:
                self.conn.execute("UPDATE users SET last_login=? WHERE username=?", (time.time(), username))
                self.conn.commit()
        return ok

    @staticmethod
    def _skey(token: str) -> str:
        """Sessions are stored as SHA-256 of the cookie – a copy of the database contains no usable logins."""
        return token if token.startswith("h:") else "h:" + hashlib.sha256(token.encode()).hexdigest()

    def _hash_old_sessions(self) -> None:
        with self.lock:
            rows = self.conn.execute("SELECT token FROM sessions WHERE token NOT LIKE 'h:%'").fetchall()
            for r in rows:
                self.conn.execute("UPDATE sessions SET token=? WHERE token=?", (self._skey(r["token"]), r["token"]))
            if rows:
                self.conn.commit()

    def new_session(self, username: str, hours: int = 12, ip: str = "", user_agent: str = "") -> str:
        token = secrets.token_urlsafe(32)
        now = time.time()
        with self.lock:
            self.conn.execute("DELETE FROM sessions WHERE expires < ?", (now,))
            self.conn.execute("INSERT INTO sessions (token, username, expires, ip, user_agent, created, last_seen) VALUES (?,?,?,?,?,?,?)",
                              (self._skey(token), username, now + hours * 3600, ip[:64], user_agent[:300], now, now))
            self.conn.commit()
        return token

    @classmethod
    def session_id(cls, token: str) -> str:
        return cls._skey(token)[2:18]

    def list_sessions(self) -> list[dict]:
        with self.lock:
            rows = self.conn.execute("SELECT s.token, s.username, s.expires, s.ip, s.user_agent, s.created, s.last_seen, u.role "
                                     "FROM sessions s LEFT JOIN users u ON u.username = s.username WHERE s.expires > ? "
                                     "ORDER BY COALESCE(s.last_seen, s.created) DESC", (time.time(),)).fetchall()
        return [{"id": self.session_id(r["token"]), "username": r["username"], "role": r["role"] or "", "ip": r["ip"] or "",
                 "user_agent": r["user_agent"] or "", "last_seen": r["last_seen"] or r["created"], "expires_at": r["expires"],
                 "_token": r["token"]} for r in rows]

    def revoke_session(self, sid: str) -> bool:
        for s in self.list_sessions():
            if s["id"] == sid:
                self.end_session(s["_token"])
                return True
        return False

    def session_user(self, token: str | None) -> str | None:
        if not token:
            return None
        with self.lock:
            key = self._skey(token) if not token.startswith("h:") else ""        # a stored hash is no cookie
            row = self.conn.execute("SELECT username, expires, last_seen FROM sessions WHERE token=?", (key,)).fetchone()
            if row and row["expires"] > time.time():
                if time.time() - (row["last_seen"] or 0) > 60:          # „zuletzt aktiv“ höchstens einmal je Minute schreiben
                    self.conn.execute("UPDATE sessions SET last_seen=? WHERE token=?", (time.time(), key))
                    self.conn.commit()
                return row["username"]
        return None

    def end_other_sessions(self, username: str, keep_token: str | None) -> int:
        """Nach eigenem Passwortwechsel: alle anderen Anmeldungen dieses Benutzers beenden, die aktuelle behalten."""
        keep = self._skey(keep_token) if keep_token else ""
        with self.lock:
            n = self.conn.execute("DELETE FROM sessions WHERE username=? AND token<>?", (username, keep)).rowcount
            self.conn.commit()
        return n

    def end_session(self, token: str) -> None:
        with self.lock:
            self.conn.execute("DELETE FROM sessions WHERE token=?", (self._skey(token),))
            self.conn.commit()

    # ------------------------------------------------------------ Last Heard
    def lh_insert(self, entry: dict) -> int:
        with self.lock:
            cur = self.conn.execute(
                "INSERT INTO lastheard (ts_start, ts_end, duration, source, name, callsign, detail, dmr_id, targets, status)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)",
                (entry["ts_start"], None, 0, entry["source"], entry.get("name"), entry.get("callsign"),
                 entry.get("detail"), entry.get("dmr_id"), json.dumps(entry.get("targets", [])),
                 entry.get("status", "live")))
            self.conn.commit()
            return cur.lastrowid

    def lh_update(self, row_id: int, **kw) -> None:
        if not kw:
            return
        if "targets" in kw:
            kw["targets"] = json.dumps(kw["targets"])
        cols = ", ".join(f"{k}=?" for k in kw)
        with self.lock:
            self.conn.execute(f"UPDATE lastheard SET {cols} WHERE id=?", (*kw.values(), row_id))
            self.conn.commit()

    def lh_recent(self, limit: int = 50) -> list[dict]:
        with self.lock:
            rows = self.conn.execute("SELECT * FROM lastheard ORDER BY ts_start DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["targets"] = json.loads(d["targets"] or "[]")
            out.append(d)
        return out

    def stats(self, since: float) -> dict:
        with self.lock:
            c = self.conn
            total = c.execute("SELECT COUNT(*), COALESCE(SUM(duration),0), COUNT(DISTINCT COALESCE(callsign,name))"
                              " FROM lastheard WHERE ts_start>=? AND status!='blocked'", (since,)).fetchone()
            by_src = {r[0]: {"talks": r[1], "airtime": r[2]} for r in c.execute(
                "SELECT source, COUNT(*), COALESCE(SUM(duration),0) FROM lastheard WHERE ts_start>=? AND status!='blocked'"
                " GROUP BY source", (since,))}
            top = [dict(name=r[0], callsign=r[1], talks=r[2], airtime=r[3], source=r[4]) for r in c.execute(
                "SELECT MAX(name), COALESCE(callsign,name) cs, COUNT(*), COALESCE(SUM(duration),0), MAX(source), MAX(dmr_id)"
                " FROM lastheard WHERE ts_start>=? AND status!='blocked' GROUP BY cs ORDER BY 4 DESC LIMIT 15", (since,))]
            hours = [0] * 24
            for r in c.execute("SELECT CAST(strftime('%H', ts_start, 'unixepoch', 'localtime') AS INT), COUNT(*)"
                               " FROM lastheard WHERE ts_start>=? GROUP BY 1", (since,)):
                if r[0] is not None:
                    hours[r[0]] = r[1]
            blocked = c.execute("SELECT COUNT(*) FROM lastheard WHERE ts_start>=? AND status='blocked'", (since,)).fetchone()[0]
        return {"talks": total[0], "airtime": total[1], "stations": total[2], "by_source": by_src,
                "top": top, "hours": hours, "blocked": blocked}

    def cleanup(self, keep_days: int) -> None:
        cutoff = time.time() - keep_days * 86400
        with self.lock:
            self.conn.execute("DELETE FROM lastheard WHERE ts_start < ?", (cutoff,))
            self.conn.execute("DELETE FROM events WHERE ts < ?", (cutoff,))
            self.conn.commit()

    # ------------------------------------------------------------ Ereignisse
    def event(self, level: str, text: str) -> None:
        with self.lock:
            self.conn.execute("INSERT INTO events (ts, level, text) VALUES (?,?,?)", (time.time(), level, text))
            self.conn.commit()

    def events(self, limit: int = 100) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))]

    # ------------------------------------------------------------ Meta
    def meta_get(self, key: str) -> str | None:
        with self.lock:
            r = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return r[0] if r else None

    def meta_set(self, key: str, value: str) -> None:
        with self.lock:
            self.conn.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, value))
            self.conn.commit()

    def default_password_active(self) -> bool:
        with self.lock:
            row = self.conn.execute("SELECT pw_hash FROM users WHERE username=?", (DEFAULT_USER,)).fetchone()
        return bool(row) and verify_password(DEFAULT_PASSWORD, row["pw_hash"])
