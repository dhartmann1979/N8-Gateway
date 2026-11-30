// Seite 7: Erster Start – Antenne, Strom, warten, Weboberfläche; Hilfe bei Problemen.
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../state.dart';
import '../theme.dart';

class FirstbootPage extends StatelessWidget {
  const FirstbootPage({super.key});

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final s = app.settings;
    final url = 'http://${s.hostname}.local${s.port == 80 ? '' : ':${s.port}'}/';
    final opi0 = app.board.id == 'opi-zero';
    void copy(String x) {
      Clipboard.setData(ClipboardData(text: x));
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t('Kopiert', 'Copied')), duration: const Duration(seconds: 1)));
    }

    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          StepItem(1, t('Antenne an das SA818', 'Antenna on the SA818'),
              t('Vor dem Einschalten! Ohne Antenne kann das Modul beim ersten Senden kaputtgehen.', 'Before powering on! Without an antenna the module can be destroyed on the first transmission.'),
              icon: Icons.settings_input_antenna),
          StepItem(2, t('SD-Karte einstecken, Netzwerkkabel anschließen', 'Insert the SD card, connect the network cable'),
              opi0
                  ? t('Beim Orange Pi Zero bitte für den ersten Start ein LAN-Kabel nehmen (WLAN-Treiber wird erst gebaut).', 'On the Orange Pi Zero please use a LAN cable for the first boot (the Wi-Fi driver is built first).')
                  : t('LAN-Kabel ist am zuverlässigsten. Mit eingetragenem WLAN geht es auch ohne.', 'A LAN cable is most reliable. With Wi-Fi configured it also works without.'),
              icon: Icons.sd_card_outlined),
          StepItem(3, t('Strom anschließen', 'Connect power'), t('Die Platine startet sofort. Die grüne LED blinkt bzw. flackert bei Aktivität.', 'The board starts immediately. The green LED blinks or flickers during activity.'),
              icon: Icons.power),
          StepItem(
              4,
              t('Warten – 15 bis 30 Minuten', 'Wait – 15 to 30 minutes'),
              t('DietPi richtet sich ein und aktualisiert sich, danach installiert sich das N8 Gateway${opi0 ? ' samt WLAN-Treiber' : ''}. '
                      'Am Ende startet die Platine einmal neu. Nicht vom Strom trennen!',
                  'DietPi sets itself up and updates, then N8 Gateway installs itself${opi0 ? ' including the Wi-Fi driver' : ''}. '
                      'At the end the board reboots once. Do not unplug!'),
              icon: Icons.hourglass_bottom),
          StepItem(5, t('Im Browser öffnen', 'Open in the browser'), t('Auf einem Gerät im selben Netz:', 'On a device in the same network:'),
              icon: Icons.language,
              trailing: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                CodeLine(url, onCopy: () => copy(url)),
                const SizedBox(height: 8),
                Text(t('Klappt der Name nicht (manche Android-Geräte, alte Windows-Versionen), die IP-Adresse aus der Geräteliste des Routers nehmen.',
                    'If the name does not work (some Android devices, older Windows versions), use the IP address from your router\'s device list.'),
                    style: const TextStyle(color: N8.muted, fontSize: 13)),
              ])),
          StepItem(6, t('Anmelden: n8schicht / n8schicht', 'Log in: n8schicht / n8schicht'),
              t('Neues Passwort vergeben. Der Einrichtungsassistent sucht dann das SA818, liest die Firmware aus und führt durch Kanal, CTCSS, Lautstärke und Squelch.',
                  'Set a new password. The setup assistant then finds the SA818, reads its firmware and guides you through channel, CTCSS, volume and squelch.'),
              icon: Icons.login),
        ]),
      ),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(t('Wenn etwas nicht klappt', 'If something does not work'), style: h2),
          const SizedBox(height: 12),
          _Faq(t('Seite nach 30 Minuten nicht erreichbar', 'Page not reachable after 30 minutes'),
              t('Im Router nachsehen, ob „${s.hostname}“ eine Adresse bekommen hat. Wenn nicht: Kabel prüfen, Netzteil prüfen, Karte neu schreiben.',
                  'Check in your router whether "${s.hostname}" got an address. If not: check the cable and power supply, rewrite the card.')),
          _Faq(t('Mit SSH nachsehen', 'Check via SSH'), t('Mit dem System-Passwort anmelden und das Protokoll der Ersteinrichtung lesen:', 'Log in with the system password and read the first-boot log:'),
              code: 'ssh root@${s.hostname}.local\ncat /var/lib/n8gateway/firstboot.log', onCopy: copy),
          _Faq(t('Ersteinrichtung wiederholen', 'Repeat the first-boot setup'), t('Zum Beispiel nach einem Netzwerkfehler:', 'For example after a network error:'),
              code: 'sudo bash /boot/Automation_Custom_Script.sh', onCopy: copy),
          _Faq(t('Serielle Konsole', 'Serial console'),
              app.board.isRpi
                  ? t('Beim Raspberry Pi ist die serielle Konsole abgeschaltet – der UART gehört dem SA818. Bildschirm und Tastatur gehen immer.',
                      'On the Raspberry Pi the serial console is disabled – the UART belongs to the SA818. Screen and keyboard always work.')
                  : app.board.id == 'tinker'
                      ? t('UART2 an Pin 32/33, 115200 Baud.', 'UART2 on pins 32/33, 115200 baud.')
                      : t('Am 3-poligen Debug-Anschluss (UART0), 115200 Baud.', 'On the 3-pin debug header (UART0), 115200 baud.')),
        ]),
      ),
      const SizedBox(height: 18),
      Note(
        t('Viel Spaß mit deinem N8 Gateway! Anleitung, Handbuch und Neuigkeiten findest du im GitHub-Repo.',
            'Have fun with your N8 Gateway! Guide, manual and news are in the GitHub repository.'),
        kind: 'ok',
        icon: Icons.nightlight_round,
      ),
      const SizedBox(height: 10),
      GhostButton(label: 'github.com/dhartmann1979/N8-Gateway', icon: Icons.open_in_new, onPressed: () => openExternal('https://github.com/dhartmann1979/N8-Gateway')),
    ]);
  }
}

class _Faq extends StatelessWidget {
  const _Faq(this.q, this.a, {this.code, this.onCopy});
  final String q, a;
  final String? code;
  final void Function(String)? onCopy;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 14),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(q, style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 3),
          Text(a, style: const TextStyle(color: N8.muted, height: 1.4)),
          if (code != null) ...[const SizedBox(height: 6), CodeLine(code!, onCopy: () => onCopy?.call(code!))],
        ]),
      );
}
