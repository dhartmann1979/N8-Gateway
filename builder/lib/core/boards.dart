// N8 Gateway Image-Builder – Board-Katalog (image/boards.json im Repo, als Asset mitgeliefert).
import 'dart:convert';

class PinInfo {
  PinInfo(this.pin, this.name, this.use);
  final int pin;
  final String name;

  /// uart | ptt | sql | i2c | spi | dc | rst | null
  final String? use;

  /// GPIO-Bezeichnung ohne Zusatz, z. B. „PA7“ aus „PA7 · PTT (VoltNode)“
  String get gpio => name.split('·').first.trim();
}

/// Eine Leitung zwischen Ton-Anschluss der Platine und SA818 (bzw. Masse)
class AudioLine {
  AudioLine({required this.pin, required this.name, required this.to, this.pinEn, this.nameEn});
  final String pin, name;

  /// af = kommt vom SA818 AF_OUT (Empfang), mic = geht an SA818 MIC_IN (Senden), gnd = Masse
  final String to;
  final String? pinEn, nameEn;
  String pinL(bool en) => en ? (pinEn ?? pin) : pin;
  String nameL(bool en) => en ? (nameEn ?? name) : name;
}

/// Ton-Ausstattung einer Platine
class BoardAudio {
  BoardAudio({required this.kind, required this.de, required this.en, required this.connector, required this.connectorEn, this.lines = const [], this.header = const []});

  /// codec (analog ein+aus an Leiste) | jack (Kombi-Klinke) | lineout (nur Ausgang) | usb (USB-Soundkarte)
  final String kind;
  final String de, en, connector, connectorEn;
  final List<AudioLine> lines;

  /// Belegung der ganzen Audio-Leiste (Pin 1 … n), falls bekannt
  final List<String> header;

  /// Analoger Ein- UND Ausgang ohne Zusatzteile
  bool get analog => kind == 'codec' || kind == 'jack';
  String text(bool english) => english ? en : de;
  String connectorL(bool english) => english ? connectorEn : connector;

  factory BoardAudio.fromJson(Map<String, dynamic> j) => BoardAudio(
        kind: j['kind'] ?? 'usb',
        de: j['de'] ?? '',
        en: j['en'] ?? j['de'] ?? '',
        connector: j['connector'] ?? '',
        connectorEn: j['connector_en'] ?? j['connector'] ?? '',
        lines: [
          for (final l in (j['lines'] as List? ?? []))
            AudioLine(pin: '${l['pin']}', name: l['name'], to: l['to'], pinEn: l['pin_en'], nameEn: l['name_en']),
        ],
        header: [...?(j['header'] as List?)?.cast<String>()],
      );

  static final none = BoardAudio(kind: 'usb', de: '', en: '', connector: 'USB', connectorEn: 'USB');
}

/// Abschnitt einer Stiftleiste (ROCK Pi S hat zwei 26-polige Leisten)
class HeaderPart {
  HeaderPart(this.from, this.to, this.label);
  final int from, to;
  final String label;
}

class BoardVariant {
  BoardVariant({required this.id, required this.label, required this.dietpi});
  final String id;
  final String label;

  /// z. B. "NanoPiNEO-ARMv7" → `DietPi_NanoPiNEO-ARMv7-<Distro>.img.xz`
  final String dietpi;
}

class UbootSwap {
  UbootSwap({required this.package, required this.arch, required this.file, required this.offset, this.hold});
  final String package;
  final String arch;
  final String file;
  final int offset;
  final String? hold;
}

class Board {
  Board({
    required this.id,
    required this.name,
    required this.soc,
    required this.picture,
    required this.gatewayBoard,
    required this.variants,
    required this.config,
    required this.serialConsole,
    required this.uart,
    required this.pins,
    this.recommended = false,
    this.uboot,
    this.fdtfile,
    this.overlayPrefix,
    this.overlays = const [],
    this.envParams = const {},
    this.dietpiTxt = const {},
    this.removeConsoles = const [],
    this.rpiConfig = const [],
    this.wifi = '',
    this.note,
    this.presets = const [],
    this.family = '',
    this.tested = false,
    BoardAudio? audio,
    this.headers = const [],
  }) : audio = audio ?? BoardAudio.none;

  final String id, name, soc, picture, gatewayBoard, config, uart, wifi;
  final List<BoardVariant> variants;
  final int serialConsole;
  final List<PinInfo> pins;
  final bool recommended;
  final UbootSwap? uboot;
  final String? fdtfile, overlayPrefix, note;
  final List<String> overlays, removeConsoles, rpiConfig, presets;
  final Map<String, String> envParams;
  /// Zusätzliche Zeilen für dietpi.txt nur für diese Platine (z. B. CONFIG_SOUNDCARD=h3-analogue)
  final Map<String, String> dietpiTxt;
  final String family;

  /// an echter Hardware geprüft
  final bool tested;
  final BoardAudio audio;
  final List<HeaderPart> headers;

  PinInfo? pinFor(String use, [int n = 0]) {
    final l = pins.where((p) => p.use == use).toList();
    return l.length > n ? l[n] : null;
  }

