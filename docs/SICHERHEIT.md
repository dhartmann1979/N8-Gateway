# 🔐 Sicherheit & N8 Kit

[← Übersicht](../README.md)

Diese Seite beschreibt, wie das Dashboard sich schützt, was du als Betreiber noch tun kannst (Reverse-Proxy), und das **N8 Kit** – die gemeinsamen Bausteine, die N8 Gateway, HBlink4-FreeRadioID, adn-frn-server und N8-HotSpot gleich aussehen und sich gleich verhalten lassen.

## Was das Dashboard selbst tut

### Keine offene API-Beschreibung

FastAPI legt normalerweise unter `/docs`, `/redoc` und `/openapi.json` eine vollständige Beschreibung aller Routen an – mit allen Admin-Endpunkten und ihren Datenformaten. Das ist **abgeschaltet**; die drei Adressen antworten mit 404.

Zum Entwickeln lässt sie sich einschalten, nur mit einer Umgebungsvariablen beim Start:

```bash
N8_API_DOCS=1 /opt/n8gateway/venv/bin/python -m n8gateway
```

### Sicherheits-Header bei jeder Antwort

| Header | Wert | Wofür |
|---|---|---|
| `Content-Security-Policy` | `default-src 'self'`; Skripte, Styles, Schriften nur vom eigenen Server; Bilder auch `https:` (Kartenkacheln, Avatare); Verbindungen nur zum eigenen Server (`ws:`/`wss:` für Live-Daten); `object-src 'none'`, `base-uri 'self'`, `form-action 'self'`, `frame-ancestors 'self'` | fremde Skripte, Plugins, `<base>`-Tricks, fremde Formularziele und Einbetten in fremde Seiten werden vom Browser blockiert |
| `Strict-Transport-Security` | `max-age=31536000` | nur wenn die Seite über **HTTPS** kommt (direkt oder über einen Proxy mit `X-Forwarded-Proto: https`); verhindert SSL-Stripping |
| `Permissions-Policy` | Kamera, Mikrofon, Zahlung, USB, Seriell, Sensoren aus; Standort nur für die eigene Seite | Seiten können diese Geräte nicht ansprechen |
| `X-Content-Type-Options` | `nosniff` | Dateien werden nur als das ausgeführt, was sie sind |
| `X-Frame-Options` | `SAMEORIGIN` | kein Einbetten in fremde Seiten (Clickjacking) |
| `Referrer-Policy` | `same-origin` | Adressen des Dashboards gehen nicht an fremde Seiten |
| `Cross-Origin-Opener-Policy` / `-Resource-Policy` | `same-origin` / `same-site` | Fenster und Dateien sind von fremden Seiten getrennt |

Der Header `server: uvicorn` wird **nicht** mehr gesendet.

**Seit 1.11 ohne `'unsafe-inline'` für Skripte:** `script-src 'self'` – der Browser führt nur Skripte aus, die als Datei vom
Gateway kommen. Die Seiten haben keine Inline-Skripte und keine Inline-Handler (`onclick`, `onload`, `onerror` …) mehr: das
Farbschema kommt als JSON in `data-theme` an `static/theme-boot.js`, der Start der Kopfzeile steht in `static/gateway-boot.js`,
Bilder melden sich über `data-load`/`data-err`. Gelangt jemals HTML in die Seite (Rufzeichen, Servername, Ereignistext), läuft
darin enthaltener Code nicht – eine zweite Schutzschicht neben dem Escapen (nächster Abschnitt). `n8_security.py` bleibt die
gemeinsame Datei aller N8-Systeme; das Gateway verschärft die Regel in `web/server.py` (`csp=CSP`). Styles dürfen weiter inline sein.

### Daten aus den Netzen

Rufzeichen, Namen und Orte kommen von FRN-Clients – fremde Eingaben. Jedes dieser Felder geht beim Anzeigen durch `esc()` bzw. wird als `textContent` gesetzt (Live, On Air, Last Heard, Netze, Statistik, Statusleiste, Ereignisse). Das Farbschema wird auf dem Server geprüft (nur bekannte Schlüssel, Farben als `#rrggbb`, Zahlen im erlaubten Bereich), bevor es in die Seite kommt.

