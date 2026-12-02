// N8 Gateway Image-Builder – Verdrahtungsplan als Grafik: Platine links, Gerät rechts, farbige Leitungen dazwischen.
import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../core/wiring.dart';
import 'theme.dart';

/// Farbe je Leitungsart (gleich in Plan, Tabelle, Stiftleiste und Legende)
Color wireColor(String? kind) => switch (kind) {
  'uart' => N8.accent,
  'ptt' => N8.moon2,
  'sql' => N8.pink,
  'power' => const Color(0xFFFF6961),
  'v5' => const Color(0xFFFF453A),
  'gnd' => const Color(0xFF9AA3B5),
  'af' => N8.moon,
  'mic' => const Color(0xFFFF8AD8),
  'i2c' => const Color(0xFFBF5AF2),
  'spi' => N8.ok,
  'dc' || 'rst' => const Color(0xFF66D4CF),
  'ant' => N8.pink,
  _ => N8.muted,
};

String wireKindLabel(String kind, bool en) => switch (kind) {
  'uart' => 'UART',
  'ptt' => 'PTT',
  'sql' => 'Squelch',
  'power' => '3,3 V',
  'v5' => '5 V',
  'gnd' => en ? 'Ground' : 'Masse',
  'af' => en ? 'RX audio' : 'Empfangston',
  'mic' => en ? 'TX audio' : 'Sendeton',
  'i2c' => 'I2C',
  'spi' => 'SPI',
  'dc' || 'rst' => 'DC / RST',
  _ => kind,
};

/// Zeichnet einen [WiringPlan]. Höhe ergibt sich aus der Zahl der Leitungen.
class WiringDiagram extends StatelessWidget {
  const WiringDiagram({super.key, required this.plan});
  final WiringPlan plan;

  static const rowH = 44.0, headH = 58.0, pad = 18.0;

  double heightFor(int rows) => headH + rows * rowH + pad * 2 + 8;

  @override
  Widget build(BuildContext context) {
    final right = _rightRows(plan);
    final rows = math.max(plan.wires.length, right.length);
    return LayoutBuilder(
      builder: (context, c) {
        final w = c.maxWidth.isFinite ? c.maxWidth : 900.0;
        return SizedBox(
          width: w,
          height: heightFor(rows),
          child: CustomPaint(painter: _WiringPainter(plan, right)),
        );
      },
    );
  }
}

/// Zeilen der Geräteseite: jedes Geräte-Ende nur einmal, nach Pin-Nummer sortiert (wie am echten Modul), dann Extras
List<(WireEnd, String?, String?)> _rightRows(WiringPlan p) {
  final seen = <String>{};
  final rows = <(WireEnd, String?, String?)>[];
  for (final w in p.wires) {
    if (seen.add('${w.device.pin}|${w.device.label}')) rows.add((w.device, w.kind, null));
  }
  final numeric = rows.every((r) => int.tryParse(r.$1.pin) != null);
  final all = [...rows, for (final e in p.extras) (e.$1, e.$1.label == 'ANT' ? 'ant' : null, e.$2)];
  if (numeric && p.extras.every((e) => int.tryParse(e.$1.pin) != null)) {
    all.sort((a, b) => int.parse(a.$1.pin).compareTo(int.parse(b.$1.pin)));
  }
  return all;
}

class _WiringPainter extends CustomPainter {
  _WiringPainter(this.plan, this.right);
  final WiringPlan plan;
  final List<(WireEnd, String?, String?)> right;

  static const rowH = WiringDiagram.rowH, headH = WiringDiagram.headH, pad = WiringDiagram.pad;

  TextPainter _tp(String s, TextStyle st, {double max = 400, TextAlign align = TextAlign.left}) => TextPainter(
    text: TextSpan(text: s, style: st),
    textDirection: TextDirection.ltr,
    textAlign: align,
    maxLines: 1,
    ellipsis: '…',
  )..layout(maxWidth: max);

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final leftW = math.min(330.0, w * .36), rightW = math.min(300.0, w * .32);
    final antSpace = plan.extras.any((e) => e.$1.label == 'ANT') ? 54.0 : 0.0;
    final lx = pad, rx = w - pad - rightW - antSpace;
    final rowsL = plan.wires.length, rowsR = right.length;
    final top = pad;

