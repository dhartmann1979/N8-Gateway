// N8 Gateway Image-Builder – Rahmen: Seitenleiste mit Schritten, Seite, Zurück/Weiter.
import 'package:material_ui/material_ui.dart';

import '../core/version.dart';
import 'pages/board_page.dart';
import 'pages/build_page.dart';
import 'pages/firstboot_page.dart';
import 'pages/network_page.dart';
import 'pages/system_page.dart';
import 'pages/welcome_page.dart';
import 'pages/wiring_page.dart';
import 'pages/write_page.dart';
import 'state.dart';
import 'theme.dart';

class PageInfo {
  const PageInfo(this.de, this.en, this.icon, this.subDe, this.subEn);
  final String de, en, subDe, subEn;
  final IconData icon;
}

const pages = [
  PageInfo('Willkommen', 'Welcome', Icons.waving_hand_outlined, 'Was du brauchst und wie es abläuft', 'What you need and how it works'),
  PageInfo('Platine', 'Board', Icons.memory, 'Welcher Einplatinenrechner?', 'Which single-board computer?'),
  PageInfo('Verdrahtung', 'Wiring', Icons.cable, 'SA818, Ton und Display richtig anschließen', 'Connect SA818, audio and display correctly'),
  PageInfo('Netzwerk', 'Network', Icons.lan_outlined, 'LAN, WLAN und Gerätename', 'LAN, Wi-Fi and hostname'),
  PageInfo('System', 'System', Icons.tune, 'Passwort, Sprache, Zeitzone', 'Password, language, time zone'),
  PageInfo('Image bauen', 'Build image', Icons.construction, 'DietPi laden und einrichten', 'Download and set up DietPi'),
  PageInfo('SD-Karte', 'SD card', Icons.sd_card_outlined, 'Image auf die Karte schreiben', 'Write the image to the card'),
  PageInfo('Erster Start', 'First boot', Icons.power_settings_new, 'Antenne, Strom, Weboberfläche', 'Antenna, power, web interface'),
];

class Wizard extends StatelessWidget {
  const Wizard({super.key});

  Widget _page(int i) => switch (i) {
        0 => const WelcomePage(),
        pageBoard => const BoardPage(),
        pageWiring => const WiringPage(),
        pageNetwork => const NetworkPage(),
        pageSystem => const SystemPage(),
        pageBuild => const BuildPage(),
        pageWrite => const WritePage(),
        _ => const FirstbootPage(),
      };

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final p = app.page;
    final info = pages[p];
    final problems = app.problemsFor(p);
    final busy = app.phase == BuildPhase.running;
    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(
          gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Color(0xFF0F1736), N8.bg, Color(0xFF120B2E)], stops: [0, .55, 1]),
        ),
        child: Row(children: [
          const _Sidebar(),
          Expanded(
            child: Column(children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(36, 26, 36, 6),
                child: Row(crossAxisAlignment: CrossAxisAlignment.center, children: [
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text('${app.t('Schritt', 'Step')} ${p + 1} / ${pages.length}'.toUpperCase(),
                          style: const TextStyle(color: N8.moon, letterSpacing: 1.6, fontSize: 12, fontWeight: FontWeight.w700)),
                      const SizedBox(height: 6),
                      GradientTitle(app.en ? info.en : info.de),
                      const SizedBox(height: 4),
                      Text(app.en ? info.subEn : info.subDe, style: const TextStyle(color: N8.muted, fontSize: 15)),
                    ]),
                  ),
                  if (p > 0) const _BoardChip(),
                ]),
              ),
              Expanded(
                child: AnimatedSwitcher(
                  duration: const Duration(milliseconds: 260),
                  switchInCurve: Curves.easeOutCubic,
                  layoutBuilder: (cur, prev) => Stack(fit: StackFit.expand, children: [...prev, ?cur]),
                  transitionBuilder: (child, a) => FadeTransition(
                    opacity: a,
                    child: SlideTransition(position: Tween(begin: const Offset(.015, 0), end: Offset.zero).animate(a), child: child),
                  ),
                  child: SingleChildScrollView(
                    key: PageStorageKey('page$p'),
                    padding: const EdgeInsets.fromLTRB(36, 18, 36, 24),
                    child: Align(
                      alignment: Alignment.topLeft,
                      child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 1000), child: _page(p)),
                    ),
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.fromLTRB(36, 14, 36, 18),
                decoration: const BoxDecoration(border: Border(top: BorderSide(color: N8.glassBorder))),
                child: Row(children: [
                  if (p > 0) GhostButton(label: app.t('Zurück', 'Back'), onPressed: busy ? null : () => app.go(p - 1)),
                  const SizedBox(width: 16),
                  Expanded(
                    child: problems.isEmpty
                        ? _Progress(p: p)
                        : Row(children: [
                            const Icon(Icons.error_outline, color: N8.pink, size: 18),
                            const SizedBox(width: 8),
                            Expanded(child: Text(problems.first, style: const TextStyle(color: N8.pink), maxLines: 2, overflow: TextOverflow.ellipsis)),
                          ]),
                  ),
                  const SizedBox(width: 16),
                  if (p < pages.length - 1)
                    PillButton(
                      label: app.t('Weiter', 'Next'),
                      icon: Icons.arrow_forward_rounded,
                      onPressed: problems.isNotEmpty || busy || (p == pageBuild && app.phase != BuildPhase.done) ? null : () => app.go(p + 1),
                    ),
                ]),
              ),
            ]),
          ),
        ]),
      ),
    );
  }
}

