// N8 Gateway Image-Builder – kleiner FAT12/16/32-Treiber für das Stammverzeichnis einer Partition im Image.
//
// Wozu: DietPi legt seine Einstellungsdateien (dietpi.txt, dietpi-wifi.txt, dietpiEnv.txt, config.txt …)
// in eine FAT-Partition – bei Raspberry Pi die Boot-Partition, bei allen anderen Platinen die 1 MiB große
// Partition „DIETPISETUP“ am Ende. Diese Dateien ändern wir direkt im Image, BEVOR es auf die Karte kommt.
// So braucht es weder Administratorrechte zum Einhängen noch fremde Werkzeuge – unter Windows, macOS und
// Linux gleich. Unterstützt: Dateien im Stammverzeichnis lesen, ersetzen und neu anlegen (mit langen Namen).
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

class FatError implements Exception {
  FatError(this.message);
  final String message;
  @override
  String toString() => 'FAT: $message';
}

class FatEntry {
  FatEntry({
    required this.name,
    required this.shortName,
    required this.attr,
    required this.firstCluster,
    required this.size,
    required this.slot,
    required this.lfnSlots,
    required this.modified,
  });

  final String name;
  final String shortName;
  final int attr;
  final int firstCluster;
  final int size;

  /// Index des 8.3-Eintrags im Stammverzeichnis
  final int slot;

  /// Indizes der zugehörigen LFN-Einträge (davor)
  final List<int> lfnSlots;
  final DateTime modified;

  bool get isDir => attr & 0x10 != 0;
  bool get isVolumeLabel => attr & 0x08 != 0 && attr != 0x0F;
}

class FatVolume {
  FatVolume._(this._f, this.base);

  final RandomAccessFile _f;

  /// Byte-Offset der Partition im Image
  final int base;

  late int bytesPerSector, sectorsPerCluster, reservedSectors, numFats, rootEntries, totalSectors, fatSectors;
  late int fatType; // 12, 16, 32
  late int rootCluster; // nur FAT32
  late int fsInfoSector; // nur FAT32
  late int clusterCount;
  late String label;
  late Uint8List _fat; // erste FAT-Kopie im Speicher
  bool _fatDirty = false;

  int get clusterSize => bytesPerSector * sectorsPerCluster;
  int get _fatStart => reservedSectors * bytesPerSector;
  int get _rootDirStart => (reservedSectors + numFats * fatSectors) * bytesPerSector; // FAT12/16
  int get _rootDirSectors => ((rootEntries * 32) + bytesPerSector - 1) ~/ bytesPerSector;
  int get _dataStart => _rootDirStart + _rootDirSectors * bytesPerSector;
  int get _eoc => fatType == 12 ? 0xFFF : (fatType == 16 ? 0xFFFF : 0x0FFFFFFF);
  int get _eocMin => fatType == 12 ? 0xFF8 : (fatType == 16 ? 0xFFF8 : 0x0FFFFFF8);

  static FatVolume open(RandomAccessFile f, int base) {
    final v = FatVolume._(f, base);
    v._readBootSector();
    return v;
  }

  /// true, wenn an [offset] ein FAT-Bootsektor liegt
  static bool probe(RandomAccessFile f, int offset) {
    try {
      final b = _readAt(f, offset, 512);
      if (b.length < 512) return false;
      final bd = ByteData.sublistView(b);
      final bps = bd.getUint16(11, Endian.little);
      final spc = b[13];
      final fats = b[16];
      final okSig = b[510] == 0x55 && b[511] == 0xAA;
      return okSig && const [512, 1024, 2048, 4096].contains(bps) && spc > 0 && (spc & (spc - 1)) == 0 && fats >= 1 && fats <= 4;
    } catch (_) {
      return false;
    }
  }

  static Uint8List _readAt(RandomAccessFile f, int pos, int len) {
    f.setPositionSync(pos);
    return f.readSync(len);
  }

  Uint8List _read(int pos, int len) => _readAt(_f, base + pos, len);

  void _write(int pos, List<int> data) {
    _f.setPositionSync(base + pos);
    _f.writeFromSync(data);
  }

