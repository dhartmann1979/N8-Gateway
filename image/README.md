# image/ – Bausteine für das fertige SD-Karten-Image

| Datei | Zweck |
|---|---|
| `boards.json` | Board-Katalog: welches offizielle DietPi-Image, ggf. Armbian-U-Boot, Overlays, Device Tree, Pinbelegung, Vorbelegungen (z. B. VoltNode) und die Vorlage für `dietpi.txt` |
| `firstboot/Automation_Custom_Script.sh` | Ersteinrichtung beim ersten Start: Repo klonen, `install.sh --auto`, ggf. Neustart. Der Block `# >>> N8-CONFIG` wird vom Image-Builder ersetzt |
| `ci-verify.sh` | Prüft im CI ein gebautes Image (fsck, Konfiguration, Device Tree, Overlays, Bootloader) |

Große Dateien (Images, Bootloader) liegen **nicht** im Repo – der Image-Builder lädt sie beim Bauen von
`dietpi.com` und `apt.armbian.com` und prüft die SHA-256-Summen.

`install.sh --auto` (bzw. `N8G_AUTO=1`) beantwortet alle Fragen mit der Vorgabe. Zusätzlich gelesen werden
`N8G_TITLE`, `N8G_PORT` und `N8G_PRESET` (`voltnode`). Einen nötigen Neustart fordert der Installer im Auto-Modus
über `/var/lib/n8gateway/reboot.request` an.

Nach Änderungen an `boards.json` oder dem Skript: `cd builder && dart run tool/embed.dart`.
Anleitung: [docs/IMAGE.md](../docs/IMAGE.md).
