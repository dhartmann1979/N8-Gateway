// N8 Gateway Image-Builder – Zustand der App (Eingaben, Bau-Fortschritt, Sprache).
import 'dart:async';
import 'dart:io';

import 'package:material_ui/material_ui.dart';

import '../core/boards.dart';
import '../core/embedded.dart';
import '../core/image_builder.dart';
import '../core/net.dart';
import '../core/settings.dart';
import '../core/version.dart';

/// Seitennummern des Assistenten (0-basiert)
const pageWelcome = 0, pageBoard = 1, pageWiring = 2, pageNetwork = 3, pageSystem = 4, pageBuild = 5, pageWrite = 6, pageFirstboot = 7;

enum BuildPhase { idle, running, done, failed, cancelled }

class StepState {
  int done = 0, total = 0;
  String? info;
  bool finished = false;
  double? get fraction => total > 0 ? (done / total).clamp(0, 1).toDouble() : null;
}

class AppState extends ChangeNotifier {
  AppState() {
    catalog = Catalog.parse(embeddedBoardsJson);
    final b = catalog.boards.firstWhere((b) => b.recommended, orElse: () => catalog.boards.first);
    settings = BuildSettings(boardId: b.id, variantId: b.variants.first.id, branch: catalog.branch);
    if (b.presets.isNotEmpty) settings.preset = b.presets.first;
    outputDir = defaultOutputDir();
  }

  late final Catalog catalog;
  late final BuildSettings settings;
  bool en = false;
  int page = 0;

  /// Reiter auf der Seite Verdrahtung (0 SA818, 1 Ton, 2 Display I2C, 3 Display SPI, 4 Stiftleiste)
  int wiringTab = 0;

  /// Filter auf der Seite Platine: all | analog | other
  String boardFilter = 'all';
  String passwordRepeat = '';
  String outputDir = '';
  String localImage = '';

  // Bau
  BuildPhase phase = BuildPhase.idle;
  final steps = <BuildStep, StepState>{};
  BuildStep? current;
  final log = <String>[];
  String? error;
  File? result;
  CancelToken? _cancel;

  String t(String de, String english) => en ? english : de;
  Board get board => catalog.board(settings.boardId);
  BoardVariant get variant => board.variants.firstWhere((v) => v.id == settings.variantId, orElse: () => board.variants.first);

  void update([VoidCallback? f]) {
    f?.call();
    notifyListeners();
  }

  void selectBoard(String id) {
    final b = catalog.board(id);
    settings.boardId = id;
    settings.variantId = b.variants.first.id;
    settings.preset = b.presets.isNotEmpty ? b.presets.first : '';
    notifyListeners();
  }

  void go(int p) {
    page = p;
    notifyListeners();
  }

  /// Fehler, die für eine Seite relevant sind (0-basiert wie die Seiten)
  List<String> problems() {
    final e = settings.validate(catalog, en: en);
    if (passwordRepeat != settings.rootPassword) e.add(t('System-Passwort: Wiederholung stimmt nicht', 'System password: repetition does not match'));
    return e;
  }

  List<String> problemsFor(int page) {
    final all = problems();
    final net = [t('Gerätename', 'Hostname'), t('WLAN', 'Wi-Fi'), t('Länder', 'Country'), t('Feste IP', 'Static IP'), 'Router', t('Netzmaske', 'Netmask'), 'DNS'];
    final sys = [t('System-Passwort', 'System password'), 'Port', t('Titel', 'Title'), t('Zweig', 'Branch'), t('Zeitzone', 'Time zone')];
    final keys = page == pageNetwork ? net : (page == pageSystem ? sys : <String>[]);
    return all.where((m) => keys.any((k) => m.startsWith(k))).toList();
  }

  String get imageName => defaultImageName(settings);
  String get outputPath => '$outputDir${Platform.pathSeparator}$imageName';

