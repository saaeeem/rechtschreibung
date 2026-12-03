"""Einstellungen pro Geraet (JSON) inkl. einmaliger Uebernahme aus der AutoHotkey-Version (settings.ini)."""

import configparser
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .languages import BY_CODE

CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "saaeeem-rechtschreibung"
CONFIG_FILE = CONFIG_DIR / "settings.json"
OLD_INI = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Rechtschreibung" / "settings.ini"

DEFAULT_HK_CLAUDE = "Ctrl+Alt+Q"
DEFAULT_HK_LT = "Ctrl+Alt+W"


@dataclass
class Settings:
    ui_lang: str = "en"
    corr_lang: str = "en-US"
    claude_active: bool = True
    hk_claude: str = DEFAULT_HK_CLAUDE
    lt_active: bool = False
    hk_lt: str = DEFAULT_HK_LT
    show_tray: bool = True    # Meldung unten rechts
    show_tip: bool = True     # Hinweis neben dem Text
    autostart: bool = True    # mit Windows starten (nur die installierte .exe)

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")


def ahk_to_qt(hk: str) -> str:
    """'^!q' -> 'Ctrl+Alt+Q' (Format der AutoHotkey-Version)."""
    if not hk:
        return ""
    names = {"^": "Ctrl", "!": "Alt", "+": "Shift", "#": "Meta"}
    parts, i = [], 0
    while i < len(hk) and hk[i] in names:
        parts.append(names[hk[i]])
        i += 1
    parts.append(hk[i:].upper())
    return "+".join(parts)


def _read_old_ini() -> Settings | None:
    if not OLD_INI.exists():
        return None
    raw = OLD_INI.read_bytes()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", "replace")
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    try:
        cp.read_string(text)
    except configparser.Error:
        return None
    g = lambda sec, key, d: cp.get(sec, key, fallback=d)
    s = Settings(
        # Installationen von vor v1.1 hatten keine Sprache -> Deutsch / de-CH
        ui_lang=g("Sprache", "Oberflaeche", "de"),
        corr_lang=g("Sprache", "Korrektur", "de-CH"),
        claude_active=g("Claude", "Aktiv", "1") == "1",
        hk_claude=ahk_to_qt(g("Tasten", "Claude", "^!q")),
        lt_active=g("LanguageTool", "Aktiv", "0") == "1",
        hk_lt=ahk_to_qt(g("Tasten", "LanguageTool", "^!w")),
        show_tray=g("Anzeige", "Benachrichtigung", "1") == "1",
        show_tip=g("Anzeige", "Hinweis", "1") == "1",
    )
    return s


def load() -> tuple[Settings, bool]:
    """Gibt (Einstellungen, ist_neu) zurueck. ist_neu = noch nie gespeichert -> Einstellungsfenster zeigen."""
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            s = Settings(**{k: v for k, v in data.items() if k in Settings.__dataclass_fields__})
            is_new = False
        except (ValueError, TypeError):
            s, is_new = Settings(), True
    else:
        old = _read_old_ini()
        s, is_new = (old, False) if old else (Settings(), True)
        if old:
            s.save()
    if s.ui_lang not in ("de", "en"):
        s.ui_lang = "en"
    if s.corr_lang not in BY_CODE:
        s.corr_lang = "en-US"
    return s, is_new
