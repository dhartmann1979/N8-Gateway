// Seite 3: Verdrahtung – Pläne für SA818, Ton, Displays und die Stiftleiste der gewählten Platine; als Bild speicherbar.
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/wiring.dart';
import '../pinout.dart';
import '../state.dart';
import '../theme.dart';
import '../wiring_view.dart';

class WiringTab {
  const WiringTab(this.de, this.en, this.icon);
  final String de, en;
  final IconData icon;
}

const wiringTabs = [
  WiringTab('Funkmodul SA818', 'SA818 radio', Icons.settings_input_antenna),
  WiringTab('Ton', 'Audio', Icons.graphic_eq),
  WiringTab('Display I2C', 'Display I2C', Icons.crop_7_5),
  WiringTab('Display SPI', 'Display SPI', Icons.tv),
  WiringTab('Stiftleiste', 'Pin header', Icons.view_column_outlined),
];

class WiringPage extends StatefulWidget {
  const WiringPage({super.key});
  @override
  State<WiringPage> createState() => _WiringPageState();
}

class _WiringPageState extends State<WiringPage> {
  final _shot = GlobalKey();

  WiringPlan? _plan() {
    final c = app.catalog, b = app.board, en = app.en;
    return switch (app.wiringTab) {
      0 => sa818Plan(c, b, en: en),
      1 => audioPlan(c, b, en: en),
      2 => i2cDisplayPlan(c, b, en: en),
      3 => spiDisplayPlan(c, b, en: en),
      _ => null,
    };
  }

