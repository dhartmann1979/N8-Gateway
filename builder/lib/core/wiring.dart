// N8 Gateway Image-Builder – Verdrahtungspläne je Platine (SA818, Ton, Displays) aus image/boards.json.
//
// Reiner Dart-Kern ohne Oberfläche: Die App zeichnet daraus die Pläne, das Kommandozeilen-Werkzeug
// gibt sie als Tabelle aus (`n8image wiring --board opi-zero`).
import 'boards.dart';

/// Ein Ende einer Leitung: Anschluss (z. B. „Pin 8“, „16“, „Spitze“) und Bezeichnung
class WireEnd {
  const WireEnd(this.pin, this.label, {this.sub});
  final String pin, label;
  final String? sub;
}

/// Eine Leitung von der Platine (links) zum Gerät (rechts)
class Wire {
  const Wire({required this.board, required this.device, required this.kind, this.part, this.toBoard = false, this.note});
  final WireEnd board, device;

  /// Farbe/Art: uart | ptt | sql | power | v5 | gnd | af | mic | i2c | spi | dc | rst | ant
  final String kind;

  /// Bauteil in der Leitung, z. B. „1 µF“
  final String? part;

  /// Signal läuft vom Gerät zur Platine (Pfeil nach links)
  final bool toBoard;
  final String? note;
}

/// Ein Plan: Platinen-Seite links, Gerät rechts, Leitungen dazwischen, Hinweise darunter
class WiringPlan {
  WiringPlan({required this.id, required this.title, required this.boardTitle, required this.deviceTitle, required this.wires, this.notes = const [], this.extras = const []});
  final String id, title, boardTitle, deviceTitle;
  final List<Wire> wires;
  final List<String> notes;

  /// Anschlüsse am Gerät ohne Leitung zur Platine (z. B. ANT → Antenne, H/L offen)
  final List<(WireEnd, String)> extras;
}

String _t(bool en, String de, String english) => en ? english : de;

WireEnd _bp(Board b, PinInfo p, [String? role]) => WireEnd('Pin ${p.pin}', role == null ? p.gpio : '${p.gpio} · $role');

WireEnd _named(Board b, String name, String label) {
  final n = b.firstPinNamed(name);
  return WireEnd(n == null ? '–' : 'Pin $n', label);
}

PinInfo? _spi(Board b, String role) {
  for (final p in b.pins) {
    final n = p.name.toUpperCase();
    if (p.use == 'spi' && (n.contains(role) || (role == 'CS' && RegExp(r'\bCE\d').hasMatch(n)))) return p;
  }
  return null;
}

String? _devPin(Catalog c, String use) {
  for (final p in c.sa818) {
    if (p.use == use) return '${p.pin}';
  }
  return null;
}

/// SA818 an die Stiftleiste: UART über Kreuz, PTT, Squelch, Versorgung, Antenne
WiringPlan sa818Plan(Catalog c, Board b, {bool en = false}) {
  final tx = b.pinFor('uart', 0), rx = b.pinFor('uart', 1), ptt = b.pinFor('ptt'), sql = b.pinFor('sql');
  String d(String use, String fallback) => _devPin(c, use) ?? fallback;
  final wires = <Wire>[
    if (tx != null) Wire(board: _bp(b, tx, 'TX'), device: WireEnd(d('rxd', '16'), 'RXD'), kind: 'uart', note: 'UART TX → RXD'),
    if (rx != null) Wire(board: _bp(b, rx, 'RX'), device: WireEnd(d('txd', '17'), 'TXD'), kind: 'uart', toBoard: true, note: 'UART RX ← TXD'),
    if (ptt != null)
      Wire(board: _bp(b, ptt, 'PTT'), device: WireEnd(d('ptt', '5'), 'PTT'), kind: 'ptt', note: _t(en, 'Senden: low = senden', 'Transmit: low = transmit')),
    if (sql != null)
      Wire(
          board: _bp(b, sql, 'SQL'),
          device: WireEnd(d('sql', '1'), 'SQ'),
          kind: 'sql',
          toBoard: true,
          note: _t(en, 'Squelch: low = Signal', 'Squelch: low = signal')),
    Wire(board: _named(b, '3,3 V', '3,3 V'), device: WireEnd(d('pd', '6'), 'PD'), kind: 'power', note: _t(en, 'Modul eingeschaltet', 'module on')),
    Wire(board: _named(b, '5 V', '5 V'), device: WireEnd(d('vbat', '8'), 'VBAT'), kind: 'v5', note: _t(en, 'bis 750 mA beim Senden', 'up to 750 mA when transmitting')),
    Wire(board: _named(b, 'GND', 'GND'), device: WireEnd(d('gnd', '9'), 'GND'), kind: 'gnd'),
  ];
  return WiringPlan(
    id: 'sa818',
    title: _t(en, 'Funkmodul SA818', 'SA818 radio module'),
    boardTitle: '${b.name} · ${_t(en, 'Stiftleiste', 'pin header')}',
    deviceTitle: 'SA818',
    wires: wires,
    extras: [
      (WireEnd(d('ant', '12'), 'ANT'), _t(en, 'Antenne (50 Ω) – nie ohne senden!', 'antenna (50 Ω) – never transmit without!')),
      (WireEnd(d('hl', '7'), 'H/L'), _t(en, 'offen = 1 W · an GND = 0,5 W', 'open = 1 W · to GND = 0.5 W')),
    ],
    notes: [
      _t(en, 'TX der Platine an RXD des Moduls, RX an TXD – über Kreuz. Logikpegel 3,3 V.',
          'Board TX to module RXD, RX to TXD – crossed. 3.3 V logic.'),
      _t(en, 'PTT und SQ des SA818 sind low-aktiv: direkt angeschlossen in der Weboberfläche „invertiert“ wählen. '
          'Mit Transistorstufe (z. B. VoltNode) bleibt es „aktiv high“.',
          'SA818 PTT and SQ are active low: when wired directly choose "inverted" in the web interface. '
          'With a transistor stage (e.g. VoltNode) keep "active high".'),
      _t(en, 'VBAT 3,3–5,5 V: Netzteil mit mindestens 2 A verwenden, nahe am Modul 100 µF + 100 nF gegen Masse.',
          'VBAT 3.3–5.5 V: use a power supply of at least 2 A, place 100 µF + 100 nF to ground close to the module.'),
    ],
  );
}