class _Sidebar extends StatelessWidget {
  const _Sidebar();
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final busy = app.phase == BuildPhase.running;
    return Container(
      width: 270,
      decoration: const BoxDecoration(
        color: Color(0x99070B17),
        border: Border(right: BorderSide(color: N8.glassBorder)),
      ),
      padding: const EdgeInsets.fromLTRB(18, 22, 18, 16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        // Eigenes App-Icon + Schriftzug, damit man den Image-Builder sofort vom Gateway unterscheidet
        Center(child: Image.asset('assets/logos/app-icon.png', width: 118, height: 118, semanticLabel: 'N8 Gateway Image-Builder')),
        const SizedBox(height: 8),
        const Text('N8 Gateway', textAlign: TextAlign.center,
            style: TextStyle(fontFamily: 'Exo2', fontWeight: FontWeight.w600, fontSize: 15, color: N8.accent2, letterSpacing: .8)),
        const Center(
          child: GradientTitle('Image-Builder', style: TextStyle(fontFamily: 'Exo2', fontWeight: FontWeight.w700, fontSize: 26)),
        ),
        const SizedBox(height: 18),
        for (var i = 0; i < pages.length; i++) _StepTile(i, enabled: !busy && (i <= app.page || _reachable(i)), last: i == pages.length - 1),
        const Spacer(),
        Row(mainAxisAlignment: MainAxisAlignment.center, children: [
          SegmentedButton<bool>(
            showSelectedIcon: false,
            segments: const [ButtonSegment(value: false, label: Text('DE')), ButtonSegment(value: true, label: Text('EN'))],
            selected: {app.en},
            onSelectionChanged: (s) => app.update(() => app.en = s.first),
          ),
        ]),
        const SizedBox(height: 14),
        Opacity(opacity: .85, child: ClipRRect(borderRadius: BorderRadius.circular(10), child: Image.asset('assets/logos/n8schicht-logo.png'))),
        const SizedBox(height: 8),
        Text('Version $builderVersion', textAlign: TextAlign.center, style: const TextStyle(color: N8.muted, fontSize: 12)),
      ]),
    );
  }

  bool _reachable(int i) {
    // Schritte bis zum Bau frei wählbar, solange die Eingaben stimmen; danach erst nach fertigem Image
    if (i <= pageBuild) return app.problems().isEmpty || i <= pageSystem;
    return app.phase == BuildPhase.done;
  }
}

