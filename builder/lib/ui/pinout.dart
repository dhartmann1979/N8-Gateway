// Stiftleisten-Darstellung und Anschlusstabelle für das SA818 (Daten aus image/boards.json).
import 'package:material_ui/material_ui.dart';

import '../core/boards.dart';
import 'state.dart';
import 'theme.dart';

Color? useColor(String? use) => switch (use) { 'uart' => N8.accent, 'ptt' => N8.moon2, 'sql' => N8.pink, _ => null };

int headerPins(Board b) => b.pins.any((p) => p.pin > 26) ? 40 : 26;

class WiringTable extends StatelessWidget {
  const WiringTable({super.key, required this.board});
  final Board board;

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    PinInfo? pin(String use, [int n = 0]) {
      final l = board.pins.where((p) => p.use == use).toList();
      return l.length > n ? l[n] : null;
    }

    final tx = pin('uart', 0), rx = pin('uart', 1), ptt = pin('ptt'), sql = pin('sql');
    String clean(String s) => s.split('·').first.trim();
    final rows = <(String, String, String, Color?)>[
      if (tx != null) ('SA818 RXD', 'Pin ${tx.pin}', '${clean(tx.name)} · UART TX', N8.accent),
      if (rx != null) ('SA818 TXD', 'Pin ${rx.pin}', '${clean(rx.name)} · UART RX', N8.accent),
      if (ptt != null) ('SA818 PTT', 'Pin ${ptt.pin}', '${clean(ptt.name)} · ${t('Sendetaste', 'push to talk')}', N8.moon2),
      if (sql != null) ('SA818 SQ', 'Pin ${sql.pin}', '${clean(sql.name)} · ${t('Squelch / Träger', 'squelch / carrier')}', N8.pink),
      ('GND', board.isRpi || board.id == 'tinker' ? 'Pin 6' : 'Pin 6 / 9 / 14', t('Masse – immer verbinden', 'ground – always connect'), null),
      (
        t('Ton', 'Audio'),
        board.id == 'opi-zero' ? t('Mic / Line-Out', 'mic / line out') : 'USB',
        board.id == 'opi-zero'
            ? t('analoger Ein-/Ausgang (13-Pin-Leiste) – oder USB-Soundkarte (CM108)', 'analog in/out (13-pin header) – or USB sound card (CM108)')
            : t('USB-Soundkarte (CM108) für Mikrofon- und Lautsprecherleitung', 'USB sound card (CM108) for mic and speaker lines'),
        null
      ),
    ];
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Table(
        columnWidths: const {0: IntrinsicColumnWidth(), 1: IntrinsicColumnWidth(), 2: FlexColumnWidth()},
        defaultVerticalAlignment: TableCellVerticalAlignment.middle,
        children: [
          for (final r in rows)
            TableRow(children: [
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 7),
                child: Row(mainAxisSize: MainAxisSize.min, children: [
                  Container(width: 10, height: 10, decoration: BoxDecoration(shape: BoxShape.circle, color: r.$4 ?? N8.muted)),
                  const SizedBox(width: 8),
                  Text(r.$1, style: const TextStyle(fontWeight: FontWeight.w700)),
                ]),
              ),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 14),
                child: Text(r.$2, style: mono.copyWith(color: r.$4 ?? N8.text, fontWeight: FontWeight.w700)),
              ),
              Text(r.$3, style: const TextStyle(color: N8.muted)),
            ]),
        ],
      ),
      const SizedBox(height: 12),
      Text(
          t('TX der Platine geht an RXD des Moduls und umgekehrt (über Kreuz). Logikpegel 3,3 V. '
              'PTT und Squelch lassen sich später in der Weboberfläche auf andere Pins legen.',
              'The board\'s TX goes to the module\'s RXD and vice versa (crossed). 3.3 V logic. '
              'PTT and squelch can be moved to other pins later in the web interface.'),
          style: const TextStyle(fontSize: 13, height: 1.4)),
    ]);
  }
}

/// Stiftleiste als Tabelle wie auf den üblichen Pinout-Bildern: ungerade Pins links, gerade rechts
class HeaderDiagram extends StatelessWidget {
  const HeaderDiagram({super.key, required this.board});
  final Board board;

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final n = headerPins(board);
    final byPin = {for (final p in board.pins) p.pin: p};
    String name(int pin) => byPin[pin]?.name ?? _default(pin, n);
    Widget dot(int pin) {
      final c = useColor(byPin[pin]?.use);
      final nm = name(pin);
      final power = nm.contains('V') && nm.length < 7;
      final gnd = nm == 'GND';
      return Tooltip(
        message: 'Pin $pin: $nm',
        child: Container(
          width: 26,
          height: 26,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            shape: pin == 1 ? BoxShape.rectangle : BoxShape.circle,
            borderRadius: pin == 1 ? BorderRadius.circular(4) : null,
            color: c ?? (power ? const Color(0xFFB0303A) : (gnd ? const Color(0xFF1C1C1C) : const Color(0xFF2A3358))),
            border: Border.all(color: Colors.white.withValues(alpha: .25)),
          ),
          child: Text('$pin', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w800, color: c != null ? N8.bg : Colors.white)),
        ),
      );
    }

    TextStyle st(int pin) {
      final c = useColor(byPin[pin]?.use);
      return TextStyle(fontSize: 12.5, color: c ?? (byPin[pin] == null ? N8.muted.withValues(alpha: .7) : N8.text), fontWeight: c != null ? FontWeight.w700 : FontWeight.w400);
    }

    return Column(children: [
      for (var r = 0; r < n ~/ 2; r++)
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 2),
          child: Row(children: [
            Expanded(child: Text(name(2 * r + 1), textAlign: TextAlign.right, style: st(2 * r + 1), overflow: TextOverflow.ellipsis)),
            const SizedBox(width: 10),
            dot(2 * r + 1),
            const SizedBox(width: 6),
            dot(2 * r + 2),
            const SizedBox(width: 10),
            Expanded(child: Text(name(2 * r + 2), style: st(2 * r + 2), overflow: TextOverflow.ellipsis)),
          ]),
        ),
      const SizedBox(height: 12),
      Wrap(spacing: 18, runSpacing: 6, children: [
        _legend(N8.accent, 'UART (SA818)'),
        _legend(N8.moon2, 'PTT'),
        _legend(N8.pink, 'Squelch'),
        _legend(const Color(0xFFB0303A), app.t('Spannung', 'Power')),
        _legend(const Color(0xFF1C1C1C), app.t('Masse', 'Ground')),
      ]),
    ]);
  }

  Widget _legend(Color c, String s) => Row(mainAxisSize: MainAxisSize.min, children: [
        Container(width: 12, height: 12, decoration: BoxDecoration(color: c, shape: BoxShape.circle, border: Border.all(color: Colors.white24))),
        const SizedBox(width: 6),
        Text(s, style: const TextStyle(fontSize: 12.5)),
      ]);
}

/// Strom- und Massepins sind bei allen 26/40-Pin-Leisten (Raspberry-Pi-kompatibel) gleich
String _default(int pin, int n) {
  const v33 = {1, 17};
  const v5 = {2, 4};
  const gnd = {6, 9, 14, 20, 25, 30, 34, 39};
  if (v33.contains(pin)) return '3,3 V';
  if (v5.contains(pin)) return '5 V';
  if (gnd.contains(pin)) return 'GND';
  return 'GPIO';
}
