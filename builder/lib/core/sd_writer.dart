// N8 Gateway Image-Builder – Image direkt auf die SD-Karte schreiben und prüfen.
//
// Schreiben auf ein Laufwerk braucht Administrator-Rechte. Die App selbst läuft ohne – nur ein kleines Hilfsskript
// bekommt sie, nach einer Abfrage des Systems:
//
//   Linux:   pkexec /bin/sh skript   (als root: direkt)          – Passwortabfrage von polkit
//   macOS:   osascript … with administrator privileges            – Passwortabfrage von macOS
//   Windows: PowerShell mit „Als Administrator ausführen“ (UAC)
//
// Linux/macOS: Das Skript hängt die Karte aus und schreibt mit dd. Die Daten fließen durch eine benannte Pipe (FIFO):
// die App liest das Image, zählt den Fortschritt und bildet nebenbei die SHA-256-Summe. Zum Prüfen liest dd die Karte
// zurück in eine zweite Pipe, die App vergleicht die Summe. So gibt es nur EINE Passwortabfrage.
// Windows: Das PowerShell-Skript schreibt und prüft selbst und meldet den Fortschritt über eine Statusdatei.
//
// Das Image wird auf ganze 512-Byte-Sektoren aufgefüllt (Rohgeräte verlangen das).
import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';

import 'drives.dart';
import 'net.dart';

enum WritePhase { prepare, write, verify, done }

class WriteProgress {
  const WriteProgress(this.phase, this.done, this.total);
  final WritePhase phase;
  final int done, total;
  double get fraction => total > 0 ? (done / total).clamp(0, 1).toDouble() : 0;
}

class WriteResult {
  const WriteResult({required this.bytes, required this.sha256, required this.verified});
  final int bytes;
  final String sha256;
  final bool verified;
}

class WriteError implements Exception {
  WriteError(this.message);
  final String message;
  @override
  String toString() => message;
}

int padTo512(int n) => (n + 511) ~/ 512 * 512;

/// Größte Blockgröße, die [size] genau teilt (für dd count=…, ohne GNU-Erweiterungen wie iflag=count_bytes)
int blockFor(int size) {
  for (final b in [4 << 20, 1 << 20, 256 << 10, 64 << 10, 4096, 512]) {
    if (size % b == 0) return b;
  }
  return 512;
}

String _sq(String s) => "'${s.replaceAll("'", "'\\''")}'";

/// Hilfsskript für Linux und macOS (läuft als root). Werte sind fest eingetragen – pkexec gibt keine Umgebung weiter.
String unixWriteScript({
  required String device,
  required String inFifo,
  required String outFifo,
  required String status,
  required String cancelFile,
  required int size,
  required bool verify,
  required bool mac,
}) {
  final raw = mac ? device.replaceFirst('/dev/disk', '/dev/rdisk') : device;
  final bs = blockFor(size);
  return '''#!/bin/sh
# N8 Gateway Image-Builder – Image auf die SD-Karte schreiben (läuft mit Administrator-Rechten, wird danach gelöscht)
DEV=${_sq(device)}
RAW=${_sq(raw)}
IN=${_sq(inFifo)}
OUT=${_sq(outFifo)}
ST=${_sq(status)}
CANCEL=${_sq(cancelFile)}
say() { echo "\$*" >> "\$ST"; }
fail() { say "error \$*"; exit 1; }
${mac ? '[ -e "\$RAW" ] || fail NODEV' : '[ -b "\$DEV" ] || fail NODEV'}
${mac ? '''# Startlaufwerk? (doppelte Sicherung – die App zeigt es gar nicht erst an)
BOOT=\$(diskutil info / 2>/dev/null | awk -F': *' '/Part of Whole/ {print \$2; exit}')
[ -n "\$BOOT" ] && [ "/dev/\$BOOT" = "\$DEV" ] && fail SYSTEM
diskutil unmountDisk force "\$DEV" >/dev/null 2>&1 || fail UNMOUNT''' : '''# Systemlaufwerk? (doppelte Sicherung – die App zeigt es gar nicht erst an)
lsblk -lnpo MOUNTPOINT "\$DEV" 2>/dev/null | grep -qE '^(/|/boot.*|/efi|/home|/usr|/var|/opt|\\[SWAP\\])\$' && fail SYSTEM
for p in \$(lsblk -lnpo NAME "\$DEV" | tail -n +2); do umount "\$p" 2>/dev/null; done
lsblk -lnpo MOUNTPOINT "\$DEV" 2>/dev/null | grep -q . && fail UNMOUNT'''}
say write
dd of="\$RAW" ibs=65536 obs=4194304 < "\$IN" 2> "\$ST.dd" || fail "WRITE \$(tail -n 1 "\$ST.dd")"
[ -f "\$CANCEL" ] && { say cancelled; exit 9; }
sync
${mac ? '' : 'blockdev --flushbufs "\$DEV" 2>/dev/null'}
${verify ? '''say verify
dd if="\$RAW" bs=$bs count=${size ~/ bs} 2> "\$ST.dd" > "\$OUT" || fail "READ \$(tail -n 1 "\$ST.dd")"
[ -f "\$CANCEL" ] && { say cancelled; exit 9; }''' : ''}
${mac ? 'diskutil eject "\$DEV" >/dev/null 2>&1' : 'blockdev --rereadpt "\$DEV" 2>/dev/null'}
say done
exit 0
''';
}

