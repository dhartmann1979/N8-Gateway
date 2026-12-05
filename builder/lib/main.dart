// N8 Gateway Image-Builder – Desktop-App (Windows, Linux, macOS) im Design der N8schicht.
import 'dart:io';

import 'package:material_ui/material_ui.dart';

import 'core/drives.dart';
import 'core/sd_writer.dart';
import 'ui/state.dart';
import 'ui/theme.dart';
import 'ui/wizard.dart';

void main() {
  // Für die Screenshots der Anleitung: N8_PAGE=3 N8_LANG=en N8_DEMO=1 N8_BOARD=rpi N8_TAB=1 (Verdrahtung)
  final env = Platform.environment;
  if (env['N8_LANG'] == 'en') app.en = true;
  final p = int.tryParse(env['N8_PAGE'] ?? '');
  if (p != null) app.page = p;
  final board = env['N8_BOARD'] ?? '';
  if (board.isNotEmpty) app.selectBoard(board);
  final tab = int.tryParse(env['N8_TAB'] ?? '');
  if (tab != null) app.wiringTab = tab;
  final filter = env['N8_FILTER'] ?? '';
  if (filter.isNotEmpty) app.boardFilter = filter;
  if (env['N8_DEMO'] == '1') {
    app.settings
      ..hostname = 'n8gateway'
      ..rootPassword = 'n8-demo-2026'
      ..wifiSsid = 'Funkbude'
      ..wifiKey = 'geheim-geheim';
    app.passwordRepeat = app.settings.rootPassword;
    app.outputDir = '/home/n8schicht/Downloads';
    if (p == pageBuild && env['N8_DONE'] == '1') app.demoDone();
  }
  // SD-Karte: N8_DRIVES=demo zeigt Beispiel-Laufwerke, N8_WRITE=progress|done einen Schreibvorgang
  if (env['N8_DRIVES'] == 'demo') {
    app.demoDrives = [
      Drive(device: '/dev/sdb', name: 'Generic SD/MMC Reader', size: 31914983424, bus: 'usb', removable: true, mounts: ['/media/n8schicht/boot']),
      Drive(device: '/dev/mmcblk0', name: 'SD-Karte', size: 15931539456, bus: 'mmc', removable: true),
      Drive(device: '/dev/nvme0n1', name: 'Samsung SSD 980', size: 512110190592, bus: 'nvme', system: true, systemReason: 'eingehängt als /'),
    ];
    app.allDrives = app.demoDrives!;
    app.selectedDrive = '/dev/sdb';
    app.writeImagePath = '/home/n8schicht/Downloads/${app.imageName}';
    app.demoImageSize = 2147483648;
    if (env['N8_WRITE'] == 'progress') {
      app.writing = true;
      app.writeStarted = DateTime.now().subtract(const Duration(seconds: 41));
      app.writeProgress = const WriteProgress(WritePhase.write, 1291845632, 2147483648);
    } else if (env['N8_WRITE'] == 'done') {
      app.writeResult = const WriteResult(bytes: 2147483648, sha256: '', verified: true);
      app.writeProgress = const WriteProgress(WritePhase.done, 2147483648, 2147483648);
    }
  }
  runApp(const N8ImageBuilderApp());
}

class N8ImageBuilderApp extends StatelessWidget {
  const N8ImageBuilderApp({super.key});
  @override
  Widget build(BuildContext context) => AppScope(
        child: MaterialApp(
          title: 'N8 Gateway Image-Builder',
          debugShowCheckedModeBanner: false,
          theme: N8.theme(),
          home: const Wizard(),
        ),
      );
}
