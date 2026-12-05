// Ganzer Einricht-Ablauf auf nachgebauten DietPi-Images (Orange Pi Zero mit DIETPISETUP + U-Boot-Tausch,
// Raspberry Pi mit Boot-Partition) – Gegenprobe mit mtools und fsck.fat.
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:n8_image_builder/core/boards.dart';
import 'package:n8_image_builder/core/customize.dart';
import 'package:n8_image_builder/core/dietpi_config.dart';
import 'package:n8_image_builder/core/embedded.dart';
import 'package:n8_image_builder/core/image_builder.dart';
import 'package:n8_image_builder/core/partitions.dart';
import 'package:n8_image_builder/core/settings.dart';

import 'helpers.dart';

const dietpiTxt = '''##### DietPi-Ersatz für Tests #####
AUTO_SETUP_LOCALE=C.UTF-8
AUTO_SETUP_KEYBOARD_LAYOUT=gb
AUTO_SETUP_TIMEZONE=Europe/London
AUTO_SETUP_NET_ETHERNET_ENABLED=1
AUTO_SETUP_NET_WIFI_ENABLED=0
AUTO_SETUP_NET_WIFI_COUNTRY_CODE=GB
AUTO_SETUP_NET_USESTATIC=0
AUTO_SETUP_NET_STATIC_IP=192.168.0.100
AUTO_SETUP_NET_STATIC_MASK=255.255.255.0
AUTO_SETUP_NET_STATIC_GATEWAY=192.168.0.1
AUTO_SETUP_NET_STATIC_DNS=9.9.9.9 149.112.112.112
AUTO_SETUP_NET_HOSTNAME=DietPi
AUTO_SETUP_BOOT_WAIT_FOR_NETWORK=1
AUTO_SETUP_SSH_SERVER_INDEX=-1
AUTO_SETUP_WEB_SERVER_INDEX=0
#AUTO_SETUP_APT_INSTALLS=
AUTO_SETUP_CUSTOM_SCRIPT_EXEC=0
AUTO_SETUP_GLOBAL_PASSWORD=dietpi
AUTO_SETUP_AUTOMATED=0
SURVEY_OPTED_IN=-1
CONFIG_SERIAL_CONSOLE_ENABLE=1
''';
const wifiTxt = "aWIFI_SSID[0]=''\naWIFI_KEY[0]=''\naWIFI_KEYMGR[0]='WPA-PSK'\n";
const envTxt = 'rootdev=UUID=1\nrootfstype=ext4\nconsoleargs=console=ttyS0,115200 console=tty1\n'
    'overlay_path=\noverlay_prefix=sun8i-h3\noverlays=usbhost1 usbhost2\nuser_overlays=\n';

Uint8List fakeUboot(int len) {
  final b = Uint8List(len);
  for (var i = 0; i < len; i++) {
    b[i] = (i * 13 + 5) & 0xFF;
  }
  b.setRange(4, 12, 'eGON.BT0'.codeUnits);
  return b;
}

