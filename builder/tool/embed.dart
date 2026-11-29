// Schreibt lib/core/embedded.dart aus ../image/boards.json und ../image/firstboot/Automation_Custom_Script.sh.
// Aufruf (im Ordner builder):  dart run tool/embed.dart
// Der Test test/embedded_test.dart schlägt fehl, wenn die eingebetteten Dateien veraltet sind.
import 'dart:convert';
import 'dart:io';

String render(String boards, String script) {
  String b64(String s) {
    final enc = base64.encode(utf8.encode(s));
    final lines = <String>[];
    for (var i = 0; i < enc.length; i += 100) {
      lines.add("    '${enc.substring(i, i + 100 > enc.length ? enc.length : i + 100)}'");
    }
    return lines.join('\n');
  }

  return '''// ERZEUGT von tool/embed.dart – nicht von Hand ändern.
// Quelle: image/boards.json und image/firstboot/Automation_Custom_Script.sh im Repo.
import 'dart:convert';

String _d(String s) => utf8.decode(base64.decode(s));

/// image/boards.json
final String embeddedBoardsJson = _d(
${b64(boards)});

/// image/firstboot/Automation_Custom_Script.sh
final String embeddedFirstbootScript = _d(
${b64(script)});
''';
}

void main() {
  final root = File.fromUri(Platform.script).parent.parent.parent.path;
  final boards = File('$root/image/boards.json').readAsStringSync();
  final script = File('$root/image/firstboot/Automation_Custom_Script.sh').readAsStringSync();
  File('${File.fromUri(Platform.script).parent.parent.path}/lib/core/embedded.dart').writeAsStringSync(render(boards, script));
  stdout.writeln('lib/core/embedded.dart aktualisiert');
}
