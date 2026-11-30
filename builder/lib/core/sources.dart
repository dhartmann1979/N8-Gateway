// N8 Gateway Image-Builder – woher die Bausteine kommen: offizielle DietPi-Images und Armbian-U-Boot-Pakete.
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:archive/archive.dart';
import 'package:crypto/crypto.dart';

import 'boards.dart';
import 'debpkg.dart';
import 'net.dart';

class ImageSource {
  ImageSource(this.name, this.url, this.sha256Url, this.distro);
  final String name, distro;
  final Uri url, sha256Url;
}

/// Dateinamen „DietPi_…img.xz“ aus der Verzeichnisliste von dietpi.com
Set<String> parseDietpiIndex(String html) =>
    RegExp(r'DietPi_[A-Za-z0-9._-]+?\.img\.xz(?![.\w])').allMatches(html).map((m) => m[0]!).toSet();

/// Wählt das Image für [dietpiName] (z. B. „NanoPiNEO-ARMv7“) – erste vorhandene Distribution in [distros].
ImageSource? pickImage(Set<String> available, String base, String dietpiName, List<String> distros) {
  final b = Uri.parse(base.endsWith('/') ? base : '$base/');
  for (final d in distros) {
    final n = 'DietPi_$dietpiName-$d.img.xz';
    if (available.contains(n)) return ImageSource(n, b.resolve(n), b.resolve('$n.sha256'), d);
  }
  return null;
}

Future<ImageSource> resolveImage(Catalog cat, BoardVariant v, {String? distro}) async {
  final html = await fetchText(Uri.parse(cat.dietpiImages));
  final avail = parseDietpiIndex(html);
  final order = distro != null && distro.isNotEmpty ? [distro] : cat.distros;
  final src = pickImage(avail, cat.dietpiImages, v.dietpi, order);
  if (src == null) {
    throw NetError('Auf ${cat.dietpiImages} gibt es kein DietPi-Image „${v.dietpi}“ (${order.join('/')}). '
        'Bitte den Image-Builder aktualisieren.');
  }
  return src;
}

/// Inhalt einer .sha256-Datei („hash  dateiname“) → hash
String parseSha256File(String text) {
  final m = RegExp(r'\b([0-9a-fA-F]{64})\b').firstMatch(text);
  if (m == null) throw NetError('Prüfsummen-Datei ohne SHA-256');
  return m[1]!.toLowerCase();
}

/// Holt den Bootloader [UbootSwap.file] aus dem Armbian-Paket [UbootSwap.package] (geprüft über SHA-256 im Paketindex).
/// Gibt außerdem die Paketversion zurück.
Future<(Uint8List, String)> fetchUboot(Catalog cat, UbootSwap u, {Directory? cache}) async {
  final base = Uri.parse(cat.armbianApt.endsWith('/') ? cat.armbianApt : '${cat.armbianApt}/');
  Object? lastErr;
  for (final suite in ['trixie', 'bookworm', 'noble']) {
    AptPackage? pkg;
    try {
      final gz = await fetchBytes(base.resolve('dists/$suite/main/binary-${u.arch}/Packages.gz'));
      final index = utf8.decode(GZipDecoder().decodeBytes(gz), allowMalformed: true);
      pkg = findInPackages(index, u.package);
    } catch (e) {
      lastErr = e;
      continue;
    }
    if (pkg == null) continue;
    final name = pkg.filename.split('/').last;
    Uint8List? deb;
    final cached = cache == null ? null : File('${cache.path}${Platform.pathSeparator}$name');
    if (cached != null && cached.existsSync()) {
      final b = cached.readAsBytesSync();
      if (pkg.sha256 == null || sha256.convert(b).toString() == pkg.sha256) deb = b;
    }
    if (deb == null) {
      deb = Uint8List.fromList(await fetchBytes(base.resolve(pkg.filename), timeout: const Duration(minutes: 3)));
      if (pkg.sha256 != null && sha256.convert(deb).toString() != pkg.sha256) {
        throw NetError('Prüfsumme von $name stimmt nicht');
      }
      cached?.writeAsBytesSync(deb);
    }
    return (extractFromDeb(deb, u.file), pkg.version);
  }
  throw NetError('Armbian-Paket ${u.package} (${u.arch}) nicht gefunden${lastErr != null ? ': $lastErr' : ''}');
}
