// N8 Gateway Image-Builder – Kommandozeile (gleicher Kern wie die Desktop-App).
//
//   n8image boards                       Platinen und Modelle anzeigen
//   n8image build --board opi-zero …     Image bauen (lädt das offizielle DietPi-Image)
//   n8image check                        prüfen, ob alle Images und Bootloader erreichbar sind
//   n8image wiring --board opi-zero      Verdrahtung (SA818, Ton, Displays) als Tabelle
//   n8image drives                       SD-Karten bzw. Kartenleser anzeigen
//   n8image write --image X --device D   Image auf die SD-Karte schreiben und prüfen
//   n8image help                         Hilfe
import 'dart:io';

import 'package:n8_image_builder/core/boards.dart';
import 'package:n8_image_builder/core/drives.dart';
import 'package:n8_image_builder/core/embedded.dart';
import 'package:n8_image_builder/core/image_builder.dart';
import 'package:n8_image_builder/core/net.dart';
import 'package:n8_image_builder/core/sd_writer.dart';
import 'package:n8_image_builder/core/settings.dart';
import 'package:n8_image_builder/core/sources.dart';
import 'package:n8_image_builder/core/version.dart';
import 'package:n8_image_builder/core/wiring.dart';

const _help = '''
N8 Gateway Image-Builder $builderVersion – baut ein fertiges DietPi-Image für das N8 Gateway.

Aufruf:
  n8image boards
  n8image build --board ID [Optionen]
  n8image check [--board ID]
  n8image wiring --board ID [--lang en]
  n8image drives [--all]
  n8image write --image DATEI --device GERÄT [--yes] [--no-verify] [--all]

Platinen (n8image boards zeigt alle Modelle):
  opi-zero, nanopi-neo, nanopi-neo2, rockpi-s, tinker   analoger Ton ein + aus direkt an der Platine
  opi-zero2, opi-zero3                                  analoger Ausgang, Eingang über USB-Soundkarte
  rpi                                                   Ton über USB-Soundkarte (CM108)

Optionen für build:
  --board ID            Platine, siehe oben
  --variant ID          Modell (Raspberry Pi: rpi234 | rpi5 | rpi2 | rpi1,
                        NanoPi NEO2: nanopi-neo2 | nanopi-neo2-black), sonst wie --board
  --hostname NAME       Gerätename im Netz (Vorgabe n8gateway)
  --password PW         System-Passwort (root/dietpi). Besser: Umgebungsvariable N8_PASSWORD,
                        sonst wird danach gefragt.
  --wifi-ssid NAME      WLAN-Name (leer = nur LAN)
  --wifi-key PW         WLAN-Passwort (oder N8_WIFI_KEY)
  --country CC          WLAN-Ländercode (Vorgabe DE)
  --timezone TZ         Vorgabe Europe/Berlin
  --locale L            Vorgabe de_DE.UTF-8
  --keyboard K          Vorgabe de
  --static IP/PREFIX    feste Adresse, z. B. 192.168.1.50/24 (sonst DHCP)
  --gateway IP          Router bei fester Adresse
  --dns "IP IP"         DNS bei fester Adresse (Vorgabe 9.9.9.9 1.1.1.1)
  --openssh             OpenSSH statt Dropbear
  --title TEXT          Titel des Gateways (Vorgabe N8 Gateway)
  --port N              Port der Weboberfläche (Vorgabe 80)
  --preset ID           Vorbelegung, z. B. voltnode (nur Orange Pi Zero)
  --branch NAME         Zweig des N8-Gateway-Repos (Vorgabe main)
  --distro NAME         Trixie | Bookworm (Vorgabe: neueste vorhandene)
  --image DATEI         eigenes DietPi-Image (.img oder .img.xz) statt Download
  --cache ORDNER        Zwischenspeicher für Downloads
  --out DATEI           Ausgabedatei (Vorgabe N8-Gateway_<modell>_<name>_<datum>.img)

Optionen für build (Fortsetzung):
  --write GERÄT         nach dem Bauen gleich auf die SD-Karte schreiben (wie write)

SD-Karte schreiben (write):
  --image DATEI         das Image (.img)
  --device GERÄT        Linux /dev/sdX bzw. /dev/mmcblkN, macOS /dev/diskN, Windows \\\\.\\PhysicalDriveN
                        (n8image drives zeigt die passenden)
  --yes                 ohne Rückfrage (für Skripte – Vorsicht!)
  --no-verify           nicht zurücklesen und prüfen
  --all                 auch interne und große Laufwerke (> 256 GB) zulassen – Systemlaufwerke nie
  Linux/macOS: als normaler Benutzer fragt das System nach dem Administrator-Passwort (pkexec bzw. macOS),
  mit sudo geht es direkt. Windows: Abfrage „Als Administrator ausführen“.

Oder das Image mit Raspberry Pi Imager, balenaEtcher oder dd auf die SD-Karte schreiben.
''';

