// Seite 6: Image auf die SD-Karte schreiben – direkt aus der App (Laufwerk wählen, schreiben, prüfen)
// oder wie bisher mit Raspberry Pi Imager, balenaEtcher oder dd.
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/drives.dart';
import '../../core/sd_writer.dart';
import '../state.dart';
import '../theme.dart';
import 'fields.dart';

class WritePage extends StatefulWidget {
  const WritePage({super.key});
  @override
  State<WritePage> createState() => _WritePageState();
}

class _WritePageState extends State<WritePage> {
  @override
  void initState() {
    super.initState();
    if (app.allDrives.isEmpty && !app.drivesLoading && !app.writing) Future.microtask(app.refreshDrives);
  }

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final img = app.result?.path ?? app.outputPath;
    final name = img.split(Platform.pathSeparator).last;
    void copy(String s) {
      Clipboard.setData(ClipboardData(text: s));
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t('Kopiert', 'Copied')), duration: const Duration(seconds: 1)));
    }

    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Glass(
        child: Row(children: [
          const Icon(Icons.sd_card, size: 46, color: N8.moon2),
          const SizedBox(width: 16),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(t('Dein Image', 'Your image'), style: const TextStyle(color: N8.muted)),
              SelectableText(name, style: mono.copyWith(fontSize: 15, color: N8.text)),
              const SizedBox(height: 4),
              Text(t('microSD-Karte in den Kartenleser stecken. Alles, was darauf ist, wird überschrieben.',
                  'Insert the microSD card into the card reader. Everything on it will be overwritten.'), style: const TextStyle(color: N8.muted)),
            ]),
          ),
          if (app.result != null) GhostButton(label: t('Im Ordner zeigen', 'Show in folder'), icon: Icons.folder_open, onPressed: () => revealFile(app.result!)),
        ]),
      ),
      const SizedBox(height: 18),
      const DirectWriteCard(),
      const SizedBox(height: 26),
      Text(t('Andere Wege', 'Other ways'), style: h2.copyWith(fontSize: 22, color: N8.text)),
      const SizedBox(height: 4),
      Text(t('Falls das direkte Schreiben nicht klappt (z. B. ohne Administrator-Rechte) – das Image funktioniert mit jedem Programm.',
          'If writing directly does not work (e.g. without administrator rights) – the image works with any tool.'), style: const TextStyle(color: N8.muted)),
      const SizedBox(height: 14),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(child: Text('Raspberry Pi Imager', style: h2)),
            GhostButton(label: 'raspberrypi.com/software', icon: Icons.open_in_new, onPressed: () => openExternal('https://www.raspberrypi.com/software/')),
          ]),
          const SizedBox(height: 6),
          Text(t('Kostenlos für Windows, macOS und Linux – funktioniert für alle Platinen, nicht nur Raspberry Pi.',
              'Free for Windows, macOS and Linux – works for all boards, not just Raspberry Pi.'), style: const TextStyle(color: N8.muted)),
          const SizedBox(height: 16),
          StepItem(1, t('Raspberry Pi Imager starten', 'Start Raspberry Pi Imager'), t('Bei „Raspberry Pi Modell“ ist die Auswahl egal (oder „Kein Filter“).', 'The "Raspberry Pi device" choice does not matter (or "No filtering").')),
          StepItem(2, t('Betriebssystem wählen → ganz unten „Eigenes Image“', 'Choose OS → at the bottom "Use custom"'), t('Dann die Datei $name auswählen.', 'Then select the file $name.')),
          StepItem(3, t('SD-Karte wählen', 'Choose storage'), t('Genau hinsehen: die richtige Karte, nicht eine USB-Festplatte!', 'Look carefully: the right card, not a USB hard drive!')),
          StepItem(4, t('Bei „OS-Anpassungen anwenden?“ → NEIN', 'At "Apply OS customisation?" → NO'),
              t('Alle Einstellungen stecken schon im Image. Anpassungen des Imagers würden sie bei DietPi nicht übernehmen.',
                  'All settings are already in the image. The Imager\'s customisation would not apply to DietPi anyway.')),
          StepItem(5, t('Schreiben und Prüfen abwarten', 'Wait for writing and verification'), t('Dauert je nach Karte 2–5 Minuten. Danach die Karte auswerfen.', 'Takes 2–5 minutes depending on the card. Then eject the card.')),
        ]),
      ),
      const SizedBox(height: 18),
      LayoutBuilder(builder: (context, c) {
        final etcher = Glass(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(t('Alternative: balenaEtcher', 'Alternative: balenaEtcher'), style: h2),
            const SizedBox(height: 10),
            StepItem(1, 'Flash from file', t('Die .img-Datei wählen', 'Choose the .img file')),
            StepItem(2, 'Select target', t('Die SD-Karte wählen', 'Choose the SD card')),
            StepItem(3, 'Flash!', t('Warten, bis „Flash Complete“ erscheint', 'Wait for "Flash Complete"')),
            GhostButton(label: 'etcher.balena.io', icon: Icons.open_in_new, onPressed: () => openExternal('https://etcher.balena.io/')),
          ]),
        );
        final dd = Glass(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(t('Für Profis: Terminal (Linux/macOS)', 'For experts: terminal (Linux/macOS)'), style: h2),
            const SizedBox(height: 10),
            Text(t('Kartenname mit lsblk (Linux) bzw. diskutil list (macOS) herausfinden und /dev/sdX ersetzen:',
                'Find the card name with lsblk (Linux) or diskutil list (macOS) and replace /dev/sdX:'), style: const TextStyle(color: N8.muted)),
            const SizedBox(height: 10),
            CodeLine('sudo dd if="$img" of=/dev/sdX bs=4M conv=fsync status=progress', onCopy: () => copy('sudo dd if="$img" of=/dev/sdX bs=4M conv=fsync status=progress')),
            const SizedBox(height: 10),
            Note(t('Ein falscher Gerätename löscht die falsche Festplatte!', 'A wrong device name erases the wrong disk!'), kind: 'danger'),
          ]),
        );
        return c.maxWidth > 820
            ? IntrinsicHeight(child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [Expanded(child: etcher), const SizedBox(width: 18), Expanded(child: dd)]))
            : Column(children: [etcher, const SizedBox(height: 18), dd]);
      }),
      const SizedBox(height: 18),
      Note(
        t('Windows meldet nach dem Schreiben oft „Sie müssen den Datenträger formatieren“. Unbedingt auf ABBRECHEN klicken – '
            'die Karte ist in Ordnung, Windows kann nur das Linux-Dateisystem nicht lesen.',
            'After writing, Windows often says "You need to format the disk". Always click CANCEL – '
            'the card is fine, Windows just cannot read the Linux file system.'),
        kind: 'warn',
        title: t('Windows: nicht formatieren!', 'Windows: do not format!'),
      ),
    ]);
  }
}


