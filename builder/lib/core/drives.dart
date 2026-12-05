// N8 Gateway Image-Builder – Laufwerke finden, auf die ein Image geschrieben werden darf (SD-Karten, USB-Kartenleser).
//
// Systemlaufwerke (Startplatte, Laufwerk mit /, /boot, /home, Swap bzw. Windows-Start-/Systemplatte) erscheinen nie.
// Interne Platten und sehr große Laufwerke (> 256 GB) nur mit „alle Laufwerke zeigen“ – und auch dann nie Systemplatten.
//
//   Linux:   lsblk -J -b -o NAME,PATH,SIZE,TYPE,RM,HOTPLUG,TRAN,MODEL,VENDOR,RO,MOUNTPOINT
//   macOS:   diskutil list -plist external physical  +  diskutil info -plist /dev/diskN
//   Windows: Get-Disk (PowerShell) als JSON
import 'dart:convert';
import 'dart:io';

/// Größer als das gilt ein Laufwerk nicht mehr als SD-Karte (wird nur mit „alle zeigen“ angeboten).
const largeDriveBytes = 256 * 1000 * 1000 * 1000;

class Drive {
  Drive({
    required this.device,
    required this.name,
    required this.size,
    this.bus = '',
    this.removable = false,
    this.system = false,
    this.readOnly = false,
    this.mounts = const [],
    this.systemReason = '',
  });

  /// Linux /dev/sdb, macOS /dev/disk4, Windows \\.\PhysicalDrive2
  final String device;
  final String name;
  final int size;
  final String bus;
  final bool removable;
  final bool system;
  final bool readOnly;
  final List<String> mounts;
  final String systemReason;

  /// Windows: Nummer der Platte (für Get-Disk -Number)
  int? get windowsNumber {
    final m = RegExp(r'PhysicalDrive(\d+)$', caseSensitive: false).firstMatch(device);
    return m == null ? null : int.parse(m.group(1)!);
  }

  bool get large => size > largeDriveBytes;

  /// Darf hierauf geschrieben werden? [all]: auch interne bzw. große Laufwerke (nie Systemlaufwerke).
  bool eligible({bool all = false}) => !system && !readOnly && size > 0 && (all || (removable && !large));

  String get sizeText => formatBytes(size);
  String get label => '${name.isEmpty ? device : name} · $sizeText${bus.isEmpty ? '' : ' · ${bus.toUpperCase()}'}';

  @override
  String toString() => '$device ($label)';
}

String formatBytes(int b) {
  if (b >= 1000 * 1000 * 1000) return '${(b / 1e9).toStringAsFixed(b >= 100e9 ? 0 : 1).replaceAll('.', ',')} GB';
  if (b >= 1000 * 1000) return '${(b / 1e6).toStringAsFixed(0)} MB';
  return '${(b / 1e3).toStringAsFixed(0)} kB';
}

// ------------------------------------------------------------ Linux
const _sysMounts = {'/', '/boot', '/boot/efi', '/boot/firmware', '/efi', '/home', '/usr', '/var', '/opt', '/srv', '/nix', '[SWAP]'};

bool _truthy(Object? v) => v == true || v == 1 || v == '1' || v == 'true';
int _int(Object? v) => v is int ? v : (v is num ? v.toInt() : int.tryParse('${v ?? ''}'.trim()) ?? 0);