Future<void> main(List<String> argv) async {
  if (argv.isEmpty || argv.first == 'help' || argv.contains('--help') || argv.contains('-h')) {
    stdout.write(_help);
    return;
  }
  final cat = Catalog.parse(embeddedBoardsJson);
  final cmd = argv.first;
  final opts = <String, String>{};
  final flags = <String>{};
  for (var i = 1; i < argv.length; i++) {
    final a = argv[i];
    if (!a.startsWith('--')) _die('Unbekanntes Argument $a');
    final k = a.substring(2);
    if (const {'openssh', 'yes', 'no-verify', 'all'}.contains(k)) {
      flags.add(k);
    } else {
      if (i + 1 >= argv.length) _die('Wert für $a fehlt');
      opts[k] = argv[++i];
    }
  }
  try {
    switch (cmd) {
      case 'boards':
        for (final b in cat.boards) {
          final audio = switch (b.audio.kind) { 'codec' || 'jack' => 'Ton analog ein+aus', 'lineout' => 'Ton: Ausgang + USB', _ => 'Ton: USB' };
          stdout.writeln('${b.id.padRight(12)} ${b.name}  [$audio]${b.recommended ? '  (empfohlen)' : ''}${b.tested ? '' : '  (an Hardware ungeprüft)'}');
          for (final v in b.variants) {
            stdout.writeln('    ${v.id.padRight(18)} ${v.label}  ← DietPi_${v.dietpi}');
          }
        }
      case 'check':
        await _check(cat, opts['board']);
      case 'wiring':
        final id = opts['board'] ?? _die('--board fehlt (n8image boards zeigt alle)');
        final en = opts['lang'] == 'en';
        for (final p in allPlans(cat, cat.board(id), en: en)) {
          stdout.writeln(planAsText(p));
        }
      case 'build':
        final img = await _build(cat, opts, flags);
        if (opts['write'] != null) await _write({...opts, 'image': img.path, 'device': opts['write']!}, flags);
      case 'drives':
        await _drives(flags.contains('all'));
      case 'write':
        await _write(opts, flags);
      default:
        _die('Unbekannter Befehl $cmd (help zeigt die Hilfe)');
    }
    await stdout.flush();
    exit(0);
  } on CancelledError {
    _die('abgebrochen');
  } catch (e) {
    _die('$e');
  }
}

Never _die(String m) {
  stderr.writeln('Fehler: $m');
  exit(1);
}

Future<void> _check(Catalog cat, String? only) async {
  var bad = 0;
  for (final b in cat.boards.where((b) => only == null || b.id == only)) {
    for (final v in b.variants) {
      try {
        final s = await resolveImage(cat, v);
        stdout.writeln('ok    ${v.id.padRight(10)} ${s.url}');
      } catch (e) {
        bad++;
        stdout.writeln('FEHLT ${v.id.padRight(10)} $e');
      }
    }
    if (b.uboot != null) {
      try {
        final (data, ver) = await fetchUboot(cat, b.uboot!);
        stdout.writeln('ok    ${b.id.padRight(10)} ${b.uboot!.package} $ver (${data.length} Bytes)');
      } catch (e) {
        bad++;
        stdout.writeln('FEHLT ${b.id.padRight(10)} $e');
      }
    }
  }
  if (bad > 0) _die('$bad Quelle(n) nicht erreichbar');
}

String _secret(String prompt) {
  stdout.write(prompt);
  try {
    stdin.echoMode = false;
  } catch (_) {}
  final v = stdin.readLineSync() ?? '';
  try {
    stdin.echoMode = true;
  } catch (_) {}
  stdout.writeln();
  return v;
}