/// Ton: SA818 AF_OUT → Eingang der Platine, Ausgang der Platine → SA818 MIC_IN
WiringPlan audioPlan(Catalog c, Board b, {bool en = false}) {
  final a = b.audio;
  final usb = a.kind == 'usb';
  final wires = <Wire>[];
  for (final l in a.lines) {
    final pin = l.pinL(en);
    final end = WireEnd(RegExp(r'^\d+$').hasMatch(pin) ? 'Pin $pin' : pin, l.nameL(en));
    switch (l.to) {
      case 'af':
        wires.add(Wire(
            board: end,
            device: WireEnd(_devPin(c, 'af') ?? '3', 'AF_OUT'),
            kind: 'af',
            toBoard: true,
            part: '1 µF · 10 kΩ/1 kΩ',
            note: _t(en, 'Empfangston ins Gateway', 'receive audio into the gateway')));
      case 'mic':
        wires.add(Wire(
            board: end,
            device: WireEnd(_devPin(c, 'mic') ?? '18', 'MIC_IN'),
            kind: 'mic',
            part: '1 µF · 10 kΩ',
            note: _t(en, 'Sendeton ins Funkmodul', 'transmit audio to the radio')));
      default:
        wires.add(Wire(board: end, device: const WireEnd('10', 'GND'), kind: 'gnd'));
    }
  }
  return WiringPlan(
    id: 'audio',
    title: _t(en, 'Ton', 'Audio'),
    boardTitle: '${b.name} · ${a.connectorL(en)}',
    deviceTitle: 'SA818',
    wires: wires,
    notes: [
      if (a.text(en).isNotEmpty) a.text(en),
      _t(en, 'AF_OUT liefert etwa 700 mV – für den Mikrofoneingang mit 10 kΩ/1 kΩ teilen und mit 1 µF entkoppeln. '
          'Den Sendepegel mit einem 10-kΩ-Trimmer vor MIC_IN einstellen; fein geht es danach im Webinterface (🔊 Audio).',
          'AF_OUT delivers about 700 mV – divide with 10 kΩ/1 kΩ for the mic input and couple with 1 µF. '
          'Set the transmit level with a 10 kΩ trimmer in front of MIC_IN; fine-tune afterwards in the web interface (🔊 Audio).'),
      if (usb)
        _t(en, 'Die USB-Soundkarte (CM108) erkennt das Gateway von selbst; sie kann auch die PTT über GPIO3 schalten.',
            'The gateway detects the USB sound card (CM108) automatically; it can also key PTT via GPIO3.'),
      if (a.kind == 'lineout')
        _t(en, 'Der Ausgang der Platine geht an MIC_IN, der Empfangston kommt über die USB-Soundkarte.',
            'The board output goes to MIC_IN, receive audio comes via the USB sound card.'),
      _t(en, 'Werte sind Richtwerte – Bauteile mit kurzen Leitungen, Masse sternförmig führen.',
          'Values are guidelines – keep leads short, route ground star-shaped.'),
    ],
  );
}