  /// Anzahl Pins der Stiftleiste(n)
  int get headerSize {
    if (headers.isNotEmpty) return headers.last.to;
    final m = pins.fold<int>(0, (a, p) => p.pin > a ? p.pin : a);
    return m > 26 ? 40 : (m > 24 ? 26 : 24);
  }

  /// Name eines Pins inkl. der Standard-Strom-/Massepins (Raspberry-Pi-kompatible Leiste)
  String pinName(int pin) {
    for (final p in pins) {
      if (p.pin == pin) return p.name;
    }
    if (headers.isNotEmpty) return '–';
    const v33 = {1, 17};
    const v5 = {2, 4};
    const gnd = {6, 9, 14, 20, 25, 30, 34, 39};
    if (v33.contains(pin)) return '3,3 V';
    if (v5.contains(pin)) return '5 V';
    if (gnd.contains(pin)) return 'GND';
    return 'GPIO';
  }

  /// Erster Pin mit diesem Namen (z. B. „GND“, „3,3 V“, „5 V“)
  int? firstPinNamed(String n) {
    for (var i = 1; i <= headerSize; i++) {
      if (pinName(i) == n) return i;
    }
    return null;
  }

  bool get isRpi => config == 'rpi';

  factory Board.fromJson(Map<String, dynamic> j) {
    final env = (j['env'] as Map<String, dynamic>?) ?? {};
    final ub = j['uboot'] as Map<String, dynamic>?;
    return Board(
      id: j['id'],
      name: j['name'],
      soc: j['soc'] ?? '',
      picture: j['picture'] ?? j['id'],
      gatewayBoard: j['gateway_board'] ?? j['id'],
      recommended: j['recommended'] == true,
      variants: [
        for (final v in (j['variants'] as List)) BoardVariant(id: v['id'], label: v['label'], dietpi: v['dietpi']),
      ],
      config: j['config'] ?? 'setup',
      uboot: ub == null
          ? null
          : UbootSwap(package: ub['package'], arch: ub['arch'], file: ub['file'], offset: ub['offset'], hold: ub['hold']),
      fdtfile: env['fdtfile'],
      overlayPrefix: env['overlay_prefix'],
      overlays: [...?(env['overlays'] as List?)?.cast<String>()],
      envParams: {...?(env['params'] as Map?)?.cast<String, String>()},
      dietpiTxt: {...?(j['dietpi_txt'] as Map?)?.cast<String, String>()},
      removeConsoles: [...?(env['remove_consoles'] as List?)?.cast<String>()],
      rpiConfig: [...?(j['rpi_config'] as List?)?.cast<String>()],
      serialConsole: j['serial_console'] ?? 1,
      uart: j['uart'] ?? '',
      wifi: j['wifi'] ?? '',
      note: j['note'],
      presets: [...?(j['presets'] as List?)?.cast<String>()],
      family: j['family'] ?? '',
      tested: j['tested'] == true,
      audio: j['audio'] == null ? null : BoardAudio.fromJson(j['audio']),
      headers: [for (final h in (j['headers'] as List? ?? [])) HeaderPart(h['from'], h['to'], h['label'])],
      pins: [for (final p in (j['pins'] as List? ?? [])) PinInfo(p['pin'], p['name'], p['use'])],
    );
  }
}

class Preset {
  Preset(this.id, this.name, this.text, this.boards);
  final String id, name, text;
  final List<String> boards;
}

class Catalog {
  Catalog({
    required this.dietpiImages,
    required this.distros,
    required this.armbianApt,
    required this.repo,
    required this.branch,
    required this.boards,
    required this.presets,
    required this.dietpiSettings,
    this.sa818 = const [],
  });

  final String dietpiImages, armbianApt, repo, branch;
  final List<String> distros;
  final List<Board> boards;
  final Map<String, Preset> presets;

  /// Vorlage für dietpi.txt mit Platzhaltern {{…}}
  final Map<String, String> dietpiSettings;

  /// Anschlüsse des SA818 (Pin 1–18)
  final List<PinInfo> sa818;

  Board board(String id) => boards.firstWhere((b) => b.id == id, orElse: () => throw ArgumentError('unbekannte Platine $id'));

  factory Catalog.parse(String json) {
    final j = jsonDecode(json) as Map<String, dynamic>;
    return Catalog(
      dietpiImages: j['dietpi_images'],
      distros: (j['distros'] as List).cast<String>(),
      armbianApt: j['armbian_apt'],
      repo: j['repo'],
      branch: j['branch'],
      boards: [for (final b in (j['boards'] as List)) Board.fromJson(b)],
      presets: {
        for (final e in ((j['presets'] as Map?) ?? {}).entries)
          e.key: Preset(e.key, e.value['name'], e.value['text'], (e.value['boards'] as List).cast<String>()),
      },
      dietpiSettings: (j['dietpi'] as Map).cast<String, String>(),
      sa818: [for (final p in ((j['sa818'] as Map?)?['pins'] as List? ?? [])) PinInfo(p['pin'], p['name'], p['use'])],
    );
  }
}
