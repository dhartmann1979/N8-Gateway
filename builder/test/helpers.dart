// Gemeinsame Hilfen für die Tests: Images mit echten FAT-Dateisystemen (mkfs.fat) bauen und mit mtools prüfen.
import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

bool have(String tool) => Process.runSync('sh', ['-c', 'command -v $tool']).exitCode == 0;
final bool tools = have('mkfs.fat') && have('mcopy') && have('fsck.fat') && have('sfdisk');

/// Leeres Image mit MBR und einer FAT-Partition ab 1 MiB
File makeImage(Directory dir, {required int fatBits, required int sizeKiB, String label = 'TEST', bool trailing = false}) {
  final img = File('${dir.path}/t$fatBits.img');
  final start = trailing ? 4096 : 2048; // trailing: vorne eine „Root“-Partition wie bei DietPi
  final total = start + sizeKiB * 2 + 2048;
  Process.runSync('truncate', ['-s', '${total * 512}', img.path]);
  final layout = trailing
      ? 'label: dos\nstart=2048, size=2048, type=83\nstart=$start, size=${sizeKiB * 2}, type=c\n'
      : 'label: dos\nstart=$start, size=${sizeKiB * 2}, type=c\n';
  final p = Process.runSync('sh', ['-c', 'sfdisk -q "${img.path}" <<EOF\n${layout}EOF']);
  expect(p.exitCode, 0, reason: p.stderr.toString());
  final part = File('${dir.path}/p.fat');
  if (part.existsSync()) part.deleteSync();
  final mk = Process.runSync('mkfs.fat', ['-C', '-F', '$fatBits', '-n', label, part.path, '$sizeKiB']);
  expect(mk.exitCode, 0, reason: mk.stderr.toString());
  final raf = img.openSync(mode: FileMode.append);
  raf.setPositionSync(start * 512);
  raf.writeFromSync(part.readAsBytesSync());
  raf.closeSync();
  return img;
}

String mtype(File img, int offset, String name) =>
    Process.runSync('mtype', ['-i', '${img.path}@@$offset', '::$name'], stdoutEncoding: utf8).stdout as String;

void mput(File img, int offset, String name, String content, Directory dir) {
  final f = File('${dir.path}/put.tmp')..writeAsStringSync(content);
  final r = Process.runSync('mcopy', ['-o', '-i', '${img.path}@@$offset', f.path, '::$name']);
  expect(r.exitCode, 0, reason: r.stderr.toString());
}

void fsckOk(File img, int offset, int size, Directory dir) {
  final part = File('${dir.path}/check.fat');
  final raf = img.openSync();
  raf.setPositionSync(offset);
  part.writeAsBytesSync(raf.readSync(size));
  raf.closeSync();
  final r = Process.runSync('fsck.fat', ['-n', '-v', part.path]);
  final out = '${r.stdout}${r.stderr}';
  expect(r.exitCode, 0, reason: out);
  expect(out.contains('Free cluster summary wrong') || out.toLowerCase().contains('orphan'), isFalse, reason: out);
}