Future<File> _build(Catalog cat, Map<String, String> o, Set<String> flags) async {
  final boardId = o['board'] ?? _die('--board fehlt (n8image boards zeigt die Auswahl)');
  final board = cat.board(boardId);
  final s = BuildSettings(boardId: boardId, variantId: o['variant'] ?? board.variants.first.id);
  s.hostname = o['hostname'] ?? s.hostname;
  s.rootPassword = o['password'] ?? Platform.environment['N8_PASSWORD'] ?? '';
  if (s.rootPassword.isEmpty) {
    s.rootPassword = _secret('System-Passwort (mind. 8 Zeichen): ');
    if (_secret('Wiederholen: ') != s.rootPassword) _die('Passwörter stimmen nicht überein');
  }
  s.wifiSsid = o['wifi-ssid'] ?? '';
  s.wifiKey = o['wifi-key'] ?? Platform.environment['N8_WIFI_KEY'] ?? '';
  s.country = o['country'] ?? s.country;
  s.timezone = o['timezone'] ?? s.timezone;
  s.locale = o['locale'] ?? s.locale;
  s.keyboard = o['keyboard'] ?? s.keyboard;
  if (o['static'] != null) {
    final p = o['static']!.split('/');
    s.staticIp = true;
    s.ip = p[0];
    s.prefix = p.length > 1 ? int.tryParse(p[1]) ?? -1 : 24;
    s.gateway = o['gateway'] ?? '';
    s.dns = o['dns'] ?? s.dns;
  }
  s.openSsh = flags.contains('openssh');
  s.title = o['title'] ?? s.title;
  s.port = int.tryParse(o['port'] ?? '80') ?? -1;
  s.preset = o['preset'] ?? '';
  s.branch = o['branch'] ?? cat.branch;
  s.distro = o['distro'] ?? '';
  final errs = s.validate(cat);
  if (errs.isNotEmpty) _die('\n  ${errs.join('\n  ')}');

  final cache = Directory(o['cache'] ?? '${Directory.systemTemp.path}${Platform.pathSeparator}n8-image-builder');
  final out = File(o['out'] ?? defaultImageName(s));
  final builder = ImageBuilder(catalog: cat, firstbootTemplate: embeddedFirstbootScript, cacheDir: cache, builderVersion: builderVersion);
  final cancel = CancelToken();
  // Strg+C bricht sauber ab (Teil-Downloads bleiben für den nächsten Versuch liegen)
  final sig = ProcessSignal.sigint.watch().listen((_) => cancel.cancel());
  BuildStep? last;
  var lastPct = -1;
  final tty = stdout.hasTerminal;
  final r = await builder.build(s, out, localImage: o['image'] != null ? File(o['image']!) : null, cancel: cancel, onEvent: (e) {
    if (e.step != last) {
      if (tty && lastPct >= 0) stdout.writeln();
      last = e.step;
      lastPct = -1;
      if (e.step != BuildStep.done) stdout.writeln('» ${stepLabels[e.step]}');
    }
    final f = e.fraction;
    if (f != null && f < 1 && e.total > 1) {
      final pct = (f * 100).floor();
      if (pct != lastPct && (tty || pct % 10 == 0)) {
        lastPct = pct;
        final mb = '${(e.done / 1048576).toStringAsFixed(0)}/${(e.total / 1048576).toStringAsFixed(0)} MiB';
        if (tty) {
          stdout.write('\r  $pct %  $mb   ');
        } else {
          stdout.writeln('  $pct %  $mb');
        }
      }
    }
    if (e.message != null && e.step != BuildStep.done) {
      if (tty && lastPct >= 0) stdout.writeln();
      lastPct = -1;
      stdout.writeln('  ${e.message}');
    }
  });
  await sig.cancel();
  stdout.writeln('\nFertig: ${r.image.path} (${(r.image.lengthSync() / 1048576).toStringAsFixed(0)} MiB)');
  if (o['write'] == null) {
    stdout.writeln('Jetzt auf die SD-Karte schreiben: n8image write --image "${r.image.path}" --device … (n8image drives zeigt die Karten)');
  }
  stdout.writeln('Erster Start: Antenne an das SA818, Strom an, 15–30 Minuten warten, dann http://${s.hostname}.local/');
  return r.image;
}

