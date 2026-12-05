// N8 Gateway Image-Builder – Einstellungen für ein Image (was der Nutzer im Assistenten eingibt).
import 'boards.dart';

class BuildSettings {
  BuildSettings({
    required this.boardId,
    required this.variantId,
    this.hostname = 'n8gateway',
    this.rootPassword = '',
    this.wifiSsid = '',
    this.wifiKey = '',
    this.country = 'DE',
    this.timezone = 'Europe/Berlin',
    this.locale = 'de_DE.UTF-8',
    this.keyboard = 'de',
    this.staticIp = false,
    this.ip = '',
    this.prefix = 24,
    this.gateway = '',
    this.dns = '9.9.9.9 1.1.1.1',
    this.openSsh = false,
    this.title = 'N8 Gateway',
    this.port = 80,
    this.preset = '',
    this.branch = 'main',
    this.repo = '',
    this.distro = '',
  });

  String boardId, variantId, hostname, rootPassword, wifiSsid, wifiKey, country, timezone, locale, keyboard;
  bool staticIp, openSsh;
  String ip, gateway, dns, title, preset, branch, repo, distro;
  int prefix, port;

  bool get wifi => wifiSsid.isNotEmpty;

  /// Liste der Fehler (leer = alles in Ordnung). Texte auf Deutsch, für Oberfläche und CLI.
  List<String> validate(Catalog cat, {bool en = false}) {
    final e = <String>[];
    String m(String de, String english) => en ? english : de;
    Board? b;
    try {
      b = cat.board(boardId);
    } catch (_) {
      e.add(m('Unbekannte Platine „$boardId“', 'Unknown board "$boardId"'));
    }
    if (b != null && !b.variants.any((v) => v.id == variantId)) e.add(m('Unbekannte Modellvariante „$variantId“', 'Unknown model "$variantId"'));
    if (!RegExp(r'^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$').hasMatch(hostname)) {
      e.add(m('Gerätename: nur Buchstaben, Ziffern und Bindestrich (1–63 Zeichen, nicht am Anfang/Ende)',
          'Hostname: letters, digits and hyphen only (1–63 characters, not at start/end)'));
    }
    if (rootPassword.length < 8) e.add(m('System-Passwort: mindestens 8 Zeichen', 'System password: at least 8 characters'));
    if (rootPassword.contains('\n')) e.add(m('System-Passwort: keine Zeilenumbrüche', 'System password: no line breaks'));
    if (wifi) {
      if (wifiSsid.length > 32) e.add(m('WLAN-Name: höchstens 32 Zeichen', 'Wi-Fi name: at most 32 characters'));
      if (wifiKey.isNotEmpty && (wifiKey.length < 8 || wifiKey.length > 63)) e.add(m('WLAN-Passwort: 8 bis 63 Zeichen (oder leer für offenes WLAN)', 'Wi-Fi password: 8 to 63 characters (or empty for an open network)'));
      if (!RegExp(r'^[A-Z]{2}$').hasMatch(country)) e.add(m('Ländercode: zwei Großbuchstaben, z. B. DE', 'Country code: two capital letters, e.g. DE'));
    }
    if (staticIp) {
      if (!isIpv4(ip)) e.add(m('Feste IP-Adresse ist ungültig', 'Static IP address is invalid'));
      if (!isIpv4(gateway)) e.add(m('Router/Gateway-Adresse ist ungültig', 'Router/gateway address is invalid'));
      if (prefix < 8 || prefix > 30) e.add(m('Netzmaske: Präfix 8 bis 30', 'Netmask: prefix 8 to 30'));
      if (dns.trim().split(RegExp(r'\s+')).any((d) => !isIpv4(d))) e.add(m('DNS-Server: IPv4-Adressen mit Leerzeichen getrennt', 'DNS servers: IPv4 addresses separated by spaces'));
    }
    if (port < 1 || port > 65535) e.add(m('Port: 1 bis 65535', 'Port: 1 to 65535'));
    if (title.trim().isEmpty) e.add(m('Titel darf nicht leer sein', 'Title must not be empty'));
    if (!RegExp(r'^[A-Za-z0-9._/-]+$').hasMatch(branch)) e.add(m('Zweig (Branch) ist ungültig', 'Branch name is invalid'));
    if (preset.isNotEmpty && !cat.presets.containsKey(preset)) e.add(m('Unbekannte Vorbelegung „$preset“', 'Unknown preset "$preset"'));
    if (!timezone.contains('/') && timezone != 'UTC') e.add(m('Zeitzone z. B. Europe/Berlin', 'Time zone e.g. Europe/Berlin'));
    return e;
  }

  /// Werte für dietpi.txt (Vorlage aus boards.json, Platzhalter ersetzt)
  Map<String, String> dietpiValues(Catalog cat, Board board) {
    final ph = <String, String>{
      'PASSWORD': rootPassword,
      'LOCALE': locale,
      'KEYBOARD': keyboard,
      'TIMEZONE': timezone,
      'WIFI': wifi ? '1' : '0',
      'COUNTRY': country,
      'STATIC': staticIp ? '1' : '0',
      'STATIC_IP': ip,
      'STATIC_GATEWAY': gateway,
      'STATIC_DNS': dns.trim(),
      'HOSTNAME': hostname,
      'SSH': openSsh ? '-2' : '-1',
      'SERIAL_CONSOLE': board.serialConsole.toString(),
    };
    final out = <String, String>{};
    for (final kv in cat.dietpiSettings.entries) {
      if (!staticIp && kv.key.startsWith('AUTO_SETUP_NET_STATIC_')) continue;
      out[kv.key] = kv.value.replaceAllMapped(RegExp(r'\{\{([A-Z_]+)\}\}'), (m) {
        final v = ph[m[1]];
        if (v == null) throw StateError('Platzhalter {{${m[1]}}} unbekannt');
        return v;
      });
    }
    if (staticIp) out['AUTO_SETUP_NET_STATIC_MASK'] = prefixToMask(prefix);
    out.addAll(board.dietpiTxt);   // z. B. analoger Ton: CONFIG_SOUNDCARD=h3-analogue (wie dietpi-config)
    return out;
  }

  Map<String, Object?> toJson() => {
        'board': boardId,
        'variant': variantId,
        'hostname': hostname,
        'wifi_ssid': wifiSsid,
        'country': country,
        'timezone': timezone,
        'locale': locale,
        'keyboard': keyboard,
        'static': staticIp,
        'ip': ip,
        'prefix': prefix,
        'gateway': gateway,
        'dns': dns,
        'openssh': openSsh,
        'title': title,
        'port': port,
        'preset': preset,
        'branch': branch,
        'distro': distro,
      };
}

bool isIpv4(String s) {
  final p = s.trim().split('.');
  if (p.length != 4) return false;
  return p.every((x) {
    final n = int.tryParse(x);
    return n != null && n >= 0 && n <= 255 && x == '$n';
  });
}

String prefixToMask(int prefix) {
  final m = prefix == 0 ? 0 : (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF;
  return [24, 16, 8, 0].map((s) => (m >> s) & 0xFF).join('.');
}
