// Eingabefelder, die ihren Wert im AppState halten (ohne den Cursor beim Neuzeichnen zu verlieren).
import 'package:material_ui/material_ui.dart';

import '../state.dart';

class Field extends StatefulWidget {
  const Field({super.key, required this.label, required this.value, required this.onChanged, this.helper, this.secret = false, this.hint, this.width, this.mono = false});
  final String label;
  final String value;
  final ValueChanged<String> onChanged;
  final String? helper, hint;
  final bool secret, mono;
  final double? width;
  @override
  State<Field> createState() => _FieldState();
}

class _FieldState extends State<Field> {
  late final c = TextEditingController(text: widget.value);
  bool show = false;

  @override
  void didUpdateWidget(covariant Field old) {
    super.didUpdateWidget(old);
    if (widget.value != c.text) c.text = widget.value;
  }

  @override
  void dispose() {
    c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    AppScope.watch(context);
    final f = TextField(
      controller: c,
      obscureText: widget.secret && !show,
      onChanged: (v) => app.update(() => widget.onChanged(v)),
      style: widget.mono ? const TextStyle(fontFamily: 'JetBrainsMono') : null,
      decoration: InputDecoration(
        labelText: widget.label,
        helperText: widget.helper,
        helperMaxLines: 3,
        hintText: widget.hint,
        suffixIcon: widget.secret
            ? IconButton(icon: Icon(show ? Icons.visibility_off : Icons.visibility), onPressed: () => setState(() => show = !show))
            : null,
      ),
    );
    return widget.width != null ? SizedBox(width: widget.width, child: f) : f;
  }
}

class Choice<T> extends StatelessWidget {
  const Choice({super.key, required this.label, required this.value, required this.items, required this.onChanged, this.width = 300, this.helper});
  final String label;
  final T value;
  final Map<T, String> items;
  final ValueChanged<T> onChanged;
  final double width;
  final String? helper;
  @override
  Widget build(BuildContext context) => SizedBox(
        width: width,
        child: DropdownButtonFormField<T>(
          initialValue: items.containsKey(value) ? value : null,
          isExpanded: true,
          decoration: InputDecoration(labelText: label, helperText: helper, helperMaxLines: 2),
          items: [for (final e in items.entries) DropdownMenuItem(value: e.key, child: Text(e.value, overflow: TextOverflow.ellipsis))],
          onChanged: (v) => app.update(() => onChanged(v as T)),
        ),
      );
}
