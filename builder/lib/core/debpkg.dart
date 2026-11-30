// N8 Gateway Image-Builder – Datei aus einem Debian-Paket (.deb) holen und Pakete im Armbian-Archiv finden.
//
// Wird für den U-Boot-Tausch gebraucht (Orange Pi Zero 1/2): DietPi hat für diese Platinen kein eigenes
// Image, aber Armbian liefert den passenden Bootloader als normales Debian-Paket.
import 'dart:convert';
import 'dart:typed_data';

import 'package:archive/archive.dart';

class DebError implements Exception {
  DebError(this.message);
  final String message;
  @override
  String toString() => message;
}

/// Mitglieder eines ar-Archivs (Format von .deb)
Map<String, Uint8List> readAr(Uint8List data) {
  if (data.length < 8 || latin1.decode(data.sublist(0, 8)) != '!<arch>\n') throw DebError('keine .deb-Datei (ar-Kopf fehlt)');
  final out = <String, Uint8List>{};
  var p = 8;
  while (p + 60 <= data.length) {
    final h = latin1.decode(data.sublist(p, p + 60));
    var name = h.substring(0, 16).trim();
    if (name.endsWith('/')) name = name.substring(0, name.length - 1);
    final size = int.parse(h.substring(48, 58).trim());
    p += 60;
    out[name] = Uint8List.sublistView(data, p, p + size);
    p += size + (size.isOdd ? 1 : 0);
  }
  return out;
}

Uint8List _decompress(String name, Uint8List b) {
  if (name.endsWith('.xz')) return XZDecoder().decodeBytes(b, verify: true);
  if (name.endsWith('.gz')) return GZipDecoder().decodeBytes(b, verify: true);
  if (name.endsWith('.zst')) return ZstdDecoder().decodeBytes(b);
  if (name.endsWith('.bz2')) return BZip2Decoder().decodeBytes(b, verify: true);
  if (name.endsWith('.tar')) return b;
  throw DebError('unbekanntes Format $name');
}

/// Sucht im Datenteil eines .deb die erste Datei, deren Pfad auf [fileName] endet.
Uint8List extractFromDeb(Uint8List deb, String fileName) {
  final members = readAr(deb);
  final dataName = members.keys.firstWhere((k) => k.startsWith('data.tar'), orElse: () => throw DebError('data.tar fehlt im Paket'));
  final tar = TarDecoder().decodeBytes(_decompress(dataName, members[dataName]!));
  for (final f in tar.files) {
    if (f.isFile && (f.name == fileName || f.name.endsWith('/$fileName'))) {
      final b = f.readBytes();
      if (b != null && b.isNotEmpty) return b;
    }
  }
  throw DebError('$fileName nicht im Paket gefunden');
}

class AptPackage {
  AptPackage(this.name, this.version, this.filename, this.size, this.sha256);
  final String name, version, filename;
  final int size;
  final String? sha256;
}

/// Liest einen Packages-Index (Debian-Format) und liefert den Eintrag für [package] (höchste Version zuerst gefunden)
AptPackage? findInPackages(String index, String package) {
  AptPackage? best;
  for (final stanza in index.split(RegExp(r'\n\s*\n'))) {
    final f = <String, String>{};
    for (final line in stanza.split('\n')) {
      final i = line.indexOf(': ');
      if (i > 0 && !line.startsWith(' ')) f[line.substring(0, i)] = line.substring(i + 2).trim();
    }
    if (f['Package'] != package || f['Filename'] == null) continue;
    final p = AptPackage(package, f['Version'] ?? '', f['Filename']!, int.tryParse(f['Size'] ?? '') ?? 0, f['SHA256']);
    if (best == null || _cmpVersion(p.version, best.version) > 0) best = p;
  }
  return best;
}

int _cmpVersion(String a, String b) {
  final pa = a.split(RegExp(r'[.\-+~:]')), pb = b.split(RegExp(r'[.\-+~:]'));
  for (var i = 0; i < pa.length || i < pb.length; i++) {
    final x = i < pa.length ? pa[i] : '', y = i < pb.length ? pb[i] : '';
    final nx = int.tryParse(x), ny = int.tryParse(y);
    final c = (nx != null && ny != null) ? nx.compareTo(ny) : x.compareTo(y);
    if (c != 0) return c;
  }
  return 0;
}
