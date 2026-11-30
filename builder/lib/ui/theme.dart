// N8 Gateway Image-Builder – Corporate Design der N8schicht (Farben, Schriften, Glas-Karten, Pillen-Knöpfe).
import 'package:material_ui/material_ui.dart';

class N8 {
  static const bg = Color(0xFF070B17);
  static const badge = Color(0xFF0C1230);
  static const accent = Color(0xFF5AC8FA);
  static const accent2 = Color(0xFF9BD8FF);
  static const text = Color(0xFFF5F7FB);
  static const muted = Color(0xFFAEB9D6);
  static const titleTo = Color(0xFFB4E2FF);
  static const moon = Color(0xFFFFD60A);
  static const moon2 = Color(0xFFFF9F0A);
  static const pink = Color(0xFFFF375F);
  static const ok = Color(0xFF30D158);
  static const glass = Color(0x0EFFFFFF); // rgba(255,255,255,.055)
  static const glassBorder = Color(0x1FFFFFFF); // rgba(255,255,255,.12)
  static const pill = LinearGradient(colors: [moon2, pink]);
  static const sky = LinearGradient(
      begin: Alignment.topLeft, end: Alignment.bottomRight, colors: [Color(0xFF14204A), badge, Color(0xFF251055)], stops: [0, .55, 1]);

  static ThemeData theme() {
    final base = ThemeData(
      brightness: Brightness.dark,
      useMaterial3: true,
      fontFamily: 'Inter',
      scaffoldBackgroundColor: bg,
      colorScheme: const ColorScheme.dark(primary: accent, secondary: moon2, surface: badge, error: pink, onPrimary: bg),
    );
    return base.copyWith(
      textTheme: base.textTheme.apply(bodyColor: text, displayColor: text),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: const Color(0x14FFFFFF),
        labelStyle: const TextStyle(color: muted),
        helperStyle: const TextStyle(color: muted),
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: glassBorder)),
        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: glassBorder)),
        focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: accent, width: 1.6)),
      ),
      dividerColor: glassBorder,
      tooltipTheme: const TooltipThemeData(decoration: BoxDecoration(color: badge, borderRadius: BorderRadius.all(Radius.circular(8)))),
      segmentedButtonTheme: SegmentedButtonThemeData(
        style: ButtonStyle(
          side: const WidgetStatePropertyAll(BorderSide(color: glassBorder)),
          backgroundColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? accent.withValues(alpha: .22) : null),
          foregroundColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? Colors.white : muted),
        ),
      ),
    );
  }
}

const headline = TextStyle(fontFamily: 'Exo2', fontWeight: FontWeight.w700, fontSize: 30, height: 1.15);
const h2 = TextStyle(fontFamily: 'Exo2', fontWeight: FontWeight.w600, fontSize: 19, color: N8.accent2);
const mono = TextStyle(fontFamily: 'JetBrainsMono', fontSize: 13);

/// Überschrift mit Farbverlauf weiß → hellblau wie in der Weboberfläche
class GradientTitle extends StatelessWidget {
  const GradientTitle(this.text, {super.key, this.style = headline});
  final String text;
  final TextStyle style;
  @override
  Widget build(BuildContext context) => ShaderMask(
        shaderCallback: (r) => const LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [Colors.white, N8.titleTo])
            .createShader(r),
        child: Text(text, style: style.copyWith(color: Colors.white)),
      );
}

class Glass extends StatelessWidget {
  const Glass({super.key, required this.child, this.padding = const EdgeInsets.all(20), this.border, this.color});
  final Widget child;
  final EdgeInsets padding;
  final Color? border, color;
  @override
  Widget build(BuildContext context) => Container(
        padding: padding,
        decoration: BoxDecoration(
          color: color ?? N8.glass,
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: border ?? N8.glassBorder),
        ),
        // eigene (durchsichtige) Material-Fläche, damit Klick-Effekte von ListTile/ExpansionTile/InkWell sichtbar bleiben
        child: Material(type: MaterialType.transparency, child: child),
      );
}