  Future<void> startBuild() async {
    if (phase == BuildPhase.running) return;
    phase = BuildPhase.running;
    steps.clear();
    log.clear();
    error = null;
    result = null;
    current = null;
    _cancel = CancelToken();
    notifyListeners();
    final b = ImageBuilder(catalog: catalog, firstbootTemplate: embeddedFirstbootScript, cacheDir: cacheDir(), builderVersion: builderVersion);
    var lastNotify = DateTime.now();
    try {
      Directory(outputDir).createSync(recursive: true);
      final r = await b.build(settings, File(outputPath),
          localImage: localImage.trim().isEmpty ? null : File(localImage.trim()), cancel: _cancel, onEvent: (e) {
        if (current != null && current != e.step) steps[current]!.finished = true;
        current = e.step;
        final s = steps.putIfAbsent(e.step, StepState.new);
        s.done = e.done;
        s.total = e.total;
        if (e.message != null) {
          s.info = e.message;
          log.add('${stepLabels[e.step]}: ${e.message}');
        }
        if (e.total > 0 && e.done >= e.total) s.finished = true;
        final now = DateTime.now();
        if (now.difference(lastNotify).inMilliseconds > 100 || e.message != null) {
          lastNotify = now;
          notifyListeners();
        }
      });
      result = r.image;
      for (final s in steps.values) {
        s.finished = true;
      }
      phase = BuildPhase.done;
    } on CancelledError {
      phase = BuildPhase.cancelled;
    } catch (e) {
      error = '$e';
      log.add('FEHLER: $e');
      phase = BuildPhase.failed;
    }
    notifyListeners();
  }

  void cancelBuild() => _cancel?.cancel();

  /// Für Screenshots der Anleitung: fertigen Bau vortäuschen
  void demoDone() {
    phase = BuildPhase.done;
    for (final s in BuildStep.values) {
      if (s == BuildStep.bootloader && board.uboot == null) continue;
      steps[s] = StepState()
        ..finished = true
        ..done = 1
        ..total = 1;
    }
    steps[BuildStep.resolve]!.info = 'DietPi_${variant.dietpi}-Trixie.img.xz (Debian Trixie)';
    steps[BuildStep.verify]!.info = t('SHA-256 in Ordnung', 'SHA-256 OK');
    if (board.uboot != null) steps[BuildStep.bootloader]!.info = '${board.uboot!.package} 26.11.4';
    result = File(outputPath);
  }
}

String _home() => Platform.environment['HOME'] ?? Platform.environment['USERPROFILE'] ?? Directory.current.path;

String defaultOutputDir() {
  final sep = Platform.pathSeparator;
  final dl = Directory('${_home()}${sep}Downloads');
  return dl.existsSync() ? dl.path : _home();
}

Directory cacheDir() {
  final sep = Platform.pathSeparator;
  if (Platform.isWindows) {
    final base = Platform.environment['LOCALAPPDATA'] ?? _home();
    return Directory('$base${sep}N8 Gateway Image-Builder${sep}Cache');
  }
  if (Platform.isMacOS) return Directory('${_home()}/Library/Caches/N8 Gateway Image-Builder');
  final xdg = Platform.environment['XDG_CACHE_HOME'];
  return Directory('${xdg ?? '${_home()}/.cache'}/n8-image-builder');
}

/// Ordner oder Webseite mit dem Programm des Systems öffnen
Future<void> openExternal(String target) async {
  try {
    if (Platform.isWindows) {
      await Process.start('explorer', [target], runInShell: false);
    } else if (Platform.isMacOS) {
      await Process.start('open', [target]);
    } else {
      await Process.start('xdg-open', [target]);
    }
  } catch (_) {}
}

/// Datei im Dateimanager markieren (wo möglich)
Future<void> revealFile(File f) async {
  try {
    if (Platform.isWindows) {
      await Process.start('explorer', ['/select,', f.path]);
    } else if (Platform.isMacOS) {
      await Process.start('open', ['-R', f.path]);
    } else {
      await Process.start('xdg-open', [f.parent.path]);
    }
  } catch (_) {}
}

final app = AppState();

/// Macht den AppState im Widget-Baum bekannt. Jedes Widget, das `app` liest, ruft in build() [AppScope.watch] auf und
/// wird so bei jeder Änderung neu gezeichnet – auch wenn es als `const` eingebaut ist (sonst überspringt Flutter es).
class AppScope extends InheritedNotifier<AppState> {
  AppScope({super.key, required super.child}) : super(notifier: app);

  static void watch(BuildContext context) => context.dependOnInheritedWidgetOfExactType<AppScope>();
}