  Future<void> _savePng() async {
    final t = app.t;
    try {
      final boundary = _shot.currentContext!.findRenderObject() as RenderRepaintBoundary;
      final img = await boundary.toImage(pixelRatio: 2);
      final data = await img.toByteData(format: ui.ImageByteFormat.png);
      final tab = ['sa818', 'ton', 'display-i2c', 'display-spi', 'stiftleiste'][app.wiringTab];
      final f = File('${app.outputDir}${Platform.pathSeparator}N8-Verdrahtung_${app.board.id}_$tab.png');
      await f.parent.create(recursive: true);
      await f.writeAsBytes(data!.buffer.asUint8List());
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text(t('Gespeichert: ${f.path}', 'Saved: ${f.path}')),
        action: SnackBarAction(label: t('Zeigen', 'Show'), onPressed: () => revealFile(f)),
      ));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t('Speichern fehlgeschlagen: $e', 'Saving failed: $e'))));
    }
  }

  void _copy(String text) {
    Clipboard.setData(ClipboardData(text: text));
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(app.t('Als Text kopiert', 'Copied as text')), duration: const Duration(seconds: 1)));
  }

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final b = app.board;
    final plan = _plan();
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      // Kopf: Platine + Ton-Ausstattung + Reiter
      Glass(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(b.name, style: h2.copyWith(fontSize: 21)),
                const SizedBox(height: 3),
                Text(b.soc, style: const TextStyle(color: N8.muted, fontSize: 13)),
              ]),
            ),
            AudioBadge(kind: b.audio.kind),
          ]),
          const SizedBox(height: 14),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(children: [
              for (var i = 0; i < wiringTabs.length; i++)
                Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: _TabChip(
                    key: ValueKey('wiring-tab-$i'),
                    label: app.en ? wiringTabs[i].en : wiringTabs[i].de,
                    icon: wiringTabs[i].icon,
                    selected: app.wiringTab == i,
                    onTap: () => app.update(() => app.wiringTab = i),
                  ),
                ),
            ]),
          ),
        ]),
      ),
      const SizedBox(height: 16),
      // Plan (als Bild speicherbar)
      RepaintBoundary(
        key: _shot,
        child: Container(
          padding: const EdgeInsets.fromLTRB(18, 16, 18, 14),
          decoration: BoxDecoration(
            gradient: const LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Color(0xFF0F1736), N8.bg, Color(0xFF120B2E)]),
            borderRadius: BorderRadius.circular(20),
            border: Border.all(color: N8.glassBorder),
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Icon(wiringTabs[app.wiringTab].icon, color: N8.accent, size: 20),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                    '${t('Verdrahtung', 'Wiring')} · ${app.en ? wiringTabs[app.wiringTab].en : wiringTabs[app.wiringTab].de} · ${b.name}',
                    style: const TextStyle(fontFamily: 'Exo2', fontWeight: FontWeight.w700, fontSize: 17)),
              ),
              Image.asset('assets/logos/app-icon.png', width: 30, height: 30),
            ]),
            const SizedBox(height: 6),
            if (plan != null) ...[
              WiringDiagram(plan: plan),
              WireLegend(plan: plan, en: app.en),
            ] else ...[
              const SizedBox(height: 8),
              HeaderDiagram(board: b),
              if (b.audio.header.isNotEmpty) ...[
                const SizedBox(height: 18),
                Text('${t('Audio', 'Audio')} · ${b.audio.connectorL(app.en)}',
                    style: const TextStyle(color: N8.moon, letterSpacing: 1.2, fontSize: 12, fontWeight: FontWeight.w700)),
                const SizedBox(height: 8),
                AudioHeaderStrip(board: b),
              ],
            ],
            const SizedBox(height: 8),
            Text('N8 Gateway Image-Builder · ${t('Richtwerte, ohne Gewähr – vor dem Einschalten prüfen', 'guide values, no warranty – check before powering on')}',
                style: TextStyle(color: N8.muted.withValues(alpha: .75), fontSize: 11)),
          ]),
        ),
      ),
      const SizedBox(height: 12),
      Wrap(spacing: 10, runSpacing: 10, children: [
        PillButton(label: t('Als Bild speichern', 'Save as image'), icon: Icons.image_outlined, onPressed: _savePng),
        if (plan != null)
          GhostButton(label: t('Als Text kopieren', 'Copy as text'), icon: Icons.copy_rounded, onPressed: () => _copy(planAsText(plan))),
        GhostButton(
          label: t('Alle Pläne als Text', 'All plans as text'),
          icon: Icons.description_outlined,
          onPressed: () => _copy(allPlans(app.catalog, b, en: app.en).map(planAsText).join('\n')),
        ),
      ]),
      const SizedBox(height: 18),
      if (plan != null)
        LayoutBuilder(builder: (context, c) {
          final table = Glass(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(t('Verbindungen', 'Connections'), style: h2),
              const SizedBox(height: 10),
              _ConnectionTable(plan: plan),
            ]),
          );
          final notes = Glass(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(t('Gut zu wissen', 'Good to know'), style: h2),
              const SizedBox(height: 10),
              for (final n in plan.notes)
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Padding(padding: EdgeInsets.only(top: 3), child: Icon(Icons.bolt, size: 15, color: N8.moon)),
                    const SizedBox(width: 6),
                    Expanded(child: Text(n, style: const TextStyle(height: 1.4, fontSize: 13.5))),
                  ]),
                ),
            ]),
          );
          return c.maxWidth > 860
              ? IntrinsicHeight(
                  child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [Expanded(flex: 6, child: table), const SizedBox(width: 16), Expanded(flex: 5, child: notes)]))
              : Column(children: [table, const SizedBox(height: 16), notes]);
        }),
      if (app.wiringTab == 0) ...[
        const SizedBox(height: 16),
        Note(
          t('Das SA818 darf niemals ohne Antenne (oder 50-Ω-Dummy-Load) senden. Antenne zuerst anschließen, dann einschalten.',
              'The SA818 must never transmit without an antenna (or 50 Ω dummy load). Connect the antenna first, then power on.'),
          kind: 'danger',
          title: t('Nie ohne Antenne senden', 'Never transmit without an antenna'),
          icon: Icons.settings_input_antenna,
        ),
      ],
      if (app.wiringTab == 1 || app.wiringTab == 0) ...[
        const SizedBox(height: 16),
        _Bom(tab: app.wiringTab),
      ],
      if (!b.tested) ...[
        const SizedBox(height: 16),
        Note(
          t('Diese Belegung stammt aus den Unterlagen des Herstellers und ist an echter Hardware noch nicht geprüft. '
              'Bitte vor dem Löten mit dem Aufdruck auf der Platine vergleichen – Rückmeldungen gerne im GitHub-Repo.',
              'This pinout comes from the manufacturer\'s documentation and has not been checked on real hardware yet. '
              'Please compare with the board silkscreen before soldering – feedback welcome in the GitHub repository.'),
          kind: 'warn',
          title: t('An Hardware noch ungeprüft', 'Not yet verified on hardware'),
        ),
      ],
    ]);
  }
}

