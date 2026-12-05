#!/bin/bash
# Installiert Rechtschreibung auf dem Mac (Apple Silicon), ohne Administratorrechte. Gegenstueck zu Einrichten.ps1.
# Quelle: Release von https://github.com/saaeeem/rechtschreibung
# Lokal:  ~/Applications/Rechtschreibung.app
# Die Anwendung richtet den Autostart (LaunchAgent) beim ersten Start selbst ein und prueft bei jedem
# Start, ob es ein neueres Release gibt.
#
# Installation (Terminal):
#   curl -fsSL https://github.com/saaeeem/rechtschreibung/releases/latest/download/Einrichten.sh | bash
# Eine bestimmte Version (z. B. Vorabversion zum Testen):
#   curl -fsSL https://github.com/saaeeem/rechtschreibung/releases/download/v2.1/Einrichten.sh | bash -s v2.1
# Ohne Claude (nur LanguageTool):  ... | RS_NO_CLAUDE=1 bash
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

ask() {   # ask "Frage" -> 0 bei Ja (liest von der Tastatur, auch wenn das Skript per Pipe kommt)
    local a=""
    read -r -p "$1 [j/n] " a </dev/tty || true
    [[ "$a" =~ ^[jJyY] ]]
}

# 1. Claude Code CLI (fuer die Claude-Korrektur, braucht ein eigenes Claude-Abo)
CLAUDE="$HOME/.local/bin/claude"
if [ -z "${RS_NO_CLAUDE:-}" ]; then
    if [ ! -x "$CLAUDE" ] && ! command -v claude >/dev/null 2>&1; then
        if ask "Claude Code CLI installieren (fuer die Claude-Korrektur, Claude-Abo noetig)?"; then
            curl -fsSL https://claude.ai/install.sh | bash
        fi
    else
        echo "Claude Code vorhanden."
    fi
    [ -x "$CLAUDE" ] || CLAUDE=$(command -v claude || true)
    if [ -n "$CLAUDE" ] && [ -x "$CLAUDE" ]; then
        if ! "$CLAUDE" auth status 2>/dev/null | grep -q '"loggedIn": *true'; then
            if ask "Jetzt im Browser mit dem eigenen Claude-Konto anmelden?"; then
                "$CLAUDE" auth login </dev/tty
            fi
        fi
    fi
fi

# 2. Laufende Version beenden
pkill -f "Rechtschreibung.app/Contents/MacOS/Rechtschreibung" 2>/dev/null || true

# 3. update.json (Manifest des Releases) nennt Datei und Pruefsumme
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

# 4. Installieren nach ~/Applications
mkdir -p "$TMP/x" "$HOME/Applications"
ditto -x -k "$TMP/$FILE" "$TMP/x"
rm -rf "$APP"
mv "$TMP/x/Rechtschreibung.app" "$APP"
xattr -dr com.apple.quarantine "$APP" 2>/dev/null || true
echo "Installiert: $APP"

# 5. Starten mit Einstellungsfenster (richtet den Autostart ein und fragt nach der Berechtigung)
open -a "$APP" --args --settings
echo "Fertig. Bitte im Fenster die Tastenkombinationen waehlen und danach die Berechtigung"
echo "«Bedienungshilfen» erteilen (Systemeinstellungen -> Datenschutz & Sicherheit -> Bedienungshilfen)."