### Anmeldung

Sitzungs-Cookie `HttpOnly`, `SameSite=Strict`, über HTTPS `Secure`. Jede schreibende Anfrage an `/api/` braucht den Header `X-N8` – eine fremde Webseite kann so nichts im Namen eines angemeldeten Admins auslösen (CSRF-Schutz). Sitzungen liegen in der Datenbank nur als SHA-256-Prüfsumme: wer eine Kopie der Datenbank hat, kann sich damit nicht anmelden (alte Sitzungen werden beim Start umgestellt).

<p align="center"><img src="screenshots/anmeldung.png" alt="Anmeldefenster" width="45%"></p>

Das **Anmeldefenster** ist in allen N8-Systemen gleich: Logo und Titel des Systems, Benutzername und Passwort mit 👁 zum Anzeigen, Hinweis bei
eingeschalteter Feststelltaste, Schalter „Angemeldet bleiben“, Sprachmenü und ein Hinweis, ob die Verbindung verschlüsselt ist. Ein falsches
Passwort oder eine Sperre wird direkt im Fenster gemeldet. Angemeldet zeigt die Kopfleiste **Avatar + Name ▾** – das Menü darunter enthält
Rolle, Konto bzw. Passwort, den Adminbereich, **🔑 Mein Konto** und **Abmelden**.

### 🔑 Eigenes Passwort ändern (auch als Superadmin)


Jeder angemeldete Benutzer – **auch der Superadmin** – ändert sein Passwort selbst: Benutzermenü → **🔑 Mein Konto**
(Dialog wie beim N8 Hotspot: Benutzername, aktuelles Passwort, neues Passwort (mind. 8), Wiederholen; danach enden **alle**
Anmeldungen des Kontos, neu anmelden). Alternativ *⚙️ Admin → 👥 Benutzer & Zugang → Benutzer*, eigene Zeile mit **DU** →
*Bearbeiten* – dort gilt:

- **Aktuelles Passwort** ist Pflicht (falsche Eingabe wird gebremst), das neue Passwort braucht mindestens 8 Zeichen und wird
  **zweimal** eingegeben; dasselbe wie das alte geht nicht.
- Danach werden **alle anderen Anmeldungen** dieses Kontos beendet (andere Browser/Geräte), die aktuelle bleibt bestehen. Im
  📜 Protokoll steht „Benutzer … hat das eigene Passwort geändert“.
- Rolle, Sperre und Löschen gibt es für das eigene Konto nicht – so kann sich niemand aus Versehen aussperren.
- Gespeichert wird nur ein **PBKDF2-SHA256-Hash** (200 000 Runden, eigenes Zufalls-Salz je Benutzer) in der SQLite-Datenbank,
  nie das Passwort selbst.
- **Superadmin und Backups:** Neue Backups werden ab sofort mit dem **neuen** Passwort verschlüsselt. Ältere Backups öffnet man weiter
  mit dem Passwort, das zum Zeitpunkt des Backups galt (siehe [BACKUP.md](BACKUP.md)) – nach dem Wechsel am besten gleich ein
  neues Backup machen.


Solange der Standard-Login `n8schicht / n8schicht` gilt, sind alle Admin-Änderungen gesperrt – außer dem Ändern des **eigenen** Passworts
(Benutzermenü → 🔑 Passwort ändern). Andere Konten lassen sich mit dem Standard-Login weder ändern noch löschen. Mithören läuft über einen
eigenen WebSocket, der nur angemeldete Admins annimmt – und nur von der eigenen Seite (siehe unten).

<p align="center"><img src="screenshots/admin-benutzer.png" alt="Benutzer & Zugang" width="80%"></p>

### 👥 Sitzungen und Protokoll

- Setzt ein Admin einem **anderen** Benutzer ein neues Passwort, sind dessen bisherige Anmeldungen sofort ungültig (im 📜 Protokoll:
  „… – N Anmeldung(en) beendet“). Gesperrte und gelöschte Konten verlieren ihre Anmeldungen ebenfalls sofort.