class _StepTile extends StatelessWidget {
  const _StepTile(this.i, {required this.enabled, this.last = false});
  final int i;
  final bool enabled, last;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final sel = app.page == i;
    final done = i < app.page;
    final info = pages[i];
    return Padding(
      padding: const EdgeInsets.only(bottom: 2),
      child: Material(
        color: sel ? N8.accent.withValues(alpha: .14) : Colors.transparent,
        borderRadius: BorderRadius.circular(12),
        child: InkWell(
          borderRadius: BorderRadius.circular(12),
          onTap: enabled ? () => app.go(i) : null,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
            child: Row(children: [
              Container(
                width: 28,
                height: 28,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: sel ? const LinearGradient(colors: [N8.moon, N8.moon2]) : null,
                  color: sel ? null : (done ? N8.accent.withValues(alpha: .25) : N8.glass),
                  border: Border.all(color: sel ? Colors.transparent : N8.glassBorder),
                ),
                child: done && !sel
                    ? const Icon(Icons.check, size: 16, color: N8.accent)
                    : Text('${i + 1}', style: TextStyle(fontWeight: FontWeight.w800, color: sel ? N8.bg : N8.muted, fontSize: 13)),
              ),
              const SizedBox(width: 12),
              Icon(info.icon, size: 18, color: sel ? N8.accent : N8.muted.withValues(alpha: enabled ? 1 : .5)),
              const SizedBox(width: 8),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(app.en ? info.en : info.de,
                      style: TextStyle(
                          fontWeight: sel ? FontWeight.w700 : FontWeight.w500,
                          color: sel ? N8.text : N8.muted.withValues(alpha: enabled ? 1 : .5))),
                  if (sel)
                    Text(app.en ? info.subEn : info.subDe,
                        maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 11, color: N8.muted)),
                ]),
              ),
            ]),
          ),
        ),
      ),
    );
  }
}

/// Fortschrittsbalken unten in der Mitte (wenn kein Fehler angezeigt wird)
class _Progress extends StatelessWidget {
  const _Progress({required this.p});
  final int p;
  @override
  Widget build(BuildContext context) {
    final f = (p + 1) / pages.length;
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 320),
        child: Row(children: [
          Expanded(
            child: ClipRRect(
              borderRadius: BorderRadius.circular(999),
              child: Stack(children: [
                Container(height: 6, color: N8.glass),
                FractionallySizedBox(
                  widthFactor: f,
                  child: Container(height: 6, decoration: const BoxDecoration(gradient: LinearGradient(colors: [N8.accent, N8.moon, N8.moon2]))),
                ),
              ]),
            ),
          ),
          const SizedBox(width: 10),
          Text('${(f * 100).round()} %', style: const TextStyle(color: N8.muted, fontSize: 12, fontWeight: FontWeight.w700)),
        ]),
      ),
    );
  }
}

/// Gewählte Platine oben rechts – mit Klick zurück zur Auswahl
class _BoardChip extends StatelessWidget {
  const _BoardChip();
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final b = app.board;
    return Material(
      color: Colors.black.withValues(alpha: .25),
      shape: const StadiumBorder(side: BorderSide(color: N8.glassBorder)),
      child: InkWell(
        customBorder: const StadiumBorder(),
        onTap: app.phase == BuildPhase.running ? null : () => app.go(pageBoard),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(8, 6, 16, 6),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            CircleAvatar(radius: 15, backgroundColor: N8.accent.withValues(alpha: .15), child: const Icon(Icons.memory, size: 17, color: N8.accent)),
            const SizedBox(width: 10),
            Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
              Text(b.name, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
              Text(app.variant.label == b.name ? b.soc.split('·').first.trim() : app.variant.label,
                  style: const TextStyle(color: N8.muted, fontSize: 11)),
            ]),
          ]),
        ),
      ),
    );
  }
}