List<Drive> parseLsblk(String json) {
  final root = jsonDecode(json) as Map<String, dynamic>;
  final out = <Drive>[];
  for (final d in (root['blockdevices'] as List? ?? const [])) {
    final m = d as Map<String, dynamic>;
    if (m['type'] != 'disk') continue;
    final name = '${m['name'] ?? ''}';
    if (RegExp(r'^(loop|ram|zram|sr|fd|nbd|md|dm-)').hasMatch(name) || RegExp(r'boot\d+$|rpmb$').hasMatch(name)) continue;
    final mounts = <String>[];
    void collect(Map<String, dynamic> n) {
      for (final k in ['mountpoint', 'mountpoints']) {
        final v = n[k];
        if (v is String && v.isNotEmpty) mounts.add(v);
        if (v is List) mounts.addAll(v.whereType<String>().where((s) => s.isNotEmpty));
      }
      for (final c in (n['children'] as List? ?? const [])) {
        collect(c as Map<String, dynamic>);
      }
    }

    collect(m);
    final sys = mounts.where((p) => _sysMounts.contains(p) || p.startsWith('/boot')).toList();
    final tran = '${m['tran'] ?? ''}'.toLowerCase();
    final model = [m['vendor'], m['model']].where((s) => s != null && '$s'.trim().isNotEmpty).map((s) => '$s'.trim()).join(' ');
    out.add(Drive(
      device: '${m['path'] ?? '/dev/$name'}',
      name: model.isNotEmpty ? model : (name.startsWith('mmcblk') ? 'SD-Karte' : name),
      size: _int(m['size']),
      bus: tran.isNotEmpty ? tran : (name.startsWith('mmcblk') ? 'mmc' : ''),
      removable: _truthy(m['rm']) || _truthy(m['hotplug']) || {'usb', 'mmc', 'sdio', 'ieee1394'}.contains(tran) || name.startsWith('mmcblk'),
      system: sys.isNotEmpty,
      systemReason: sys.isEmpty ? '' : 'eingehängt als ${sys.join(', ')}',
      readOnly: _truthy(m['ro']),
      mounts: mounts,
    ));
  }
  return out;
}

// ------------------------------------------------------------ macOS (Property-Listen)
/// Kleiner Leser für XML-Property-Listen (dict, array, string, integer, real, true, false, data, date).
Object? parsePlist(String xml) {
  final tokens = RegExp(r'<(/?)(\w+)(/?)>([^<]*)').allMatches(xml).toList();
  var i = 0;
  Object? value() {
    while (i < tokens.length) {
      final t = tokens[i];
      final close = t.group(1) == '/', tag = t.group(2)!, selfClose = t.group(3) == '/';
      if (close || tag == 'plist' || tag == 'key') {
        i++;
        continue;
      }
      i++;
      String text() => _xmlText(t.group(4) ?? '');
      switch (tag) {
        case 'true':
          return true;
        case 'false':
          return false;
        case 'string' || 'data' || 'date':
          if (selfClose) return '';
          final s = text();
          i++; // </string>
          return s;
        case 'integer':
          final v = int.tryParse(text().trim()) ?? 0;
          i++;
          return v;
        case 'real':
          final v = double.tryParse(text().trim()) ?? 0;
          i++;
          return v;
        case 'array':
          final l = <Object?>[];
          if (selfClose) return l;
          while (i < tokens.length && !(tokens[i].group(1) == '/' && tokens[i].group(2) == 'array')) {
            l.add(value());
          }
          i++;
          return l;
        case 'dict':
          final d = <String, Object?>{};
          if (selfClose) return d;
          while (i < tokens.length && !(tokens[i].group(1) == '/' && tokens[i].group(2) == 'dict')) {
            final k = tokens[i];
            if (k.group(2) == 'key' && k.group(1) != '/') {
              final key = _xmlText(k.group(4) ?? '');
              i += 2; // <key>…</key>
              d[key] = value();
            } else {
              i++;
            }
          }
          i++;
          return d;
      }
    }
    return null;
  }

  return value();
}

String _xmlText(String s) =>
    s.replaceAll('&lt;', '<').replaceAll('&gt;', '>').replaceAll('&quot;', '"').replaceAll('&apos;', "'").replaceAll('&amp;', '&');

/// [listPlist]: `diskutil list -plist external physical`, [info]: `diskutil info -plist` je Platte, [bootDisk]: Platte mit /
List<Drive> parseDiskutil(String listPlist, Map<String, String> info, {String bootDisk = ''}) {
  final root = parsePlist(listPlist);
  final whole = (root is Map ? root['WholeDisks'] : null) as List? ?? const [];
  final out = <Drive>[];
  for (final w in whole.whereType<String>()) {
    final p = parsePlist(info[w] ?? '');
    final m = p is Map ? p : const {};
    final internal = m['Internal'] == true;
    final virtual = '${m['VirtualOrPhysical'] ?? ''}' == 'Virtual';
    final isBoot = w == bootDisk;
    out.add(Drive(
      device: '/dev/$w',
      name: '${m['MediaName'] ?? m['IORegistryEntryName'] ?? w}'.trim(),
      size: _int(m['TotalSize'] ?? m['Size']),
      bus: '${m['BusProtocol'] ?? ''}',
      removable: !internal && (m['RemovableMedia'] == true || m['Ejectable'] == true || m['Removable'] == true ||
          '${m['BusProtocol']}' == 'USB' || '${m['BusProtocol']}'.contains('Secure Digital')),
      system: internal || virtual || isBoot,
      systemReason: isBoot ? 'Startlaufwerk' : (internal ? 'internes Laufwerk' : (virtual ? 'virtuelles Laufwerk' : '')),
      readOnly: m['WritableMedia'] == false,
    ));
  }
  return out;
}