/// 💾 Direkt schreiben: Laufwerk wählen → Sicherheitsabfrage → schreiben + prüfen mit Fortschritt
class DirectWriteCard extends StatelessWidget {
  const DirectWriteCard({super.key});

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final img = app.writeImage;
    final imgOk = app.writeImageExists;
    return Glass(
      border: N8.accent.withValues(alpha: .55),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          const Icon(Icons.bolt, color: N8.moon, size: 26),
          const SizedBox(width: 8),
          Expanded(child: Text(t('Direkt auf die SD-Karte schreiben', 'Write directly to the SD card'), style: h2)),
          if (!app.writing)
            GhostButton(
                label: app.drivesLoading ? t('Suche …', 'Searching …') : t('Aktualisieren', 'Refresh'),
                icon: Icons.refresh,
                onPressed: app.drivesLoading ? null : app.refreshDrives),
        ]),
        const SizedBox(height: 6),
        Text(
            t('Schreiben und Prüfen in einem Schritt. Dein System fragt einmal nach dem Administrator-Passwort – '
                'Systemlaufwerke werden nie angeboten.',
                'Writing and verifying in one step. Your system asks once for the administrator password – '
                'system drives are never offered.'),
            style: const TextStyle(color: N8.muted)),
        const SizedBox(height: 14),
        if (!imgOk && app.result == null) ...[
          Note(t('Noch kein Image gebaut. Erst auf der Seite „Image bauen“ bauen – oder hier eine vorhandene .img-Datei angeben.',
              'No image built yet. Build it on the "Build image" page first – or enter an existing .img file here.'), kind: 'warn'),
          const SizedBox(height: 10),
        ],
        if (!app.writing && app.writeResult == null)
          Field(
            label: t('Image-Datei', 'Image file'),
            value: app.writeImagePath.isEmpty ? img.path : app.writeImagePath,
            mono: true,
            onChanged: (v) => app.writeImagePath = v,
          ),
        const SizedBox(height: 12),
        if (app.writing || app.writeProgress?.phase == WritePhase.done && app.writeResult != null)
          const _WriteProgressView()
        else ...[
          if (app.drivesError != null) Note(app.drivesError!, kind: 'danger', title: t('Laufwerke nicht lesbar', 'Cannot read drives')),
          if (app.drivesError == null && app.drives.isEmpty && !app.drivesLoading)
            Note(t('Keine SD-Karte gefunden. Karte bzw. Kartenleser einstecken und auf „Aktualisieren“ klicken.',
                'No SD card found. Insert the card or card reader and click "Refresh".'), icon: Icons.sd_card_alert_outlined),
          for (final d in app.drives) _DriveTile(d),
          Row(children: [
            Checkbox(value: app.showAllDrives, onChanged: (v) => app.update(() => app.showAllDrives = v ?? false)),
            Flexible(
                child: Text(t('Auch interne und große Laufwerke zeigen (> 256 GB) – Systemlaufwerke nie',
                    'Also show internal and large drives (> 256 GB) – never system drives'), style: const TextStyle(color: N8.muted))),
            const SizedBox(width: 16),
            Checkbox(value: app.verifyWrite, onChanged: (v) => app.update(() => app.verifyWrite = v ?? true)),
            Text(t('Nach dem Schreiben prüfen', 'Verify after writing'), style: const TextStyle(color: N8.muted)),
          ]),
          if (app.writeError != null) ...[
            const SizedBox(height: 8),
            Note(app.writeError!, kind: 'danger', title: t('Schreiben fehlgeschlagen', 'Writing failed')),
          ],
          if (app.writeCancelled) ...[
            const SizedBox(height: 8),
            Note(t('Abgebrochen – die Karte ist jetzt unvollständig beschrieben. Einfach erneut schreiben.',
                'Cancelled – the card is now only partly written. Simply write again.'), kind: 'warn'),
          ],
          const SizedBox(height: 12),
          Align(
            alignment: Alignment.centerRight,
            child: PillButton(
              label: t('Auf SD-Karte schreiben', 'Write to SD card'),
              icon: Icons.sd_card,
              big: true,
              onPressed: app.drive != null && imgOk ? () => _confirm(context) : null,
            ),
          ),
        ],
      ]),
    );
  }

  Future<void> _confirm(BuildContext context) async {
    final t = app.t;
    final d = app.drive!;
    var sure = false;
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, set) => AlertDialog(
          backgroundColor: N8.badge,
          title: Row(children: [
            const Icon(Icons.warning_amber_rounded, color: N8.pink),
            const SizedBox(width: 10),
            Text(t('Alles auf der Karte wird gelöscht', 'Everything on the card will be erased')),
          ]),
          content: SizedBox(
            width: 520,
            child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(t('Ziel:', 'Target:'), style: const TextStyle(color: N8.muted)),
              Text(d.label, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
              SelectableText(d.device, style: mono.copyWith(color: N8.accent2)),
              if (d.mounts.isNotEmpty) Text(t('eingehängt: ', 'mounted: ') + d.mounts.join(', '), style: const TextStyle(color: N8.muted, fontSize: 12.5)),
              const SizedBox(height: 12),
              Text(t('Image:', 'Image:'), style: const TextStyle(color: N8.muted)),
              SelectableText(app.writeImage.path.split(Platform.pathSeparator).last, style: mono),
              const SizedBox(height: 14),
              Row(children: [
                Checkbox(value: sure, onChanged: (v) => set(() => sure = v ?? false)),
                Expanded(
                    child: Text(t('Das ist die richtige Karte. Alle Daten darauf dürfen gelöscht werden.',
                        'This is the right card. All data on it may be erased.'))),
              ]),
            ]),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(t('Abbrechen', 'Cancel'))),
            PillButton(label: t('Jetzt schreiben', 'Write now'), icon: Icons.sd_card, onPressed: sure ? () => Navigator.pop(ctx, true) : null),
          ],
        ),
      ),
    );
    if (ok == true) await app.startWrite();
  }
}

