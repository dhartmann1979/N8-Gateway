// N8 Image-Builder – Einstellungen für ein Image (was der Nutzer im Assistenten eingibt).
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
  List<String> validate(Catalog cat) {
    final e = <String>[];
    Board? b;
    try {
      b = cat.board(boardId);
    } catch (_) {
      e.add('Unbekannte Platine „$boardId“');
    }
    if (b != null && !b.variants.any((v) => v.id == variantId)) e.add('Unbekannte Modellvariante „$variantId“');
    if (!RegExp(r'^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$').hasMatch(hostname)) {
      e.add('Gerätename: nur Buchstaben, Ziffern und Bindestrich (1–63 Zeichen, nicht am Anfang/Ende)');
    }
    if (rootPassword.length < 8) e.add('System-Passwort: mindestens 8 Zeichen');
    if (rootPassword.contains('\n')) e.add('System-Passwort: keine Zeilenumbrüche');
    if (wifi) {
      if (wifiSsid.length > 32) e.add('WLAN-Name: höchstens 32 Zeichen');
      if (wifiKey.isNotEmpty && (wifiKey.length < 8 || wifiKey.length > 63)) e.add('WLAN-Passwort: 8 bis 63 Zeichen (oder leer für offenes WLAN)');
      if (!RegExp(r'^[A-Z]{2}$').hasMatch(country)) e.add('Ländercode: zwei Großbuchstaben, z. B. DE');
    }
    if (staticIp) {
      if (!isIpv4(ip)) e.add('Feste IP-Adresse ist ungültig');
      if (!isIpv4(gateway)) e.add('Router/Gateway-Adresse ist ungültig');
      if (prefix < 8 || prefix > 30) e.add('Netzmaske: Präfix 8 bis 30');
      if (dns.trim().split(RegExp(r'\s+')).any((d) => !isIpv4(d))) e.add('DNS-Server: IPv4-Adressen mit Leerzeichen getrennt');
    }
    if (port < 1 || port > 65535) e.add('Port: 1 bis 65535');
    if (title.trim().isEmpty) e.add('Titel darf nicht leer sein');
    if (!RegExp(r'^[A-Za-z0-9._/-]+$').hasMatch(branch)) e.add('Zweig (Branch) ist ungültig');
    if (preset.isNotEmpty && !cat.presets.containsKey(preset)) e.add('Unbekannte Vorbelegung „$preset“');
    if (!timezone.contains('/') && timezone != 'UTC') e.add('Zeitzone z. B. Europe/Berlin');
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
