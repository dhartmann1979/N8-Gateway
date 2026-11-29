// .deb lesen (ar + data.tar.xz/gz), Packages-Index, xz-Entpacken mit Größe aus dem Index.
import 'dart:io';
import 'dart:math';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:n8_image_builder/core/debpkg.dart';
import 'package:n8_image_builder/core/xz.dart';

import 'helpers.dart';

void main() {
  late Directory dir;
  setUp(() => dir = Directory.systemTemp.createTempSync('n8deb'));
  tearDown(() => dir.deleteSync(recursive: true));

  for (final comp in ['xz', 'gz']) {
    test('Datei aus .deb mit data.tar.$comp', () {
      final root = Directory('${dir.path}/root/usr/lib/linux-u-boot-current-orangepizero')..createSync(recursive: true);
      final data = Uint8List.fromList(List.generate(5001, (i) => i * 7 % 251));
      File('${root.path}/u-boot-sunxi-with-spl.bin').writeAsBytesSync(data);
      File('${dir.path}/debian-binary').writeAsStringSync('2.0\n');
      File('${dir.path}/control.tar.gz').writeAsBytesSync([0x1f, 0x8b]);
      final flag = comp == 'xz' ? 'J' : 'z';
      var r = Process.runSync('tar', ['-c${flag}f', '${dir.path}/data.tar.$comp', '-C', '${dir.path}/root', './usr']);
      expect(r.exitCode, 0, reason: r.stderr.toString());
      r = Process.runSync('ar', ['rc', 'p.deb', 'debian-binary', 'control.tar.gz', 'data.tar.$comp'], workingDirectory: dir.path);
      expect(r.exitCode, 0, reason: r.stderr.toString());
      final deb = File('${dir.path}/p.deb').readAsBytesSync();
      expect(readAr(deb).keys, ['debian-binary', 'control.tar.gz', 'data.tar.$comp']);
      expect(extractFromDeb(deb, 'u-boot-sunxi-with-spl.bin'), data);
      expect(() => extractFromDeb(deb, 'fehlt.bin'), throwsA(isA<DebError>()));
    }, skip: !have('ar') || !have('xz') ? 'ar/xz fehlt' : false);
  }

  test('keine .deb', () => expect(() => readAr(Uint8List(100)), throwsA(isA<DebError>())));

  test('Packages-Index: höchste Version gewinnt', () {
    const idx = 'Package: linux-u-boot-orangepizero-current\nVersion: 25.8.1\nFilename: pool/a_25.8.1.deb\nSize: 100\nSHA256: aa\n\n'
        'Package: andere\nVersion: 99\nFilename: pool/x.deb\n\n'
        'Package: linux-u-boot-orangepizero-current\nVersion: 26.11.4\nFilename: pool/a_26.11.4.deb\nSize: 200\nSHA256: bb\n'
        'Description: x\n mehrzeilig: ja\n\n'
        'Package: linux-u-boot-orangepizero-current\nVersion: 26.2.1\nFilename: pool/a_26.2.1.deb\n';
    final p = findInPackages(idx, 'linux-u-boot-orangepizero-current')!;
    expect(p.version, '26.11.4');
    expect(p.filename, 'pool/a_26.11.4.deb');
    expect(p.size, 200);
    expect(p.sha256, 'bb');
    expect(findInPackages(idx, 'gibtsnicht'), isNull);
  });

  test('xz: Größe aus dem Index und Entpacken im Isolate', () async {
    final raw = File('${dir.path}/a.img');
    final rnd = Random(1);
    final b = Uint8List(3 * 1024 * 1024 + 123);
    for (var i = 0; i < b.length; i += 4096) {
      b[i] = rnd.nextInt(256);
    }
    raw.writeAsBytesSync(b);
    // mehrere Blöcke wie bei den DietPi-Images (xz -T)
    final r = Process.runSync('xz', ['-k', '-1', '--block-size=1MiB', raw.path]);
    expect(r.exitCode, 0, reason: r.stderr.toString());
    final xz = File('${raw.path}.xz');
    expect(xzUncompressedSize(xz), b.length);
    final out = File('${dir.path}/out.img');
    var calls = 0;
    await unxz(xz, out, onProgress: (d, t) => calls++);
    expect(out.readAsBytesSync(), b);
    expect(calls, greaterThan(0));
    expect(File('${out.path}.part').existsSync(), isFalse);
  }, skip: !have('xz') ? 'xz fehlt' : false);

  test('xz: kaputte Datei wird gemeldet', () async {
    final bad = File('${dir.path}/kaputt.img.xz')..writeAsBytesSync(List.filled(4096, 7));
    expect(xzUncompressedSize(bad), isNull);
    await expectLater(unxz(bad, File('${dir.path}/o.img')), throwsA(isA<FormatException>()));
  });
}
