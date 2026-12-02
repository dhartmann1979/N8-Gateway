// Seite 2: Platine wählen – Galerie mit Filter (analoger Ton), Steckbrief, Hinweise, Vorbelegung (VoltNode).
import 'package:flutter_svg/flutter_svg.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/boards.dart';
import '../state.dart';
import '../theme.dart';
import 'wiring_page.dart';

class BoardPage extends StatelessWidget {
  const BoardPage({super.key});

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final b = app.board;
    final shown = app.catalog.boards.where((x) => switch (app.boardFilter) {
          'analog' => x.audio.analog,
          'other' => !x.audio.analog,
          _ => true,
        });
    final analogCount = app.catalog.boards.where((x) => x.audio.analog).length;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [
        Expanded(
          child: Text(
              t('Am einfachsten geht es mit Platinen, die einen analogen Ton-Ein- und -Ausgang schon eingebaut haben – '
                  'dann hängt das SA818 ohne Soundkarte direkt dran.',
                  'Boards with a built-in analog audio input and output are the easiest – the SA818 connects directly, no sound card needed.'),
              style: const TextStyle(color: N8.muted, height: 1.4)),
        ),
      ]),
      const SizedBox(height: 12),
      Wrap(spacing: 8, runSpacing: 8, children: [
        _Filter('all', t('Alle (${app.catalog.boards.length})', 'All (${app.catalog.boards.length})'), Icons.apps),
        _Filter('analog', t('Analoger Ton eingebaut ($analogCount)', 'Built-in analog audio ($analogCount)'), Icons.graphic_eq),
        _Filter('other', t('Mit USB-Soundkarte', 'With USB sound card'), Icons.usb),
      ]),
      const SizedBox(height: 14),
      Wrap(spacing: 14, runSpacing: 14, children: [for (final x in shown) _BoardCard(x)]),
      const SizedBox(height: 22),
      _Details(b: b),
      if (b.presets.isNotEmpty) ...[
        const SizedBox(height: 18),
        for (final pid in b.presets) _PresetCard(app.catalog.presets[pid]!),
      ],
    ]);
  }
}

class _Filter extends StatelessWidget {
  const _Filter(this.id, this.label, this.icon);
  final String id, label;
  final IconData icon;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final sel = app.boardFilter == id;
    return FilterChip(
      key: ValueKey('filter-$id'),
      selected: sel,
      showCheckmark: false,
      avatar: Icon(icon, size: 16, color: sel ? N8.bg : N8.accent),
      label: Text(label),
      labelStyle: TextStyle(fontWeight: FontWeight.w700, color: sel ? N8.bg : N8.text, fontSize: 13),
      backgroundColor: Colors.black.withValues(alpha: .22),
      selectedColor: N8.accent,
      side: BorderSide(color: sel ? N8.accent : N8.glassBorder),
      shape: const StadiumBorder(),
      onSelected: (_) => app.update(() => app.boardFilter = id),
    );
  }
}