class _DriveTile extends StatelessWidget {
  const _DriveTile(this.d);
  final Drive d;
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final sel = app.selectedDrive == d.device;
    final tooSmall = d.size > 0 && app.writeImageExists && d.size < app.writeImageSize;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: () => app.update(() => app.selectedDrive = d.device),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            color: sel ? N8.accent.withValues(alpha: .14) : Colors.white.withValues(alpha: .04),
            border: Border.all(color: sel ? N8.accent : N8.glassBorder, width: sel ? 1.6 : 1),
          ),
          child: Row(children: [
            Icon(sel ? Icons.radio_button_checked : Icons.radio_button_unchecked, color: sel ? N8.accent : N8.muted),
            const SizedBox(width: 12),
            Icon(d.bus.toLowerCase().contains('usb') ? Icons.usb : Icons.sd_card, color: N8.moon2),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(d.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                Text('${d.device}${d.bus.isEmpty ? '' : ' · ${d.bus.toUpperCase()}'}${d.mounts.isEmpty ? '' : ' · ${d.mounts.first}'}',
                    style: mono.copyWith(color: N8.muted, fontSize: 12)),
              ]),
            ),
            if (d.large) Padding(padding: const EdgeInsets.only(right: 8), child: Icon(Icons.warning_amber_rounded, color: N8.moon2, size: 20)),
            if (tooSmall) Text(app.t('zu klein', 'too small'), style: const TextStyle(color: N8.pink)),
            Text(d.sizeText, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
          ]),
        ),
      ),
    );
  }
}

