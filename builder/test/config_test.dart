// Konfigurationsdateien (dietpi.txt, dietpi-wifi.txt, dietpiEnv.txt, config.txt, cmdline.txt), Einstellungen, Katalog.
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:n8_image_builder/core/boards.dart';
import 'package:n8_image_builder/core/dietpi_config.dart';
import 'package:n8_image_builder/core/embedded.dart';
import 'package:n8_image_builder/core/settings.dart';
import 'package:n8_image_builder/core/sources.dart';

import 'helpers.dart';

void main() {
  final cat = Catalog.parse(embeddedBoardsJson);

  group('dietpi.txt', () {
    const sample = '# Kommentar\nAUTO_SETUP_LOCALE=C.UTF-8\nAUTO_SETUP_AUTOMATED=0\n#AUTO_SETUP_APT_INSTALLS=vim\nSURVEY_OPTED_IN=-1\nAUTO_SETUP_LOCALE=en\n';
    test('ersetzt, ergänzt nach Beispielzeile, hängt an, entfernt Doppelte', () {
      final t = setKeyValues(sample, {
        'AUTO_SETUP_LOCALE': 'de_DE.UTF-8',
        'AUTO_SETUP_AUTOMATED': '1',
        'AUTO_SETUP_APT_INSTALLS': 'git curl',
        'NEU': 'x',
      });
      expect(getKeyValue(t, 'AUTO_SETUP_LOCALE'), 'de_DE.UTF-8');
      expect(RegExp('^AUTO_SETUP_LOCALE=', multiLine: true).allMatches(t).length, 1);
      expect(getKeyValue(t, 'AUTO_SETUP_AUTOMATED'), '1');
      expect(t, contains('#AUTO_SETUP_APT_INSTALLS=vim\nAUTO_SETUP_APT_INSTALLS=git curl'));
      expect(getKeyValue(t, 'NEU'), 'x');
      expect(t, startsWith('# Kommentar\n'));
    });
    test('Windows-Zeilenenden bleiben lesbar', () {
      final t = setKeyValues('A=1\r\nB=2\r\n', {'B': '3'});
      expect(getKeyValue(t, 'B'), '3');
      expect(getKeyValue(t, 'A'), '1');
    });
  });

  test('dietpi-wifi.txt mit Sonderzeichen', () {
    const w = "aWIFI_SSID[0]=''\naWIFI_KEY[0]=''\naWIFI_KEYMGR[0]='WPA-PSK'\naWIFI_SSID[1]=''\n";
    final t = setWifi(w, ssid: "Mein 'WLAN'", key: r'p@ss$wo"rd');
    expect(t, contains(r"aWIFI_SSID[0]='Mein '\''WLAN'\'''"));
    expect(t, contains(r"""aWIFI_KEY[0]='p@ss$wo"rd'"""));
    expect(t, contains("aWIFI_KEYMGR[0]='WPA-PSK'"));
    expect(t, contains("aWIFI_SSID[1]=''"));
    // Gegenprobe mit der Bash
    if (have('bash')) {
      final r = Process.runSync('bash', ['-c', '$t\nprintf "%s|%s" "\${aWIFI_SSID[0]}" "\${aWIFI_KEY[0]}"']);
      expect(r.stdout, "Mein 'WLAN'|p@ss\$wo\"rd");
    }
    expect(setWifi(w, ssid: 'offen', key: ''), contains("aWIFI_KEYMGR[0]='NONE'"));
  });

  test('dietpiEnv.txt: Overlays ergänzen, Präfix behalten, Device Tree setzen', () {
    const env = 'rootdev=UUID=1234\nconsoleargs=console=ttyS0,115200 console=tty1\noverlay_path=\noverlay_prefix=sun8i-h3\noverlays=usbhost1 usbhost2\n';
    final t = patchDietpiEnv(env,
        overlayPrefix: 'sun8i-h3', overlays: ['uart1', 'i2c0', 'usbhost2'], params: {'fdtfile': 'sun8i-h2-plus-orangepi-zero.dtb'});
    expect(getKeyValue(t, 'overlays'), 'usbhost1 usbhost2 uart1 i2c0');
    expect(getKeyValue(t, 'overlay_prefix'), 'sun8i-h3');
    expect(getKeyValue(t, 'fdtfile'), 'sun8i-h2-plus-orangepi-zero.dtb');
    expect(getKeyValue(t, 'rootdev'), 'UUID=1234');
    final t2 = patchDietpiEnv(env, removeConsoles: ['ttyS0']);
    expect(getKeyValue(t2, 'consoleargs'), 'console=tty1');
  });

  test('config.txt und cmdline.txt (Raspberry Pi)', () {
    const cfg = 'dtparam=audio=on\n[pi4]\narm_boost=1\n[all]\nenable_uart=0\n';
    final t = patchRpiConfig(cfg, ['enable_uart=1', 'dtparam=i2c_arm=on']);
    expect(t, endsWith('# >>> N8 Gateway (Image-Builder)\n[all]\nenable_uart=1\ndtparam=i2c_arm=on\n# <<< N8 Gateway\n'));
    expect(t, contains('[pi4]\narm_boost=1\n'));
    // zweimal anwenden ergibt dasselbe
    expect(patchRpiConfig(t, ['enable_uart=1', 'dtparam=i2c_arm=on']), t);
    expect(patchRpiCmdline('console=serial0,115200 console=tty1 root=PARTUUID=1 rootwait\n'), 'console=tty1 root=PARTUUID=1 rootwait\n');
  });

  test('Ersteinrichtungs-Skript: Block ersetzen, Werte sicher quoten', () {
    final s = renderFirstbootScript(embeddedFirstbootScript, {'N8G_TITLE': "Dan's \$(reboot) Gateway", 'N8G_BOARD': 'opi-zero'});
    expect(s, contains(r"N8G_TITLE='Dan'\''s $(reboot) Gateway'"));
    expect(s, isNot(contains("N8G_BRANCH='main'"))); // alter Block ist weg
    expect(() => renderFirstbootScript(s, {'BÖSE': 'x'}), throwsArgumentError);
    if (have('bash')) {
      final r = Process.runSync('bash', ['-n', '-c', s]);
      expect(r.exitCode, 0, reason: r.stderr.toString());
    }
  });

  group('Einstellungen', () {
    BuildSettings ok() => BuildSettings(boardId: 'opi-zero', variantId: 'opi-zero', rootPassword: 'geheim123');
    test('gültig', () => expect(ok().validate(cat), isEmpty));
    test('Fehler werden erkannt', () {
      final s = ok()
        ..hostname = '-x'
        ..rootPassword = 'kurz'
        ..wifiSsid = 'W'
        ..wifiKey = '123'
        ..staticIp = true
        ..ip = '192.168.1.300'
        ..gateway = '192.168.1.1'
        ..preset = 'gibtsnicht';
      final e = s.validate(cat).join('\n');
      for (final w in ['Gerätename', 'System-Passwort', 'WLAN-Passwort', 'Feste IP', 'Vorbelegung']) {
        expect(e, contains(w));
      }
    });
    test('dietpi.txt-Werte: DHCP lässt feste Adresse weg', () {
      final s = ok();
      final v = s.dietpiValues(cat, cat.board('opi-zero'));
      expect(v['AUTO_SETUP_GLOBAL_PASSWORD'], 'geheim123');
      expect(v['AUTO_SETUP_NET_USESTATIC'], '0');
      expect(v.keys.where((k) => k.startsWith('AUTO_SETUP_NET_STATIC_')), isEmpty);
      expect(v['AUTO_SETUP_SSH_SERVER_INDEX'], '-1');
      expect(v.values.any((x) => x.contains('{{')), isFalse);
      final st = ok()
        ..staticIp = true
        ..ip = '10.0.0.5'
        ..prefix = 23
        ..gateway = '10.0.0.1';
      final w = st.dietpiValues(cat, cat.board('rpi'));
      expect(w['AUTO_SETUP_NET_STATIC_MASK'], '255.255.254.0');
      expect(w['AUTO_SETUP_NET_STATIC_IP'], '10.0.0.5');
      expect(w['CONFIG_SERIAL_CONSOLE_ENABLE'], '0');
    });
  });

  group('Katalog', () {
    test('alle Platinen vollständig', () {
      expect(cat.boards.map((b) => b.id), containsAll(['opi-zero', 'nanopi-neo', 'nanopi-neo2', 'rockpi-s', 'opi-zero2', 'opi-zero3', 'rpi', 'tinker']));
      for (final b in cat.boards) {
        expect(b.variants, isNotEmpty, reason: b.id);
        expect(b.uart, startsWith('/dev/'), reason: b.id);
        expect(b.pins.where((p) => p.use == 'uart').length, 2, reason: b.id);
        for (final p in b.presets) {
          expect(cat.presets[p]!.boards, contains(b.id));
        }
        if (!b.isRpi) expect(b.overlayPrefix, isNotNull, reason: b.id);
        if (b.uboot != null) expect(b.fdtfile, isNotNull, reason: b.id);
        expect(File('assets/boards/${b.picture}.svg').existsSync(), isTrue, reason: 'Bild für ${b.id}');
      }
    });
    test('VoltNode-Belegung am Orange Pi Zero', () {
      final z = cat.board('opi-zero');
      expect(z.pins.firstWhere((p) => p.use == 'ptt').pin, 12);
      expect(z.pins.firstWhere((p) => p.use == 'sql').pin, 26);
      expect(z.uart, '/dev/ttyS1');
    });
  });

  test('DietPi-Verzeichnisliste und Prüfsumme', () {
    const html = '<a href="DietPi_NanoPiNEO-ARMv7-Bookworm.img.xz">x</a> <a href="DietPi_NanoPiNEO-ARMv7-Trixie.img.xz">'
        '<a href="DietPi_NanoPiNEO-ARMv7-Trixie.img.xz.sha256"> DietPi_RPi5-ARMv8-Trixie.img.xz.asc';
    final av = parseDietpiIndex(html);
    expect(av, {'DietPi_NanoPiNEO-ARMv7-Bookworm.img.xz', 'DietPi_NanoPiNEO-ARMv7-Trixie.img.xz'});
    final p = pickImage(av, 'https://dietpi.com/downloads/images', 'NanoPiNEO-ARMv7', ['Trixie', 'Bookworm'])!;
    expect(p.url.toString(), 'https://dietpi.com/downloads/images/DietPi_NanoPiNEO-ARMv7-Trixie.img.xz');
    expect(p.sha256Url.toString(), endsWith('.img.xz.sha256'));
    expect(pickImage(av, 'https://x/', 'RPi5-ARMv8', ['Trixie']), isNull);
    expect(parseSha256File('${'A' * 64}  DietPi_x.img.xz\n'), 'a' * 64);
  });

  test('Eingebettete Dateien entsprechen dem Repo (sonst: dart run tool/embed.dart)', () {
    expect(embeddedBoardsJson, File('../image/boards.json').readAsStringSync());
    expect(embeddedFirstbootScript, File('../image/firstboot/Automation_Custom_Script.sh').readAsStringSync());
  });
}
