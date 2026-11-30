// Seite 4: System – Passwort, Sprache/Zeitzone/Tastatur, SSH, Gateway-Titel/Port, Erweitert.
import 'package:material_ui/material_ui.dart';

import '../state.dart';
import '../theme.dart';
import 'fields.dart';

const timezones = [
  'Europe/Berlin', 'Europe/Vienna', 'Europe/Zurich', 'Europe/Luxembourg', 'Europe/Amsterdam', 'Europe/Brussels', 'Europe/Paris',
  'Europe/Rome', 'Europe/Madrid', 'Europe/Copenhagen', 'Europe/Stockholm', 'Europe/Oslo', 'Europe/Helsinki', 'Europe/Warsaw',
  'Europe/Prague', 'Europe/Budapest', 'Europe/London', 'Europe/Dublin', 'UTC',
];
const locales = {
  'de_DE.UTF-8': 'Deutsch (Deutschland)', 'de_AT.UTF-8': 'Deutsch (Österreich)', 'de_CH.UTF-8': 'Deutsch (Schweiz)',
  'en_GB.UTF-8': 'English (UK)', 'en_US.UTF-8': 'English (US)', 'nl_NL.UTF-8': 'Nederlands', 'fr_FR.UTF-8': 'Français',
  'it_IT.UTF-8': 'Italiano', 'es_ES.UTF-8': 'Español', 'sv_SE.UTF-8': 'Svenska', 'hu_HU.UTF-8': 'Magyar', 'C.UTF-8': 'C (neutral)',
};
const keyboards = {'de': 'Deutsch', 'ch': 'Schweiz', 'gb': 'English (UK)', 'us': 'English (US)', 'fr': 'Français', 'nl': 'Nederlands', 'it': 'Italiano', 'es': 'Español', 'se': 'Svenska', 'hu': 'Magyar'};

class SystemPage extends StatefulWidget {
  const SystemPage({super.key});
  @override
  State<SystemPage> createState() => _SystemPageState();
}

