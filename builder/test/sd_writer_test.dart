// SD-Karte direkt schreiben: Laufwerke erkennen (Linux/macOS/Windows), Systemlaufwerke ausschließen,
// Hilfsskripte und – unter Linux als root mit Loop-Gerät – ein echter Schreib- und Prüfdurchlauf.
import 'dart:io';
import 'dart:math';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:n8_image_builder/core/drives.dart';
import 'package:n8_image_builder/core/net.dart';
import 'package:n8_image_builder/core/sd_writer.dart';

const _lsblk = '''
{"blockdevices": [
  {"name":"loop0","path":"/dev/loop0","size":67108864,"type":"loop","rm":false,"hotplug":false,"tran":null,"model":null,"vendor":null,"ro":false,"mountpoint":null},
  {"name":"nvme0n1","path":"/dev/nvme0n1","size":512110190592,"type":"disk","rm":false,"hotplug":false,"tran":"nvme","model":"Samsung SSD 980","vendor":null,"ro":false,"mountpoint":null,
   "children":[{"name":"nvme0n1p1","path":"/dev/nvme0n1p1","size":536870912,"type":"part","rm":false,"hotplug":false,"tran":"nvme","model":null,"vendor":null,"ro":false,"mountpoint":"/boot/efi"},
               {"name":"nvme0n1p2","path":"/dev/nvme0n1p2","size":511573319680,"type":"part","rm":false,"hotplug":false,"tran":"nvme","model":null,"vendor":null,"ro":false,"mountpoint":"/"}]},
  {"name":"sda","path":"/dev/sda","size":2000398934016,"type":"disk","rm":false,"hotplug":false,"tran":"sata","model":"WDC Blue","vendor":"ATA     ","ro":false,"mountpoint":null,
   "children":[{"name":"sda1","path":"/dev/sda1","size":2000397885440,"type":"part","rm":false,"hotplug":false,"tran":"sata","model":null,"vendor":null,"ro":false,"mountpoint":"/home"}]},
  {"name":"sdb","path":"/dev/sdb","size":"31914983424","type":"disk","rm":"1","hotplug":"1","tran":"usb","model":"SD/MMC Reader","vendor":"Generic ","ro":"0","mountpoint":null,
   "children":[{"name":"sdb1","path":"/dev/sdb1","size":31913934848,"type":"part","rm":"1","hotplug":"1","tran":"usb","model":null,"vendor":null,"ro":"0","mountpoint":"/media/daniel/SDCARD"}]},
  {"name":"sdc","path":"/dev/sdc","size":4000787030016,"type":"disk","rm":false,"hotplug":true,"tran":"usb","model":"Expansion HDD","vendor":"Seagate","ro":false,"mountpoint":null},
  {"name":"mmcblk0","path":"/dev/mmcblk0","size":15931539456,"type":"disk","rm":false,"hotplug":false,"tran":null,"model":null,"vendor":null,"ro":false,"mountpoint":null},
  {"name":"mmcblk0boot0","path":"/dev/mmcblk0boot0","size":4194304,"type":"disk","rm":false,"hotplug":false,"tran":null,"model":null,"vendor":null,"ro":true,"mountpoint":null},
  {"name":"sdd","path":"/dev/sdd","size":0,"type":"disk","rm":true,"hotplug":true,"tran":"usb","model":"Card Reader","vendor":null,"ro":false,"mountpoint":null}
]}''';

String _plistDict(Map<String, Object> m) {
  final b = StringBuffer('<?xml version="1.0" encoding="UTF-8"?>\n<plist version="1.0">\n<dict>\n');
  m.forEach((k, v) {
    b.write('  <key>$k</key>\n  ');
    if (v is bool) {
      b.write(v ? '<true/>' : '<false/>');
    } else if (v is int) {
      b.write('<integer>$v</integer>');
    } else if (v is List) {
      b.write('<array>${v.map((e) => '<string>$e</string>').join()}</array>');
    } else {
      b.write('<string>$v</string>');
    }
    b.write('\n');
  });
  b.write('</dict>\n</plist>\n');
  return b.toString();
}

