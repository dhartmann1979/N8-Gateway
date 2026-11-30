// Seite 3: Netzwerk – Gerätename, LAN/WLAN, DHCP oder feste Adresse.
import 'package:material_ui/material_ui.dart';

import '../state.dart';
import '../theme.dart';
import 'fields.dart';

const countries = {
  'DE': 'Deutschland', 'AT': 'Österreich', 'CH': 'Schweiz', 'LI': 'Liechtenstein', 'LU': 'Luxemburg', 'NL': 'Nederland',
  'BE': 'Belgique', 'FR': 'France', 'IT': 'Italia', 'ES': 'España', 'DK': 'Danmark', 'SE': 'Sverige', 'NO': 'Norge',
  'FI': 'Suomi', 'PL': 'Polska', 'CZ': 'Česko', 'HU': 'Magyarország', 'GB': 'United Kingdom', 'IE': 'Ireland', 'US': 'United States',
};

class NetworkPage extends StatelessWidget {
  const NetworkPage({super.key});

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final t = app.t;
    final s = app.settings;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(t('Gerätename', 'Hostname'), style: h2),
          const SizedBox(height: 12),
          Field(
            label: t('Name im Netzwerk', 'Name on the network'),
            value: s.hostname,
            width: 360,
            onChanged: (v) => s.hostname = v.trim(),
            helper: t('Unter diesem Namen findest du das Gateway später: http://${s.hostname}.local/',
                'You will find the gateway under this name later: http://${s.hostname}.local/'),
          ),
        ]),
      ),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(child: Text(t('Verbindung', 'Connection'), style: h2)),
          ]),
          const SizedBox(height: 8),
          Text(t('Ein LAN-Kabel funktioniert immer und ohne Einstellungen. WLAN kannst du zusätzlich eintragen.',
              'A LAN cable always works without any settings. You can add Wi-Fi as well.'), style: const TextStyle(color: N8.muted)),
          const SizedBox(height: 14),
          SegmentedButton<bool>(
            segments: [
              ButtonSegment(value: false, icon: const Icon(Icons.lan_outlined), label: Text(t('Nur LAN-Kabel', 'LAN cable only'))),
              ButtonSegment(value: true, icon: const Icon(Icons.wifi), label: Text(t('LAN + WLAN', 'LAN + Wi-Fi'))),
            ],
            selected: {s.wifi || _wifiOn},
            onSelectionChanged: (v) => app.update(() {
              _wifiOn = v.first;
              if (!v.first) {
                s.wifiSsid = '';
                s.wifiKey = '';
              }
            }),
          ),
          if (s.wifi || _wifiOn) ...[
            const SizedBox(height: 18),
            Wrap(spacing: 16, runSpacing: 16, children: [
              Field(label: t('WLAN-Name (SSID)', 'Wi-Fi name (SSID)'), value: s.wifiSsid, width: 300, onChanged: (v) => s.wifiSsid = v),
              Field(label: t('WLAN-Passwort', 'Wi-Fi password'), value: s.wifiKey, width: 300, secret: true, onChanged: (v) => s.wifiKey = v),
              Choice<String>(
                label: t('Land (Funkregeln)', 'Country (radio rules)'),
                value: s.country,
                width: 260,
                items: {for (final e in countries.entries) e.key: '${e.key} – ${e.value}'},
                onChanged: (v) => s.country = v,
              ),
            ]),
            if (app.board.id == 'opi-zero') ...[
              const SizedBox(height: 14),
              Note(
                t('Der WLAN-Chip XR819 des Orange Pi Zero läuft erst richtig, wenn N8 Gateway beim ersten Start seinen gepflegten Treiber gebaut hat. '
                    'Für den ersten Start deshalb bitte ein LAN-Kabel anschließen – danach übernimmt das WLAN.',
                    'The Orange Pi Zero\'s XR819 Wi-Fi chip only works properly after N8 Gateway has built its maintained driver on first boot. '
                    'Please connect a LAN cable for the first boot – Wi-Fi takes over afterwards.'),
                kind: 'warn',
                title: t('Erster Start beim Orange Pi Zero: bitte mit LAN-Kabel', 'First boot on the Orange Pi Zero: please use a LAN cable'),
              ),
            ],
          ],
        ]),
      ),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(t('IP-Adresse', 'IP address'), style: h2),
          const SizedBox(height: 12),
          SegmentedButton<bool>(
            segments: [
              ButtonSegment(value: false, label: Text(t('Automatisch (DHCP, empfohlen)', 'Automatic (DHCP, recommended)'))),
              ButtonSegment(value: true, label: Text(t('Feste Adresse', 'Static address'))),
            ],
            selected: {s.staticIp},
            onSelectionChanged: (v) => app.update(() => s.staticIp = v.first),
          ),
          if (s.staticIp) ...[
            const SizedBox(height: 18),
            Wrap(spacing: 16, runSpacing: 16, children: [
              Field(label: t('IP-Adresse', 'IP address'), value: s.ip, width: 200, hint: '192.168.1.50', mono: true, onChanged: (v) => s.ip = v.trim()),
              Choice<int>(
                label: t('Netzmaske', 'Netmask'),
                value: s.prefix,
                width: 200,
                items: {for (final p in [16, 20, 22, 23, 24, 25, 26, 27, 28]) p: '/$p'},
                onChanged: (v) => s.prefix = v,
              ),
              Field(label: t('Router (Gateway)', 'Router (gateway)'), value: s.gateway, width: 200, hint: '192.168.1.1', mono: true, onChanged: (v) => s.gateway = v.trim()),
              Field(label: 'DNS', value: s.dns, width: 260, mono: true, onChanged: (v) => s.dns = v),
            ]),
            const SizedBox(height: 12),
            Note(t('Die Adresse muss im Netz frei sein und außerhalb des DHCP-Bereichs deines Routers liegen.',
                'The address must be unused and outside your router\'s DHCP range.')),
          ],
        ]),
      ),
    ]);
  }
}

bool _wifiOn = false;
