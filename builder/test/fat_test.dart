// FAT-Treiber gegen echte Dateisysteme von mkfs.fat prüfen; Gegenprobe mit mtools und fsck.fat.
// Läuft nur, wo dosfstools und mtools installiert sind (Linux-CI), sonst werden die Tests übersprungen.
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:flutter_test/flutter_test.dart';
import 'package:n8_image_builder/core/fat.dart';
import 'package:n8_image_builder/core/partitions.dart';

import 'helpers.dart';

void main() {
  late Directory dir;
  setUp(() => dir = Directory.systemTemp.createTempSync('n8fat'));
  tearDown(() => dir.deleteSync(recursive: true));

  for (final (bits, kib, trailing) in [(12, 1024, true), (16, 32 * 1024, false), (32, 128 * 1024, false)]) {
    test('FAT$bits: lesen, ersetzen, neu anlegen (lange Namen), fsck sauber', () {
      final img = makeImage(dir, fatBits: bits, sizeKiB: kib, label: trailing ? 'DIETPISETUP' : 'BOOT', trailing: trailing);
      final parts = readPartitions(img.openSync());
      final p = parts.last;
      // Ausgangslage wie im DietPi-Image (Dateien von Linux/mtools angelegt)
      final big = List.generate(800, (i) => 'AUTO_SETUP_KEY_$i=wert_$i').join('\n');
      mput(img, p.offset, 'dietpi.txt', 'AUTO_SETUP_AUTOMATED=0\n$big\n', dir);
      mput(img, p.offset, 'dietpi-wifi.txt', "aWIFI_SSID[0]=''\n", dir);
      mput(img, p.offset, 'README.TXT', 'hallo', dir);

      final raf = img.openSync(mode: FileMode.append);
      final vol = findConfigVolume(raf, parts.map((e) => e.offset).toList())!;
      expect(vol.fatType, bits);
      if (trailing) expect(vol.label, 'DIETPISETUP');
      final names = vol.list().where((e) => !e.isVolumeLabel).map((e) => e.name).toSet();
      expect(names, containsAll(['dietpi.txt', 'dietpi-wifi.txt', 'README.TXT']));
      expect(vol.readText('dietpi.txt'), startsWith('AUTO_SETUP_AUTOMATED=0\n'));
      expect(vol.readText('DIETPI~1.TXT'), "aWIFI_SSID[0]=''\n");

      // Ersetzen: kürzer und länger als vorher
      vol.writeText('dietpi-wifi.txt', "aWIFI_SSID[0]='N8 Netz'\naWIFI_KEY[0]='geheim'\n${'x' * 9000}\n",
          modified: DateTime(2026, 11, 29, 22, 15, 10));
      vol.writeText('dietpi.txt', 'AUTO_SETUP_AUTOMATED=1\n');
      // Neu anlegen mit langem Namen
      final script = '#!/bin/bash\necho N8 – Ümlaut\n${List.generate(300, (i) => '# Zeile $i').join('\n')}\n';
      vol.writeText('Automation_Custom_Script.sh', script);
      vol.writeText('Automation_Custom_Script.sh', '$script# zweimal geschrieben\n'); // bleibt eine Datei
      raf.closeSync();

      expect(mtype(img, p.offset, 'dietpi.txt'), 'AUTO_SETUP_AUTOMATED=1\n');
      expect(mtype(img, p.offset, 'dietpi-wifi.txt'), startsWith("aWIFI_SSID[0]='N8 Netz'\n"));
      expect(mtype(img, p.offset, 'Automation_Custom_Script.sh'), '$script# zweimal geschrieben\n');
      expect(mtype(img, p.offset, 'README.TXT'), 'hallo');
      final dirList = Process.runSync('mdir', ['-a', '-i', '${img.path}@@${p.offset}', '::'], stdoutEncoding: utf8).stdout as String;
      expect('Automation_Custom_Script.sh'.allMatches(dirList).length, 1, reason: dirList);
      expect(dirList, contains('2026-11-29  22:15'), reason: dirList);
      fsckOk(img, p.offset, p.size, dir);

      // nochmal öffnen: Werte von uns selbst wieder lesbar
      final v2 = findConfigVolume(img.openSync(), [p.offset])!;
      expect(v2.find('automation_custom_script.sh')!.size, utf8.encode('$script# zweimal geschrieben\n').length);
      expect(v2.find('dietpi-wifi.txt')!.modified, DateTime(2026, 11, 29, 22, 15, 10));
    }, skip: tools ? false : 'mkfs.fat/mtools fehlen');
  }

  test('FAT32: Stammverzeichnis wächst über einen Cluster hinaus', () {
    final img = makeImage(dir, fatBits: 32, sizeKiB: 64 * 1024);
    final p = readPartitions(img.openSync()).first;
    final raf = img.openSync(mode: FileMode.append);
    final vol = FatVolume.open(raf, p.offset);
    final rnd = Random(7);
    for (var i = 0; i < 60; i++) {
      vol.writeText('langer_dateiname_nummer_$i.konfiguration', 'inhalt $i ${'z' * rnd.nextInt(3000)}');
    }
    raf.closeSync();
    expect(mtype(img, p.offset, 'langer_dateiname_nummer_59.konfiguration'), startsWith('inhalt 59 '));
    fsckOk(img, p.offset, p.size, dir);
  }, skip: tools ? false : 'mkfs.fat/mtools fehlen');

  test('FAT12: volle Partition meldet einen verständlichen Fehler', () {
    final img = makeImage(dir, fatBits: 12, sizeKiB: 1024, trailing: true);
    final p = readPartitions(img.openSync()).last;
    final raf = img.openSync(mode: FileMode.append);
    final vol = FatVolume.open(raf, p.offset);
    expect(() => vol.writeFile('gross.bin', List.filled(2 * 1024 * 1024, 1)), throwsA(isA<FatError>()));
    raf.closeSync();
  }, skip: tools ? false : 'mkfs.fat/mtools fehlen');
}