void main() {
  group('Linux (lsblk)', () {
    final d = {for (final x in parseLsblk(_lsblk)) x.device: x};
    test('Loop-, eMMC-Boot- und leere Laufwerke', () {
      expect(d.containsKey('/dev/loop0'), isFalse);
      expect(d.containsKey('/dev/mmcblk0boot0'), isFalse);
      expect(d['/dev/sdd']!.eligible(), isFalse, reason: 'Kartenleser ohne Karte (0 Byte)');
    });
    test('Systemplatten nie – auch nicht mit „alle zeigen“', () {
      expect(d['/dev/nvme0n1']!.system, isTrue);
      expect(d['/dev/nvme0n1']!.eligible(all: true), isFalse);
      expect(d['/dev/sda']!.system, isTrue, reason: '/home liegt darauf');
      expect(d['/dev/sda']!.eligible(all: true), isFalse);
    });
    test('SD-Karte im USB-Kartenleser (auch wenn eingehängt)', () {
      final s = d['/dev/sdb']!;
      expect(s.eligible(), isTrue);
      expect(s.removable, isTrue);
      expect(s.name, 'Generic SD/MMC Reader');
      expect(s.size, 31914983424);
      expect(s.mounts, contains('/media/daniel/SDCARD'));
    });
    test('eingebauter Kartenleser (mmcblk)', () {
      expect(d['/dev/mmcblk0']!.eligible(), isTrue);
      expect(d['/dev/mmcblk0']!.name, 'SD-Karte');
    });
    test('große USB-Festplatte nur mit „alle zeigen“', () {
      expect(d['/dev/sdc']!.large, isTrue);
      expect(d['/dev/sdc']!.eligible(), isFalse);
      expect(d['/dev/sdc']!.eligible(all: true), isTrue);
    });
    test('Größe lesbar', () {
      expect(formatBytes(31914983424), '31,9 GB');
      expect(formatBytes(512110190592), '512 GB');
    });
  });

  group('macOS (diskutil)', () {
    final list = _plistDict({'WholeDisks': ['disk4', 'disk5', 'disk6']});
    final info = {
      'disk4': _plistDict({'MediaName': 'Apple SDXC Reader Media', 'TotalSize': 63864569856, 'Internal': false, 'RemovableMedia': true,
        'WritableMedia': true, 'BusProtocol': 'Secure Digital', 'VirtualOrPhysical': 'Physical'}),
      'disk5': _plistDict({'MediaName': 'Samsung T7 &amp; Co', 'TotalSize': 1000204886016, 'Internal': false, 'RemovableMedia': false,
        'Ejectable': true, 'WritableMedia': true, 'BusProtocol': 'USB', 'VirtualOrPhysical': 'Physical'}),
      'disk6': _plistDict({'MediaName': 'Boot-SSD', 'TotalSize': 240057409536, 'Internal': false, 'Ejectable': true,
        'WritableMedia': true, 'BusProtocol': 'USB'}),
    };
    final d = {for (final x in parseDiskutil(list, info, bootDisk: 'disk6')) x.device: x};
    test('Property-Liste', () {
      final p = parsePlist(info['disk5']!) as Map;
      expect(p['MediaName'], 'Samsung T7 & Co');
      expect(p['TotalSize'], 1000204886016);
      expect(p['RemovableMedia'], false);
    });
    test('SD-Karte ja, große SSD nur mit „alle“, Startlaufwerk nie', () {
      expect(d['/dev/disk4']!.eligible(), isTrue);
      expect(d['/dev/disk5']!.eligible(), isFalse);
      expect(d['/dev/disk5']!.eligible(all: true), isTrue);
      expect(d['/dev/disk6']!.system, isTrue);
      expect(d['/dev/disk6']!.eligible(all: true), isFalse);
    });
  });

  group('Windows (Get-Disk)', () {
    test('Liste, Start-/Systemplatte, Bus als Zahl', () {
      final d = parseWindowsDisks('[{"Number":0,"FriendlyName":"NVMe Samsung","Size":512110190592,"Bus":"NVMe","IsBoot":true,"IsSystem":true,"IsReadOnly":false},'
          '{"Number":2,"FriendlyName":"Generic- SD/MMC","Size":31914983424,"Bus":"USB","IsBoot":false,"IsSystem":false,"IsReadOnly":false},'
          '{"Number":3,"FriendlyName":"SDXC Card","Size":63864569856,"Bus":"12","IsBoot":false,"IsSystem":false,"IsReadOnly":false}]');
      expect(d[0].system, isTrue);
      expect(d[0].eligible(all: true), isFalse);
      expect(d[1].device, r'\\.\PhysicalDrive2');
      expect(d[1].windowsNumber, 2);
      expect(d[1].eligible(), isTrue);
      expect(d[2].bus, 'SD');
      expect(d[2].eligible(), isTrue);
    });
    test('Offline- und schreibgeschützte Platten nie', () {
      final d = parseWindowsDisks('[{"Number":4,"FriendlyName":"USB Stick","Size":8000000000,"Bus":"USB","IsOffline":true},'
          '{"Number":5,"FriendlyName":"SD gesperrt","Size":8000000000,"Bus":"SD","IsReadOnly":true}]');
      expect(d.every((x) => !x.eligible(all: true)), isTrue);
    });
    test('einzelnes Laufwerk (kein Array)', () {
      final d = parseWindowsDisks('{"Number":1,"FriendlyName":"USB","Size":8000000000,"Bus":"USB","IsBoot":false,"IsSystem":false,"IsReadOnly":true}');
      expect(d.single.readOnly, isTrue);
      expect(d.single.eligible(), isFalse);
    });
    test('Befehl ohne doppelte Anführungszeichen', () => expect(windowsListCommand.contains('"'), isFalse));
  });

  group('Hilfsskripte', () {
    test('Linux: aushängen, schreiben, prüfen, Systemschutz', () {
      final s = unixWriteScript(device: '/dev/sdb', inFifo: '/tmp/x/in', outFifo: '/tmp/x/out', status: '/tmp/x/status',
          cancelFile: '/tmp/x/cancel', size: 3 * 1048576 + 512, verify: true, mac: false);
      expect(s, contains("DEV='/dev/sdb'"));
      expect(s, contains('umount "\$p"'));
      expect(s, contains('fail SYSTEM'));
      expect(s, contains('dd of="\$RAW" ibs=65536 obs=4194304 < "\$IN"'));
      expect(s, contains('blockdev --flushbufs'));
      expect(s, contains('dd if="\$RAW" bs=512 count=6145'));
      expect(s, isNot(contains('diskutil')));
    });
    test('macOS: rdisk, diskutil, auswerfen', () {
      final s = unixWriteScript(device: '/dev/disk4', inFifo: 'a', outFifo: 'b', status: 'c', cancelFile: 'd', size: 8 << 20, verify: true, mac: true);
      expect(s, contains("RAW='/dev/rdisk4'"));
      expect(s, contains('diskutil unmountDisk force'));
      expect(s, contains('diskutil eject'));
      expect(s, contains('bs=4194304 count=2'));
    });
    test('ohne Prüfen kein Zurücklesen', () {
      final s = unixWriteScript(device: '/dev/sdb', inFifo: 'a', outFifo: 'b', status: 'c', cancelFile: 'd', size: 1 << 20, verify: false, mac: false);
      expect(s, isNot(contains('say verify')));
    });
    test("Pfade mit ' werden sicher gequotet", () {
      final s = unixWriteScript(device: '/dev/sdb', inFifo: "/tmp/o'neil/in", outFifo: 'b', status: 'c', cancelFile: 'd', size: 1 << 20, verify: true, mac: false);
      expect(s, contains(r"IN='/tmp/o'\''neil/in'"));
    });
    test('Windows: Schutz, Partitionstabelle zuletzt, Prüfung', () {
      final s = windowsWriteScript(image: r"C:\Users\Dan's\x.img", disk: 2, status: r'C:\t\s.txt', cancelFile: r'C:\t\c', size: 8 << 20, verify: true);
      expect(s, contains(r"$img = 'C:\Users\Dan''s\x.img'"));
      expect(s, contains('if (\$d.IsBoot -or \$d.IsSystem) { throw \'SYSTEM\' }'));
      expect(s, contains('Clear-Disk -Number \$num'));
      expect(s, contains('\$dev.Write(\$head, 0, 1048576)'));
      expect(s, contains("throw 'VERIFY'"));
      expect(s, contains(r'PhysicalDrive$num'));
    });
    test('Fehlertexte', () {
      expect(explainWriteError('SYSTEM'), contains('Systemlaufwerk'));
      expect(explainWriteError('VERIFY'), contains('Prüfung fehlgeschlagen'));
      expect(explainWriteError('UNMOUNT', en: true), contains('unmounted'));
      expect(blockFor(3 * 1048576 + 512), 512);
      expect(blockFor(8 << 20), 4 << 20);
      expect(padTo512(1000), 1024);
    });
  });

  test('Systemlaufwerk wird auch im Kern abgelehnt', () async {
    final img = File('${Directory.systemTemp.createTempSync('n8t').path}/x.img')..writeAsBytesSync(Uint8List(2 << 20));
    final w = SdWriter(runner: (_) => throw StateError('darf nicht starten'));
    expect(() => w.write(img, Drive(device: '/dev/sda', name: 'x', size: 1 << 30, system: true)), throwsA(isA<WriteError>()));
    expect(() => w.write(img, Drive(device: '/dev/sdb', name: 'x', size: 1 << 20, removable: true)),
        throwsA(isA<WriteError>().having((e) => e.message, 'm', contains('zu klein'))));
  });

  // ------------------------------------------------------------ echter Durchlauf (Linux, root, Loop-Gerät)
  final canLoop = Platform.isLinux && Process.runSync('id', ['-u']).stdout.toString().trim() == '0' &&
      Process.runSync('sh', ['-c', 'command -v losetup']).exitCode == 0;
  group('echter Durchlauf mit Loop-Gerät', () {
    late Directory tmp;
    late String loop;
    setUp(() {
      tmp = Directory.systemTemp.createTempSync('n8-loop-');
      final disk = File('${tmp.path}/disk.bin')..writeAsBytesSync(Uint8List(16 << 20));
      final r = Process.runSync('losetup', ['-f', '--show', disk.path]);
      loop = '${r.stdout}'.trim();
    });
    tearDown(() {
      Process.runSync('losetup', ['-d', loop]);
      tmp.deleteSync(recursive: true);
    });
    Future<Process> direct(String s) => Process.start('/bin/sh', [s]);

    test('schreiben + prüfen, Image nicht auf 512 Byte gerundet', () async {
      final rnd = Random(7);
      final data = Uint8List.fromList(List.generate(5 * 1048576 + 300, (_) => rnd.nextInt(256)));
      final img = File('${tmp.path}/a.img')..writeAsBytesSync(data);
      final seen = <WritePhase>{};
      final r = await SdWriter(runner: direct).write(img, Drive(device: loop, name: 'Loop', size: 16 << 20, removable: true),
          onProgress: (p) => seen.add(p.phase));
      expect(r.verified, isTrue);
      expect(r.bytes, padTo512(data.length));
      expect(seen, containsAll([WritePhase.prepare, WritePhase.write, WritePhase.verify, WritePhase.done]));
      Process.runSync('sync', []);
      final back = File('${tmp.path}/disk.bin').openSync()..setPositionSync(0);   // Datei hinter dem Loop-Gerät
      final got = back.readSync(r.bytes);
      back.closeSync();
      expect(got.sublist(0, data.length), data);
      expect(got.sublist(data.length).every((b) => b == 0), isTrue);
      final padded = Uint8List(r.bytes)..setAll(0, data);
      expect(r.sha256, sha256.convert(padded).toString());
    }, skip: canLoop ? false : 'nur als root mit losetup');

    test('Abbruch während des Schreibens', () async {
      final img = File('${tmp.path}/b.img')..writeAsBytesSync(Uint8List(12 << 20));
      final c = CancelToken();
      var cancelled = false;
      await expectLater(
          SdWriter(runner: direct).write(img, Drive(device: loop, name: 'Loop', size: 16 << 20, removable: true), cancel: c, onProgress: (p) {
            if (p.phase == WritePhase.write && p.done > 0 && !cancelled) {
              cancelled = true;
              c.cancel();
            }
          }),
          throwsA(isA<CancelledError>()));
    }, skip: canLoop ? false : 'nur als root mit losetup');

    test('Admin-Abfrage abgelehnt', () async {
      final img = File('${tmp.path}/c.img')..writeAsBytesSync(Uint8List(2 << 20));
      await expectLater(
          SdWriter(runner: (_) => Process.start('/bin/sh', ['-c', 'echo "Error executing command as another user: Not authorized" >&2; exit 126']))
              .write(img, Drive(device: loop, name: 'Loop', size: 16 << 20, removable: true)),
          throwsA(isA<WriteError>().having((e) => e.message, 'm', contains('Keine Administrator-Rechte'))));
    }, skip: canLoop ? false : 'nur als root mit losetup');
  });
}