    void box(double x, double width, int rows, String title, String sub, Color edge) {
      final r = RRect.fromRectAndRadius(Rect.fromLTWH(x, top, width, headH + rows * rowH + 8), const Radius.circular(18));
      canvas.drawRRect(
        r,
        Paint()
          ..shader = const LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [Color(0xFF16224F), Color(0xFF0C1230)],
          ).createShader(r.outerRect),
      );
      canvas.drawRRect(
        r,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1.4
          ..color = edge.withValues(alpha: .55),
      );
      _tp(
        title,
        const TextStyle(fontFamily: 'Exo2', fontWeight: FontWeight.w700, fontSize: 16, color: N8.text),
        max: width - 28,
      ).paint(canvas, Offset(x + 16, top + 12));
      _tp(sub, const TextStyle(fontSize: 11.5, color: N8.muted, letterSpacing: .3), max: width - 28).paint(canvas, Offset(x + 16, top + 34));
    }

    final parts = plan.boardTitle.split(' · ');
    box(lx, leftW, rowsL, parts.first, parts.length > 1 ? parts.sublist(1).join(' · ') : '', N8.accent);
    box(rx, rightW, rowsR, plan.deviceTitle, plan.title, N8.moon2);

    double rowY(int i) => top + headH + i * rowH + rowH / 2;

    // Anschluss-Plakette (Pin-Nummer) – farbig je Leitungsart
    Rect badge(Offset c, String text, Color col, {bool filled = true}) {
      final tp = _tp(text, TextStyle(fontFamily: 'JetBrainsMono', fontSize: 12, fontWeight: FontWeight.w700, color: filled ? N8.bg : col));
      final bw = math.max(30.0, tp.width + 14);
      final rect = Rect.fromCenter(center: c, width: bw, height: 24);
      final rr = RRect.fromRectAndRadius(rect, const Radius.circular(7));
      canvas.drawRRect(rr, Paint()..color = filled ? col : col.withValues(alpha: .12));
      if (!filled) {
        canvas.drawRRect(
          rr,
          Paint()
            ..style = PaintingStyle.stroke
            ..color = col.withValues(alpha: .6),
        );
      }
      tp.paint(canvas, Offset(rect.center.dx - tp.width / 2, rect.center.dy - tp.height / 2));
      return rect;
    }

    // linke Seite
    final leftAnchor = <Offset>[];
    for (var i = 0; i < rowsL; i++) {
      final wi = plan.wires[i];
      final col = wireColor(wi.kind);
      final y = rowY(i);
      if (i.isOdd) {
        canvas.drawRect(Rect.fromLTWH(lx + 1, y - rowH / 2, leftW - 2, rowH), Paint()..color = Colors.white.withValues(alpha: .025));
      }
      final b = badge(Offset(lx + leftW - 40, y), wi.board.pin.replaceFirst('Pin ', ''), col);
      canvas.drawCircle(Offset(lx + 16, y), 4, Paint()..color = col);
      _tp(
        wi.board.label,
        const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: N8.text),
        max: b.left - lx - 40,
      ).paint(canvas, Offset(lx + 28, y - 9));
      leftAnchor.add(Offset(lx + leftW, y));
    }

    // rechte Seite
    final rightAnchor = <String, Offset>{};
    for (var i = 0; i < rowsR; i++) {
      final (end, kind, note) = right[i];
      final y = rowY(i);
      final col = kind == null ? N8.muted : wireColor(kind);
      if (i.isOdd) {
        canvas.drawRect(Rect.fromLTWH(rx + 1, y - rowH / 2, rightW - 2, rowH), Paint()..color = Colors.white.withValues(alpha: .025));
      }
      final b = badge(Offset(rx + 34, y), end.pin, col, filled: note == null || kind == 'ant');
      if (note == null) {
        _tp(
          end.label,
          const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: N8.text),
          max: rightW - (b.right - rx) - 16,
        ).paint(canvas, Offset(b.right + 10, y - 9));
      } else {
        _tp(end.label, const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, color: N8.text), max: 60).paint(canvas, Offset(b.right + 10, y - 16));
        _tp(
          note,
          TextStyle(fontSize: 11, color: kind == 'ant' ? N8.pink : N8.muted),
          max: rightW - (b.right - rx) - 16,
        ).paint(canvas, Offset(b.right + 10, y + 1));
      }
      rightAnchor['${end.pin}|${end.label}'] = Offset(rx, y);
      if (kind == 'ant') _antenna(canvas, Offset(rx + rightW, y));
    }

    // Leitungen
    final placed = <Rect>[];
    final labels = <void Function()>[];
    for (var i = 0; i < rowsL; i++) {
      final wi = plan.wires[i];
      final a = leftAnchor[i];
      final b = rightAnchor['${wi.device.pin}|${wi.device.label}'];
      if (b == null) continue;
      final col = wireColor(wi.kind);
      final dx = (b.dx - a.dx) * .45;
      final path = Path()
        ..moveTo(a.dx, a.dy)
        ..cubicTo(a.dx + dx, a.dy, b.dx - dx, b.dy, b.dx, b.dy);
      canvas.drawPath(
        path,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 8
          ..strokeCap = StrokeCap.round
          ..color = col.withValues(alpha: .12),
      );
      canvas.drawPath(
        path,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2.6
          ..strokeCap = StrokeCap.round
          ..color = col,
      );
      canvas.drawCircle(a, 4.5, Paint()..color = col);
      canvas.drawCircle(b, 4.5, Paint()..color = col);
      // Pfeil in Signalrichtung (Masse/Spannung ohne Pfeil)
      if (wi.kind != 'gnd') {
        final metric = path.computeMetrics().first;
        final t = metric.getTangentForOffset(metric.length * (wi.toBoard ? .22 : .78))!;
        var dir = t.vector;
        if (wi.toBoard) dir = -dir;
        final p = t.position;
        final n = Offset(-dir.dy, dir.dx);
        final tri = Path()
          ..moveTo(p.dx + dir.dx * 7, p.dy + dir.dy * 7)
          ..lineTo(p.dx - dir.dx * 5 + n.dx * 5.5, p.dy - dir.dy * 5 + n.dy * 5.5)
          ..lineTo(p.dx - dir.dx * 5 - n.dx * 5.5, p.dy - dir.dy * 5 - n.dy * 5.5)
          ..close();
        canvas.drawPath(tri, Paint()..color = col);
      }
      // Bauteil in der Leitung
      if (wi.part != null) {
        final metric = path.computeMetrics().first;
        final tp = _tp(wi.part!, TextStyle(fontFamily: 'JetBrainsMono', fontSize: 11, fontWeight: FontWeight.w700, color: col));
        // Beschriftungen dürfen sich nicht überdecken – entlang der Leitung ausweichen
        var m = metric.getTangentForOffset(metric.length * .5)!.position;
        for (final f in const [.5, .3, .7, .2, .8]) {
          final c = metric.getTangentForOffset(metric.length * f)!.position;
          final rect = Rect.fromCenter(center: c, width: tp.width + 20, height: 26);
          if (!placed.any((x) => x.overlaps(rect))) {
            m = c;
            break;
          }
        }
        placed.add(Rect.fromCenter(center: m, width: tp.width + 20, height: 26));
        labels.add(() {
          final r = RRect.fromRectAndRadius(Rect.fromCenter(center: m, width: tp.width + 16, height: 22), const Radius.circular(999));
          canvas.drawRRect(r, Paint()..color = const Color(0xFF070B17));
          canvas.drawRRect(
            r,
            Paint()
              ..style = PaintingStyle.stroke
              ..strokeWidth = 1.4
              ..color = col,
          );
          tp.paint(canvas, Offset(m.dx - tp.width / 2, m.dy - tp.height / 2));
        });
      }
    }
    for (final l in labels) {
      l();
    }
  }

  void _antenna(Canvas canvas, Offset at) {
    final p = Paint()
      ..color = N8.pink
      ..strokeWidth = 2.4
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;
    final x = at.dx + 30;
    canvas.drawLine(at, Offset(x, at.dy), p);
    canvas.drawLine(Offset(x, at.dy), Offset(x, at.dy - 18), p);
    canvas.drawLine(Offset(x, at.dy - 18), Offset(x - 9, at.dy - 30), p);
    canvas.drawLine(Offset(x, at.dy - 18), Offset(x + 9, at.dy - 30), p);
    canvas.drawLine(Offset(x, at.dy - 18), Offset(x, at.dy - 32), p);
  }

  @override
  bool shouldRepaint(covariant _WiringPainter old) => old.plan != plan;
}

/// Kleine Legende der Leitungsarten eines Plans
class WireLegend extends StatelessWidget {
  const WireLegend({super.key, required this.plan, required this.en});
  final WiringPlan plan;
  final bool en;
  @override
  Widget build(BuildContext context) {
    final kinds = <String>[];
    for (final w in plan.wires) {
      if (!kinds.contains(w.kind)) kinds.add(w.kind);
    }
    return Wrap(
      spacing: 16,
      runSpacing: 6,
      children: [
        for (final k in kinds)
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 18,
                height: 4,
                decoration: BoxDecoration(color: wireColor(k), borderRadius: BorderRadius.circular(2)),
              ),
              const SizedBox(width: 6),
              Text(wireKindLabel(k, en), style: const TextStyle(fontSize: 12.5, color: N8.muted)),
            ],
          ),
      ],
    );
  }
}
