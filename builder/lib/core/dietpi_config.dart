// N8 Gateway Image-Builder – Textdateien von DietPi anpassen (dietpi.txt, dietpi-wifi.txt, dietpiEnv.txt,
// config.txt, cmdline.txt) und das Ersteinrichtungs-Skript erzeugen. Reine Textfunktionen, gut testbar.

/// Setzt `KEY=wert`-Zeilen. Vorhandene aktive Zeile wird ersetzt, sonst die erste auskommentierte
/// Beispielzeile `#KEY=…`, sonst wird angehängt. Kommentare und Reihenfolge bleiben erhalten.
String setKeyValues(String text, Map<String, String> values) {
  final nl = text.contains('\r\n') ? '\r\n' : '\n';
  final lines = text.split(RegExp(r'\r?\n'));
  final trailingNewline = lines.isNotEmpty && lines.last.isEmpty;
  if (trailingNewline) lines.removeLast();
  for (final e in values.entries) {
    final k = RegExp.escape(e.key);
    final active = RegExp('^$k=');
    final commented = RegExp('^#$k=');
    final line = '${e.key}=${e.value}';
    var idx = lines.indexWhere(active.hasMatch);
    if (idx >= 0) {
      lines[idx] = line;
      // doppelte aktive Zeilen entfernen, damit nicht eine spätere gewinnt
      for (var i = lines.length - 1; i > idx; i--) {
        if (active.hasMatch(lines[i])) lines.removeAt(i);
      }
      continue;
    }
    idx = lines.indexWhere(commented.hasMatch);
    if (idx >= 0) {
      lines.insert(idx + 1, line);
    } else {
      lines.add(line);
    }
  }
  return lines.join(nl) + (trailingNewline ? nl : '');
}

/// Liest `KEY=wert` (erste aktive Zeile)
String? getKeyValue(String text, String key) {
  for (final l in text.split(RegExp(r'\r?\n'))) {
    if (l.startsWith('$key=')) return l.substring(key.length + 1);
  }
  return null;
}

/// Für Werte in einfachen Anführungszeichen (dietpi-wifi.txt wird von bash eingelesen)
String shellSingleQuote(String s) => "'${s.replaceAll("'", r"'\''")}'";

/// WLAN-Eintrag 0 in dietpi-wifi.txt setzen
String setWifi(String text, {required String ssid, required String key}) {
  final lines = text.split('\n');
  void put(String name, String value) {
    final re = RegExp('^${RegExp.escape(name)}\\[0\\]=');
    final v = '$name[0]=${shellSingleQuote(value)}';
    final i = lines.indexWhere(re.hasMatch);
    if (i >= 0) {
      lines[i] = v;
    } else {
      final end = lines.isNotEmpty && lines.last.isEmpty;
      if (end) lines.removeLast();
      lines.add(v);
      if (end) lines.add('');
    }
  }

  put('aWIFI_SSID', ssid);
  put('aWIFI_KEY', key);
  put('aWIFI_KEYMGR', key.isEmpty ? 'NONE' : 'WPA-PSK');
  return lines.join('\n');
}

/// dietpiEnv.txt (U-Boot, Allwinner/Rockchip): Overlays ergänzen, Parameter setzen, Konsole anpassen
String patchDietpiEnv(String text,
    {String? overlayPrefix,
    List<String> overlays = const [],
    Map<String, String> params = const {},
    List<String> removeConsoles = const []}) {
  final values = <String, String>{...params};
  if (overlayPrefix != null && overlayPrefix.isNotEmpty) {
    final cur = (getKeyValue(text, 'overlay_prefix') ?? '').split(RegExp(r'\s+')).where((s) => s.isNotEmpty).toList();
    if (!cur.contains(overlayPrefix)) cur.add(overlayPrefix);
    values['overlay_prefix'] = cur.join(' ');
  }
  if (overlays.isNotEmpty) {
    final cur = (getKeyValue(text, 'overlays') ?? '').split(RegExp(r'\s+')).where((s) => s.isNotEmpty).toList();
    for (final o in overlays) {
      if (!cur.contains(o)) cur.add(o);
    }
    values['overlays'] = cur.join(' ');
  }
  if (removeConsoles.isNotEmpty) {
    final ca = getKeyValue(text, 'consoleargs');
    if (ca != null) {
      final parts = ca.split(RegExp(r'\s+')).where((p) {
        if (!p.startsWith('console=')) return p.isNotEmpty;
        final dev = p.substring(8).split(',').first;
        return !removeConsoles.contains(dev);
      }).toList();
      if (!parts.any((p) => p.startsWith('console='))) parts.add('console=tty1');
      values['consoleargs'] = parts.join(' ');
    }
  }
  return setKeyValues(text, values);
}

/// config.txt (Raspberry Pi): Zeilen setzen, ohne Abschnitte wie [pi4] zu zerstören –
/// unsere Zeilen kommen in einen eigenen [all]-Block am Ende.
String patchRpiConfig(String text, List<String> lines) {
  const begin = '# >>> N8 Gateway (Image-Builder)';
  const end = '# <<< N8 Gateway';
  var t = text;
  final b = t.indexOf(begin);
  if (b >= 0) {
    final e = t.indexOf(end, b);
    t = t.substring(0, b) + (e >= 0 ? t.substring(e + end.length).replaceFirst(RegExp(r'^\r?\n'), '') : '');
  }
  if (t.isNotEmpty && !t.endsWith('\n')) t += '\n';
  final todo = <String>[];
  for (final l in lines) {
    final key = l.split('=').first;
    // schon gleich gesetzt (außerhalb von Abschnitten)? dann nicht doppelt schreiben
    final exists = RegExp('^${RegExp.escape(l)}\$', multiLine: true).hasMatch(t);
    if (!exists || key.startsWith('dtoverlay')) todo.add(l);
  }
  if (todo.isEmpty) return t;
  return '$t$begin\n[all]\n${todo.join('\n')}\n$end\n';
}

/// cmdline.txt (Raspberry Pi): serielle Konsolen entfernen (dort hängt das SA818)
String patchRpiCmdline(String text, {List<String> removeConsoles = const ['serial0', 'ttyAMA0', 'ttyS0']}) {
  final line = text.split('\n').firstWhere((l) => l.trim().isNotEmpty, orElse: () => '');
  final parts = line.trim().split(RegExp(r'\s+')).where((p) {
    if (!p.startsWith('console=')) return p.isNotEmpty;
    return !removeConsoles.contains(p.substring(8).split(',').first);
  }).toList();
  return '${parts.join(' ')}\n';
}

/// Ersetzt den Konfigurationsblock im Ersteinrichtungs-Skript (zwischen den Markierungen)
String renderFirstbootScript(String template, Map<String, String> config) {
  const begin = '# >>> N8-CONFIG';
  const end = '# <<< N8-CONFIG';
  final b = template.indexOf(begin);
  final e = template.indexOf(end);
  if (b < 0 || e < b) throw StateError('Vorlage ohne N8-CONFIG-Block');
  final block = StringBuffer('$begin (vom N8 Gateway Image-Builder geschrieben)\n');
  for (final kv in config.entries) {
    if (!RegExp(r'^N8G_[A-Z0-9_]+$').hasMatch(kv.key)) throw ArgumentError('ungültiger Schlüssel ${kv.key}');
    block.writeln('${kv.key}=${shellSingleQuote(kv.value)}');
  }
  return template.substring(0, b) + block.toString() + template.substring(e);
}