class _SystemPageState extends State<SystemPage> {
  bool advanced = false;

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final s = app.settings;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(t('System-Passwort', 'System password'), style: h2),
          const SizedBox(height: 12),
          Wrap(spacing: 16, runSpacing: 16, children: [
            Field(label: t('Passwort (mind. 8 Zeichen)', 'Password (min. 8 characters)'), value: s.rootPassword, width: 300, secret: true, onChanged: (v) => s.rootPassword = v),
            Field(label: t('Wiederholen', 'Repeat'), value: app.passwordRepeat, width: 300, secret: true, onChanged: (v) => app.passwordRepeat = v),
          ]),
          const SizedBox(height: 16),
          LayoutBuilder(builder: (context, c) {
            final a = _Access(
              icon: Icons.terminal,
              title: t('System (SSH / Konsole)', 'System (SSH / console)'),
              who: 'root · dietpi',
              text: t('Mit diesem Passwort. Nur für Wartung nötig – z. B. ssh root@${s.hostname}.local',
                  'With this password. Only needed for maintenance – e.g. ssh root@${s.hostname}.local'),
            );
            final b = _Access(
              icon: Icons.language,
              title: t('Weboberfläche N8 Gateway', 'N8 Gateway web interface'),
              who: 'n8schicht · n8schicht',
              text: t('Beim ersten Anmelden musst du dieses Passwort ändern. Danach führt der Einrichtungsassistent weiter.',
                  'You must change this password at the first login. The setup assistant then guides you on.'),
            );
            return c.maxWidth > 700
                ? IntrinsicHeight(child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [Expanded(child: a), const SizedBox(width: 14), Expanded(child: b)]))
                : Column(children: [a, const SizedBox(height: 14), b]);
          }),
        ]),
      ),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(t('Sprache und Zeit', 'Language and time'), style: h2),
          const SizedBox(height: 14),
          Wrap(spacing: 16, runSpacing: 16, children: [
            Choice<String>(label: t('Zeitzone', 'Time zone'), value: s.timezone, items: {for (final z in timezones) z: z}, onChanged: (v) => s.timezone = v, width: 260),
            Choice<String>(label: t('Systemsprache', 'System language'), value: s.locale, items: locales, onChanged: (v) => s.locale = v, width: 260),
            Choice<String>(label: t('Tastatur', 'Keyboard'), value: s.keyboard, items: keyboards, onChanged: (v) => s.keyboard = v, width: 200),
          ]),
        ]),
      ),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('N8 Gateway', style: h2),
          const SizedBox(height: 14),
          Wrap(spacing: 16, runSpacing: 16, children: [
            Field(label: t('Titel', 'Title'), value: s.title, width: 300, onChanged: (v) => s.title = v),
            Field(
                label: t('Port der Weboberfläche', 'Web interface port'),
                value: '${s.port}',
                width: 200,
                onChanged: (v) => s.port = int.tryParse(v.trim()) ?? -1,
                helper: t('80 = ohne Portangabe im Browser', '80 = no port needed in the browser')),
          ]),
          const SizedBox(height: 14),
          SegmentedButton<bool>(
            segments: [
              ButtonSegment(value: false, label: Text(t('SSH: Dropbear (klein, Standard)', 'SSH: Dropbear (small, default)'))),
              const ButtonSegment(value: true, label: Text('SSH: OpenSSH')),
            ],
            selected: {s.openSsh},
            onSelectionChanged: (v) => app.update(() => s.openSsh = v.first),
          ),
        ]),
      ),
      const SizedBox(height: 18),
      Glass(
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 6),
        child: Theme(
          data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
          child: ExpansionTile(
            initiallyExpanded: advanced,
            onExpansionChanged: (v) => advanced = v,
            tilePadding: EdgeInsets.zero,
            title: Text(t('Erweitert', 'Advanced'), style: h2),
            subtitle: Text(t('Nur ändern, wenn du weißt, was du tust', 'Only change if you know what you are doing'), style: const TextStyle(color: N8.muted)),
            childrenPadding: const EdgeInsets.only(bottom: 16),
            children: [
              Wrap(spacing: 16, runSpacing: 16, children: [
                Choice<String>(
                  label: t('Debian-Version', 'Debian version'),
                  value: s.distro,
                  width: 260,
                  items: {'': t('automatisch (neueste)', 'automatic (latest)'), for (final d in app.catalog.distros) d: d},
                  onChanged: (v) => s.distro = v,
                ),
                Field(
                    label: t('Zweig des N8-Gateway-Repos', 'N8 Gateway repository branch'),
                    value: s.branch,
                    width: 260,
                    mono: true,
                    onChanged: (v) => s.branch = v.trim()),
                Field(
                  label: t('Eigenes DietPi-Image (.img / .img.xz)', 'Own DietPi image (.img / .img.xz)'),
                  value: app.localImage,
                  width: 560,
                  onChanged: (v) => app.localImage = v,
                  helper: t('Leer lassen = offizielles Image von dietpi.com laden. Pfad zu einer bereits geladenen Datei spart den Download.',
                      'Leave empty = download the official image from dietpi.com. A path to an already downloaded file saves the download.'),
                ),
              ]),
            ],
          ),
        ),
      ),
    ]);
  }
}

class _Access extends StatelessWidget {
  const _Access({required this.icon, required this.title, required this.who, required this.text});
  final IconData icon;
  final String title, who, text;
  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(color: Colors.black.withValues(alpha: .22), borderRadius: BorderRadius.circular(14), border: Border.all(color: N8.glassBorder)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Icon(icon, color: N8.accent, size: 20),
            const SizedBox(width: 8),
            Expanded(child: Text(title, style: const TextStyle(fontWeight: FontWeight.w700))),
          ]),
          const SizedBox(height: 8),
          Text(who, style: mono.copyWith(color: N8.moon)),
          const SizedBox(height: 6),
          Text(text, style: const TextStyle(color: N8.muted, height: 1.4, fontSize: 13)),
        ]),
      );
}