  void _readBootSector() {
    final b = _read(0, 512);
    final bd = ByteData.sublistView(b);
    if (!probe(_f, base)) throw FatError('keine FAT-Partition an Offset $base');
    bytesPerSector = bd.getUint16(11, Endian.little);
    sectorsPerCluster = b[13];
    reservedSectors = bd.getUint16(14, Endian.little);
    numFats = b[16];
    rootEntries = bd.getUint16(17, Endian.little);
    final ts16 = bd.getUint16(19, Endian.little);
    totalSectors = ts16 != 0 ? ts16 : bd.getUint32(32, Endian.little);
    final fs16 = bd.getUint16(22, Endian.little);
    fatSectors = fs16 != 0 ? fs16 : bd.getUint32(36, Endian.little);
    final dataSectors = totalSectors - (reservedSectors + numFats * fatSectors + _rootDirSectors);
    clusterCount = dataSectors ~/ sectorsPerCluster;
    // Typ nach Microsoft-Regel allein aus der Clusterzahl
    fatType = clusterCount < 4085 ? 12 : (clusterCount < 65525 ? 16 : 32);
    if (fatType == 32) {
      rootCluster = bd.getUint32(44, Endian.little);
      fsInfoSector = bd.getUint16(48, Endian.little);
      label = latin1.decode(b.sublist(71, 82)).trim();
    } else {
      rootCluster = 0;
      fsInfoSector = 0;
      label = b[38] == 0x29 ? latin1.decode(b.sublist(43, 54)).trim() : '';
    }
    _fat = _read(_fatStart, fatSectors * bytesPerSector);
  }

  // ------------------------------------------------------------------ FAT-Tabelle
  int _get(int n) {
    switch (fatType) {
      case 12:
        final o = n + (n >> 1);
        final v = _fat[o] | (_fat[o + 1] << 8);
        return n.isOdd ? v >> 4 : v & 0xFFF;
      case 16:
        return _fat[n * 2] | (_fat[n * 2 + 1] << 8);
      default:
        final o = n * 4;
        return (_fat[o] | (_fat[o + 1] << 8) | (_fat[o + 2] << 16) | (_fat[o + 3] << 24)) & 0x0FFFFFFF;
    }
  }

  void _set(int n, int value) {
    _fatDirty = true;
    switch (fatType) {
      case 12:
        final o = n + (n >> 1);
        if (n.isOdd) {
          _fat[o] = (_fat[o] & 0x0F) | ((value << 4) & 0xF0);
          _fat[o + 1] = (value >> 4) & 0xFF;
        } else {
          _fat[o] = value & 0xFF;
          _fat[o + 1] = (_fat[o + 1] & 0xF0) | ((value >> 8) & 0x0F);
        }
      case 16:
        _fat[n * 2] = value & 0xFF;
        _fat[n * 2 + 1] = (value >> 8) & 0xFF;
      default:
        final o = n * 4;
        final keep = _fat[o + 3] & 0xF0; // obere 4 Bit sind reserviert
        _fat[o] = value & 0xFF;
        _fat[o + 1] = (value >> 8) & 0xFF;
        _fat[o + 2] = (value >> 16) & 0xFF;
        _fat[o + 3] = keep | ((value >> 24) & 0x0F);
    }
  }

  List<int> _chain(int first) {
    final out = <int>[];
    var c = first;
    while (c >= 2 && c < _eocMin && c < clusterCount + 2) {
      if (out.length > clusterCount) throw FatError('Cluster-Kette defekt (Schleife)');
      out.add(c);
      c = _get(c);
    }
    return out;
  }

  int _clusterPos(int c) => _dataStart + (c - 2) * clusterSize;

  List<int> _allocate(int count) {
    final got = <int>[];
    for (var c = 2; c < clusterCount + 2 && got.length < count; c++) {
      if (_get(c) == 0) got.add(c);
    }
    if (got.length < count) throw FatError('kein Platz mehr in der Partition ($label)');
    for (var i = 0; i < got.length; i++) {
      _set(got[i], i == got.length - 1 ? _eoc : got[i + 1]);
    }
    return got;
  }

  void _free(int first) {
    for (final c in _chain(first)) {
      _set(c, 0);
    }
  }

  void _flushFat() {
    if (!_fatDirty) return;
    for (var i = 0; i < numFats; i++) {
      _write(_fatStart + i * fatSectors * bytesPerSector, _fat);
    }
    if (fatType == 32 && fsInfoSector > 0 && fsInfoSector != 0xFFFF) {
      // Freie Cluster als „unbekannt“ markieren – das System zählt beim nächsten Einhängen neu
      final p = fsInfoSector * bytesPerSector;
      final fsi = _read(p, 512);
      if (ByteData.sublistView(fsi).getUint32(0, Endian.little) == 0x41615252) {
        _write(p + 488, [0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]);
      }
    }
    _fatDirty = false;
  }

