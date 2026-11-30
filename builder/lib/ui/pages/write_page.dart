// Seite 6: Image auf die SD-Karte schreiben – Raspberry Pi Imager, balenaEtcher oder dd.
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../state.dart';
import '../theme.dart';

class WritePage extends StatelessWidget {
  const WritePage({super.key});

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
      Glass(
        border: N8.accent.withValues(alpha: .5),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(child: Text(t('Empfohlen: Raspberry Pi Imager', 'Recommended: Raspberry Pi Imager'), style: h2)),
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