class _WriteProgressView extends StatelessWidget {
  const _WriteProgressView();
  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final p = app.writeProgress;
    final r = app.writeResult;
    if (r != null && !app.writing) {
      return Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
        _doneNote(r, t),
        const SizedBox(height: 10),
        GhostButton(
            label: t('Weitere Karte schreiben', 'Write another card'),
            icon: Icons.replay,
            onPressed: () => app.update(() {
                  app.writeResult = null;
                  app.writeProgress = null;
                })),
      ]);
    }
    return _running(t, p);
  }

  Widget _doneNote(WriteResult r, String Function(String, String) t) => Note(
        r.verified
            ? t('Geschrieben und geprüft (${formatBytes(r.bytes)}, SHA-256 stimmt). Die Karte kann jetzt entnommen werden – rein in die Platine, Strom an.',
                'Written and verified (${formatBytes(r.bytes)}, SHA-256 matches). You can remove the card now – into the board, power on.')
            : t('Geschrieben (${formatBytes(r.bytes)}, ohne Prüfung). Die Karte kann jetzt entnommen werden.',
                'Written (${formatBytes(r.bytes)}, not verified). You can remove the card now.'),
        kind: 'ok',
        title: t('Fertig ✓', 'Done ✓'),
      );

  Widget _running(String Function(String, String) t, WriteProgress? p) {
    final phase = switch (p?.phase) {
      WritePhase.write => t('Schreibe …', 'Writing …'),
      WritePhase.verify => t('Prüfe …', 'Verifying …'),
      WritePhase.done => t('Fertig', 'Done'),
      _ => t('Vorbereiten – bitte das Administrator-Passwort eingeben …', 'Preparing – please enter the administrator password …'),
    };
    final speed = app.writeSpeed;
    final left = p != null && speed > 0 ? ((p.total - p.done) / speed).round() : null;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [
        Expanded(child: Text(phase, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16))),
        if (p != null && p.total > 0) Text('${(p.fraction * 100).toStringAsFixed(0)} %', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
      ]),
      const SizedBox(height: 8),
      ClipRRect(
        borderRadius: BorderRadius.circular(99),
        child: LinearProgressIndicator(
            value: p == null || p.phase == WritePhase.prepare ? null : p.fraction,
            minHeight: 10,
            backgroundColor: Colors.white10,
            color: p?.phase == WritePhase.verify ? N8.ok : N8.accent),
      ),
      const SizedBox(height: 6),
      if (p != null && p.total > 0 && p.phase != WritePhase.prepare)
        Text(
            '${formatBytes(p.done)} / ${formatBytes(p.total)}'
            '${speed > 0 ? ' · ${(speed / 1e6).toStringAsFixed(1).replaceAll('.', ',')} MB/s' : ''}'
            '${left != null ? ' · ${t('noch', 'about')} ${left ~/ 60}:${(left % 60).toString().padLeft(2, '0')} min' : ''}',
            style: const TextStyle(color: N8.muted)),
      const SizedBox(height: 10),
      Align(
          alignment: Alignment.centerRight,
          child: GhostButton(label: t('Abbrechen', 'Cancel'), icon: Icons.close, onPressed: app.cancelWrite)),
    ]);
  }
}
