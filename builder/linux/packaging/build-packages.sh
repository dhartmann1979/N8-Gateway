#!/usr/bin/env bash
# N8 Gateway Image-Builder – Linux-Pakete bauen: DEB (Debian, Ubuntu, Mint), RPM (Fedora, openSUSE), Arch (pacman).
#   linux/packaging/build-packages.sh <bundle-ordner> <n8image-programm> <version> <ziel-ordner> [amd64|arm64]   (aus builder/)
# Ohne Architektur gilt die des Rechners (uname -m).
# Braucht nfpm (https://nfpm.goreleaser.com).
set -euo pipefail
cd "$(dirname "$0")/../.."
BUNDLE="$(realpath "${1:?Bundle-Ordner fehlt}")"; CLI="$(realpath "${2:?n8image fehlt}")"; V="${3:?Version fehlt}"; OUT="${4:?Ziel-Ordner fehlt}"
ARCH="${5:-$(case "$(uname -m)" in aarch64|arm64) echo arm64;; *) echo amd64;; esac)}"
case "$ARCH" in amd64|arm64) ;; *) echo "Architektur $ARCH nicht unterstützt (amd64, arm64)" >&2; exit 1;; esac
mkdir -p "$OUT"; OUT="$(realpath "$OUT")"
command -v nfpm >/dev/null || { echo "nfpm fehlt – siehe https://nfpm.goreleaser.com/install/" >&2; exit 1; }
test -x "$BUNDLE/N8-Gateway-Image-Builder" || { echo "$BUNDLE/N8-Gateway-Image-Builder fehlt" >&2; exit 1; }
find "$BUNDLE" -type d -exec chmod 755 {} +
find "$BUNDLE" -type f -exec chmod 644 {} +
chmod 755 "$BUNDLE/N8-Gateway-Image-Builder"; [ -f "$BUNDLE/menue-eintrag.sh" ] && chmod 755 "$BUNDLE/menue-eintrag.sh"
find "$BUNDLE/lib" -name '*.so*' -exec chmod 755 {} + 2>/dev/null || true
CFG="$(mktemp --suffix=.yaml)"; trap 'rm -f "$CFG"' EXIT
sed -e "s#\${N8_BUNDLE}#$BUNDLE#g" -e "s#\${N8_CLI}#$CLI#g" -e "s#\${N8_VERSION}#$V#g" -e "s#\${N8_ARCH}#$ARCH#g" linux/packaging/nfpm.yaml > "$CFG"
for p in deb rpm archlinux; do nfpm package -f "$CFG" -p "$p" -t "$OUT/"; done
ls -l "$OUT"
