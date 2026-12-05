"""Plattformwahl: laedt den Sonderteil des laufenden Systems. Alle anderen Module importieren nur diesen:

    from .sysplat import plat
    plat.send_copy()

Jeder Sonderteil (platform_win, platform_mac, spaeter platform_linux) bietet dieselben Namen (REQUIRED).
Ein neues System: Modul platform_<name>.py mit allen Namen aus REQUIRED anlegen und unten eintragen.
Die Imports stehen ausgeschrieben da, damit PyInstaller sie findet."""

import sys

# Namen, die jeder Sonderteil bereitstellen muss (prueft tests/test_logic.py auf allen Systemen)
REQUIRED = (
    "PLATFORM",                    # Schluessel in update.json: "windows" / "macos" / "linux"
    "NO_WINDOW",                   # creationflags fuer Hintergrundprozesse (ohne Konsolenfenster)
    "LT_INSTALLER",                # Dateiname des LanguageTool-Installationsskripts
    "HTML_FRAGMENT_MARKERS",       # True: HTML der Zwischenablage hat <!--StartFragment--> (Windows)
    "parse_hotkey", "HotkeyWindow", "wait_modifiers_released",
    "send_copy", "send_paste", "foreground_window", "window_process_name",
    "missing_permissions", "request_permissions", "open_permission_settings", "activate_app",
    "OfficeJob", "office_kind", "office_collect", "office_apply",
    "find_java", "kill_processes", "run_installer",
    "set_autostart", "ensure_start_menu",
    "selftest",
)


def module_name(sys_platform: str = sys.platform) -> str:
    if sys_platform.startswith("win"):
        return "platform_win"
    if sys_platform == "darwin":
        return "platform_mac"
    return "platform_linux"


if sys.platform.startswith("win"):
    from . import platform_win as plat
elif sys.platform == "darwin":
    from . import platform_mac as plat
else:   # Linux folgt in v2.2 (platform_linux.py)
    raise ImportError(f"System {sys.platform} wird noch nicht unterstuetzt")

__all__ = ["plat", "REQUIRED", "module_name"]