/// PowerShell-Hilfsskript für Windows (läuft als Administrator). Meldet „write N GESAMT“, „verify N GESAMT“,
/// „done SHA256“ bzw. „error CODE“ zeilenweise in [status].
String windowsWriteScript({
  required String image,
  required int disk,
  required String status,
  required String cancelFile,
  required int size,
  required bool verify,
}) {
  String q(String s) => "'${s.replaceAll("'", "''")}'";
  return '''# N8 Gateway Image-Builder – Image auf die SD-Karte schreiben (läuft als Administrator, wird danach gelöscht)
\$ErrorActionPreference = 'Stop'
\$img = ${q(image)}
\$num = $disk
\$st = ${q(status)}
\$cancel = ${q(cancelFile)}
\$total = [int64]$size
\$verify = \$${verify ? 'true' : 'false'}
function Say(\$s) { Add-Content -LiteralPath \$st -Value \$s -Encoding ASCII }
function ReadFull(\$s, \$b, \$want) { \$o = 0; while (\$o -lt \$want) { \$n = \$s.Read(\$b, \$o, \$want - \$o); if (\$n -le 0) { break }; \$o += \$n }; return \$o }
\$dev = \$null; \$fs = \$null
try {
  \$d = Get-Disk -Number \$num
  if (\$d.IsBoot -or \$d.IsSystem) { throw 'SYSTEM' }
  if (\$d.Size -lt \$total) { throw 'TOOSMALL' }
  if (\$d.IsReadOnly) { Set-Disk -Number \$num -IsReadOnly \$false }
  if (\$d.IsOffline) { Set-Disk -Number \$num -IsOffline \$false }
  Say 'prepare'
  # Partitionen und Laufwerksbuchstaben entfernen – auf eingehängte Bereiche lässt Windows nicht schreiben
  try { Clear-Disk -Number \$num -RemoveData -RemoveOEM -Confirm:\$false } catch { }
  Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices; using Microsoft.Win32.SafeHandles;
public static class N8Disk {
  [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
  public static extern SafeFileHandle CreateFile(string name, uint access, uint share, IntPtr sec, uint disp, uint flags, IntPtr tmpl);
}
"@
  # GENERIC_READ|GENERIC_WRITE, FILE_SHARE_READ|WRITE, OPEN_EXISTING, FILE_FLAG_WRITE_THROUGH
  \$h = [N8Disk]::CreateFile("\\\\.\\PhysicalDrive\$num", [uint32]3221225472, [uint32]3, [IntPtr]::Zero, [uint32]3, [uint32]2147483648, [IntPtr]::Zero)
  if (\$h.IsInvalid) { throw ('OPEN ' + [Runtime.InteropServices.Marshal]::GetLastWin32Error()) }
  \$dev = New-Object IO.FileStream(\$h, [IO.FileAccess]::ReadWrite, 4096)
  \$fs = [IO.File]::OpenRead(\$img)
  \$sha = [Security.Cryptography.SHA256]::Create()
  \$buf = New-Object byte[] 4194304
  # Der erste MiB (Partitionstabelle) kommt zuletzt – sonst hängt Windows die neuen Partitionen mitten im Schreiben ein
  \$head = New-Object byte[] 1048576
  \$hn = ReadFull \$fs \$head 1048576
  [void]\$sha.TransformBlock(\$head, 0, 1048576, \$null, 0)
  \$dev.Position = 0
  \$dev.Write((New-Object byte[] 1048576), 0, 1048576)
  \$done = [int64]1048576
  \$sw = [Diagnostics.Stopwatch]::StartNew()
  while (\$true) {
    \$n = ReadFull \$fs \$buf \$buf.Length
    if (\$n -le 0) { break }
    if (\$n % 512) { \$pad = 512 - (\$n % 512); [Array]::Clear(\$buf, \$n, \$pad); \$n += \$pad }
    [void]\$sha.TransformBlock(\$buf, 0, \$n, \$null, 0)
    \$dev.Write(\$buf, 0, \$n)
    \$done += \$n
    if (\$sw.ElapsedMilliseconds -gt 400) { \$sw.Restart(); Say "write \$done \$total"; if (Test-Path -LiteralPath \$cancel) { throw 'CANCEL' } }
  }
  \$dev.Position = 0
  \$dev.Write(\$head, 0, 1048576)
  \$dev.Flush()
  [void]\$sha.TransformFinalBlock((New-Object byte[] 0), 0, 0)
  \$want = -join (\$sha.Hash | ForEach-Object { \$_.ToString('x2') })
  Say "write \$total \$total"
  if (\$verify) {
    \$dev.Position = 0
    \$sha2 = [Security.Cryptography.SHA256]::Create()
    \$left = \$total; \$got = [int64]0
    while (\$left -gt 0) {
      \$n = [int][Math]::Min([int64]\$buf.Length, \$left)
      \$r = ReadFull \$dev \$buf \$n
      if (\$r -ne \$n) { throw 'READ' }
      [void]\$sha2.TransformBlock(\$buf, 0, \$n, \$null, 0)
      \$left -= \$n; \$got += \$n
      if (\$sw.ElapsedMilliseconds -gt 400) { \$sw.Restart(); Say "verify \$got \$total"; if (Test-Path -LiteralPath \$cancel) { throw 'CANCEL' } }
    }
    [void]\$sha2.TransformFinalBlock((New-Object byte[] 0), 0, 0)
    \$have = -join (\$sha2.Hash | ForEach-Object { \$_.ToString('x2') })
    if (\$have -ne \$want) { throw 'VERIFY' }
  }
  \$dev.Dispose(); \$dev = \$null
  try { Update-Disk -Number \$num } catch { }
  Say "done \$want"
  exit 0
} catch {
  Say ('error ' + \$_.Exception.Message)
  exit 1
} finally {
  if (\$fs) { \$fs.Dispose() }
  if (\$dev) { \$dev.Dispose() }
}
''';
}

