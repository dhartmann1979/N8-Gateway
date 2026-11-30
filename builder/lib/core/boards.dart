// N8 Gateway Image-Builder – Board-Katalog (image/boards.json im Repo, als Asset mitgeliefert).
import 'dart:convert';

class PinInfo {
  PinInfo(this.pin, this.name, this.use);
  final int pin;
  final String name;

  /// uart | ptt | sql | null
  final String? use;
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
    this.removeConsoles = const [],
    this.rpiConfig = const [],
    this.wifi = '',
    this.note,
    this.presets = const [],
  });

  final String id, name, soc, picture, gatewayBoard, config, uart, wifi;
  final List<BoardVariant> variants;
  final int serialConsole;
  final List<PinInfo> pins;
  final bool recommended;
  final UbootSwap? uboot;
  final String? fdtfile, overlayPrefix, note;
  final List<String> overlays, removeConsoles, rpiConfig, presets;
  final Map<String, String> envParams;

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
      removeConsoles: [...?(env['remove_consoles'] as List?)?.cast<String>()],
      rpiConfig: [...?(j['rpi_config'] as List?)?.cast<String>()],
      serialConsole: j['serial_console'] ?? 1,
      uart: j['uart'] ?? '',
      wifi: j['wifi'] ?? '',
      note: j['note'],
      presets: [...?(j['presets'] as List?)?.cast<String>()],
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
  });

  final String dietpiImages, armbianApt, repo, branch;
  final List<String> distros;
  final List<Board> boards;
  final Map<String, Preset> presets;

  /// Vorlage für dietpi.txt mit Platzhaltern {{…}}
  final Map<String, String> dietpiSettings;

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
    );
  }
}