class _TabChip extends StatelessWidget {
  const _TabChip({super.key, required this.label, required this.icon, required this.selected, required this.onTap});
  final String label;
  final IconData icon;
  final bool selected;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) => Material(
        color: selected ? N8.accent.withValues(alpha: .18) : Colors.black.withValues(alpha: .22),
        shape: StadiumBorder(side: BorderSide(color: selected ? N8.accent : N8.glassBorder, width: selected ? 1.6 : 1)),
        child: InkWell(
          customBorder: const StadiumBorder(),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
            child: Row(mainAxisSize: MainAxisSize.min, children: [
              Icon(icon, size: 17, color: selected ? N8.accent : N8.muted),
              const SizedBox(width: 7),
              Text(label, style: TextStyle(fontWeight: selected ? FontWeight.w700 : FontWeight.w500, color: selected ? N8.text : N8.muted)),
            ]),
          ),
        ),
      );
}

class _ConnectionTable extends StatelessWidget {
  const _ConnectionTable({required this.plan});
  final WiringPlan plan;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    TextStyle head = const TextStyle(color: N8.muted, fontSize: 11.5, fontWeight: FontWeight.w700, letterSpacing: .8);
    return Table(
      columnWidths: const {0: IntrinsicColumnWidth(), 1: FlexColumnWidth(1.2), 2: IntrinsicColumnWidth(), 3: FlexColumnWidth(1)},
      defaultVerticalAlignment: TableCellVerticalAlignment.middle,
      children: [
        TableRow(children: [
          Padding(padding: const EdgeInsets.only(bottom: 6, right: 12), child: Text(t('PLATINE', 'BOARD'), style: head)),
          Text('', style: head),
          Padding(padding: const EdgeInsets.symmetric(horizontal: 10), child: Text('', style: head)),
          Text(plan.deviceTitle.toUpperCase(), style: head),
        ]),
        for (final w in plan.wires)
          TableRow(
            decoration: const BoxDecoration(border: Border(top: BorderSide(color: N8.glassBorder))),
            children: [
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 8),
                child: Row(mainAxisSize: MainAxisSize.min, children: [
                  Container(width: 10, height: 10, decoration: BoxDecoration(shape: BoxShape.circle, color: wireColor(w.kind))),
                  const SizedBox(width: 8),
                  Text(w.board.pin, style: mono.copyWith(fontWeight: FontWeight.w700, color: wireColor(w.kind))),
                  const SizedBox(width: 12),
                ]),
              ),
              Text(w.board.label, style: const TextStyle(fontSize: 13)),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 10),
                child: Icon(w.kind == 'gnd' ? Icons.horizontal_rule : (w.toBoard ? Icons.west : Icons.east), size: 16, color: N8.muted),
              ),
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${w.device.pin == w.device.label ? '' : '${w.device.pin} · '}${w.device.label}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                  if (w.part != null || w.note != null)
                    Text([if (w.part != null) w.part!, if (w.note != null) w.note!].join(' · '), style: const TextStyle(color: N8.muted, fontSize: 11.5)),
                ]),
              ),
            ],
          ),
      ],
    );
  }
}