/// Fehlercodes der Hilfsskripte → Text für Menschen
String explainWriteError(String code, {bool en = false}) {
  final c = code.trim();
  String t(String de, String e) => en ? e : de;
  if (c.startsWith('SYSTEM')) return t('Das ist ein Systemlaufwerk – Schreiben verweigert.', 'This is a system drive – writing refused.');
  if (c.startsWith('NODEV')) return t('Das Laufwerk ist nicht mehr da – Karte noch eingesteckt?', 'The drive is gone – is the card still inserted?');
  if (c.startsWith('UNMOUNT')) {
    return t('Die Karte ließ sich nicht aushängen – Fenster/Programme schließen, die darauf zugreifen.',
        'The card could not be unmounted – close windows/programs that use it.');
  }
  if (c.startsWith('TOOSMALL')) return t('Die Karte ist zu klein für das Image.', 'The card is too small for the image.');
  if (c.startsWith('VERIFY')) {
    return t('Prüfung fehlgeschlagen: Die Karte liefert andere Daten zurück, als geschrieben wurden – Karte defekt oder gefälscht?',
        'Verification failed: the card returns different data than was written – faulty or fake card?');
  }
  if (c.startsWith('CANCEL')) return t('abgebrochen', 'cancelled');
  if (c.startsWith('OPEN')) return t('Laufwerk ließ sich nicht öffnen ($c).', 'Could not open the drive ($c).');
  if (c.startsWith('WRITE')) return t('Schreiben fehlgeschlagen: ${c.substring(5).trim()}', 'Writing failed: ${c.substring(5).trim()}');
  if (c.startsWith('READ')) return t('Zurücklesen fehlgeschlagen: ${c.substring(4).trim()}', 'Reading back failed: ${c.substring(4).trim()}');
  return c;
}

