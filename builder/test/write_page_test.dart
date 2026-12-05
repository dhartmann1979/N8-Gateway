// Oberflächentest SD-Karte: nur SD-Karten wählbar (kein Systemlaufwerk), Schreiben erst nach ausdrücklicher Bestätigung.
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:n8_image_builder/core/drives.dart';
import 'package:n8_image_builder/main.dart';
import 'package:n8_image_builder/ui/state.dart';
import 'package:n8_image_builder/ui/theme.dart';

void main() {
  testWidgets('Laufwerke, Sicherheitsabfrage, Abbrechen', (tester) async {
    tester.view.physicalSize = const Size(1320, 1600);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final img = File('${Directory.systemTemp.createTempSync('n8w').path}/t.img')..writeAsBytesSync(Uint8List(2 << 20));
    app
      ..en = false
      ..page = pageWrite
      ..writeImagePath = img.path
      ..demoDrives = [
        Drive(device: '/dev/sdb', name: 'Generic SD/MMC Reader', size: 31914983424, bus: 'usb', removable: true),
        Drive(device: '/dev/sdc', name: 'Seagate Expansion', size: 4000787030016, bus: 'usb', removable: true),
        Drive(device: '/dev/nvme0n1', name: 'Samsung SSD 980', size: 512110190592, bus: 'nvme', system: true),
      ];
    await tester.pumpWidget(const N8ImageBuilderApp());
    await tester.pumpAndSettle();

    expect(find.text('Direkt auf die SD-Karte schreiben'), findsOneWidget);
    expect(find.text('Generic SD/MMC Reader'), findsOneWidget);
    expect(find.text('Seagate Expansion'), findsNothing, reason: 'große Platte nur mit „alle zeigen“');
    expect(find.text('Samsung SSD 980'), findsNothing, reason: 'Systemlaufwerk nie');
    expect(app.selectedDrive, '/dev/sdb', reason: 'die einzige Karte ist gleich gewählt');

    // „alle zeigen“: große Platte erscheint, Systemlaufwerk weiter nicht
    await tester.tap(find.byType(Checkbox).first);
    await tester.pumpAndSettle();
    expect(find.text('Seagate Expansion'), findsOneWidget);
    expect(find.text('Samsung SSD 980'), findsNothing);
    await tester.tap(find.byType(Checkbox).first);
    await tester.pumpAndSettle();

    // Sicherheitsabfrage: „Jetzt schreiben“ erst nach dem Haken
    await tester.tap(find.widgetWithText(PillButton, 'Auf SD-Karte schreiben'));
    await tester.pumpAndSettle();
    expect(find.text('Alles auf der Karte wird gelöscht'), findsOneWidget);
    PillButton now() => tester.widget<PillButton>(find.widgetWithText(PillButton, 'Jetzt schreiben'));
    expect(now().onPressed, isNull);
    await tester.tap(find.descendant(of: find.byType(AlertDialog), matching: find.byType(Checkbox)));
    await tester.pumpAndSettle();
    expect(now().onPressed, isNotNull);
    // abbrechen – nichts wird geschrieben
    await tester.tap(find.text('Abbrechen'));
    await tester.pumpAndSettle();
    expect(app.writing, isFalse);
    expect(app.writeResult, isNull);
  });
}