  // ------------------------------------------------------------------ Stammverzeichnis
  /// Byte-Position jedes 32-Byte-Slots im Stammverzeichnis
  List<int> _rootSlots() {
    if (fatType != 32) {
      return List.generate(rootEntries, (i) => _rootDirStart + i * 32);
    }
    final out = <int>[];
    for (final c in _chain(rootCluster)) {
      final p = _clusterPos(c);
      for (var i = 0; i < clusterSize ~/ 32; i++) {
        out.add(p + i * 32);
      }
    }
    return out;
  }

  Uint8List _readSlots(List<int> slots) {
    final out = Uint8List(slots.length * 32);
    if (slots.isEmpty) return out;
    // zusammenhängende Bereiche am Stück lesen
    var i = 0;
    while (i < slots.length) {
      var j = i;
      while (j + 1 < slots.length && slots[j + 1] == slots[j] + 32) {
        j++;
      }
      out.setRange(i * 32, (j + 1) * 32, _read(slots[i], (j - i + 1) * 32));
      i = j + 1;
    }
    return out;
  }

  static DateTime _fatTime(int date, int time) {
    if (date == 0) return DateTime(1980);
    return DateTime(1980 + (date >> 9), ((date >> 5) & 0xF).clamp(1, 12), (date & 0x1F).clamp(1, 31), time >> 11,
        (time >> 5) & 0x3F, (time & 0x1F) * 2);
  }

  List<FatEntry> list() {
    final slots = _rootSlots();
    final raw = _readSlots(slots);
    final out = <FatEntry>[];
    final lfnParts = <int, String>{};
    final lfnSlots = <int>[];
    var lfnSum = -1;
    for (var i = 0; i < slots.length; i++) {
      final e = Uint8List.sublistView(raw, i * 32, i * 32 + 32);
      if (e[0] == 0x00) break;
      if (e[0] == 0xE5) {
        lfnParts.clear();
        lfnSlots.clear();
        continue;
      }
      final attr = e[11];
      if (attr == 0x0F) {
        if (e[0] & 0x40 != 0) {
          lfnParts.clear();
          lfnSlots.clear();
          lfnSum = e[13];
        }
        final units = <int>[];
        for (final r in const [
          [1, 11],
          [14, 26],
          [28, 32]
        ]) {
          for (var k = r[0]; k < r[1]; k += 2) {
            units.add(e[k] | (e[k + 1] << 8));
          }
        }
        final end = units.indexWhere((u) => u == 0x0000 || u == 0xFFFF);
        lfnParts[e[0] & 0x1F] = String.fromCharCodes(end < 0 ? units : units.sublist(0, end));
        lfnSlots.add(i);
        continue;
      }
      final bd = ByteData.sublistView(e);
      final base8 = latin1.decode(e.sublist(0, 8)).trimRight();
      final ext3 = latin1.decode(e.sublist(8, 11)).trimRight();
      final short = ext3.isEmpty ? base8 : '$base8.$ext3';
      String name;
      if (lfnParts.isNotEmpty && lfnSum == _checksum(e.sublist(0, 11))) {
        final keys = lfnParts.keys.toList()..sort();
        name = keys.map((k) => lfnParts[k]).join();
      } else {
        final nt = e[12];
        final b = nt & 0x08 != 0 ? base8.toLowerCase() : base8;
        final x = nt & 0x10 != 0 ? ext3.toLowerCase() : ext3;
        name = x.isEmpty ? b : '$b.$x';
      }
      final hi = fatType == 32 ? bd.getUint16(20, Endian.little) : 0;
      out.add(FatEntry(
        name: name,
        shortName: short,
        attr: attr,
        firstCluster: (hi << 16) | bd.getUint16(26, Endian.little),
        size: bd.getUint32(28, Endian.little),
        slot: i,
        lfnSlots: List.of(lfnSlots),
        modified: _fatTime(bd.getUint16(24, Endian.little), bd.getUint16(22, Endian.little)),
      ));
      lfnParts.clear();
      lfnSlots.clear();
    }
    return out;
  }

  FatEntry? find(String name) {
    final n = name.toLowerCase();
    for (final e in list()) {
      if (!e.isVolumeLabel && (e.name.toLowerCase() == n || e.shortName.toLowerCase() == n)) return e;
    }
    return null;
  }