class _Details extends StatelessWidget {
  const _Details({required this.b});
  final Board b;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final ptt = b.pinFor('ptt'), sql = b.pinFor('sql'), tx = b.pinFor('uart', 0), rx = b.pinFor('uart', 1);
    final info = Glass(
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
            isExpanded: true,
            initialValue: app.settings.variantId,
            decoration: InputDecoration(labelText: t('Modell', 'Model')),
            items: [for (final v in b.variants) DropdownMenuItem(value: v.id, child: Text(v.label, overflow: TextOverflow.ellipsis))],
            onChanged: (v) => app.update(() => app.settings.variantId = v!),
          ),
        ],
        const SizedBox(height: 14),
        Wrap(spacing: 8, runSpacing: 8, children: [
          AudioBadge(kind: b.audio.kind),
          _Fact(Icons.download_outlined, 'DietPi_${app.variant.dietpi}'),
          _Fact(Icons.cable, 'SA818: ${b.uart}'),
          if (b.wifi.isNotEmpty) _Fact(Icons.wifi, b.wifi),
          _Fact(b.tested ? Icons.verified_outlined : Icons.science_outlined,
              b.tested ? t('an Hardware geprüft', 'verified on hardware') : t('an Hardware noch ungeprüft', 'not yet verified on hardware')),
        ]),
        if (b.audio.text(app.en).isNotEmpty) ...[
          const SizedBox(height: 14),
          Note(b.audio.text(app.en), kind: b.audio.analog ? 'ok' : 'info', title: t('Ton', 'Audio'), icon: Icons.graphic_eq),
        ],
        if (b.note != null) ...[
          const SizedBox(height: 12),
          Note(app.en ? _noteEn(b) : b.note!, kind: b.uboot != null ? 'warn' : 'info', title: t('Gut zu wissen', 'Good to know')),
        ],
      ]),
    );
    Widget row(String k, String v, Color c) => Padding(
          padding: const EdgeInsets.symmetric(vertical: 5),
          child: Row(children: [
            Container(width: 10, height: 10, decoration: BoxDecoration(shape: BoxShape.circle, color: c)),
            const SizedBox(width: 8),
            SizedBox(width: 92, child: Text(k, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13))),
            Expanded(child: Text(v, style: mono.copyWith(color: c, fontSize: 12.5), overflow: TextOverflow.ellipsis)),
          ]),
        );
    final pic = Glass(
      child: Column(children: [
        SvgPicture.asset('assets/boards/${b.picture}.svg', height: 200),
        const SizedBox(height: 12),
        if (tx != null) row('SA818 RXD', 'Pin ${tx.pin} · ${tx.gpio}', N8.accent),
        if (rx != null) row('SA818 TXD', 'Pin ${rx.pin} · ${rx.gpio}', N8.accent),
        if (ptt != null) row('PTT', 'Pin ${ptt.pin} · ${ptt.gpio}', N8.moon2),
        if (sql != null) row('Squelch', 'Pin ${sql.pin} · ${sql.gpio}', N8.pink),
        const SizedBox(height: 10),
        Align(
          alignment: Alignment.centerRight,
          child: TextButton.icon(
            onPressed: () => app.go(pageWiring),
            icon: const Icon(Icons.cable, size: 18),
            label: Text(t('Komplette Verdrahtung ansehen', 'View complete wiring')),
          ),
        ),
      ]),
    );
    return LayoutBuilder(
      builder: (context, c) => c.maxWidth > 820
          ? IntrinsicHeight(child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [Expanded(flex: 6, child: info), const SizedBox(width: 18), Expanded(flex: 5, child: pic)]))
          : Column(children: [info, const SizedBox(height: 18), pic]),
    );
  }

  String _noteEn(Board b) => switch (b.id) {
        'opi-zero' => 'DietPi no longer offers its own image for the Orange Pi Zero. The base is therefore the official DietPi image for the '
            'NanoPi NEO (same H3 chip). The image builder writes the official Armbian U-Boot for the Orange Pi Zero into it and selects its device tree.',
        'opi-zero2' => 'DietPi offers no image for the Zero 2. The base is the official DietPi image for the Zero 3 (same family) with the '
            'official Armbian U-Boot for the Zero 2.',
        'tinker' => 'The serial console stays on UART2 (pins 32/33). The SA818 is connected to UART1 (pins 8/10).',
        'nanopi-neo' => 'Official DietPi image for the NanoPi NEO – no bootloader swap needed. Same chip as the Orange Pi Zero, but a 24-pin header '
            'and its own audio header. Debug console on the 4-pin header (UART0).',
        'nanopi-neo2' => 'Official DietPi image for the NEO2 or NEO2 Black (64-bit). Note: the audio header of the NEO2 is wired differently from the NEO.',
        'rockpi-s' => 'The debug console is on UART0 (header 1, pins 8/10, 1,500,000 baud). The SA818 therefore goes to UART3 on header 2 (pins 39/40). '
            'On first boot the gateway enables I2C1 and SPI2 for displays with its own overlay.',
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
          Flexible(child: Text(text, style: const TextStyle(fontSize: 12.5))),
        ]),
      );
}

class _BoardCard extends StatefulWidget {
  const _BoardCard(this.b);
  final Board b;
  @override
  State<_BoardCard> createState() => _BoardCardState();
}

class _BoardCardState extends State<_BoardCard> {
  bool _hover = false;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final b = widget.b;
    final sel = app.settings.boardId == b.id;
    return MouseRegion(
      onEnter: (_) => setState(() => _hover = true),
      onExit: (_) => setState(() => _hover = false),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 160),
        width: 222,
        transform: Matrix4.translationValues(0, _hover && !sel ? -3 : 0, 0),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(20),
          boxShadow: [
            if (sel) BoxShadow(color: N8.accent.withValues(alpha: .28), blurRadius: 22, offset: const Offset(0, 6)),
            if (_hover && !sel) BoxShadow(color: Colors.black.withValues(alpha: .35), blurRadius: 16, offset: const Offset(0, 8)),
          ],
        ),
        child: Material(
          color: sel ? N8.accent.withValues(alpha: .13) : N8.glass,
          shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(20), side: BorderSide(color: sel ? N8.accent : (_hover ? N8.accent2.withValues(alpha: .5) : N8.glassBorder), width: sel ? 2 : 1)),
          child: InkWell(
            borderRadius: BorderRadius.circular(20),
            onTap: () => app.selectBoard(b.id),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(14, 12, 14, 14),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  Text(b.family.toUpperCase(), style: const TextStyle(color: N8.muted, fontSize: 10.5, letterSpacing: 1.2, fontWeight: FontWeight.w700)),
                  const Spacer(),
                  if (b.recommended) const Icon(Icons.star_rounded, color: N8.moon, size: 18),
                  if (sel) const Icon(Icons.check_circle, color: N8.accent, size: 18),
                ]),
                const SizedBox(height: 6),
                Center(child: SizedBox(height: 104, child: SvgPicture.asset('assets/boards/${b.picture}.svg'))),
                const SizedBox(height: 10),
                Text(b.name, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5), maxLines: 1, overflow: TextOverflow.ellipsis),
                const SizedBox(height: 2),
                Text(b.soc.split('·').first.trim(), style: const TextStyle(color: N8.muted, fontSize: 12)),
                const SizedBox(height: 8),
                AudioBadge(kind: b.audio.kind, small: true),
              ]),
            ),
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
