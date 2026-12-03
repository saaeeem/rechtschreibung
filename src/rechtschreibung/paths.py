"""Pfade: Installationsordner, mitgelieferte Dateien, laeuft als .exe oder aus dem Quellcode."""

import os
import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))          # True = gebaute .exe (PyInstaller)
INSTALL_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Programs" / "Rechtschreibung"
EXE_NAME = "Rechtschreibung.exe"


def resource(name: str) -> Path:
    """Mitgelieferte Datei: in der .exe (_MEIPASS) bzw. im Repository-Hauptordner."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / name


def own_exe() -> Path | None:
    """Pfad der laufenden .exe, None beim Start aus dem Quellcode."""
    return Path(sys.executable).resolve() if FROZEN else None


def is_installed_copy() -> bool:
    """Nur die installierte .exe aktualisiert sich und richtet den Autostart ein (nicht die Entwicklerversion)."""
    exe = own_exe()
    return bool(exe) and str(exe.parent).lower() == str(INSTALL_DIR.resolve()).lower()