// ------------------------------------------------------------ Windows
// ohne doppelte Anführungszeichen – die übersteht die Windows-Kommandozeile nicht zuverlässig
const windowsListCommand = r'''Get-Disk | Select-Object Number,FriendlyName,Size,@{n='Bus';e={[string]$_.BusType}},IsBoot,IsSystem,IsReadOnly,IsOffline | ConvertTo-Json -Compress''';
const _winBusNames = {7: 'USB', 12: 'SD', 13: 'MMC', 11: 'SATA', 17: 'NVMe', 8: 'RAID', 10: 'SAS', 15: 'Virtual'};

List<Drive> parseWindowsDisks(String json) {
  if (json.trim().isEmpty) return [];
  final v = jsonDecode(json);
  final list = v is List ? v : [v];
  final out = <Drive>[];
  for (final e in list.whereType<Map<String, dynamic>>()) {
    var bus = '${e['Bus'] ?? e['BusType'] ?? ''}';
    final n = int.tryParse(bus);
    if (n != null) bus = _winBusNames[n] ?? bus;
    final boot = _truthy(e['IsBoot']), sys = _truthy(e['IsSystem']);
    out.add(Drive(
      device: r'\\.\PhysicalDrive' '${_int(e['Number'])}',
      name: '${e['FriendlyName'] ?? 'Laufwerk ${e['Number']}'}'.trim(),
      size: _int(e['Size']),
      bus: bus,
      removable: {'USB', 'SD', 'MMC', '1394'}.contains(bus.toUpperCase()),
      system: boot || sys,
      systemReason: boot ? 'Startlaufwerk' : (sys ? 'Systemlaufwerk' : ''),
      readOnly: _truthy(e['IsReadOnly']) || _truthy(e['IsOffline']),
    ));
  }
  return out;
}

// ------------------------------------------------------------ Abfrage
class DriveListError implements Exception {
  DriveListError(this.message);
  final String message;
  @override
  String toString() => message;
}

/// Alle Laufwerke des Rechners (auch Systemlaufwerke – mit `system: true`). Filtern mit [Drive.eligible].
Future<List<Drive>> listDrives() async {
  if (Platform.isLinux) {
    final r = await Process.run('lsblk', ['-J', '-b', '-o', 'NAME,PATH,SIZE,TYPE,RM,HOTPLUG,TRAN,MODEL,VENDOR,RO,MOUNTPOINT']);
    if (r.exitCode != 0) throw DriveListError('lsblk: ${r.stderr}'.trim());
    return parseLsblk('${r.stdout}');
  }
  if (Platform.isMacOS) {
    final l = await Process.run('diskutil', ['list', '-plist', 'external', 'physical']);
    if (l.exitCode != 0) throw DriveListError('diskutil: ${l.stderr}'.trim());
    final root = parsePlist('${l.stdout}');
    final info = <String, String>{};
    for (final w in ((root is Map ? root['WholeDisks'] : null) as List? ?? const []).whereType<String>()) {
      final r = await Process.run('diskutil', ['info', '-plist', '/dev/$w']);
      if (r.exitCode == 0) info[w] = '${r.stdout}';
    }
    var boot = '';
    final b = await Process.run('diskutil', ['info', '-plist', '/']);
    final bp = parsePlist('${b.stdout}');
    if (bp is Map) boot = '${bp['ParentWholeDisk'] ?? ''}';
    return parseDiskutil('${l.stdout}', info, bootDisk: boot);
  }
  if (Platform.isWindows) {
    final r = await Process.run('powershell', ['-NoProfile', '-NonInteractive', '-Command', windowsListCommand]);
    if (r.exitCode != 0) throw DriveListError('Get-Disk: ${r.stderr}'.trim());
    return parseWindowsDisks('${r.stdout}');
  }
  throw DriveListError('Dieses System wird nicht unterstützt');
}