- *Benutzer & Zugang → 🔑 Sitzungen* zeigt alle Anmeldungen mit IP, Browser und Ablauf; **Abmelden** beendet eine sofort.

<p align="center"><img src="screenshots/admin-sitzungen.png" alt="Sitzungen" width="80%"></p>
<p align="center"><img src="screenshots/admin-protokoll.png" alt="Protokoll" width="80%"></p>

### 🔌 Live-Verbindung nur von der eigenen Seite

Die Live-Verbindung (`/ws`), das Mithören (`/ws/audio`) und die VU-Meter des Mischpults (`/ws/sound`) prüfen den `Origin` des
Browsers: er muss zum aufgerufenen Rechnernamen passen (Port egal, damit es hinter nginx funktioniert). **Seit 1.11 wird eine
fremde Webseite abgewiesen** (WebSocket-Close `4403`) – vorher bekam sie über `/ws` noch die öffentliche Sicht. Werkzeuge ohne
`Origin` (kein Browser) bekommen weiter nur die öffentliche Sicht ohne IPs und Ports.

**Langsame Browser bremsen niemanden:** Jede Live-Meldung wird je Sicht (angemeldet/öffentlich) nur **einmal** in JSON verwandelt
und an alle Browser verteilt. Nimmt ein Browser 5 Sekunden lang nichts ab (hängendes Handy, schlechtes WLAN), wird er getrennt
und baut die Verbindung von selbst neu auf.

### ✅ Einstellungen werden geprüft

Auch beim Speichern über die normalen Einstellungen und beim **Import** einer Konfiguration prüft der Server: Web-Adresse nur als
IP-Adresse, Ports 1–65535, Update-Quelle nur als `besitzer/repository` und gültiger Branch, Links im Link-Menü nur mit `http(s)://`,
Zahlen ohne `NaN`/`∞`, lange Texte gekürzt. Ungültige Werte werden verworfen, der alte Wert bleibt.



### 🆘 Notzugang vom Portal

Ein Admin-Zugang für den Notfall, festgelegt im N8-Portal und verschlüsselt mit dem Portal-Feed verteilt (nur der Hash): siehe [Notzugang](NOTZUGANG.md).

### Schutz vor Flooding und Brute-Force (N8 Guard)

Seit dem Sicherheits-Update im November 2026 läuft in allen N8-Systemen derselbe Wächter **N8 Guard** vor dem Dashboard:

| Was | Grenze je IP-Adresse | Antwort bei Überschreitung |
|---|---|---|
| API-Aufrufe (`/api/…`) | 1200 pro Minute (kurze Spitzen erlaubt) | `429 Too Many Requests` mit `Retry-After` |
| Seitenaufrufe | 600 pro Minute | `429` |
| Anmelde-Versuche (POST an Login/Setup) | 30 pro Minute | `429` |
| WebSocket-Verbindungen | 60 neue pro Minute, höchstens 24 gleichzeitig | Verbindung wird abgelehnt |
| Größe einer Anfrage | 4 MB (seit 1.11; nur *Backup einspielen* bis 64 MB) – auch ohne Längenangabe gezählt | `413 Payload Too Large` |

Seit N8 Guard 1.2.1 gelten die Pfade mit größerer Grenze ohne Rücksicht auf Groß-/Kleinschreibung.

Dazu kommt die **Login-Sperre**: 5 Fehlversuche für denselben Benutzernamen oder 10 Fehlversuche von derselben IP innerhalb von
15 Minuten sperren für 15 Minuten (`429`, mit Hinweis in der Anmeldemaske). Eine erfolgreiche Anmeldung setzt den Zähler zurück.
Die Sperre gilt auch für Anmeldungen, deren Benutzername gar nicht existiert – von außen ist nicht zu erkennen, ob es ihn gibt.

Die IP-Adresse kommt immer aus der Verbindung selbst. Den Header `X-Forwarded-For` nimmt das Dashboard **nur vom eigenen Rechner**
(`127.0.0.1`, also vom Reverse-Proxy) an – ein Angreifer kann sich damit keine neue Adresse ausdenken, um die Sperren zu umgehen.
Statische Dateien (`/static/…`) und die Let's-Encrypt-Prüfung zählen nicht mit.

