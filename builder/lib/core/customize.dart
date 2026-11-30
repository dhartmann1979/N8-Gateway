// N8 Gateway Image-Builder – ein entpacktes DietPi-Image (.img) für das N8 Gateway einrichten.
//
// Alles passiert direkt in der Image-Datei: Partitionstabelle lesen, die FAT-Partition mit dietpi.txt
// suchen (DIETPISETUP bzw. die Boot-Partition beim Raspberry Pi), Dateien ändern, bei Bedarf den
// Bootloader tauschen. Kein Einhängen, keine Administratorrechte, auf jedem Betriebssystem gleich.
import 'dart:io';
import 'dart:typed_data';

import 'boards.dart';
import 'dietpi_config.dart';
import 'fat.dart';
import 'partitions.dart';
import 'settings.dart';

class CustomizeError implements Exception {
  CustomizeError(this.message);
  final String message;
  @override
  String toString() => message;
}

/// Was beim Einrichten geändert wurde (für Protokoll und Tests)
class CustomizeReport {
  final lines = <String>[];
  String volumeLabel = '';
  int volumeOffset = 0;
  void add(String s) => lines.add(s);
}

/// Werte für den N8-CONFIG-Block des Ersteinrichtungs-Skripts
Map<String, String> firstbootConfig(Catalog cat, Board board, BuildSettings s, {String builder = ''}) => {
      'N8G_REPO': s.repo.isNotEmpty ? s.repo : cat.repo,
      'N8G_BRANCH': s.branch.isNotEmpty ? s.branch : cat.branch,
      'N8G_BOARD': board.gatewayBoard,
      'N8G_TITLE': s.title,
      'N8G_PORT': '${s.port}',
      'N8G_PRESET': s.preset,
      'N8G_HOLD': board.uboot?.hold ?? '',
      'N8G_BUILDER': builder,
    };

