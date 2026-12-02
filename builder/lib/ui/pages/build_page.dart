// Seite 5: Image bauen – Zusammenfassung, Zielordner, Fortschritt je Schritt, Protokoll.
import 'dart:io';

import 'package:material_ui/material_ui.dart';

import '../../core/image_builder.dart';
import '../state.dart';
import '../theme.dart';
import 'fields.dart';

class BuildPage extends StatelessWidget {
  const BuildPage({super.key});

  String _mb(int b) => '${(b / 1048576).toStringAsFixed(b > 100 * 1048576 ? 0 : 1)} MB';

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final s = app.settings;
    final running = app.phase == BuildPhase.running;
    final b = app.board;
    final rows = <(String, String)>[
      (t('Platine', 'Board'), app.variant.label),
      (t('Grundlage', 'Base'), app.localImage.isNotEmpty ? app.localImage : 'DietPi_${app.variant.dietpi}-${s.distro.isEmpty ? app.catalog.distros.first : s.distro}.img.xz'),
      if (b.uboot != null) ('Bootloader', '${b.uboot!.package} (Armbian)'),
      (t('Gerätename', 'Hostname'), '${s.hostname}.local'),
      (t('Netzwerk', 'Network'), '${s.wifi ? 'LAN + WLAN „${s.wifiSsid}“' : t('LAN', 'LAN')} · ${s.staticIp ? '${s.ip}/${s.prefix}' : 'DHCP'}'),
      ('SA818', '${b.uart}${s.preset.isNotEmpty ? ' · ${app.catalog.presets[s.preset]!.name}' : ''}'),
      (t('Ton', 'Audio'), b.audio.connectorL(app.en)),
      (t('Weboberfläche', 'Web interface'), '${s.title} · Port ${s.port}'),
    ];
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(t('Zusammenfassung', 'Summary'), style: h2),
          const SizedBox(height: 10),
          for (final r in rows)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 4),
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                SizedBox(width: 150, child: Text(r.$1, style: const TextStyle(color: N8.muted))),
                Expanded(child: Text(r.$2, style: const TextStyle(fontWeight: FontWeight.w600))),
              ]),
            ),
        ]),
      ),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(t('Speicherort', 'Location'), style: h2),
          const SizedBox(height: 12),
          Row(children: [
            Expanded(
              child: Field(
                label: t('Ordner für das fertige Image', 'Folder for the finished image'),
                value: app.outputDir,
                onChanged: (v) => app.outputDir = v.trim(),
                helper: '${t('Datei', 'File')}: ${app.imageName} · ${t('ca. 1–2 GB frei', 'approx. 1–2 GB free')}',
              ),
            ),
            const SizedBox(width: 12),
            GhostButton(label: t('Öffnen', 'Open'), icon: Icons.folder_open, onPressed: () => openExternal(app.outputDir)),
          ]),
        ]),
      ),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(child: Text(t('Bauen', 'Build'), style: h2)),
            if (running) GhostButton(label: t('Abbrechen', 'Cancel'), icon: Icons.stop_circle_outlined, onPressed: app.cancelBuild),
            if (!running)
              PillButton(
                big: true,
                label: app.phase == BuildPhase.done ? t('Neu bauen', 'Build again') : t('Image bauen', 'Build image'),
                icon: Icons.construction,
                onPressed: app.problems().isEmpty && Directory(app.outputDir).parent.existsSync() ? app.startBuild : null,
              ),
          ]),
          const SizedBox(height: 16),
          for (final st in BuildStep.values)
            if (st != BuildStep.done && (st != BuildStep.bootloader || b.uboot != null)) _StepRow(st, _mb),
          if (app.phase == BuildPhase.failed) ...[
            const SizedBox(height: 8),
            Note(app.error ?? '', kind: 'danger', title: t('Das hat nicht geklappt', 'That did not work')),
          ],
          if (app.phase == BuildPhase.cancelled) ...[
            const SizedBox(height: 8),
            Note(t('Abgebrochen. Bereits geladene Teile bleiben im Zwischenspeicher und werden beim nächsten Mal weiterverwendet.',
                'Cancelled. Parts already downloaded stay in the cache and are reused next time.'), kind: 'warn'),
          ],
          if (app.phase == BuildPhase.done && app.result != null) ...[
            const SizedBox(height: 8),
            Note(
              '${app.result!.path}${app.result!.existsSync() ? ' · ${_mb(app.result!.lengthSync())}' : ''}',
              kind: 'ok',
              title: t('Fertig! Dein Image liegt hier:', 'Done! Your image is here:'),
            ),
            const SizedBox(height: 12),
            Row(children: [
              GhostButton(label: t('Im Ordner zeigen', 'Show in folder'), icon: Icons.folder_open, onPressed: () => revealFile(app.result!)),
              const SizedBox(width: 12),
              PillButton(label: t('Weiter: auf die SD-Karte', 'Next: write to SD card'), icon: Icons.sd_card, onPressed: () => app.go(pageWrite)),
            ]),
          ],
          if (app.log.isNotEmpty) ...[
            const SizedBox(height: 14),
            Theme(
              data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
              child: ExpansionTile(
                tilePadding: EdgeInsets.zero,
                title: Text(t('Protokoll', 'Log'), style: const TextStyle(color: N8.muted)),
                children: [
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(color: Colors.black.withValues(alpha: .35), borderRadius: BorderRadius.circular(10)),
                    child: SelectableText(app.log.join('\n'), style: mono.copyWith(fontSize: 12, color: N8.muted)),
                  ),
                ],
              ),
            ),
          ],
        ]),
      ),
      const SizedBox(height: 14),
      Note(t('Das DietPi-Image wird nur einmal geladen und im Zwischenspeicher behalten. Weitere Images (z. B. für ein zweites Gateway) sind in einer Minute fertig.',
          'The DietPi image is downloaded only once and kept in the cache. Further images (e.g. for a second gateway) are ready in a minute.')),
    ]);
  }
}