## 🔐 Verbindungen zwischen den N8-Systemen

Alles, was N8 Gateway mit anderen N8-Systemen austauscht, ist verschlüsselt:

| Verbindung | Richtung | Schutz |
|---|---|---|
| Portal-Feed (`POST /api/n8/feed`) | Portal → Gateway, nur aus dem LAN | Ende-zu-Ende verschlüsselt mit dem Sync-Schlüssel (N8PF1: scrypt, Schlüsselstrom, HMAC-SHA-256), jede Anfrage nur einmal und höchstens 5 min alt; seit 1.11 höchstens 256 KB und **nacheinander** entschlüsselt (jede kostet ein scrypt mit 16 MB) |
| ⚡ Push ans Portal | Gateway → Portal | wie oben verschlüsselt; ins Internet **nur über `https://`**, `http://` nur zu einem Portal im eigenen LAN |
| ⚖️ Impressum & Datenschutz vom Portal | Gateway → Portal | nur `https://` mit geprüftem Zertifikat, Umleitungen auf `http://` werden abgelehnt |
| 📰 News-Ticker | Gateway → Portal | nur `https://` mit geprüftem Zertifikat, keine Umleitung auf `http://` |
| 🔗 Logos der verbundenen Server | Gateway → FRN-Server | nur `https://` (kein Rückfall mehr auf `http://`) |
| Updates | Gateway → GitHub | `https://` (git und raw.githubusercontent.com) |

Nicht verschlüsselbar sind das **FRN-Protokoll** selbst (TCP wie bei jedem FRN-Client, vom FRN-Server vorgegeben) und das öffentliche
FRN-Fehlerprotokoll von freeradionetwork.de (nur `http://` angeboten) – über beide laufen keine Daten anderer N8-Systeme.

## 🛡️ Root-Helfer und Datenordner

Der Dienst läuft als eigener Benutzer `n8gateway` ohne Login-Shell; ihm gehört nur `/opt/n8gateway/data`. Die Helfer, die als root laufen
(Keep-Alive jede Minute, Absturz-Wächter, `update.sh`, `install.sh --fix-perms`), schreiben, kürzen, löschen und ändern Rechte im
Datenordner **nur mit den Rechten des Dienstbenutzers** (`setpriv`) und folgen dort **keinem Symlink**; Eigentümer setzen sie nur mit
`chown -h`. Der interne Zustand des Keep-Alive liegt bei root unter `/var/lib/n8-admin/n8gateway/`. So kann selbst ein übernommener
Dienst über den Datenordner keine Systemdatei verändern.

<p align="center"><img src="screenshots/admin-keepalive.png" alt="Keep-Alive" width="80%"></p>
<p align="center"><img src="screenshots/admin-berechtigungen.png" alt="Berechtigungen & sudo" width="80%"></p>

## Ohne Anmeldung keine IPs und Ports

Die Live-Seite ist öffentlich – Serveradressen, IP-Adressen und Ports aber nicht. Für Besucher ohne Anmeldung entfernt N8 Gateway sie aus
allem, was die Seite lädt (`/api/state`, `/api/events`, `/api/lastheard`, `/api/info`, die Startseite und die Live-Verbindung `/ws`):

* Felder mit Adressen fallen ganz weg (`server`, `host`, `ambeserver_host`, `usb_device`, `web_port` …) – die Netzkarten und *Netze* zeigen
  dann z. B. bei FRN keine Server-Zeile.
* In Texten (Status, Ereignisse wie „FRN verbunden mit 192.168.79.204 …“, „Verbindung zu frn.example.org:10024 fehlgeschlagen“) werden
  IPv4/IPv6 durch `•••` ersetzt, Ports entfernt bzw. maskiert (`host:port` → `host`, `Port 8080` → `Port •••`, `web_port=8070` →
  `web_port=•••`, `ws://127.0.0.1:8799/ws` → `ws://•••`). Hostnamen ohne Port und normale Links bleiben lesbar.
