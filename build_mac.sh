#!/bin/bash
# Baut dist/Rechtschreibung.app und dist/Rechtschreibung-macos.zip (Apple Silicon, arm64).
# Wird von GitHub Actions (macos-Runner) verwendet. Lokal auf einem Mac:  ./build_mac.sh
# Ohne Apple-Zertifikat: nur Ad-hoc-Signatur (Gatekeeper warnt beim Oeffnen eines Downloads, siehe README).
set -euo pipefail
cd "$(dirname "$0")"
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python
VERSION=$(sed -n 's/^APP_VERSION = "v\(.*\)"/\1/p' src/rechtschreibung/__init__.py)

"$PY" -m PyInstaller --noconfirm --clean --windowed --onedir --name Rechtschreibung \
    --osx-bundle-identifier ch.saaeeem.rechtschreibung --target-arch arm64 \
    --paths src \
    --add-data "LanguageTool-Installieren.command:." \
    --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets \
    --exclude-module PySide6.QtPdf --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtQuick \
    --exclude-module PySide6.QtQml --exclude-module PySide6.QtMultimedia \
    src/run.py

APP=dist/Rechtschreibung.app
PLIST="$APP/Contents/Info.plist"
# Nur Symbol in der Menueleiste, kein Dock-Symbol; Version fuer den Finder
plutil -replace LSUIElement -bool true "$PLIST"
plutil -replace CFBundleShortVersionString -string "$VERSION" "$PLIST"
plutil -replace CFBundleVersion -string "$VERSION" "$PLIST"
plutil -replace NSHumanReadableCopyright -string "MIT License, github.com/saaeeem/rechtschreibung" "$PLIST"
# Info.plist geaendert -> neu (ad hoc) signieren, sonst startet die App auf Apple Silicon nicht
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"

rm -f dist/Rechtschreibung-macos.zip
ditto -c -k --keepParent "$APP" dist/Rechtschreibung-macos.zip
ls -la dist