/// Richtet [image] (rohes .img, wird verändert) ein.
/// [uboot]: Bootloader für den Tausch (nur Platinen mit `uboot` im Katalog), sonst null.
CustomizeReport customizeImage(
  File image, {
  required Catalog catalog,
  required Board board,
  required BuildSettings settings,
  required String firstbootTemplate,
  Uint8List? uboot,
  String builder = '',
  DateTime? now,
}) {
  final when = now ?? DateTime.now();
  final rep = CustomizeReport();
  final raf = image.openSync(mode: FileMode.append);
  try {
    final parts = readPartitions(raf);
    if (parts.isEmpty) throw CustomizeError('Das Image hat keine Partitionen');
    rep.add('Partitionen: ${parts.map((p) => '${p.number}@${p.offset ~/ 1048576} MiB (${p.type})').join(', ')}');
    final vol = findConfigVolume(raf, [for (final p in parts) p.offset]);
    if (vol == null) throw CustomizeError('Keine FAT-Partition mit dietpi.txt gefunden – ist das ein DietPi-Image?');
    rep.volumeLabel = vol.label;
    rep.volumeOffset = vol.base;
    rep.add('Konfiguration in FAT${vol.fatType}-Partition „${vol.label}“ bei ${vol.base ~/ 1048576} MiB');

    String read(String n) {
      final t = vol.readText(n);
      if (t == null) throw CustomizeError('$n fehlt im Image');
      return t;
    }

    // dietpi.txt
    final dt = setKeyValues(read('dietpi.txt'), settings.dietpiValues(catalog, board));
    vol.writeText('dietpi.txt', dt, modified: when);
    rep.add('dietpi.txt: unbeaufsichtigte Einrichtung, Gerätename ${settings.hostname}, '
        '${settings.wifi ? 'WLAN „${settings.wifiSsid}“' : 'nur LAN'}${settings.staticIp ? ', feste IP ${settings.ip}' : ', DHCP'}');

    // dietpi-wifi.txt
    if (settings.wifi || vol.find('dietpi-wifi.txt') != null) {
      final cur = vol.readText('dietpi-wifi.txt') ?? '';
      vol.writeText('dietpi-wifi.txt', setWifi(cur, ssid: settings.wifiSsid, key: settings.wifiKey), modified: when);
      if (settings.wifi) rep.add('dietpi-wifi.txt: WLAN eingetragen');
    }

    if (board.isRpi) {
      final cfg = vol.readText('config.txt');
      if (cfg == null) throw CustomizeError('config.txt fehlt – Raspberry-Pi-Image erwartet');
      vol.writeText('config.txt', patchRpiConfig(cfg, board.rpiConfig), modified: when);
      final cmd = vol.readText('cmdline.txt');
      if (cmd != null) vol.writeText('cmdline.txt', patchRpiCmdline(cmd), modified: when);
      rep.add('config.txt: ${board.rpiConfig.join(', ')}; cmdline.txt: serielle Konsole entfernt (UART fürs SA818)');
    } else {
      final env = vol.readText('dietpiEnv.txt');
      if (env == null) throw CustomizeError('dietpiEnv.txt fehlt im Image');
      final params = <String, String>{...board.envParams};
      if (board.fdtfile != null) params['fdtfile'] = board.fdtfile!;
      final patched = patchDietpiEnv(env,
          overlayPrefix: board.overlayPrefix, overlays: board.overlays, params: params, removeConsoles: board.removeConsoles);
      vol.writeText('dietpiEnv.txt', patched, modified: when);
      rep.add('dietpiEnv.txt: Overlays ${getKeyValue(patched, 'overlays') ?? '-'}'
          '${board.fdtfile != null ? ', Device Tree ${board.fdtfile}' : ''}');
    }

    // Ersteinrichtungs-Skript
    final script = renderFirstbootScript(firstbootTemplate, firstbootConfig(catalog, board, settings, builder: builder));
    vol.writeText('Automation_Custom_Script.sh', script.replaceAll('\r\n', '\n'), modified: when);
    rep.add('Automation_Custom_Script.sh: Ersteinrichtung N8 Gateway (${settings.branch})');

    // Bootloader
    if (board.uboot != null) {
      if (uboot == null || uboot.isEmpty) throw CustomizeError('Bootloader für ${board.name} fehlt');
      writeBootloader(raf, parts, uboot, board.uboot!.offset);
      rep.add('U-Boot ${board.uboot!.package} (${uboot.length} Bytes) bei ${board.uboot!.offset ~/ 1024} KiB geschrieben');
    }
    raf.flushSync();
  } finally {
    raf.closeSync();
  }
  return rep;
}

/// Bootloader an [offset] schreiben – nur, wenn er komplett vor der ersten Partition liegt und keine GPT stört.
void writeBootloader(RandomAccessFile raf, List<Partition> parts, Uint8List data, int offset) {
  raf.setPositionSync(450);
  final t = raf.readSync(1);
  if (t.isNotEmpty && t[0] == 0xEE) throw CustomizeError('Image mit GPT – Bootloader-Tausch hier nicht vorgesehen');
  final first = parts.map((p) => p.offset).reduce((a, b) => a < b ? a : b);
  if (offset < 1024 || offset + data.length > first) {
    throw CustomizeError('Bootloader (${data.length} Bytes ab $offset) passt nicht vor die erste Partition ($first)');
  }
  // Allwinner-SPL erkennen: „eGON.BT0“ ab Byte 4
  if (data.length > 12 && String.fromCharCodes(data.sublist(4, 12)) != 'eGON.BT0') {
    throw CustomizeError('Bootloader-Datei sieht nicht nach Allwinner-U-Boot aus');
  }
  // wie Armbian (write_uboot_platform): 1 KiB bis 1 MiB leeren, dann den neuen Bootloader schreiben
  final end = first < 1048576 ? first : 1048576;
  raf.setPositionSync(1024);
  raf.writeFromSync(Uint8List(end - 1024));
  raf.setPositionSync(offset);
  raf.writeFromSync(data);
}
