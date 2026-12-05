"""Pfade pro System: Einstellungen/Protokoll, Installationsort, LanguageTool, mitgelieferte Dateien.

Windows: %APPDATA%\\saaeeem-rechtschreibung, %LOCALAPPDATA%\\Programs\\Rechtschreibung\\Rechtschreibung.exe
macOS:   ~/Library/Application Support/saaeeem-rechtschreibung, ~/Applications/Rechtschreibung.app
Linux (ab v2.2): ~/.config/saaeeem-rechtschreibung, ~/.local/share/saaeeem-rechtschreibung
Die Funktionen mit den Parametern system/home/env sind ohne das jeweilige System testbar."""

import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))          # True = gebaute Anwendung (PyInstaller)
DATA_NAME = "saaeeem-rechtschreibung"
APP_FILE = "Rechtschreibung"


def system_name(sys_platform: str = sys.platform) -> str:
    """'windows', 'macos' oder 'linux' (= Schluessel in update.json)."""
    if sys_platform.startswith("win"):
        return "windows"
    return "macos" if sys_platform == "darwin" else "linux"


SYSTEM = system_name()


def _env(home, env):
    return home or Path.home(), os.environ if env is None else env


def data_dir(system: str = SYSTEM, home: Path | None = None, env: dict | None = None) -> Path:
    """Einstellungen (settings.json) und Protokoll (log.txt), pro Geraet."""
    home, env = _env(home, env)
    if system == "windows":
        return Path(env.get("APPDATA") or home) / DATA_NAME
    if system == "macos":
        return home / "Library" / "Application Support" / DATA_NAME
    return Path(env.get("XDG_CONFIG_HOME") or home / ".config") / DATA_NAME


def lt_dir(system: str = SYSTEM, home: Path | None = None, env: dict | None = None) -> Path:
    """Lokaler LanguageTool-Server (auf macOS auch die dafuer geladene Java-Laufzeit)."""
    home, env = _env(home, env)
    if system == "windows":
        return Path(env.get("LOCALAPPDATA") or home) / "Programs" / "LanguageTool"
    if system == "macos":
        return data_dir(system, home, env) / "LanguageTool"
    return Path(env.get("XDG_DATA_HOME") or home / ".local" / "share") / DATA_NAME / "LanguageTool"


def install_target(system: str = SYSTEM, home: Path | None = None, env: dict | None = None) -> Path:
    """Installierte Anwendung: die .exe (Windows) bzw. das .app-Paket (macOS). Das ersetzt ein Update."""
    home, env = _env(home, env)
    if system == "windows":
        return Path(env.get("LOCALAPPDATA") or home) / "Programs" / "Rechtschreibung" / f"{APP_FILE}.exe"
    if system == "macos":
        return home / "Applications" / f"{APP_FILE}.app"
    return home / ".local" / "share" / DATA_NAME / APP_FILE


def bundle_of(executable: Path, system: str = SYSTEM) -> Path:
    """Austauschbare Einheit der laufenden Programmdatei: x.app/Contents/MacOS/x -> x.app, sonst die Datei selbst."""
    if system == "macos" and executable.parent.name == "MacOS" and len(executable.parents) > 2 \
            and executable.parents[2].suffix == ".app":
        return executable.parents[2]
    return executable


DATA_DIR = data_dir()
LT_DIR = lt_dir()
INSTALL_TARGET = install_target()
INSTALL_DIR = INSTALL_TARGET.parent           # Windows: Ordner der .exe (dort liegt auch settings.ini von v1)
EXE_NAME = INSTALL_TARGET.name


def resource(name: str) -> Path:
    """Mitgelieferte Datei: in der gebauten Anwendung (_MEIPASS) bzw. im Repository-Hauptordner."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / name


def own_exe() -> Path | None:
    """Pfad der laufenden Programmdatei, None beim Start aus dem Quellcode."""
    return Path(sys.executable).resolve() if FROZEN else None


def own_target() -> Path | None:
    """Laufende .exe bzw. laufendes .app-Paket (das ersetzt ein Update). None beim Start aus dem Quellcode."""
    exe = own_exe()
    return bundle_of(exe) if exe else None


def is_installed_copy() -> bool:
    """Nur die installierte Anwendung aktualisiert sich und richtet den Autostart ein (nicht die Entwicklerversion)."""
    t = own_target()
    if not t:
        return False
    try:
        if SYSTEM == "windows":   # wie v2.0: Ordner vergleichen
            return str(t.parent).lower() == str(INSTALL_DIR.resolve()).lower()
        return str(t) == str(INSTALL_TARGET.resolve())
    except OSError:
        return False