  Uint8List? readFile(String name) {
    final e = find(name);
    if (e == null || e.isDir) return null;
    final out = BytesBuilder(copy: false);
    var left = e.size;
    for (final c in _chain(e.firstCluster)) {
      if (left <= 0) break;
      final n = left < clusterSize ? left : clusterSize;
      out.add(_read(_clusterPos(c), n));
      left -= n;
    }
    if (left > 0) throw FatError('Datei $name ist kürzer als angegeben (Kette zu kurz)');
    return out.takeBytes();
  }

  String? readText(String name) {
    final b = readFile(name);
    return b == null ? null : utf8.decode(b, allowMalformed: true);
  }

  void writeText(String name, String text, {DateTime? modified}) => writeFile(name, utf8.encode(text), modified: modified);

  /// Legt [name] im Stammverzeichnis an oder ersetzt den Inhalt. [modified] setzt die Änderungszeit
  /// (wichtig: DietPi übernimmt Dateien aus DIETPISETUP nur, wenn sie neuer sind).
  void writeFile(String name, List<int> data, {DateTime? modified}) {
    final when = modified ?? DateTime.now();
    final existing = find(name);
    if (existing != null && existing.isDir) throw FatError('$name ist ein Verzeichnis');
    if (existing != null && existing.firstCluster >= 2) _free(existing.firstCluster);

    final need = (data.length + clusterSize - 1) ~/ clusterSize;
    final clusters = need == 0 ? <int>[] : _allocate(need);
    for (var i = 0; i < clusters.length; i++) {
      final chunk = Uint8List(clusterSize);
      final s = i * clusterSize;
      final e = (s + clusterSize) > data.length ? data.length : s + clusterSize;
      chunk.setRange(0, e - s, data, s);
      _write(_clusterPos(clusters[i]), chunk);
    }
    final first = clusters.isEmpty ? 0 : clusters.first;

    if (existing != null) {
      final slots = _rootSlots();
      final pos = slots[existing.slot];
      final e = _read(pos, 32);
      _fillEntry(e, first, data.length, when, keepCreate: true);
      _write(pos, e);
    } else {
      _createEntry(name, first, data.length, when);
    }
    _flushFat();
  }

  void _fillEntry(Uint8List e, int first, int size, DateTime when, {bool keepCreate = false}) {
    final bd = ByteData.sublistView(e);
    final date = ((when.year - 1980).clamp(0, 127) << 9) | (when.month << 5) | when.day;
    final time = (when.hour << 11) | (when.minute << 5) | (when.second ~/ 2);
    if (!keepCreate) {
      bd.setUint16(14, time, Endian.little);
      bd.setUint16(16, date, Endian.little);
    }
    bd.setUint16(18, date, Endian.little); // letzter Zugriff
    bd.setUint16(20, fatType == 32 ? (first >> 16) & 0xFFFF : 0, Endian.little);
    bd.setUint16(22, time, Endian.little);
    bd.setUint16(24, date, Endian.little);
    bd.setUint16(26, first & 0xFFFF, Endian.little);
    bd.setUint32(28, size, Endian.little);
    e[11] = (e[11] & 0x10) | 0x20; // Archiv
  }

  static int _checksum(List<int> sfn) {
    var sum = 0;
    for (final c in sfn) {
      sum = (((sum & 1) << 7) + (sum >> 1) + c) & 0xFF;
    }
    return sum;
  }

  static const _invalid = '"*+,/:;<=>?[\\]|';

  /// 8.3-Name (11 Bytes) und ob ein langer Name nötig ist
  (List<int>, bool) _shortName(String name, Set<String> taken) {
    String clean(String s) {
      final b = StringBuffer();
      for (final r in s.toUpperCase().runes) {
        final ch = String.fromCharCode(r);
        if (r < 0x20 || r > 0x7E || _invalid.contains(ch)) {
          b.write('_');
        } else if (ch != ' ' && ch != '.') {
          b.write(ch);
        }
      }
      return b.toString();
    }

    final dot = name.lastIndexOf('.');
    final rawBase = dot > 0 ? name.substring(0, dot) : name;
    final rawExt = dot > 0 ? name.substring(dot + 1) : '';
    final base = clean(rawBase);
    final ext = clean(rawExt);
    final fits = base.isNotEmpty &&
        base.length <= 8 &&
        ext.length <= 3 &&
        base == rawBase.toUpperCase() &&
        ext == rawExt.toUpperCase() &&
        !rawBase.contains('.');
    String pad(String s, int n) => s.padRight(n).substring(0, n);
    final exactUpper = fits && rawBase == rawBase.toUpperCase() && rawExt == rawExt.toUpperCase();
    if (fits && !taken.contains('${pad(base, 8)}${pad(ext, 3)}')) {
      return (latin1.encode('${pad(base, 8)}${pad(ext, 3)}'), !exactUpper);
    }
    for (var n = 1; n < 1000000; n++) {
      final tail = '~$n';
      final b = (base.isEmpty ? 'N8' : base);
      final cut = b.length > 8 - tail.length ? b.substring(0, 8 - tail.length) : b;
      final cand = '${pad('$cut$tail', 8)}${pad(ext, 3)}';
      if (!taken.contains(cand)) return (latin1.encode(cand), true);
    }
    throw FatError('kein freier Kurzname für $name');
  }