* Auch der Servername im Kopf wird so bereinigt, falls dort eine IP oder ein Port steht.

Angemeldete Admins sehen alles; nach dem An- oder Abmelden baut die Seite die Live-Verbindung neu auf.

## 🔒 Verbindungen zwischen den N8-Systemen (Stand 12/2026)

![Verbindungen zwischen den N8-Systemen](screenshots/n8-verbindungen.png)

Alles, was die N8-Systeme untereinander austauschen, läuft verschlüsselt. Ein Überblick:

| Verbindung | Schutz |
|---|---|
| **Portal ↔ HBlink4 / Crosslink / Hotspot / Gateway** (Widgets, Live-Push, Link-Liste) | Ende-zu-Ende verschlüsselt und signiert mit dem Sync-Schlüssel des Widgets (scrypt, HMAC-SHA-256, Schutz gegen Wiederholung, höchstens 5 Minuten alt) – zusätzlich zu HTTPS. Der Schlüssel selbst wird nie übertragen. |
| **Master ↔ Backup** (Abgleich, Übergabe, Standby) | Ende-zu-Ende verschlüsselt und signiert mit dem gemeinsamen Sync-Schlüssel – zusätzlich zu HTTPS. |
| **Impressum & Datenschutz vom Portal** (N8 Legal) | über HTTPS mit Zertifikatsprüfung. |
| **News-Ticker des Portals** (N8 Ticker) | über HTTPS mit Zertifikatsprüfung. |
| **Master/Backup-Erkennung** (Crosslink, Gateway) | Abfrage beim FRN-Server über HTTPS mit Zertifikatsprüfung. Unverschlüsseltes `http://` nur noch, wenn der Server im Heimnetz oder auf demselben Rechner steht. |
| **Updates** (N8 Admin-Kit, N8-Client, N8-WalkiTalki) | über HTTPS mit Zertifikatsprüfung von GitHub. |

Bewusst **nicht** verschlüsselt ist nur, was ein fremdes Protokoll vorgibt: das **FRN-Protokoll** selbst (Java-FRN-Server und alle
FRN-Clients) und das **HomeBrew/MMDVM-Protokoll** der DMR-Repeater und Hotspots. Daran lässt sich auf unserer Seite nichts ändern,
ohne dass bestehende Geräte nicht mehr verbinden.

## 🧹 Datenbank-Pflege einmal pro Woche (N8 DB-Wartung 1.1)

Jedes N8-System mit SQLite pflegt seine Datenbank **jede Woche automatisch** – in der Nacht von Samstag auf Sonntag um 04:00:

1. **Prüfen** (`PRAGMA quick_check`) – eine beschädigte Datenbank wird nie verkleinert, der Befund steht im Protokoll.
2. **Verkleinern** – beim ersten Mal ein vollständiges `VACUUM` (nur mit genug freiem Platz) und Umstellung auf `auto_vacuum = INCREMENTAL`,
   danach gibt `incremental_vacuum` jede Woche den freien Platz zurück.
3. **Optimieren** – `ANALYZE` und `PRAGMA optimize`.
4. **Aufräumen** – die `-wal`-Datei wird geleert (`wal_checkpoint(TRUNCATE)`).

War das Gerät zur geplanten Zeit aus, holt es die Pflege nach spätestens 8 Tagen nach. Das Ergebnis (Größe vorher/nachher, Dauer, Fehler)
steht in `dbmaint.json` im Datenordner und im Dienstprotokoll (`journalctl -u <Dienst> | grep "database maintenance"`).

N8 Gateway: gepflegt wird die Datenbank im Datenordner – auch verschlüsselt mit N8 DB-Crypt, über die bestehende Verbindung.

## Reverse-Proxy davor (empfohlen)

