#!/bin/bash
# Installiert Rechtschreibung auf dem Mac (Apple Silicon), ohne Administratorrechte. Gegenstueck zu Einrichten.ps1.
# Quelle: Release von https://github.com/saaeeem/rechtschreibung
# Lokal:  ~/Applications/Rechtschreibung.app
#
# Ab v2.1.3 laedt dieses Skript nur noch die Anwendung (update.json, SHA-256-Pruefung) und startet sie mit
# --setup. Im Fenster waehlt man aus, was eingerichtet wird: Claude Code CLI, LanguageTool (Java 17),
# Autostart, Sprachen. Die Anwendung prueft danach bei jedem Start, ob es ein neueres Release gibt.
#
# Installation (Terminal):
#   curl -fsSL https://github.com/saaeeem/rechtschreibung/releases/latest/download/Einrichten.sh | bash
# Eine bestimmte Version (z. B. Vorabversion zum Testen):
#   curl -fsSL https://github.com/saaeeem/rechtschreibung/releases/download/v2.1.3/Einrichten.sh | bash -s v2.1.3
# Claude im Assistenten nicht vorauswaehlen:  ... | RS_NO_CLAUDE=1 bash
#
# Mit curl geladene Dateien bekommen kein Quarantaene-Merkmal: Gatekeeper fragt bei diesem Weg nicht nach.
# Nutzung auf eigene Gefahr, ohne Gewaehr (siehe LICENSE im Repository).
set -euo pipefail
REPO="https://github.com/saaeeem/rechtschreibung"
TAG="${1:-}"
if [ -n "$TAG" ]; then BASE="$REPO/releases/download/$TAG/"; else BASE="$REPO/releases/latest/download/"; fi
APP="$HOME/Applications/Rechtschreibung.app"

[ "$(uname -s)" = "Darwin" ] || { echo "Nur fuer macOS."; exit 1; }
[ "$(uname -m)" = "arm64" ] || { echo "Diese Version laeuft nur auf Macs mit Apple-Chip (M1 oder neuer)."; exit 1; }

# 1. Laufende Version beenden
pkill -f "Rechtschreibung.app/Contents/MacOS/Rechtschreibung" 2>/dev/null || true

# 2. update.json (Manifest des Releases) nennt Datei und Pruefsumme
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
curl -fsSL -o "$TMP/update.json" "${BASE}update.json"
VERSION=$(plutil -extract version raw -o - "$TMP/update.json")
FILE=$(plutil -extract assets.macos.file raw -o - "$TMP/update.json")
SHA=$(plutil -extract assets.macos.sha256 raw -o - "$TMP/update.json")
echo "Lade $FILE ($VERSION) ..."
curl -fL --progress-bar -o "$TMP/$FILE" "$REPO/releases/download/$VERSION/$FILE"
GOT=$(shasum -a 256 "$TMP/$FILE" | cut -d ' ' -f 1)
[ "$GOT" = "$SHA" ] || { echo "Download beschaedigt (Pruefsumme stimmt nicht)."; exit 1; }

# 3. Installieren nach ~/Applications
mkdir -p "$TMP/x" "$HOME/Applications"
ditto -x -k "$TMP/$FILE" "$TMP/x"
rm -rf "$APP"
mv "$TMP/x/Rechtschreibung.app" "$APP"
xattr -dr com.apple.quarantine "$APP" 2>/dev/null || true
echo "Installiert: $APP"

# 4. Starten mit dem Einrichtungsassistenten. «open» gibt Umgebungsvariablen nur mit --env weiter (macOS 13+).
if [ -n "${RS_NO_CLAUDE:-}" ]; then
    open --env RS_NO_CLAUDE=1 -a "$APP" --args --setup
else
    open -a "$APP" --args --setup
fi
echo "Fertig. Bitte im Fenster «Einrichten» auswaehlen, was installiert werden soll. Danach die Berechtigung"
echo "«Bedienungshilfen» erteilen (Systemeinstellungen -> Datenschutz & Sicherheit -> Bedienungshilfen)."