/// I2C-Display (OLED 0,91″/0,96″/1,3″, Zeichen-LCD mit PCF8574)
WiringPlan i2cDisplayPlan(Catalog c, Board b, {bool en = false}) {
  final i2c = b.pins.where((p) => p.use == 'i2c').toList();
  PinInfo? role(String r) => i2c.where((p) => p.name.toUpperCase().contains(r)).firstOrNull;
  final sda = role('SDA'), scl = role('SCL');
  return WiringPlan(
    id: 'i2c',
    title: _t(en, 'Display I2C', 'Display I2C'),
    boardTitle: '${b.name} · ${_t(en, 'Stiftleiste', 'pin header')}',
    deviceTitle: _t(en, 'OLED / LCD (I2C)', 'OLED / LCD (I2C)'),
    wires: [
      Wire(board: _named(b, '3,3 V', '3,3 V'), device: const WireEnd('VCC', 'VCC'), kind: 'power'),
      Wire(board: _named(b, 'GND', 'GND'), device: const WireEnd('GND', 'GND'), kind: 'gnd'),
      if (scl != null) Wire(board: _bp(b, scl, 'SCL'), device: const WireEnd('SCL', 'SCL'), kind: 'i2c'),
      if (sda != null) Wire(board: _bp(b, sda, 'SDA'), device: const WireEnd('SDA', 'SDA'), kind: 'i2c'),
    ],
    notes: [
      _t(en, 'OLED mit 3,3 V versorgen. Zeichen-LCD (HD44780 + PCF8574) braucht 5 V – dann den Adapter nur mit Pegelwandler oder ohne Pull-ups auf 5 V betreiben.',
          'Power OLEDs with 3.3 V. Character LCDs (HD44780 + PCF8574) need 5 V – use a level shifter or remove the 5 V pull-ups on the adapter.'),
      _t(en, 'Typische Adressen: OLED 0x3C, Zeichen-LCD 0x27 oder 0x3F. Einstellen unter ⚙️ Admin → 🖥️ Display.',
          'Typical addresses: OLED 0x3C, character LCD 0x27 or 0x3F. Configure under ⚙️ Admin → 🖥️ Display.'),
    ],
  );
}

/// SPI-Display (TFT ST7735/ST7789/ILI9341, OLED SSD1306/SH1106 im SPI-Modus)
WiringPlan spiDisplayPlan(Catalog c, Board b, {bool en = false}) {
  final mosi = _spi(b, 'MOSI'), clk = _spi(b, 'CLK'), cs = _spi(b, 'CS');
  final dc = b.pinFor('dc'), rst = b.pinFor('rst');
  return WiringPlan(
    id: 'spi',
    title: _t(en, 'Display SPI', 'Display SPI'),
    boardTitle: '${b.name} · ${_t(en, 'Stiftleiste', 'pin header')}',
    deviceTitle: 'TFT / OLED (SPI)',
    wires: [
      Wire(board: _named(b, '3,3 V', '3,3 V'), device: const WireEnd('VCC', 'VCC'), kind: 'power'),
      Wire(board: _named(b, 'GND', 'GND'), device: const WireEnd('GND', 'GND'), kind: 'gnd'),
      if (clk != null) Wire(board: _bp(b, clk, 'CLK'), device: const WireEnd('SCL', 'SCK / SCL'), kind: 'spi'),
      if (mosi != null) Wire(board: _bp(b, mosi, 'MOSI'), device: const WireEnd('SDA', 'MOSI / SDA / DIN'), kind: 'spi'),
      if (cs != null) Wire(board: _bp(b, cs, 'CS'), device: const WireEnd('CS', 'CS'), kind: 'spi'),
      if (dc != null) Wire(board: _bp(b, dc, 'DC'), device: const WireEnd('DC', 'DC / RS / A0'), kind: 'dc'),
      if (rst != null) Wire(board: _bp(b, rst, 'RST'), device: const WireEnd('RES', 'RES / RST'), kind: 'rst'),
      Wire(board: _named(b, '3,3 V', '3,3 V'), device: const WireEnd('BL', _blLabel), kind: 'power'),
    ],
    notes: [
      _t(en, 'DC und RST sind Vorschläge – in der Weboberfläche (🖥️ Display → Hardware) lassen sie sich auf jeden freien Pin legen.',
          'DC and RST are suggestions – in the web interface (🖥️ Display → Hardware) they can be moved to any free pin.'),
      _t(en, 'Hintergrundlicht (BL/LED) fest an 3,3 V oder an einen freien GPIO zum Dimmen.',
          'Backlight (BL/LED) fixed to 3.3 V or to a free GPIO for dimming.'),
    ],
  );
}

const _blLabel = 'BL / LED';

/// Alle Pläne einer Platine in fester Reihenfolge
List<WiringPlan> allPlans(Catalog c, Board b, {bool en = false}) =>
    [sa818Plan(c, b, en: en), audioPlan(c, b, en: en), i2cDisplayPlan(c, b, en: en), spiDisplayPlan(c, b, en: en)];

/// Klartext für die Kommandozeile / Zwischenablage
String planAsText(WiringPlan p) {
  final sb = StringBuffer('== ${p.title}: ${p.boardTitle} → ${p.deviceTitle}\n');
  for (final w in p.wires) {
    final arrow = w.toBoard ? '←' : '→';
    sb.writeln('  ${w.board.pin.padRight(8)} ${w.board.label.padRight(14)} $arrow  ${w.device.pin.padRight(4)} ${w.device.label}'
        '${w.part != null ? '   [${w.part}]' : ''}${w.note != null ? '   (${w.note})' : ''}');
  }
  for (final e in p.extras) {
    sb.writeln('  ${''.padRight(23)}    ${e.$1.pin.padRight(4)} ${e.$1.label}   (${e.$2})');
  }
  for (final n in p.notes) {
    sb.writeln('  • $n');
  }
  return sb.toString();
}