/// Einkaufsliste für Funkmodul bzw. Ton
class _Bom extends StatelessWidget {
  const _Bom({required this.tab});
  final int tab;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final a = app.board.audio;
    final items = tab == 0
        ? [
            (Icons.memory, t('SA818 (2 m: SA818-V · 70 cm: SA818-U)', 'SA818 (2 m: SA818-V · 70 cm: SA818-U)')),
            (Icons.settings_input_antenna, t('Antenne mit SMA/IPEX-Kabel passend zum Band', 'Antenna with SMA/IPEX cable for the band')),
            (Icons.battery_charging_full, t('Elko 100 µF + Kondensator 100 nF an VBAT', 'Electrolytic 100 µF + 100 nF capacitor at VBAT')),
            (Icons.cable, t('Dupont-Kabel oder Lochraster-Platine (z. B. VoltNode)', 'Dupont wires or perfboard (e.g. VoltNode)')),
            (Icons.power, t('Netzteil 5 V / mindestens 2 A', 'Power supply 5 V / at least 2 A')),
          ]
        : [
            if (a.kind == 'usb' || a.kind == 'lineout') (Icons.usb, t('USB-Soundkarte mit CM108-Chip', 'USB sound card with CM108 chip')),
            if (a.kind == 'jack') (Icons.headset_mic_outlined, t('4-poliger 3,5-mm-Klinkenstecker (CTIA) oder Headset-Adapter', '4-pole 3.5 mm plug (CTIA) or headset adapter')),
            (Icons.circle_outlined, t('2 × Kondensator 1 µF (Folie/Keramik)', '2 × capacitor 1 µF (film/ceramic)')),
            (Icons.linear_scale, t('Widerstände 10 kΩ und 1 kΩ (Spannungsteiler AF_OUT)', 'Resistors 10 kΩ and 1 kΩ (AF_OUT divider)')),
            (Icons.tune, t('Trimmer 10 kΩ für den Sendepegel', '10 kΩ trimmer for the transmit level')),
          ];
    return Glass(
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          const Icon(Icons.shopping_basket_outlined, color: N8.moon2, size: 20),
          const SizedBox(width: 8),
          Text(t('Einkaufsliste', 'Parts list'), style: h2),
        ]),
        const SizedBox(height: 10),
        Wrap(spacing: 10, runSpacing: 10, children: [
          for (final (ic, s) in items)
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 9),
              decoration: BoxDecoration(color: Colors.black.withValues(alpha: .22), borderRadius: BorderRadius.circular(12), border: Border.all(color: N8.glassBorder)),
              child: Row(mainAxisSize: MainAxisSize.min, children: [
                Icon(ic, size: 17, color: N8.accent),
                const SizedBox(width: 8),
                Text(s, style: const TextStyle(fontSize: 13)),
              ]),
            ),
        ]),
      ]),
    );
  }
}

/// Plakette für die Ton-Ausstattung einer Platine
class AudioBadge extends StatelessWidget {
  const AudioBadge({super.key, required this.kind, this.small = false});
  final String kind;
  final bool small;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final (label, c, ic) = switch (kind) {
      'codec' => (t('Analog-Codec ein + aus', 'Analog codec in + out'), N8.ok, Icons.graphic_eq),
      'jack' => (t('Analog-Klinke ein + aus', 'Analog jack in + out'), N8.ok, Icons.headset_mic_outlined),
      'lineout' => (t('Analog aus + USB-Mikro', 'Analog out + USB mic'), N8.moon2, Icons.volume_up_outlined),
      _ => (t('USB-Soundkarte', 'USB sound card'), N8.accent, Icons.usb),
    };
    return Container(
      padding: EdgeInsets.symmetric(horizontal: small ? 8 : 11, vertical: small ? 3 : 6),
      decoration: BoxDecoration(color: c.withValues(alpha: .14), borderRadius: BorderRadius.circular(999), border: Border.all(color: c.withValues(alpha: .6))),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Icon(ic, size: small ? 12 : 15, color: c),
        SizedBox(width: small ? 4 : 6),
        Flexible(child: Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: small ? 10.5 : 12.5, fontWeight: FontWeight.w700, color: c))),
      ]),
    );
  }
}