void main() {
  final cat = Catalog.parse(embeddedBoardsJson);
  late Directory dir;
  setUp(() => dir = Directory.systemTemp.createTempSync('n8img'));
  tearDown(() => dir.deleteSync(recursive: true));

  test('Orange Pi Zero: DIETPISETUP, VoltNode, WLAN, U-Boot', () {
    final img = makeImage(dir, fatBits: 12, sizeKiB: 1024, label: 'DIETPISETUP', trailing: true);
    const off = 4096 * 512;
    // „alter“ Bootloader des NanoPi NEO, darf danach nicht mehr da sein
    final raf0 = img.openSync(mode: FileMode.append)
      ..setPositionSync(8192)
      ..writeFromSync(List.filled(700000, 0xAB))
      ..closeSync();
    expect(raf0, isNotNull);
    mput(img, off, 'dietpi.txt', dietpiTxt, dir);
    mput(img, off, 'dietpi-wifi.txt', wifiTxt, dir);
    mput(img, off, 'dietpiEnv.txt', envTxt, dir);
    final s = BuildSettings(boardId: 'opi-zero', variantId: 'opi-zero', rootPassword: 'n8geheim!', hostname: 'voltnode')
      ..wifiSsid = 'Hausnetz'
      ..wifiKey = 'wlanpass99'
      ..preset = 'voltnode'
      ..title = 'VoltNode Gateway';
    final ub = fakeUboot(550200);
    final rep = customizeImage(img,
        catalog: cat,
        board: cat.board('opi-zero'),
        settings: s,
        firstbootTemplate: embeddedFirstbootScript,
        uboot: ub,
        builder: 'Test',
        now: DateTime(2026, 11, 29, 22, 30));
    expect(rep.volumeLabel, 'DIETPISETUP');
    final dt = mtype(img, off, 'dietpi.txt');
    expect(getKeyValue(dt, 'AUTO_SETUP_AUTOMATED'), '1');
    expect(getKeyValue(dt, 'AUTO_SETUP_NET_HOSTNAME'), 'voltnode');
    expect(getKeyValue(dt, 'AUTO_SETUP_GLOBAL_PASSWORD'), 'n8geheim!');
    expect(getKeyValue(dt, 'AUTO_SETUP_NET_WIFI_ENABLED'), '1');
    expect(getKeyValue(dt, 'AUTO_SETUP_NET_WIFI_COUNTRY_CODE'), 'DE');
    expect(getKeyValue(dt, 'AUTO_SETUP_APT_INSTALLS'), contains('git'));
    expect(getKeyValue(dt, 'SURVEY_OPTED_IN'), '0');
    expect(mtype(img, off, 'dietpi-wifi.txt'), contains("aWIFI_SSID[0]='Hausnetz'"));
    final env = mtype(img, off, 'dietpiEnv.txt');
    expect(getKeyValue(env, 'fdtfile'), 'sun8i-h2-plus-orangepi-zero.dtb');
    expect(getKeyValue(env, 'overlays'), 'usbhost1 usbhost2 uart1 i2c0 spi-spidev analog-codec');
    expect(getKeyValue(env, 'param_spidev_spi_bus'), '1');
    expect(getKeyValue(dt, 'CONFIG_SOUNDCARD'), 'h3-analogue');   // analoger Ton wie dietpi-config
    final sc = mtype(img, off, 'Automation_Custom_Script.sh');
    expect(sc, contains("N8G_PRESET='voltnode'"));
    expect(sc, contains("N8G_BOARD='opi-zero'"));
    expect(sc, contains("N8G_HOLD='linux-u-boot-nanopineo-current'"));
    expect(sc, contains("N8G_TITLE='VoltNode Gateway'"));
    expect(sc, isNot(contains('\r')));
    // DietPi übernimmt nur neuere Dateien (cp -u) – Zeitstempel muss stimmen
    final dirList = Process.runSync('mdir', ['-i', '${img.path}@@$off', '::']).stdout as String;
    expect(dirList, contains('2026-11-29  22:30'));
    fsckOk(img, off, 1024 * 1024, dir);
    // Bootloader
    final raf = img.openSync();
    raf.setPositionSync(8192);
    expect(raf.readSync(ub.length), ub);
    expect(raf.readSync(4096).every((b) => b == 0), isTrue, reason: 'Reste des alten Bootloaders gelöscht');
    raf.setPositionSync(0);
    final mbr = raf.readSync(512);
    raf.closeSync();
    expect(mbr[510] == 0x55 && mbr[511] == 0xAA, isTrue, reason: 'MBR unversehrt');
    expect(readPartitions(img.openSync()).length, 2);
  }, skip: !tools ? 'dosfstools/mtools fehlen' : false);

  test('Bootloader passt nicht vor die erste Partition', () {
    final img = makeImage(dir, fatBits: 12, sizeKiB: 1024, label: 'DIETPISETUP', trailing: true);
    mput(img, 4096 * 512, 'dietpi.txt', dietpiTxt, dir);
    mput(img, 4096 * 512, 'dietpiEnv.txt', envTxt, dir);
    final s = BuildSettings(boardId: 'opi-zero', variantId: 'opi-zero', rootPassword: 'n8geheim!');
    expect(
        () => customizeImage(img,
            catalog: cat, board: cat.board('opi-zero'), settings: s, firstbootTemplate: embeddedFirstbootScript, uboot: fakeUboot(1100000)),
        throwsA(isA<CustomizeError>()));
    expect(
        () => customizeImage(img,
            catalog: cat, board: cat.board('opi-zero'), settings: s, firstbootTemplate: embeddedFirstbootScript, uboot: Uint8List(1000)),
        throwsA(isA<CustomizeError>()),
        reason: 'kein Allwinner-Bootloader');
  }, skip: !tools ? 'dosfstools/mtools fehlen' : false);

  test('Raspberry Pi über den ganzen Ablauf (eigenes .img.xz), feste IP', () async {
    final img = makeImage(dir, fatBits: 16, sizeKiB: 16384, label: 'BOOT');
    const off = 2048 * 512;
    mput(img, off, 'dietpi.txt', dietpiTxt, dir);
    mput(img, off, 'dietpi-wifi.txt', wifiTxt, dir);
    mput(img, off, 'config.txt', 'dtparam=audio=on\n[pi4]\nmax_framebuffers=2\n', dir);
    mput(img, off, 'cmdline.txt', 'console=serial0,115200 console=tty1 root=PARTUUID=abcd-02 rootfstype=ext4 rootwait\n', dir);
    final xz = Process.runSync('xz', ['-1', img.path]);
    expect(xz.exitCode, 0);
    final s = BuildSettings(boardId: 'rpi', variantId: 'rpi234', rootPassword: 'n8geheim!', hostname: 'n8gw')
      ..staticIp = true
      ..ip = '192.168.178.50'
      ..prefix = 24
      ..gateway = '192.168.178.1'
      ..openSsh = true;
    final out = File('${dir.path}/fertig.img');
    final steps = <BuildStep>{};
    final b = ImageBuilder(catalog: cat, firstbootTemplate: embeddedFirstbootScript, cacheDir: Directory('${dir.path}/cache'));
    final r = await b.build(s, out, localImage: File('${img.path}.xz'), onEvent: (e) => steps.add(e.step));
    expect(r.image.path, out.path);
    expect(steps, containsAll([BuildStep.unpack, BuildStep.configure, BuildStep.done]));
    expect(steps.contains(BuildStep.bootloader), isFalse);
    final dt = mtype(out, off, 'dietpi.txt');
    expect(getKeyValue(dt, 'AUTO_SETUP_NET_USESTATIC'), '1');
    expect(getKeyValue(dt, 'AUTO_SETUP_NET_STATIC_IP'), '192.168.178.50');
    expect(getKeyValue(dt, 'AUTO_SETUP_NET_STATIC_GATEWAY'), '192.168.178.1');
    expect(getKeyValue(dt, 'AUTO_SETUP_SSH_SERVER_INDEX'), '-2');
    expect(getKeyValue(dt, 'CONFIG_SERIAL_CONSOLE_ENABLE'), '0');
    expect(mtype(out, off, 'config.txt'), contains('[all]\nenable_uart=1\ndtparam=i2c_arm=on\ndtparam=spi=on\n'));
    expect(mtype(out, off, 'cmdline.txt'), isNot(contains('serial0')));
    expect(mtype(out, off, 'Automation_Custom_Script.sh'), contains("N8G_BOARD='rpi'"));
    fsckOk(out, off, 16384 * 1024, dir);
    expect(File('${out.path}.bau').existsSync(), isFalse);
  }, skip: !tools || !have('xz') ? 'dosfstools/mtools/xz fehlen' : false);

  test('Kein DietPi-Image', () {
    final img = makeImage(dir, fatBits: 16, sizeKiB: 16384, label: 'OTHER');
    final s = BuildSettings(boardId: 'rpi', variantId: 'rpi234', rootPassword: 'n8geheim!');
    expect(() => customizeImage(img, catalog: cat, board: cat.board('rpi'), settings: s, firstbootTemplate: embeddedFirstbootScript),
        throwsA(isA<CustomizeError>()));
  }, skip: !tools ? 'dosfstools/mtools fehlen' : false);
}