/// Hinweis-Kasten: info (blau), warn (orange), danger (rot), ok (grün)
class Note extends StatelessWidget {
  const Note(this.text, {super.key, this.kind = 'info', this.title, this.icon});
  final String text, kind;
  final String? title;
  final IconData? icon;
  @override
  Widget build(BuildContext context) {
    final c = switch (kind) { 'warn' => N8.moon2, 'danger' => N8.pink, 'ok' => N8.ok, _ => N8.accent };
    final ic = icon ?? switch (kind) { 'warn' => Icons.warning_amber_rounded, 'danger' => Icons.dangerous_outlined, 'ok' => Icons.check_circle_outline, _ => Icons.info_outline };
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: c.withValues(alpha: .10),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: c.withValues(alpha: .45)),
      ),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(ic, color: c, size: 22),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            if (title != null) Text(title!, style: TextStyle(fontWeight: FontWeight.w700, color: c)),
            if (title != null) const SizedBox(height: 3),
            Text(text, style: const TextStyle(height: 1.4)),
          ]),
        ),
      ]),
    );
  }
}

/// Knopf mit dem orange-pinken Verlauf (Hauptaktion)
class PillButton extends StatelessWidget {
  const PillButton({super.key, required this.label, this.icon, this.onPressed, this.big = false});
  final String label;
  final IconData? icon;
  final VoidCallback? onPressed;
  final bool big;
  @override
  Widget build(BuildContext context) {
    final on = onPressed != null;
    return Opacity(
      opacity: on ? 1 : .45,
      child: DecoratedBox(
        decoration: BoxDecoration(gradient: N8.pill, borderRadius: BorderRadius.circular(999), boxShadow: [
          if (on) BoxShadow(color: N8.pink.withValues(alpha: .35), blurRadius: 18, offset: const Offset(0, 6)),
        ]),
        child: Material(
          type: MaterialType.transparency,
          child: InkWell(
            borderRadius: BorderRadius.circular(999),
            onTap: onPressed,
            child: Padding(
              padding: EdgeInsets.symmetric(horizontal: big ? 30 : 22, vertical: big ? 16 : 11),
              child: Row(mainAxisSize: MainAxisSize.min, children: [
                if (icon != null) Icon(icon, color: Colors.white, size: big ? 22 : 18),
                if (icon != null) const SizedBox(width: 8),
                Text(label,
                    style: TextStyle(
                        color: Colors.white, fontWeight: FontWeight.w700, letterSpacing: .4, fontSize: big ? 16 : 14)),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}

class GhostButton extends StatelessWidget {
  const GhostButton({super.key, required this.label, this.icon, this.onPressed});
  final String label;
  final IconData? icon;
  final VoidCallback? onPressed;
  @override
  Widget build(BuildContext context) => OutlinedButton.icon(
        onPressed: onPressed,
        icon: Icon(icon ?? Icons.arrow_back, size: 18),
        label: Text(label),
        style: OutlinedButton.styleFrom(
          foregroundColor: N8.text,
          side: const BorderSide(color: N8.glassBorder),
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
          shape: const StadiumBorder(),
        ),
      );
}

/// Nummerierter Schritt einer Anleitung
class StepItem extends StatelessWidget {
  const StepItem(this.n, this.title, this.text, {super.key, this.icon, this.trailing});
  final int n;
  final String title, text;
  final IconData? icon;
  final Widget? trailing;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 14),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Container(
            width: 34,
            height: 34,
            alignment: Alignment.center,
            decoration: const BoxDecoration(shape: BoxShape.circle, gradient: LinearGradient(colors: [N8.moon, N8.moon2])),
            child: Text('$n', style: const TextStyle(color: N8.bg, fontWeight: FontWeight.w800)),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                if (icon != null) Icon(icon, size: 18, color: N8.accent),
                if (icon != null) const SizedBox(width: 6),
                Flexible(child: Text(title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15))),
              ]),
              const SizedBox(height: 4),
              Text(text, style: const TextStyle(color: N8.muted, height: 1.4)),
              if (trailing != null) Padding(padding: const EdgeInsets.only(top: 8), child: trailing),
            ]),
          ),
        ]),
      );
}

/// Kopierbarer Befehl / Adresse
class CodeLine extends StatelessWidget {
  const CodeLine(this.code, {super.key, this.onCopy});
  final String code;
  final VoidCallback? onCopy;
  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.fromLTRB(14, 6, 6, 6),
        decoration: BoxDecoration(color: Colors.black.withValues(alpha: .35), borderRadius: BorderRadius.circular(10)),
        child: Row(children: [
          Expanded(child: SelectableText(code, style: mono.copyWith(color: N8.accent2))),
          if (onCopy != null) IconButton(onPressed: onCopy, icon: const Icon(Icons.copy_rounded, size: 18), tooltip: 'Kopieren / Copy'),
        ]),
      );
}
