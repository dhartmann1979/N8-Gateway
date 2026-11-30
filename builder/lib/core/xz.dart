// N8 Gateway Image-Builder – .img.xz entpacken (in einem eigenen Isolate, Fortschritt über die Dateigröße).
import 'dart:async';
import 'dart:io';
import 'dart:isolate';
import 'dart:typed_data';

import 'package:archive/archive_io.dart';

import 'net.dart';

int _varint(Uint8List b, List<int> pos) {
  var v = 0, shift = 0;
  while (true) {
    final x = b[pos[0]++];
    v |= (x & 0x7F) << shift;
    if (x & 0x80 == 0) return v;
    shift += 7;
    if (shift > 63) throw const FormatException('xz: Zahl zu lang');
  }
}

/// Entpackte Größe aus dem Index am Ende der .xz-Datei (ohne zu entpacken). null, wenn unbekannt.
int? xzUncompressedSize(File f) {
  final raf = f.openSync();
  try {
    final len = raf.lengthSync();
    var end = len;
    var total = 0;
    // Mehrere Streams hintereinander (selten) und Stream-Padding berücksichtigen
    while (end > 12) {
      raf.setPositionSync(end - 4);
      var pad = raf.readSync(4);
      while (end > 12 && pad.every((b) => b == 0)) {
        end -= 4;
        raf.setPositionSync(end - 4);
        pad = raf.readSync(4);
      }
      raf.setPositionSync(end - 12);
      final footer = raf.readSync(12);
      if (footer[10] != 0x59 || footer[11] != 0x5A) return null; // 'YZ'
      final backward = (ByteData.sublistView(footer).getUint32(4, Endian.little) + 1) * 4;
      final indexStart = end - 12 - backward;
      if (indexStart < 12) return null;
      raf.setPositionSync(indexStart);
      final idx = raf.readSync(backward);
      if (idx[0] != 0) return null;
      final pos = [1];
      final records = _varint(idx, pos);
      var unpaddedSum = 0;
      for (var i = 0; i < records; i++) {
        final unpadded = _varint(idx, pos);
        total += _varint(idx, pos);
        unpaddedSum += (unpadded + 3) & ~3;
      }
      end = indexStart - unpaddedSum - 12; // Stream-Header
      if (end <= 0) break;
    }
    return total;
  } catch (_) {
    return null;
  } finally {
    raf.closeSync();
  }
}

/// Entpackt [src] (.xz) nach [dst]. Die Arbeit läuft in einem Isolate, damit die Oberfläche flüssig bleibt.
Future<void> unxz(File src, File dst, {Progress? onProgress, CancelToken? cancel}) async {
  final total = xzUncompressedSize(src) ?? 0;
  final tmp = File('${dst.path}.part');
  if (tmp.existsSync()) tmp.deleteSync();
  final srcPath = src.path, tmpPath = tmp.path;
  final exit = ReceivePort();
  final errors = ReceivePort();
  final iso = await Isolate.spawn<List<String>>((p) {
    final input = InputFileStream(p[0]);
    final output = OutputFileStream(p[1]);
    try {
      final ok = XZDecoder().decodeStream(input, output, verify: true);
      if (!ok) throw const FormatException('xz-Daten beschädigt');
    } finally {
      output.closeSync();
      input.closeSync();
    }
  }, [srcPath, tmpPath], onExit: exit.sendPort, onError: errors.sendPort);
  cancel?.onCancel(() => iso.kill(priority: Isolate.immediate));
  Object? error;
  final errSub = errors.listen((e) => error ??= (e is List && e.isNotEmpty) ? e.first : e);
  final timer = Timer.periodic(const Duration(milliseconds: 300), (_) {
    if (tmp.existsSync()) onProgress?.call(tmp.lengthSync(), total);
  });
  await exit.first;
  timer.cancel();
  await errSub.cancel();
  errors.close();
  if (cancel?.cancelled == true) {
    if (tmp.existsSync()) tmp.deleteSync();
    throw const CancelledError();
  }
  if (error != null) {
    if (tmp.existsSync()) tmp.deleteSync();
    throw FormatException('Entpacken fehlgeschlagen: $error');
  }
  final got = tmp.lengthSync();
  if (total > 0 && got != total) throw FormatException('Entpacken unvollständig ($got von $total Bytes)');
  if (dst.existsSync()) dst.deleteSync();
  tmp.renameSync(dst.path);
  onProgress?.call(got, total > 0 ? total : got);
}
