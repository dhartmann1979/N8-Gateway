// N8 Gateway Image-Builder – Downloads (mit Fortsetzen, Fortschritt, Abbruch) und kleine Textabrufe.
import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';

class CancelToken {
  bool _cancelled = false;
  final _listeners = <void Function()>[];
  bool get cancelled => _cancelled;
  void cancel() {
    _cancelled = true;
    for (final l in _listeners) {
      l();
    }
  }

  void onCancel(void Function() f) => _listeners.add(f);
  void offCancel(void Function() f) => _listeners.remove(f);
  void check() {
    if (_cancelled) throw const CancelledError();
  }
}

class CancelledError implements Exception {
  const CancelledError();
  @override
  String toString() => 'abgebrochen';
}

class NetError implements Exception {
  NetError(this.message);
  final String message;
  @override
  String toString() => message;
}

typedef Progress = void Function(int done, int total);

HttpClient _client() {
  final c = HttpClient()
    ..connectionTimeout = const Duration(seconds: 20)
    ..idleTimeout = const Duration(seconds: 30)
    ..userAgent = 'N8-Image-Builder';
  c.findProxy = HttpClient.findProxyFromEnvironment;
  return c;
}

Future<List<int>> fetchBytes(Uri url, {Duration timeout = const Duration(seconds: 60)}) async {
  final c = _client();
  try {
    final req = await c.getUrl(url).timeout(timeout);
    final res = await req.close().timeout(timeout);
    if (res.statusCode != 200) {
      await res.drain<void>();
      throw NetError('$url: HTTP ${res.statusCode}');
    }
    final b = BytesBuilder(copy: false);
    await for (final chunk in res.timeout(timeout)) {
      b.add(chunk);
    }
    return b.takeBytes();
  } on SocketException catch (e) {
    throw NetError('$url nicht erreichbar (${e.message})');
  } on TimeoutException {
    throw NetError('$url: Zeitüberschreitung');
  } finally {
    c.close(force: true);
  }
}

Future<String> fetchText(Uri url) async => utf8.decode(await fetchBytes(url), allowMalformed: true);

/// Lädt [url] nach [target]. Ist eine Teildatei `<target>.part` da, wird sie fortgesetzt.
/// Ist [target] schon vollständig (gleiche Größe wie auf dem Server), wird nichts geladen.
Future<File> download(Uri url, File target, {Progress? onProgress, CancelToken? cancel}) async {
  final part = File('${target.path}.part');
  final c = _client();
  cancel?.onCancel(() => c.close(force: true));
  try {
    // Größe erfragen
    int? total;
    try {
      final head = await (await c.headUrl(url)).close();
      await head.drain<void>();
      if (head.statusCode == 200 && head.contentLength > 0) total = head.contentLength;
    } catch (_) {/* manche Server kennen HEAD nicht – dann eben ohne */}
    if (total != null && target.existsSync() && target.lengthSync() == total) {
      onProgress?.call(total, total);
      return target;
    }
    for (var attempt = 1;; attempt++) {
      cancel?.check();
      var have = part.existsSync() ? part.lengthSync() : 0;
      if (total != null && have > total) {
        part.deleteSync();
        have = 0;
      }
      try {
        final req = await c.getUrl(url);
        if (have > 0) req.headers.set(HttpHeaders.rangeHeader, 'bytes=$have-');
        final res = await req.close();
        if (res.statusCode == 416 && total != null && have == total) {
          await res.drain<void>();
        } else {
          if (res.statusCode != 200 && res.statusCode != 206) {
            await res.drain<void>();
            throw NetError('Download fehlgeschlagen: HTTP ${res.statusCode} ($url)');
          }
          if (res.statusCode == 200) have = 0; // Server setzt nicht fort → neu
          total ??= res.contentLength > 0 ? res.contentLength + have : null;
          final sink = part.openWrite(mode: have > 0 ? FileMode.append : FileMode.write);
          var done = have;
          var last = DateTime.now();
          try {
            await for (final chunk in res.timeout(const Duration(seconds: 60))) {
              cancel?.check();
              sink.add(chunk);
              done += chunk.length;
              if (DateTime.now().difference(last).inMilliseconds > 150) {
                last = DateTime.now();
                onProgress?.call(done, total ?? 0);
              }
            }
          } finally {
            await sink.close();
          }
        }
        final len = part.lengthSync();
        if (total != null && len != total) throw NetError('Download unvollständig ($len von $total Bytes)');
        onProgress?.call(len, total ?? len);
        if (target.existsSync()) target.deleteSync();
        part.renameSync(target.path);
        return target;
      } on CancelledError {
        rethrow;
      } catch (e) {
        if (cancel?.cancelled == true) throw const CancelledError();
        if (attempt >= 5 || e is NetError && e.message.contains('HTTP 4')) rethrow;
        await Future<void>.delayed(Duration(seconds: 3 * attempt));
      }
    }
  } finally {
    c.close(force: true);
  }
}

/// SHA-256 einer Datei (mit Fortschritt)
Future<String> sha256File(File f, {Progress? onProgress, CancelToken? cancel}) async {
  final total = f.lengthSync();
  var done = 0;
  final out = _DigestSink();
  final input = sha256.startChunkedConversion(out);
  var last = DateTime.now();
  await for (final chunk in f.openRead()) {
    cancel?.check();
    input.add(chunk);
    done += chunk.length;
    if (DateTime.now().difference(last).inMilliseconds > 150) {
      last = DateTime.now();
      onProgress?.call(done, total);
    }
  }
  input.close();
  onProgress?.call(total, total);
  return out.value.toString();
}

class _DigestSink implements Sink<Digest> {
  late Digest value;
  @override
  void add(Digest data) => value = data;
  @override
  void close() {}
}
