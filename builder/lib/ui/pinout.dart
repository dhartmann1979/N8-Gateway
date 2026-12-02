// Stiftleisten-Darstellung (Daten aus image/boards.json): ungerade Pins links, gerade rechts, farbig nach Verwendung.
import 'package:material_ui/material_ui.dart';

import '../core/boards.dart';
import 'state.dart';
import 'theme.dart';
import 'wiring_view.dart';

Color? useColor(String? use) => use == null ? null : wireColor(use);

const _powerCol = Color(0xFFB0303A);
const _gndCol = Color(0xFF1C1C1C);

class HeaderDiagram extends StatelessWidget {
  const HeaderDiagram({super.key, required this.board});
  final Board board;

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final b = board;
    final parts = b.headers.isNotEmpty ? b.headers : [HeaderPart(1, b.headerSize, '')];
    final byPin = {for (final p in b.pins) p.pin: p};

    Widget dot(int pin) {
      final c = useColor(byPin[pin]?.use);
      final nm = b.pinName(pin);
      final power = nm == '3,3 V' || nm == '5 V';
      final gnd = nm == 'GND';
      return Tooltip(
        message: 'Pin $pin: $nm',
        child: Container(
          width: 28,
          height: 28,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            shape: pin == parts.first.from ? BoxShape.rectangle : BoxShape.circle,
            borderRadius: pin == parts.first.from ? BorderRadius.circular(5) : null,
            color: c ?? (power ? _powerCol : (gnd ? _gndCol : const Color(0xFF2A3358))),
            border: Border.all(color: Colors.white.withValues(alpha: .25)),
            boxShadow: [if (c != null) BoxShadow(color: c.withValues(alpha: .45), blurRadius: 8)],
          ),
          child: Text('$pin', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w800, color: c != null ? N8.bg : Colors.white)),
        ),
      );
    }

    TextStyle st(int pin) {
      final c = useColor(byPin[pin]?.use);
      return TextStyle(
          fontSize: 12.5,
          color: c ?? (byPin[pin] == null ? N8.muted.withValues(alpha: .7) : N8.text),
          fontWeight: c != null ? FontWeight.w700 : FontWeight.w400);
    }

    Widget row(int odd) => Padding(
          padding: const EdgeInsets.symmetric(vertical: 2),
          child: Row(children: [
            Expanded(child: Text(b.pinName(odd), textAlign: TextAlign.right, style: st(odd), overflow: TextOverflow.ellipsis)),
            const SizedBox(width: 10),
            dot(odd),
            const SizedBox(width: 6),
            dot(odd + 1),
            const SizedBox(width: 10),
            Expanded(child: Text(b.pinName(odd + 1), style: st(odd + 1), overflow: TextOverflow.ellipsis)),
          ]),
        );

    final used = b.pins.map((p) => p.use).whereType<String>().toSet();
    return Column(children: [
      for (final h in parts) ...[
        if (h.label.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 6, bottom: 6),
            child: Text(h.label.toUpperCase(), style: const TextStyle(color: N8.moon, letterSpacing: 1.4, fontSize: 12, fontWeight: FontWeight.w700)),
          ),
        for (var p = h.from; p < h.to; p += 2) row(p),
      ],
      const SizedBox(height: 14),
      Wrap(spacing: 18, runSpacing: 6, alignment: WrapAlignment.center, children: [
        if (used.contains('uart')) _legend(wireColor('uart'), 'UART (SA818)'),
        if (used.contains('ptt')) _legend(wireColor('ptt'), 'PTT'),
        if (used.contains('sql')) _legend(wireColor('sql'), 'Squelch'),
        if (used.contains('i2c')) _legend(wireColor('i2c'), 'I2C (Display)'),
        if (used.contains('spi')) _legend(wireColor('spi'), 'SPI (Display)'),
        if (used.contains('dc')) _legend(wireColor('dc'), 'DC / RST'),
        if (used.contains('af')) _legend(wireColor('af'), app.t('Ton ein (AF_OUT)', 'audio in (AF_OUT)')),
        if (used.contains('mic')) _legend(wireColor('mic'), app.t('Ton aus (MIC_IN)', 'audio out (MIC_IN)')),
        _legend(_powerCol, app.t('Spannung', 'Power')),
        _legend(_gndCol, app.t('Masse', 'Ground')),
      ]),
    ]);
  }

  Widget _legend(Color c, String s) => Row(mainAxisSize: MainAxisSize.min, children: [
        Container(width: 12, height: 12, decoration: BoxDecoration(color: c, shape: BoxShape.circle, border: Border.all(color: Colors.white24))),
        const SizedBox(width: 6),
        Text(s, style: const TextStyle(fontSize: 12.5)),
      ]);
}

/// Audio-Leiste (z. B. 13-Pin-Leiste des Orange Pi Zero) als Reihe von Lötpunkten mit Beschriftung
class AudioHeaderStrip extends StatelessWidget {
  const AudioHeaderStrip({super.key, required this.board});
  final Board board;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final a = board.audio;
    if (a.header.isEmpty) return const SizedBox();
    String? kindOf(int pin) {
      for (final l in a.lines) {
        if (l.pin == '$pin') return l.to == 'af' ? 'af' : (l.to == 'mic' ? 'mic' : 'gnd');
      }
      return null;
    }

    return Wrap(spacing: 6, runSpacing: 8, children: [
      for (var i = 0; i < a.header.length; i++)
        Builder(builder: (context) {
          final k = kindOf(i + 1);
          final c = k == null ? null : wireColor(k);
          return Container(
            width: 74,
            padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
            decoration: BoxDecoration(
              color: c?.withValues(alpha: .14) ?? N8.glass,
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: c ?? N8.glassBorder, width: c != null ? 1.6 : 1),
            ),
            child: Column(children: [
              Container(
                width: 24,
                height: 24,
                alignment: Alignment.center,
                decoration: BoxDecoration(shape: i == 0 ? BoxShape.rectangle : BoxShape.circle, borderRadius: i == 0 ? BorderRadius.circular(4) : null, color: c ?? const Color(0xFF2A3358)),
                child: Text('${i + 1}', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w800, color: c != null ? N8.bg : Colors.white)),
              ),
              const SizedBox(height: 5),
              Text(a.header[i], textAlign: TextAlign.center, style: TextStyle(fontSize: 10.5, fontWeight: c != null ? FontWeight.w700 : FontWeight.w400, color: c ?? N8.muted)),
            ]),
          );
        }),
    ]);
  }
}
