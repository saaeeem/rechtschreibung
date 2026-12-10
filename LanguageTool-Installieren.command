#!/bin/bash
# Installiert LanguageTool lokal auf dem Mac (Java 17 + LanguageTool-Server), ohne Administratorrechte.
# Ab v2.1.3 installiert normalerweise der Einrichtungsassistent der Anwendung (Menueleiste "R" ->
# "Komponenten verwalten ..."). Dieses Skript ist der Weg von Hand, mit demselben Ergebnis:
#   bash LanguageTool-Installieren.command
# Alles landet in ~/Library/Application Support/saaeeem-rechtschreibung/LanguageTool
# (Entfernen: diesen Ordner loeschen). Java wird nur dort abgelegt, nicht systemweit installiert.
set -euo pipefail
LT_DIR="$HOME/Library/Application Support/saaeeem-rechtschreibung/LanguageTool"
mkdir -p "$LT_DIR"

pause() { [ -n "${RS_NOPAUSE:-}" ] || read -r -p "Enter zum Schliessen " _ </dev/tty || true; }
fail() { echo "FEHLER: $*"; pause; exit 1; }
trap 'fail "Abbruch in Zeile $LINENO"' ERR

# 1. Java 17+ (LanguageTool laeuft nicht mit aelteren Versionen)
JAVA=""
if JH=$(/usr/libexec/java_home -v 17+ 2>/dev/null) && [ -x "$JH/bin/java" ]; then
    JAVA="$JH/bin/java"
fi
if [ -z "$JAVA" ]; then
    JAVA=$(find "$LT_DIR/jre" -path "*/Contents/Home/bin/java" 2>/dev/null | head -n 1 || true)
fi
if [ -z "$JAVA" ]; then
    case "$(uname -m)" in arm64) ARCH=aarch64 ;; *) ARCH=x64 ;; esac
    echo "Lade Java 17 (Eclipse Temurin JRE, $ARCH) ..."
    TMP=$(mktemp -d)
    curl -fL --progress-bar -o "$TMP/jre.tar.gz" \
        "https://api.adoptium.net/v3/binary/latest/17/ga/mac/$ARCH/jre/hotspot/normal/eclipse"
    mkdir -p "$LT_DIR/jre"
    tar -xzf "$TMP/jre.tar.gz" -C "$LT_DIR/jre"
    rm -rf "$TMP"
    JAVA=$(find "$LT_DIR/jre" -path "*/Contents/Home/bin/java" | head -n 1)
fi
[ -x "$JAVA" ] || fail "Java 17 konnte nicht installiert werden."
echo "Java: $JAVA"

# 2. LanguageTool
if ! find "$LT_DIR" -name languagetool-server.jar 2>/dev/null | grep -q .; then
    echo "Lade LanguageTool herunter (ca. 240 MB, das dauert etwas) ..."
    TMP=$(mktemp -d)
    curl -fL --progress-bar -o "$TMP/lt.zip" "https://languagetool.org/download/LanguageTool-stable.zip"
    echo "Entpacke ..."
    unzip -q "$TMP/lt.zip" -d "$LT_DIR"
    rm -rf "$TMP"
fi
printf '%s\n' "$JAVA" > "$LT_DIR/java.txt"
echo "LanguageTool installiert: $LT_DIR"
echo "Fertig. Die LanguageTool-Tastenkombination ist nach dem ersten Start des Servers (ca. 10-30 s) bereit."
trap - ERR
pause
