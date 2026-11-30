// Seite 2: Platine wählen – Bild, Modell, Hinweise, Stiftleiste mit SA818-Anschluss, Vorbelegung (VoltNode).
import 'package:flutter_svg/flutter_svg.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/boards.dart';
import '../pinout.dart';
import '../state.dart';
import '../theme.dart';

class BoardPage extends StatelessWidget {
  const BoardPage({super.key});

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final b = app.board;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Wrap(spacing: 14, runSpacing: 14, children: [for (final x in app.catalog.boards) _BoardCard(x)]),
      const SizedBox(height: 22),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(child: Text(b.name, style: h2.copyWith(fontSize: 22))),
            if (b.recommended) _Badge(t('empfohlen', 'recommended')),
          ]),
          const SizedBox(height: 4),
          Text(b.soc, style: const TextStyle(color: N8.muted)),
          if (b.variants.length > 1) ...[
            const SizedBox(height: 16),
            DropdownButtonFormField<String>(
              initialValue: app.settings.variantId,
              decoration: InputDecoration(labelText: t('Modell', 'Model')),
              items: [for (final v in b.variants) DropdownMenuItem(value: v.id, child: Text(v.label))],
              onChanged: (v) => app.update(() => app.settings.variantId = v!),
            ),
          ],
          const SizedBox(height: 14),
          Wrap(spacing: 10, runSpacing: 8, children: [
            _Fact(Icons.download_outlined, 'DietPi_${app.variant.dietpi}'),
            _Fact(Icons.cable, 'SA818: ${b.uart}'),
            if (b.wifi.isNotEmpty) _Fact(Icons.wifi, b.wifi),
          ]),
          if (b.note != null) ...[
            const SizedBox(height: 14),
            Note(app.en ? _noteEn(b) : b.note!, kind: b.uboot != null ? 'warn' : 'info', title: t('Gut zu wissen', 'Good to know')),
          ],
        ]),
      ),
      const SizedBox(height: 18),
      LayoutBuilder(builder: (context, c) {
        final pic = Glass(
          child: Column(children: [
            Text(t('Draufsicht (schematisch)', 'Top view (schematic)'), style: h2),
            const SizedBox(height: 12),
            SvgPicture.asset('assets/boards/${b.picture}.svg', height: 260),
          ]),
        );
        final pins = Glass(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(t('So wird das SA818 angeschlossen', 'How to connect the SA818'), style: h2),
            const SizedBox(height: 12),
            WiringTable(board: b),
          ]),
        );
        return c.maxWidth > 820
            ? IntrinsicHeight(child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [Expanded(flex: 5, child: pic), const SizedBox(width: 18), Expanded(flex: 6, child: pins)]))
            : Column(children: [pic, const SizedBox(height: 18), pins]);
      }),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(t('Stiftleiste', 'Pin header'), style: h2),
          const SizedBox(height: 4),
          Text(t('Pin 1 ist auf der Platine mit einem eckigen Lötpunkt bzw. einer „1“ markiert.', 'Pin 1 is marked on the board with a square pad or a "1".'),
              style: const TextStyle(color: N8.muted)),
          const SizedBox(height: 14),
          HeaderDiagram(board: b),
        ]),
      ),
      if (b.presets.isNotEmpty) ...[
        const SizedBox(height: 18),
        for (final pid in b.presets) _PresetCard(app.catalog.presets[pid]!),
      ],
    ]);
  }

  String _noteEn(Board b) => switch (b.id) {
        'opi-zero' => 'DietPi no longer offers its own image for the Orange Pi Zero. The base is therefore the official DietPi image for the '
            'NanoPi NEO (same H3 chip). The image builder writes the official Armbian U-Boot for the Orange Pi Zero into it and selects its device tree.',
        'opi-zero2' => 'DietPi offers no image for the Zero 2. The base is the official DietPi image for the Zero 3 (same family) with the '
            'official Armbian U-Boot for the Zero 2.',
        'tinker' => 'The serial console stays on UART2 (pins 32/33). The SA818 is connected to UART1 (pins 8/10).',
        _ => b.note ?? '',
      };
}

class _Badge extends StatelessWidget {
  const _Badge(this.text);
  final String text;
  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(gradient: N8.pill, borderRadius: BorderRadius.circular(999)),
        child: Text(text.toUpperCase(), style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w800, letterSpacing: 1.2, color: Colors.white)),
      );
}

class _Fact extends StatelessWidget {
  const _Fact(this.icon, this.text);
  final IconData icon;
  final String text;
  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        decoration: BoxDecoration(color: Colors.black.withValues(alpha: .25), borderRadius: BorderRadius.circular(999), border: Border.all(color: N8.glassBorder)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          Icon(icon, size: 15, color: N8.accent),
          const SizedBox(width: 6),
          Flexible(child: Text(text, style: const TextStyle(fontSize: 13))),
        ]),
      );
}

class _BoardCard extends StatelessWidget {
  const _BoardCard(this.b);
  final Board b;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final sel = app.settings.boardId == b.id;
    return SizedBox(
      width: 178,
      child: Material(
        color: sel ? N8.accent.withValues(alpha: .13) : N8.glass,
        shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(18), side: BorderSide(color: sel ? N8.accent : N8.glassBorder, width: sel ? 2 : 1)),
        child: InkWell(
          borderRadius: BorderRadius.circular(18),
          onTap: () => app.selectBoard(b.id),
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Column(children: [
              SizedBox(height: 110, child: SvgPicture.asset('assets/boards/${b.picture}.svg')),
              const SizedBox(height: 8),
              Text(b.name, textAlign: TextAlign.center, style: const TextStyle(fontWeight: FontWeight.w700)),
              const SizedBox(height: 2),
              Text(b.soc.split('·').first.trim(), textAlign: TextAlign.center, style: const TextStyle(color: N8.muted, fontSize: 12)),
              if (b.recommended) const Padding(padding: EdgeInsets.only(top: 6), child: Icon(Icons.star_rounded, color: N8.moon, size: 18)),
            ]),
          ),
        ),
      ),
    );
  }
}

class _PresetCard extends StatelessWidget {
  const _PresetCard(this.p);
  final Preset p;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final on = app.settings.preset == p.id;
    return Glass(
      border: on ? N8.moon2 : null,
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Icon(Icons.developer_board, color: N8.moon2, size: 28),
        const SizedBox(width: 14),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(app.t('Vorbelegung: ${p.name}', 'Preset: ${p.name}'), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
            const SizedBox(height: 4),
            Text(
                app.en && p.id == 'voltnode'
                    ? 'SA818 on UART1 (pins 8/10), PTT on pin 12 (PA7), squelch on pin 26 (PA10), audio via the analog input/output. '
                        'Source: github.com/dhartmann1979/VoltNode'
                    : p.text,
                style: const TextStyle(color: N8.muted, height: 1.4)),
            const SizedBox(height: 6),
            Text(
                app.t('Das Gateway startet damit schon fertig eingestellt (PTT, Squelch, Tonkarte). Ändern kannst du alles später in der Weboberfläche.',
                    'The gateway then starts fully configured (PTT, squelch, sound card). You can change everything later in the web interface.'),
                style: const TextStyle(fontSize: 13)),
          ]),
        ),
        Switch(value: on, onChanged: (v) => app.update(() => app.settings.preset = v ? p.id : '')),
      ]),
    );
  }
}