Future<void> _drives(bool all) async {
  final list = await listDrives();
  final ok = list.where((d) => d.eligible(all: all)).toList();
  if (ok.isEmpty) stdout.writeln('Keine SD-Karte gefunden – Karte bzw. Kartenleser einstecken.${all ? '' : ' (--all zeigt auch interne und große Laufwerke)'}');
  for (final d in ok) {
    stdout.writeln('${d.device.padRight(22)} ${d.sizeText.padLeft(9)}  ${d.name}${d.bus.isEmpty ? '' : ' [${d.bus.toUpperCase()}]'}'
        '${d.mounts.isEmpty ? '' : '  eingehängt: ${d.mounts.join(', ')}'}${d.large ? '  ⚠ groß' : ''}');
  }
  final hidden = list.where((d) => !d.eligible(all: all)).toList();
  for (final d in hidden) {
    final why = d.system ? 'Systemlaufwerk${d.systemReason.isEmpty ? '' : ' – ${d.systemReason}'}' : (d.readOnly ? 'schreibgeschützt' : (d.size == 0 ? 'leer/keine Karte' : 'intern oder > 256 GB (--all)'));
    stdout.writeln('  ausgeblendet: ${d.device} ${d.sizeText} ${d.name} – $why');
  }
}

Future<void> _write(Map<String, String> o, Set<String> flags) async {
  final img = File(o['image'] ?? _die('--image fehlt'));
  final dev = o['device'] ?? _die('--device fehlt (n8image drives zeigt die SD-Karten)');
  if (!img.existsSync()) _die('Image nicht gefunden: ${img.path}');
  final all = flags.contains('all');
  final list = await listDrives();
  final d = list.where((x) => x.device == dev || (Platform.isWindows && x.windowsNumber != null && dev == '${x.windowsNumber}')).firstOrNull ??
      _die('$dev ist kein bekanntes Laufwerk (n8image drives zeigt die SD-Karten)');
  if (d.system) _die('${d.device} ist ein Systemlaufwerk (${d.systemReason}) – das wird nie beschrieben.');
  if (!d.eligible(all: all)) _die('${d.device} (${d.label}) ist keine SD-Karte bzw. größer als 256 GB – mit --all trotzdem zulassen.');
  stdout.writeln('Ziel:  ${d.device}  ${d.label}${d.mounts.isEmpty ? '' : '  (eingehängt: ${d.mounts.join(', ')})'}');
  stdout.writeln('Image: ${img.path} (${formatBytes(img.lengthSync())})');
  if (!flags.contains('yes')) {
    if (!stdin.hasTerminal) _die('Ohne Terminal nur mit --yes');
    stdout.write('ALLE Daten auf ${d.device} werden gelöscht. Zum Bestätigen den Gerätenamen eintippen ($dev): ');
    if ((stdin.readLineSync() ?? '').trim() != dev) _die('nicht bestätigt – nichts geschrieben');
  }
  final cancel = CancelToken();
  final sig = ProcessSignal.sigint.watch().listen((_) => cancel.cancel());
  final tty = stdout.hasTerminal;
  var lastPhase = WritePhase.prepare;
  var lastPct = -1;
  final t0 = DateTime.now();
  stdout.writeln('» Vorbereiten (Administrator-Rechte) …');
  try {
    final r = await SdWriter().write(img, d, verify: !flags.contains('no-verify'), cancel: cancel, onProgress: (p) {
      if (p.phase != lastPhase) {
        if (tty && lastPct >= 0) stdout.writeln();
        lastPhase = p.phase;
        lastPct = -1;
        if (p.phase == WritePhase.write) stdout.writeln('» Schreiben');
        if (p.phase == WritePhase.verify) stdout.writeln('» Prüfen');
      }
      if (p.phase == WritePhase.write || p.phase == WritePhase.verify) {
        final pct = (p.fraction * 100).floor();
        if (pct != lastPct && (tty || pct % 10 == 0)) {
          lastPct = pct;
          final line = '  $pct %  ${formatBytes(p.done)} / ${formatBytes(p.total)}';
          tty ? stdout.write('\r$line   ') : stdout.writeln(line);
        }
      }
    });
    if (tty) stdout.writeln();
    final sec = DateTime.now().difference(t0).inSeconds;
    stdout.writeln('Fertig: ${formatBytes(r.bytes)} geschrieben${r.verified ? ' und geprüft (SHA-256 ${r.sha256.substring(0, 16)}…)' : ''} in ${sec ~/ 60}:${(sec % 60).toString().padLeft(2, '0')} min.');
    stdout.writeln('Karte entnehmen, in die Platine stecken, Antenne an, Strom an.');
  } finally {
    await sig.cancel();
  }
}