N8 Gateway bringt kein eigenes HTTPS mit. Soll das Dashboard aus dem Internet erreichbar sein, gehört ein **Reverse-Proxy** mit HTTPS davor –
am einfachsten über **⚙️ Admin → 🔒 Domains & HTTPS** (nginx + Let's Encrypt per Klick, siehe [HANDBUCH.md](HANDBUCH.md#-domains--https)).
Das Webinterface ruft dafür nur den root-Helfer `/opt/n8gateway/n8g-certs.sh` per sudo auf (eine Zeile in `/etc/sudoers.d/n8gateway`);
er nimmt nur `status`, `deps`, `add`, `ports`, `renew`, `remove` an, prüft Domain (Kleinbuchstaben, gültige Labels), E-Mail und alle Ports
(1–65535, Web-, HTTP- und HTTPS-Port verschieden), löscht nur Dateien mit geprüftem Namen `n8gateway*` unter `/etc/nginx`, schreibt nur
`/etc/nginx/sites-available/n8gateway-<domain>` und übernimmt nichts ohne erfolgreiches `nginx -t`. Die Domain-Verwaltung können nur
angemeldete Admins bedienen. Von Hand geht es so: Zertifikate, Header und Protokolle an einer Stelle. Das Dashboard lauscht dann nur lokal (Admin → Allgemein → Web-Adresse `127.0.0.1`, Port z. B. 8080; Neustart des Dienstes). Die Weiterleitungs-Header (`X-Forwarded-Proto`) wertet N8 Gateway aus.

**📶 WLAN-Verwaltung:** Der root-Helfer `/opt/n8gateway/n8g-wifi.sh` ist in `/etc/sudoers.d/n8gateway` nur mit festen
Befehlen freigegeben (`status`, `scan`, `connect`, `save`, `forget`, `priority`, `ip`, `country` – ohne Platzhalter).
Netzname, Passwort und IP-Angaben kommen als JSON über stdin (nie in der Befehlszeile, die jeder Benutzer in `ps` sieht) und
werden im Webinterface **und** im Helfer geprüft. Er nutzt das Python des Systems mit `-I` und nur die Standardbibliothek.
WPA/WPA2-Passwörter landen nur als PSK-Schlüssel in `wpa_supplicant.conf` (root, 600). Jede Änderung wird gesichert,
geprüft und bei fehlender Verbindung zurückgenommen; LAN wird nie angefasst.

**Caddy** (holt das Zertifikat selbst):

```caddy
gateway.example.org {
    encode zstd gzip
    header {
        Strict-Transport-Security "max-age=31536000"
        -Server
    }
    reverse_proxy 127.0.0.1:8080
}
```

**nginx**:

```nginx
server {
    listen 443 ssl http2;
    server_name gateway.example.org;
    ssl_certificate     /etc/letsencrypt/live/gateway.example.org/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/gateway.example.org/privkey.pem;
    server_tokens off;
    add_header Strict-Transport-Security "max-age=31536000" always;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;          # Live-Daten (WebSocket)
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;      # damit das Dashboard HSTS setzt
        proxy_read_timeout 1h;
    }
}
server { listen 80; server_name gateway.example.org; return 301 https://$host$request_uri; }
```

Die übrigen Sicherheits-Header setzt das Dashboard selbst; der Proxy muss sie nur durchreichen (beide Beispiele tun das). FRN (TCP 10024 nach außen) läuft **nicht** über den Proxy. Der Proxy muss WebSockets durchreichen (Live-Daten und Mithören) – beide Beispiele tun das.

## N8 Kit

Gemeinsame Bausteine für **HBlink4-FreeRadioID, adn-frn-server, N8-HotSpot und N8 Gateway**. Die Dateien sind in allen vier Repositories **identisch**; wer eine ändert, kopiert sie in die anderen.

| Datei | Inhalt |
|---|---|
| `n8gateway/web/static/n8-kit.js` | Sprache DE/EN, Übersetzung, Sprachumschalter, Update-Hinweis, Updates-Kachel, Update-Fortschritt |
| `n8gateway/web/static/n8-kit.css` | Aussehen dieser Bausteine, auf Basis der N8-Theme-2-Farben |
| `n8gateway/web/static/n8-theme.js`, `n8-theme.css`, `n8-light.css` | N8 Theme 2: Farbprofile, Farbeditor, helles Profil Daylight |
| `n8gateway/web/n8_security.py` | Sicherheits-Header, API-Doku aus, kein `server`-Header |
| `update.sh` | Prüfung nach dem Update und Rollback (schreibt `data/update.result` im gemeinsamen Format) |
| `n8gateway/web/static/i18n-gateway.js` | die englischen Texte dieser Oberfläche (eigene Datei je Projekt; hier ist Deutsch die Grundsprache) |

### Sprache – neun Sprachen

<p align="center"><img src="screenshots/kopfleiste-franzoesisch.png" alt="Kopfleiste auf Französisch" width="95%"></p>

- Das Sprachmenü **🌐 DE ▾** steht in der Kopfleiste neben 🔗 Links und der Anmeldung, auch ohne Anmeldung – und unten im Anmeldefenster.
- **Neun Sprachen:** Deutsch, English, Français, Français (Belgique), Magyar, Svenska, Nederlands, Italiano, Español. Übersetzt mit den
  Fachbegriffen des Funkbetriebs (Rufzeichen → *indicatif / hívójel / anropssignal / roepnaam / nominativo / indicativo*, PTT,
  CTCSS, Squelch bleiben wie im Funkalltag).
- **Beim ersten Besuch gilt die Sprache des Browsers**, wenn es eine der neun ist, sonst Deutsch. Die Wahl gilt **sofort**, ohne Neuladen, und
  wird im Cookie `n8_lang` gespeichert. Cookies gelten für alle Ports eines Servers – wer auf diesem Server Französisch wählt, sieht auch die anderen
  N8schicht-Oberflächen auf diesem Server auf Französisch.
- Datum, Uhrzeit und Zahlen folgen der Sprache (z. B. `26/11/2026` auf Französisch, `2026. 11. 26.` auf Ungarisch).
- Für einen Link in einer bestimmten Sprache: `?lang=fr` (bzw. `de`, `en`, `fr-BE`, `hu`, `sv`, `nl`, `it`, `es`) an die Adresse hängen.
- Übersetzt wird die fertige Seite: Texte und die Attribute `title`, `placeholder`, `aria-label`, `alt`. Neue Inhalte (Live-Daten, Fenster)
  werden übersetzt, sobald sie erscheinen; auch Rückfragen (`confirm`) folgen der Sprache. Rufzeichen, Namen, Raum-/Kanal-/TG-Namen und Code bleiben, wie sie sind.
- **Technik:** Deutsch und Englisch sind immer geladen. Jede weitere Sprache liegt in einer eigenen Datei `n8-i18n-<sprache>.js` (rund 80 KB)
  und wird nur geladen, wenn sie gewählt ist – beim ersten Aufruf noch vor dem Anzeigen der Seite, damit nichts auf Deutsch aufblitzt.
  Die weiteren Sprachen sind nach dem englischen Text geordnet; ein deutscher Text wird erst ins Englische und dann in die Zielsprache übersetzt.
  Fehlt eine Übersetzung, erscheint der englische Text (Français (Belgique) nutzt zuerst die belgischen Abweichungen, dann Französisch).
- Fehlt ein deutsches oder englisches Wort: in `n8gateway/web/static/i18n-gateway.js` eine Zeile 'Deutscher Text': 'English text', – ohne führende Emojis und ohne Satzzeichen am Ende,
  Zahlen über die `rules` am Ende der Datei.

### Updates – überall gleich

| | |
|---|---|
| Prüfen | jede volle Stunde, auch ohne Anmeldung; installiert wird nur auf Knopfdruck |
| Hinweis | unter der Statusleiste, nur für Admins: *Update verfügbar: alt → neu* · Was ist neu? · Jetzt aktualisieren · Details · Später (ein Tag) |
| Installieren | Fenster mit Neuerungen, dann drei Schritte mit Fortschritt; die Seite lädt danach neu |
| Prüfung danach | die neue Version ruft ihre eigene Weboberfläche auf |
| Rollback | `update.sh` prüft die Weboberfläche per HTTP und stellt sonst die vorige Version wieder her |
| Ergebnis | *Letztes Update* in Admin → Updates: erfolgreich oder zurückgenommen, mit Zeit |

---

Weiter: [Betrieb](BETRIEB.md) · [Fehlersuche](FEHLERSUCHE.md)