  void _createEntry(String name, int first, int size, DateTime when) {
    if (name.isEmpty || name.length > 255 || name.contains('/') || name.contains('\\')) throw FatError('ungültiger Dateiname $name');
    final entries = list();
    final taken = entries.map((e) {
      final p = e.shortName.split('.');
      return '${p[0].padRight(8)}${(p.length > 1 ? p[1] : '').padRight(3)}';
    }).toSet();
    final (sfn, needLfn) = _shortName(name, taken);
    final units = name.codeUnits;
    final lfnCount = needLfn ? (units.length + 12) ~/ 13 : 0;
    final total = lfnCount + 1;

    var slots = _rootSlots();
    var raw = _readSlots(slots);
    int findRun() {
      var run = 0;
      for (var i = 0; i < slots.length; i++) {
        final b = raw[i * 32];
        if (b == 0x00 || b == 0xE5) {
          run++;
          if (run == total) return i - total + 1;
        } else {
          run = 0;
        }
      }
      return -1;
    }

    var at = findRun();
    if (at < 0) {
      if (fatType != 32) throw FatError('Stammverzeichnis ist voll');
      // FAT32: Stammverzeichnis um einen (leeren) Cluster verlängern
      final chain = _chain(rootCluster);
      final add = _allocate(1).first;
      _set(chain.last, add);
      _write(_clusterPos(add), Uint8List(clusterSize));
      slots = _rootSlots();
      raw = _readSlots(slots);
      at = findRun();
      if (at < 0) throw FatError('Stammverzeichnis ist voll');
    }

    final sum = _checksum(sfn);
    for (var k = 0; k < lfnCount; k++) {
      final seq = lfnCount - k; // der letzte Namensteil steht vorne
      final e = Uint8List(32);
      e[0] = seq | (k == 0 ? 0x40 : 0);
      e[11] = 0x0F;
      e[13] = sum;
      final part = <int>[];
      for (var j = 0; j < 13; j++) {
        final idx = (seq - 1) * 13 + j;
        part.add(idx < units.length ? units[idx] : (idx == units.length ? 0x0000 : 0xFFFF));
      }
      var j = 0;
      for (final r in const [
        [1, 11],
        [14, 26],
        [28, 32]
      ]) {
        for (var p = r[0]; p < r[1]; p += 2) {
          e[p] = part[j] & 0xFF;
          e[p + 1] = part[j] >> 8;
          j++;
        }
      }
      _write(slots[at + k], e);
    }
    final e = Uint8List(32);
    e.setRange(0, 11, sfn);
    _fillEntry(e, first, size, when);
    _write(slots[at + lfnCount], e);
  }
}

/// FAT-Partition im Image finden, die eine bestimmte Datei (Vorgabe: dietpi.txt) enthält.
/// Reihenfolge: Partition mit Kennung DIETPISETUP, dann alle übrigen FAT-Partitionen.
FatVolume? findConfigVolume(RandomAccessFile f, List<int> offsets, {String marker = 'dietpi.txt'}) {
  final vols = <FatVolume>[];
  for (final o in offsets) {
    if (FatVolume.probe(f, o)) {
      try {
        vols.add(FatVolume.open(f, o));
      } on FatError {
        // keine gültige FAT – überspringen
      }
    }
  }
  vols.sort((a, b) => (b.label == 'DIETPISETUP' ? 1 : 0) - (a.label == 'DIETPISETUP' ? 1 : 0));
  for (final v in vols) {
    if (v.find(marker) != null) return v;
  }
  return null;
}
