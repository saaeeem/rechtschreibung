"""Einstellungen pro Geraet (JSON) inkl. einmaliger Uebernahme aus der AutoHotkey-Version (settings.ini)."""

import configparser
import json
from dataclasses import asdict, dataclass

from .languages import BY_CODE
from .paths import DATA_DIR, INSTALL_DIR, SYSTEM

CONFIG_DIR = DATA_DIR
CONFIG_FILE = CONFIG_DIR / "settings.json"
OLD_INI = INSTALL_DIR / "settings.ini" if SYSTEM == "windows" else None   # nur v1 (Windows)


def default_hotkeys(system: str = SYSTEM) -> tuple[str, str]:
    """Standard-Tasten (Qt-Schreibweise). Auf dem Mac steht in Qt 'Ctrl' fuer Cmd und 'Meta' fuer Control:
    Control+Option+Q/W kollidieren dort kaum mit anderen Programmen."""
    return ("Meta+Alt+Q", "Meta+Alt+W") if system == "macos" else ("Ctrl+Alt+Q", "Ctrl+Alt+W")


DEFAULT_HK_CLAUDE, DEFAULT_HK_LT = default_hotkeys()
# «Aufgabe an Claude» (nur im Testmodus). Nicht E: Ctrl+Alt+E = AltGr+E = Eurozeichen auf der Schweizer Tastatur.
DEFAULT_HK_TASK = "Meta+Alt+A" if SYSTEM == "macos" else "Ctrl+Alt+A"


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
    autostart: bool = True    # mit dem System starten (nur die installierte Anwendung)
    start_menu: bool = True   # Startmenue-Eintrag (nur Windows, nur die installierte Anwendung)
    test_mode: bool = False   # keine Meldungen/Einblendungen, dafuer Taste «Aufgabe an Claude»
    hk_task: str = DEFAULT_HK_TASK
    show_done: bool = True    # Testmodus: gruenes Kaestchen, wenn die Loesung in der Zwischenablage liegt

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")


def active_hotkeys(s: Settings) -> list[tuple[str, str]]:
    """(Name, Tastenkombination) aller zu registrierenden Tasten. «task» nur im Testmodus."""
    return [(name, seq) for name, active, seq in (("claude", s.claude_active, s.hk_claude),
                                                  ("lt", s.lt_active, s.hk_lt),
                                                  ("task", s.test_mode, s.hk_task)) if active and seq]


def check_hotkeys(s: Settings) -> tuple[str, str] | None:
    """Tasten vor dem Speichern pruefen: None = in Ordnung, sonst (Textschluessel, betroffene Taste)."""
    keys = active_hotkeys(s)
    if not any(name in ("claude", "lt") for name, _ in keys):
        return "needOne", ""
    seqs = [seq for _, seq in keys]
    if len(set(seqs)) < len(seqs):
        return "diffKeys", ""
    for seq in seqs:
        if not any(m in seq for m in ("Ctrl+", "Alt+", "Meta+")):
            return "needMod", seq
    return None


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
    if OLD_INI is None or not OLD_INI.exists():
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


def first_run_defaults(s: Settings, claude_installed: bool) -> Settings:
    """Erster Start: Ist Claude Code nicht installiert, Claude aus- und LanguageTool einschalten.
    Ab v2.1.3 zeigt der erste Start den Einrichtungsassistenten (wizard.py), der installiert."""
    if not claude_installed:
        s.claude_active = False
        s.lt_active = True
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
