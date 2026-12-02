// Seite 1: Willkommen – was man braucht, wie es abläuft, Sicherheitshinweise.
import 'package:flutter_svg/flutter_svg.dart';
import 'package:material_ui/material_ui.dart';

import '../state.dart';
import '../theme.dart';

class WelcomePage extends StatelessWidget {
  const WelcomePage({super.key});

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    Widget need(IconData i, String a, String b) => Padding(
          padding: const EdgeInsets.symmetric(vertical: 7),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(color: N8.accent.withValues(alpha: .12), borderRadius: BorderRadius.circular(10)),
              child: Icon(i, color: N8.accent, size: 20),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(a, style: const TextStyle(fontWeight: FontWeight.w700)),
                Text(b, style: const TextStyle(color: N8.muted, height: 1.35)),
              ]),
            ),
          ]),
        );
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Container(
        width: double.infinity,
        padding: const EdgeInsets.all(26),
        decoration: BoxDecoration(gradient: N8.sky, borderRadius: BorderRadius.circular(22), border: Border.all(color: N8.glassBorder)),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Image.asset('assets/logos/app-icon.png', width: 104, height: 104),
          const SizedBox(width: 20),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('N8 Gateway Image-Builder',
                  style: TextStyle(fontFamily: 'Exo2', fontWeight: FontWeight.w700, fontSize: 15, color: N8.accent2, letterSpacing: .6)),
              const SizedBox(height: 4),
              GradientTitle(t('Dein eigenes N8 Gateway – Schritt für Schritt', 'Your own N8 Gateway – step by step'),
                  style: headline.copyWith(fontSize: 24)),
              const SizedBox(height: 10),
              Text(
                t('Der Image-Builder lädt das offizielle DietPi für deine Platine, trägt Netzwerk, Passwort und die '
                    'Hardware-Einstellungen für das SA818 ein und legt die Ersteinrichtung des N8 Gateways bei. '
                    'Beim ersten Start installiert sich alles von selbst – danach geht es im Browser weiter.',
                    'The image builder downloads the official DietPi for your board, adds network, password and the '
                    'hardware settings for the SA818, and includes the N8 Gateway first-boot setup. '
                    'On first boot everything installs itself – then you continue in the browser.'),
                style: const TextStyle(fontSize: 15, height: 1.5),
              ),
            ]),
          ),
        ]),
      ),
      const SizedBox(height: 20),
      Glass(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 18),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(
              child: Text(
                  t('${app.catalog.boards.length} Platinen · ${app.catalog.boards.where((b) => b.audio.analog).length} davon mit eingebautem Analog-Ton',
                      '${app.catalog.boards.length} boards · ${app.catalog.boards.where((b) => b.audio.analog).length} with built-in analog audio'),
                  style: h2),
            ),
            TextButton.icon(
              onPressed: () => app.go(1),
              icon: const Icon(Icons.arrow_forward_rounded, size: 18),
              label: Text(t('Platine wählen', 'Choose board')),
            ),
          ]),
          const SizedBox(height: 12),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(children: [
              for (final b in app.catalog.boards)
                Container(
                  width: 112,
                  margin: const EdgeInsets.only(right: 10),
                  padding: const EdgeInsets.fromLTRB(8, 10, 8, 10),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: .22),
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: b.audio.analog ? N8.ok.withValues(alpha: .45) : N8.glassBorder),
                  ),
                  child: Column(children: [
                    SizedBox(height: 54, child: SvgPicture.asset('assets/boards/${b.picture}.svg')),
                    const SizedBox(height: 6),
                    Text(b.name.split(' / ').first, textAlign: TextAlign.center, maxLines: 2, style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, height: 1.2)),
                    const SizedBox(height: 4),
                    Icon(b.audio.analog ? Icons.graphic_eq : Icons.usb, size: 15, color: b.audio.analog ? N8.ok : N8.accent),
                  ]),
                ),
            ]),
          ),
        ]),
      ),
      const SizedBox(height: 18),
      LayoutBuilder(builder: (context, c) {
        final wide = c.maxWidth > 760;
        final a = Glass(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(t('Das brauchst du', 'What you need'), style: h2),
            const SizedBox(height: 8),
            need(Icons.memory, t('Eine Platine', 'A board'),
                t('Am einfachsten mit eingebautem Analog-Ton: Orange Pi Zero, NanoPi NEO / NEO2, ROCK Pi S, Tinker Board. '
                    'Auch: Orange Pi Zero 2 / 3 und Raspberry Pi mit USB-Soundkarte.',
                    'Easiest with built-in analog audio: Orange Pi Zero, NanoPi NEO / NEO2, ROCK Pi S, Tinker Board. '
                    'Also: Orange Pi Zero 2 / 3 and Raspberry Pi with a USB sound card.')),
            need(Icons.sd_card_outlined, t('microSD-Karte ab 8 GB', 'microSD card, 8 GB or more'),
                t('Marken-Karte (A1/Class 10) und ein Kartenleser am Computer', 'Brand card (A1/Class 10) and a card reader')),
            need(Icons.settings_input_antenna, t('SA818-Funkmodul mit Antenne', 'SA818 radio module with antenna'),
                t('z. B. der VoltNode-Aufsatz für den Orange Pi Zero', 'e.g. the VoltNode hat for the Orange Pi Zero')),
            need(Icons.power_outlined, t('Passendes Netzteil', 'Suitable power supply'),
                t('5 V / 2 A (Raspberry Pi 4: 3 A, Pi 5: 5 A)', '5 V / 2 A (Raspberry Pi 4: 3 A, Pi 5: 5 A)')),
            need(Icons.lan_outlined, t('Internet beim ersten Start', 'Internet on first boot'),
                t('Am besten per LAN-Kabel, WLAN geht auch', 'Ideally via LAN cable, Wi-Fi works too')),
          ]),
        );
        final b = Glass(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(t('So läuft es ab', 'How it works'), style: h2),
            const SizedBox(height: 12),
            StepItem(1, t('Platine wählen und verdrahten', 'Pick the board and wire it'),
                t('Der Builder zeigt für jede Platine, wie SA818, Ton und Display angeschlossen werden – zum Speichern als Bild.',
                    'For every board the builder shows how to connect the SA818, audio and display – savable as an image.'),
                icon: Icons.cable),
            StepItem(2, t('Hier einstellen', 'Configure here'), t('Netzwerk, Passwort – etwa 3 Minuten.', 'Network, password – about 3 minutes.'),
                icon: Icons.tune),
            StepItem(3, t('Image bauen', 'Build the image'),
                t('Die App lädt DietPi (ca. 150–300 MB), prüft die Prüfsumme und richtet es ein.', 'The app downloads DietPi (approx. 150–300 MB), verifies the checksum and sets it up.'),
                icon: Icons.construction),
            StepItem(4, t('Auf die SD-Karte schreiben', 'Write to the SD card'),
                t('Mit Raspberry Pi Imager oder balenaEtcher – die App zeigt, wie.', 'With Raspberry Pi Imager or balenaEtcher – the app shows how.'),
                icon: Icons.sd_card_outlined),
            StepItem(5, t('Einschalten und warten', 'Power on and wait'),
                t('15–30 Minuten richtet sich alles selbst ein.', '15–30 minutes of automatic setup.'), icon: Icons.hourglass_bottom),
            StepItem(6, t('Im Browser weiter', 'Continue in the browser'),
                t('http://n8gateway.local – Anmeldung n8schicht / n8schicht.', 'http://n8gateway.local – log in with n8schicht / n8schicht.'),
                icon: Icons.language),
          ]),
        );
        return wide
            ? IntrinsicHeight(child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [Expanded(child: a), const SizedBox(width: 18), Expanded(child: b)]))
            : Column(children: [a, const SizedBox(height: 18), b]);
      }),
      const SizedBox(height: 18),
      Note(
        t('Das SA818 darf niemals ohne angeschlossene Antenne (oder Dummy-Load) senden – die Endstufe kann sonst sofort kaputtgehen. '
            'Schließe die Antenne an, bevor du die Platine einschaltest.',
            'Never let the SA818 transmit without an antenna (or dummy load) connected – the power amplifier can be destroyed instantly. '
            'Connect the antenna before powering the board.'),
        kind: 'danger',
        title: t('Nie ohne Antenne senden', 'Never transmit without an antenna'),
        icon: Icons.settings_input_antenna,
      ),
      const SizedBox(height: 12),
      Note(
        t('Ab Werk arbeitet das Gateway lizenzfrei (Freenet auf 2 m bzw. PMR446 auf 70 cm). Freie Frequenzen im Amateurfunk-Modus '
            'nur mit gültiger Amateurfunk-Zulassung.',
            'Out of the box the gateway runs licence-free (Freenet on 2 m or PMR446 on 70 cm). Free frequencies in amateur radio mode '
            'only with a valid amateur radio licence.'),
        title: t('Lizenzfreier Betrieb', 'Licence-free operation'),
        icon: Icons.verified_outlined,
      ),
      const SizedBox(height: 12),
      Note(
        t('Deine Eingaben (WLAN- und System-Passwort) landen nur im Image auf deinem Computer – nichts davon wird ins Internet geschickt.',
            'Your input (Wi-Fi and system password) only ends up in the image on your computer – nothing is sent to the internet.'),
        kind: 'ok',
        title: t('Datenschutz', 'Privacy'),
        icon: Icons.lock_outline,
      ),
    ]);
  }
}