/// Startet ein Hilfsskript mit Administrator-Rechten (in Tests ersetzbar).
typedef ElevatedRunner = Future<Process> Function(String script);

Future<bool> _isRoot() async {
  if (Platform.isWindows) return false;
  try {
    final r = await Process.run('id', ['-u']);
    return '${r.stdout}'.trim() == '0';
  } catch (_) {
    return false;
  }
}

Future<Process> defaultRunner(String script) async {
  if (Platform.isWindows) {
    String enc(String s) {
      final b = BytesBuilder();
      for (final u in s.codeUnits) {
        b.add([u & 0xff, u >> 8]);
      }
      return base64.encode(b.toBytes());
    }

    final inner = enc("& '${script.replaceAll("'", "''")}'");
    final outer = enc('\$p = Start-Process powershell -Verb RunAs -WindowStyle Hidden -Wait -PassThru '
        "-ArgumentList '-NoProfile -ExecutionPolicy Bypass -EncodedCommand $inner'; exit \$p.ExitCode");
    return Process.start('powershell', ['-NoProfile', '-NonInteractive', '-EncodedCommand', outer]);
  }
  if (await _isRoot()) return Process.start('/bin/sh', [script]);
  if (Platform.isMacOS) {
    return Process.start('osascript', [
      '-e',
      'do shell script "/bin/sh " & quoted form of "${script.replaceAll('"', r'\"')}" with administrator privileges '
          'with prompt "Der N8 Gateway Image-Builder möchte das Image auf die SD-Karte schreiben."',
    ]);
  }
  for (final p in ['/usr/bin/pkexec', '/bin/pkexec']) {
    if (File(p).existsSync()) return Process.start(p, ['/bin/sh', script]);
  }
  throw WriteError('pkexec fehlt – bitte „n8image write …“ mit sudo im Terminal starten oder policykit-1 (polkitd) installieren.');
}

class _HashSink implements Sink<Digest> {
  Digest? value;
  @override
  void add(Digest data) => value = data;
  @override
  void close() {}
}

class SdWriter {
  SdWriter({ElevatedRunner? runner, this.mac}) : runner = runner ?? defaultRunner;
  final ElevatedRunner runner;

  /// nur für Tests: macOS-Skript erzwingen
  final bool? mac;

  Future<WriteResult> write(File image, Drive drive,
      {bool verify = true, void Function(WriteProgress p)? onProgress, CancelToken? cancel}) async {
    if (!image.existsSync()) throw WriteError('Image fehlt: ${image.path}');
    if (drive.system) throw WriteError(explainWriteError('SYSTEM'));
    final size = image.lengthSync();
    final total = padTo512(size);
    if (total < 1 << 20) throw WriteError('Image zu klein (${formatBytes(size)}) – keine gültige Image-Datei?');
    if (drive.size > 0 && drive.size < total) throw WriteError('${explainWriteError('TOOSMALL')} (${formatBytes(total)} > ${drive.sizeText})');
    onProgress?.call(WriteProgress(WritePhase.prepare, 0, total));
    final tmp = Directory.systemTemp.createTempSync('n8-sd-');
    try {
      if (Platform.isWindows) return await _windows(image, drive, tmp, total, verify, onProgress, cancel);
      return await _unix(image, drive, tmp, size, total, verify, onProgress, cancel);
    } finally {
      try {
        tmp.deleteSync(recursive: true);
      } catch (_) {}
    }
  }

  Future<String> _lastStatus(File st) async {
    try {
      final l = (await st.readAsLines()).where((s) => s.trim().isNotEmpty).toList();
      return l.isEmpty ? '' : l.last.trim();
    } catch (_) {
      return '';
    }
  }

  /// Linux/macOS: Hilfsskript mit Administrator-Rechten, Daten über zwei FIFOs
  Future<WriteResult> _unix(File image, Drive drive, Directory tmp, int size, int total, bool verify,
      void Function(WriteProgress)? onProgress, CancelToken? cancel) async {
    final sep = Platform.pathSeparator;
    final inFifo = '${tmp.path}${sep}in', outFifo = '${tmp.path}${sep}out';
    final st = File('${tmp.path}${sep}status')..writeAsStringSync('');
    final cancelFile = File('${tmp.path}${sep}cancel');
    final mk = await Process.run('mkfifo', [inFifo, outFifo]);
    if (mk.exitCode != 0) throw WriteError('mkfifo: ${mk.stderr}'.trim());
    final script = File('${tmp.path}${sep}write.sh')
      ..writeAsStringSync(unixWriteScript(
          device: drive.device, inFifo: inFifo, outFifo: outFifo, status: st.path, cancelFile: cancelFile.path,
          size: total, verify: verify, mac: mac ?? Platform.isMacOS));
    final proc = await runner(script.path);
    final procOut = StringBuffer();
    proc.stdout.transform(utf8.decoder).listen(procOut.write);
    proc.stderr.transform(utf8.decoder).listen(procOut.write);
    int? exit;
    final exitF = proc.exitCode.then((c) => exit = c);
    void onCancel() => cancelFile.writeAsStringSync('1');
    cancel?.onCancel(onCancel);

    /// Wartet, bis das Skript [want] meldet – oder endet bzw. einen Fehler meldet
    Future<void> waitFor(String want) async {
      while (true) {
        final l = await _lastStatus(st);
        if (l == want || l == 'done') return;
        if (l.startsWith('error ')) throw WriteError(explainWriteError(l.substring(6)));
        if (exit != null) {
          final o = procOut.toString().trim();
          throw WriteError(exit == 126 || exit == 127 || o.contains('dismissed') || o.contains('-128') || o.contains('Not authorized')
              ? 'Keine Administrator-Rechte erhalten (Abfrage abgebrochen?)'
              : 'Hilfsprogramm beendet (Rückgabe $exit)${o.isEmpty ? '' : ': $o'}');
        }
        await Future<void>.delayed(const Duration(milliseconds: 150));
      }
    }

    try {
      await waitFor('write');
      // ---- Schreiben: Image → FIFO → dd → Karte, nebenbei SHA-256
      final hashOut = _HashSink();
      final hasher = sha256.startChunkedConversion(hashOut);
      final sink = File(inFifo).openWrite();
      var done = 0;
      var last = DateTime.now();
      try {
        await for (final chunk in image.openRead()) {
          if (cancel?.cancelled ?? false) break;
          hasher.add(chunk);
          sink.add(chunk);
          await sink.flush();
          done += chunk.length;
          if (DateTime.now().difference(last).inMilliseconds > 150) {
            last = DateTime.now();
            onProgress?.call(WriteProgress(WritePhase.write, done, total));
          }
        }
        if (!(cancel?.cancelled ?? false) && total > size) {
          final pad = Uint8List(total - size);
          hasher.add(pad);
          sink.add(pad);
          done += pad.length;
        }
      } finally {
        await sink.close();
      }
      if (cancel?.cancelled ?? false) {
        await exitF.timeout(const Duration(seconds: 30), onTimeout: () => -1);
        throw const CancelledError();
      }
      hasher.close();
      final want = hashOut.value.toString();
      onProgress?.call(WriteProgress(WritePhase.write, total, total));
      // ---- Prüfen: Karte → dd → FIFO → SHA-256
      if (verify) {
        await waitFor('verify');
        final back = _HashSink();
        final h2 = sha256.startChunkedConversion(back);
        var got = 0;
        last = DateTime.now();
        await for (final chunk in File(outFifo).openRead()) {
          h2.add(chunk);
          got += chunk.length;
          if (cancel?.cancelled ?? false) break;
          if (DateTime.now().difference(last).inMilliseconds > 150) {
            last = DateTime.now();
            onProgress?.call(WriteProgress(WritePhase.verify, got, total));
          }
        }
        if (cancel?.cancelled ?? false) throw const CancelledError();
        h2.close();
        await exitF;
        final l = await _lastStatus(st);
        if (l.startsWith('error ')) throw WriteError(explainWriteError(l.substring(6)));
        if (got != total || back.value.toString() != want) throw WriteError(explainWriteError('VERIFY'));
        onProgress?.call(WriteProgress(WritePhase.verify, total, total));
      }
      await exitF;
      final l = await _lastStatus(st);
      if (l.startsWith('error ')) throw WriteError(explainWriteError(l.substring(6)));
      if (l != 'done') throw WriteError('Hilfsprogramm unvollständig beendet (Rückgabe $exit, Status „$l“)');
      onProgress?.call(WriteProgress(WritePhase.done, total, total));
      return WriteResult(bytes: total, sha256: want, verified: verify);
    } finally {
      cancel?.offCancel(onCancel);
      if (exit == null) {
        // Skript hängt evtl. an einer FIFO – einmal öffnen und schließen, damit es weiterläuft und endet
        onCancel();
        try {
          await File(inFifo).openWrite().close().timeout(const Duration(seconds: 2));
        } catch (_) {}
        try {
          await File(outFifo).openRead().drain<void>().timeout(const Duration(seconds: 2));
        } catch (_) {}
        await exitF.timeout(const Duration(seconds: 5), onTimeout: () {
          proc.kill();
          return -1;
        });
      }
    }
  }

  /// Windows: PowerShell-Hilfsskript als Administrator, Fortschritt über die Statusdatei
  Future<WriteResult> _windows(File image, Drive drive, Directory tmp, int total, bool verify,
      void Function(WriteProgress)? onProgress, CancelToken? cancel) async {
    final n = drive.windowsNumber ?? (throw WriteError('Unbekanntes Laufwerk ${drive.device}'));
    final sep = Platform.pathSeparator;
    final st = File('${tmp.path}${sep}status.txt')..writeAsStringSync('');
    final cancelFile = File('${tmp.path}${sep}cancel');
    final script = File('${tmp.path}${sep}write.ps1');
    // UTF-8 mit BOM – sonst liest Windows PowerShell 5.1 die Datei als ANSI
    script.writeAsBytesSync([0xEF, 0xBB, 0xBF, ...utf8.encode(windowsWriteScript(
        image: image.absolute.path, disk: n, status: st.path, cancelFile: cancelFile.path, size: total, verify: verify))]);
    final proc = await runner(script.path);
    final procOut = StringBuffer();
    proc.stdout.transform(utf8.decoder).listen(procOut.write);
    proc.stderr.transform(utf8.decoder).listen(procOut.write);
    int? exit;
    final exitF = proc.exitCode.then((c) => exit = c);
    void onCancel() => cancelFile.writeAsStringSync('1');
    cancel?.onCancel(onCancel);
    try {
      while (exit == null) {
        await Future<void>.delayed(const Duration(milliseconds: 300));
        final l = await _lastStatus(st);
        final m = RegExp(r'^(write|verify) (\d+) (\d+)$').firstMatch(l);
        if (m != null) {
          onProgress?.call(WriteProgress(m.group(1) == 'write' ? WritePhase.write : WritePhase.verify, int.parse(m.group(2)!), int.parse(m.group(3)!)));
        }
      }
      await exitF;
      final l = await _lastStatus(st);
      if (l.startsWith('done ')) {
        onProgress?.call(WriteProgress(WritePhase.done, total, total));
        return WriteResult(bytes: total, sha256: l.substring(5).trim(), verified: verify);
      }
      if (cancel?.cancelled ?? false) throw const CancelledError();
      if (l.startsWith('error ')) throw WriteError(explainWriteError(l.substring(6)));
      final o = procOut.toString().trim();
      throw WriteError(l.isEmpty
          ? 'Keine Administrator-Rechte erhalten (Abfrage abgebrochen?)${o.isEmpty ? '' : ' – $o'}'
          : 'Hilfsprogramm beendet (Rückgabe $exit, Status „$l“)');
    } finally {
      cancel?.offCancel(onCancel);
    }
  }
}
