// Oberflächentest: Der Assistent muss sich per „Weiter“ durchklicken lassen (Fehler bis 0.5.0: die Seite blieb stehen,
// weil die const-Widgets nach einer Änderung nicht neu gezeichnet wurden).
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:n8_image_builder/main.dart';
import 'package:n8_image_builder/ui/state.dart';
import 'package:n8_image_builder/ui/theme.dart';

String stepLabel(int n) => 'SCHRITT $n / 8';

void main() {
  testWidgets('Weiter, Eingaben und Zurück aktualisieren die Seite', (tester) async {
    tester.view.physicalSize = const Size(1320, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    app
      ..page = 0
      ..en = false;

    await tester.pumpWidget(const N8ImageBuilderApp());
    await tester.pumpAndSettle();
    expect(find.text(stepLabel(1)), findsOneWidget);

    // 1 → 2: Platine
    await tester.tap(find.text('Weiter'));
    await tester.pumpAndSettle();
    expect(find.text(stepLabel(2)), findsOneWidget, reason: 'Weiter auf der Willkommensseite muss zur Platine führen');

    // Platine wechseln: die Auswahl muss sichtbar umspringen
    await tester.tap(find.text('Raspberry Pi').first);
    await tester.pumpAndSettle();
    expect(app.settings.boardId, 'rpi');

    // 2 → 3: Verdrahtung – Reiter umschalten zeichnet den Plan neu
    await tester.tap(find.text('Weiter'));
    await tester.pumpAndSettle();
    expect(find.text(stepLabel(3)), findsOneWidget);
    expect(find.text('Funkmodul SA818'), findsWidgets);
    await tester.tap(find.byKey(const ValueKey('wiring-tab-1')));
    await tester.pumpAndSettle();
    expect(app.wiringTab, 1);
    expect(find.textContaining('USB-Soundkarte'), findsWidgets, reason: 'Raspberry Pi: Ton über USB-Soundkarte');
    await tester.tap(find.byKey(const ValueKey('wiring-tab-4')));
    await tester.pumpAndSettle();
    expect(find.text('GPIO14 · UART TX → SA818 RXD'), findsOneWidget, reason: 'Stiftleiste zeigt die Belegung');

    // 3 → 4: Netzwerk
    await tester.tap(find.text('Weiter'));
    await tester.pumpAndSettle();
    expect(find.text(stepLabel(4)), findsOneWidget);

    // 4 → 5: System (Standardwerte reichen)
    await tester.tap(find.text('Weiter'));
    await tester.pumpAndSettle();
    expect(find.text(stepLabel(5)), findsOneWidget);

    // Ohne Passwort: Weiter gesperrt, Hinweis sichtbar
    PillButton next() => tester.widget<PillButton>(find.widgetWithText(PillButton, 'Weiter'));
    expect(next().onPressed, isNull);

    // Passwort eintragen → Weiter wird freigegeben
    final fields = find.byType(TextField);
    await tester.enterText(fields.at(0), 'geheim-2026');
    await tester.enterText(fields.at(1), 'geheim-2026');
    await tester.pumpAndSettle();
    expect(next().onPressed, isNotNull, reason: 'nach gültigem Passwort muss Weiter freigegeben sein');

    // 5 → 6: Image bauen
    await tester.tap(find.text('Weiter'));
    await tester.pumpAndSettle();
    expect(find.text(stepLabel(6)), findsOneWidget);

    // Zurück
    await tester.tap(find.text('Zurück'));
    await tester.pumpAndSettle();
    expect(find.text(stepLabel(5)), findsOneWidget);

    // Seitenleiste: Klick auf „Netzwerk“
    await tester.tap(find.text('Netzwerk'));
    await tester.pumpAndSettle();
    expect(find.text(stepLabel(4)), findsOneWidget);

    // Sprache umschalten wirkt sofort
    await tester.tap(find.text('EN'));
    await tester.pumpAndSettle();
    expect(find.text('STEP 4 / 8'), findsOneWidget);
  });
}