class _StepRow extends StatelessWidget {
  const _StepRow(this.step, this.mb);
  final BuildStep step;
  final String Function(int) mb;

  static const _en = {
    BuildStep.resolve: 'Find the matching DietPi image',
    BuildStep.download: 'Download the DietPi image',
    BuildStep.verify: 'Verify the checksum',
    BuildStep.unpack: 'Unpack the image',
    BuildStep.bootloader: 'Fetch the bootloader (U-Boot)',
    BuildStep.configure: 'Write the N8 Gateway settings',
  };

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final s = app.steps[step];
    final active = app.current == step && app.phase == BuildPhase.running;
    final done = s?.finished == true || (s != null && !active && app.phase == BuildPhase.done);
    final failed = app.current == step && app.phase == BuildPhase.failed;
    final icon = failed
        ? const Icon(Icons.error, color: N8.pink)
        : done
            ? const Icon(Icons.check_circle, color: N8.ok)
            : active
                ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2.4))
                : Icon(Icons.radio_button_unchecked, color: N8.muted.withValues(alpha: .5));
    final f = s?.fraction;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 7),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        SizedBox(width: 26, child: icon),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(
                child: Text(app.en ? _en[step]! : stepLabels[step]!,
                    style: TextStyle(fontWeight: active ? FontWeight.w700 : FontWeight.w500, color: s == null ? N8.muted : N8.text)),
              ),
              if (active && f != null && s!.total > 1) Text('${(f * 100).floor()} %  ·  ${mb(s.done)} / ${mb(s.total)}', style: mono.copyWith(fontSize: 12, color: N8.accent2)),
            ]),
            if (active && s != null && s.total > 1) ...[
              const SizedBox(height: 6),
              ClipRRect(
                borderRadius: BorderRadius.circular(99),
                child: LinearProgressIndicator(value: f, minHeight: 7, backgroundColor: Colors.white10, color: N8.accent),
              ),
            ],
            if (s?.info != null) Padding(padding: const EdgeInsets.only(top: 3), child: Text(s!.info!, style: const TextStyle(color: N8.muted, fontSize: 12.5))),
          ]),
        ),
      ]),
    );
  }
}
