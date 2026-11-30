// N8 Gateway Image-Builder – der ganze Ablauf: Image holen → prüfen → entpacken → einrichten → fertig.
import 'dart:io';
import 'dart:typed_data';

import 'boards.dart';
import 'customize.dart';
import 'net.dart';
import 'settings.dart';
import 'sources.dart';
import 'xz.dart';

enum BuildStep { resolve, download, verify, unpack, bootloader, configure, done }

const stepLabels = {
  BuildStep.resolve: 'Passendes DietPi-Image suchen',
  BuildStep.download: 'DietPi-Image laden',
  BuildStep.verify: 'Prüfsumme kontrollieren',
  BuildStep.unpack: 'Image entpacken',
  BuildStep.bootloader: 'Bootloader (U-Boot) holen',
  BuildStep.configure: 'N8-Gateway-Einstellungen eintragen',
  BuildStep.done: 'Fertig',
};

class BuildEvent {
  BuildEvent(this.step, {this.done = 0, this.total = 0, this.message});
  final BuildStep step;
  final int done, total;
  final String? message;
  double? get fraction => total > 0 ? (done / total).clamp(0, 1).toDouble() : null;
}

class BuildResult {
  BuildResult(this.image, this.source, this.report, this.ubootVersion);
  final File image;
  final String source;
  final CustomizeReport report;
  final String? ubootVersion;
}

typedef BuildListener = void Function(BuildEvent e);

class ImageBuilder {
  ImageBuilder({required this.catalog, required this.firstbootTemplate, required this.cacheDir, this.builderVersion = ''});

  final Catalog catalog;
  final String firstbootTemplate;
  final Directory cacheDir;
  final String builderVersion;

  String _p(String name) => '${cacheDir.path}${Platform.pathSeparator}$name';

  /// Baut das Image. [localImage]: eigenes DietPi-Image (.img oder .img.xz) statt Download.
  Future<BuildResult> build(BuildSettings s, File output,
      {File? localImage, BuildListener? onEvent, CancelToken? cancel}) async {
    void ev(BuildStep st, [int d = 0, int t = 0, String? m]) => onEvent?.call(BuildEvent(st, done: d, total: t, message: m));
    final errs = s.validate(catalog);
    if (errs.isNotEmpty) throw ArgumentError(errs.join('\n'));
    final board = catalog.board(s.boardId);
    final variant = board.variants.firstWhere((v) => v.id == s.variantId);
    cacheDir.createSync(recursive: true);

    File xzFile;
    String sourceName;
    File? rawFile;
    if (localImage != null) {
      sourceName = localImage.uri.pathSegments.last;
      ev(BuildStep.resolve, 1, 1, 'eigenes Image: $sourceName');
      if (sourceName.endsWith('.xz')) {
        xzFile = localImage;
      } else {
        rawFile = localImage;
        xzFile = localImage;
      }
    } else {
      ev(BuildStep.resolve, 0, 0, catalog.dietpiImages);
      final src = await resolveImage(catalog, variant, distro: s.distro);
      sourceName = src.name;
      ev(BuildStep.resolve, 1, 1, '${src.name} (Debian ${src.distro})');
      cancel?.check();
      final expected = parseSha256File(await fetchText(src.sha256Url));
      xzFile = File(_p(src.name));
      final okMarker = File('${xzFile.path}.ok');
      final alreadyOk = xzFile.existsSync() && okMarker.existsSync() && okMarker.readAsStringSync().trim() == expected;
      if (!alreadyOk) {
        if (okMarker.existsSync()) okMarker.deleteSync();
        await download(src.url, xzFile, onProgress: (d, t) => ev(BuildStep.download, d, t), cancel: cancel);
        ev(BuildStep.verify, 0, 1);
        final got = await sha256File(xzFile, onProgress: (d, t) => ev(BuildStep.verify, d, t), cancel: cancel);
        if (got != expected) {
          xzFile.deleteSync();
          throw NetError('Prüfsumme von ${src.name} stimmt nicht – Datei gelöscht, bitte erneut versuchen.');
        }
        okMarker.writeAsStringSync(expected);
      } else {
        ev(BuildStep.download, 1, 1, 'aus dem Zwischenspeicher');
      }
      ev(BuildStep.verify, 1, 1, 'SHA-256 in Ordnung');
    }
    cancel?.check();

    // Entpacken direkt in die Ausgabedatei (die dann verändert wird)
    final tmpOut = File('${output.path}.bau');
    if (rawFile != null) {
      ev(BuildStep.unpack, 0, rawFile.lengthSync(), 'Kopie anlegen');
      await rawFile.copy(tmpOut.path);
      ev(BuildStep.unpack, 1, 1);
    } else {
      await unxz(xzFile, tmpOut, onProgress: (d, t) => ev(BuildStep.unpack, d, t), cancel: cancel);
    }
    cancel?.check();

    Uint8List? uboot;
    String? ubootVersion;
    try {
      if (board.uboot != null) {
        ev(BuildStep.bootloader, 0, 0, board.uboot!.package);
        final (data, ver) = await fetchUboot(catalog, board.uboot!, cache: cacheDir);
        uboot = data;
        ubootVersion = ver;
        ev(BuildStep.bootloader, 1, 1, '${board.uboot!.package} $ver');
      }
      cancel?.check();
      ev(BuildStep.configure, 0, 1);
      final rep = customizeImage(tmpOut,
          catalog: catalog,
          board: board,
          settings: s,
          firstbootTemplate: firstbootTemplate,
          uboot: uboot,
          builder: 'Image-Builder $builderVersion · $sourceName${ubootVersion != null ? ' · U-Boot $ubootVersion' : ''}');
      for (final l in rep.lines) {
        ev(BuildStep.configure, 0, 1, l);
      }
      if (output.existsSync()) output.deleteSync();
      tmpOut.renameSync(output.path);
      ev(BuildStep.configure, 1, 1);
      ev(BuildStep.done, 1, 1, output.path);
      return BuildResult(output, sourceName, rep, ubootVersion);
    } catch (_) {
      if (tmpOut.existsSync()) tmpOut.deleteSync();
      rethrow;
    }
  }
}

/// Vorschlag für den Dateinamen des fertigen Images
String defaultImageName(BuildSettings s, [DateTime? now]) {
  final d = now ?? DateTime.now();
  String two(int x) => x.toString().padLeft(2, '0');
  return 'N8-Gateway_${s.variantId}_${s.hostname}_${d.year}${two(d.month)}${two(d.day)}.img';
}
