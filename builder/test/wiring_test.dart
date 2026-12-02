// Verdrahtungspläne: Für jede Platine müssen SA818, Ton und beide Display-Arten vollständig und eindeutig sein.
import 'package:flutter_test/flutter_test.dart';
import 'package:n8_image_builder/core/boards.dart';
import 'package:n8_image_builder/core/embedded.dart';
import 'package:n8_image_builder/core/wiring.dart';

void main() {
  final cat = Catalog.parse(embeddedBoardsJson);

  test('SA818-Datenblatt: 18 Anschlüsse, wichtige Pins richtig', () {
    expect(cat.sa818.length, 18);
    String name(int n) => cat.sa818.firstWhere((p) => p.pin == n).name;
    expect(name(3), 'AF_OUT');
    expect(name(5), 'PTT');
    expect(name(16), 'RXD');
    expect(name(17), 'TXD');
    expect(name(18), 'MIC_IN');
    expect(name(12), 'ANT');
  });

  for (final b in cat.boards) {
    group(b.id, () {
      test('SA818: UART über Kreuz, PTT, Squelch, Versorgung', () {
        final p = sa818Plan(cat, b);
        final dev = {for (final w in p.wires) w.device.label: w};
        for (final k in ['RXD', 'TXD', 'PTT', 'SQ', 'PD', 'VBAT', 'GND']) {
          expect(dev.containsKey(k), isTrue, reason: '$k fehlt');
        }
        expect(dev['RXD']!.board.pin, 'Pin ${b.pinFor('uart', 0)!.pin}');
        expect(dev['TXD']!.toBoard, isTrue);
        expect(dev['VBAT']!.board.label, '5 V');
        expect(dev['PD']!.board.label, '3,3 V');
        expect(p.extras.map((e) => e.$1.label), contains('ANT'));
        for (final w in p.wires) {
          expect(w.board.pin, isNot('–'), reason: '${w.device.label} ohne Pin');
        }
      });

      test('Ton: Empfang und Senden belegt', () {
        final p = audioPlan(cat, b);
        expect(p.wires.where((w) => w.kind == 'af'), hasLength(1), reason: 'AF_OUT → Eingang');
        expect(p.wires.where((w) => w.kind == 'mic'), hasLength(1), reason: 'Ausgang → MIC_IN');
        expect(p.wires.any((w) => w.kind == 'gnd'), isTrue);
        expect(b.audio.de, isNotEmpty);
        expect(b.audio.en, isNotEmpty);
      });

      test('Displays I2C und SPI vollständig', () {
        final i2c = i2cDisplayPlan(cat, b).wires.map((w) => w.device.pin).toSet();
        expect(i2c, containsAll(['VCC', 'GND', 'SDA', 'SCL']));
        final spi = spiDisplayPlan(cat, b).wires.map((w) => w.device.pin).toSet();
        expect(spi, containsAll(['VCC', 'GND', 'SCL', 'SDA', 'CS', 'DC', 'RES']));
      });

      test('kein Pin doppelt verwendet', () {
        final used = <int, String>{};
        for (final p in b.pins.where((p) => p.use != null && p.use != 'af' && p.use != 'mic')) {
          expect(used.containsKey(p.pin), isFalse, reason: 'Pin ${p.pin} doppelt');
          used[p.pin] = p.use!;
        }
        expect(b.pinFor('ptt')!.pin, isNot(b.pinFor('dc')!.pin));
      });
    });
  }

  test('Textausgabe für die Kommandozeile', () {
    final s = planAsText(sa818Plan(cat, cat.board('opi-zero')));
    expect(s, contains('Pin 8'));
    expect(s, contains('RXD'));
    expect(s, contains('PA7 · PTT'));
  });

  test('Ton-Ausstattung: analoge Platinen', () {
    final analog = cat.boards.where((b) => b.audio.analog).map((b) => b.id);
    expect(analog, containsAll(['opi-zero', 'nanopi-neo', 'nanopi-neo2', 'rockpi-s', 'tinker']));
    expect(cat.board('rpi').audio.kind, 'usb');
    expect(cat.board('opi-zero3').audio.kind, 'lineout');
  });
}
