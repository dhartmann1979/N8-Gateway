# N8 Image-Builder

Desktop-App (Windows, macOS, Linux) und Kommandozeilen-Werkzeug `n8image`, die ein fertiges DietPi-Image für das
N8 Gateway bauen. Anleitung für Anwender: **[docs/IMAGE.md](../docs/IMAGE.md)**.

```bash
flutter pub get
flutter test                        # braucht dosfstools, mtools, xz-utils (Linux)
flutter run -d linux                # bzw. windows / macos
dart compile exe bin/n8image.dart -o n8image
dart run tool/embed.dart            # nach Änderungen in ../image/
python3 tool/make_board_svgs.py     # Platinenbilder neu zeichnen
```

| Ordner | Inhalt |
|---|---|
| `lib/core/` | Kern ohne Oberfläche: Partitionen, FAT12/16/32, DietPi-Konfiguration, Downloads, xz, .deb, Ablauf |
| `lib/ui/` | Oberfläche im N8schicht-Design (7 Schritte, DE/EN) |
| `bin/n8image.dart` | Kommandozeile |
| `assets/` | Logos (aus dem N8-Logo-Set), Schriften (Inter, Exo 2, JetBrains Mono – OFL), Platinenbilder |

Für Screenshots: `N8_PAGE=0…6 N8_LANG=de|en N8_DEMO=1 N8_DONE=1 N8_BOARD=rpi N8_WINDOW_HEIGHT=1400` (Linux).
