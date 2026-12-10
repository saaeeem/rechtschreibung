"""Windows-Sonderteil: Tastenkombinationen (RegisterHotKey), Tasten senden, aktives Fenster/Programm,
Word/Outlook ueber COM, Java/LanguageTool-Prozesse, Autostart- und Startmenue-Verknuepfungen.

Gleiche Namen wie platform_mac (macOS) und spaeter platform_linux, Liste in sysplat.REQUIRED.
Nicht direkt importieren, sondern ueber sysplat: from .sysplat import plat"""

import ctypes
import os
import shutil
import subprocess
import time
from ctypes import wintypes
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from .textdiff import word_edits

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

NO_WINDOW = subprocess.CREATE_NO_WINDOW
WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN = 0x10, 0x11, 0x12, 0x5B, 0x5C
KEYEVENTF_KEYUP = 0x2
PLATFORM = "windows"   # Schluessel in update.json (Release-Manifest)
HTML_FRAGMENT_MARKERS = True   # "HTML Format" der Zwischenablage hat StartFragment/EndFragment

_NAMED_KEYS = {"SPACE": 0x20, "INS": 0x2D, "INSERT": 0x2D, "DEL": 0x2E, "DELETE": 0x2E, "HOME": 0x24, "END": 0x23,
               "PGUP": 0x21, "PGDOWN": 0x22, "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27, "DOWN": 0x28,
               "PAUSE": 0x13, "PRINT": 0x2C}


# ====================================================================
# Tastenkombinationen
# ====================================================================
def parse_hotkey(seq: str) -> tuple[int, int] | None:
    """'Ctrl+Alt+Q' -> (Modifier, VirtualKey). None, wenn nicht unterstuetzt."""
    if not seq:
        return None
    parts = seq.split("+")
    key = parts[-1].strip().upper() if parts[-1] else "+"
    mods = 0
    for p in parts[:-1]:
        p = p.strip().upper()
        mods |= {"CTRL": MOD_CONTROL, "ALT": MOD_ALT, "SHIFT": MOD_SHIFT, "META": MOD_WIN, "WIN": MOD_WIN}.get(p, 0)
    if len(key) == 1 and (key.isalpha() or key.isdigit()):
        vk = ord(key)
    elif key.startswith("F") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x6F + int(key[1:])
    elif key in _NAMED_KEYS:
        vk = _NAMED_KEYS[key]
    else:
        vk = user32.VkKeyScanW(ord(key[0])) & 0xFF if len(key) == 1 else 0
    return (mods, vk) if vk else None


class HotkeyWindow(QWidget):
    """Unsichtbares Fenster, das WM_HOTKEY empfaengt und als Qt-Signal weitergibt."""
    triggered = Signal(str)   # Name der Tastenkombination, z. B. "claude"

    def __init__(self):
        super().__init__()
        self._ids: dict[int, str] = {}
        self._next = 1
        self.winId()  # natives Fenster erzeugen

    def register(self, name: str, seq: str) -> bool:
        parsed = parse_hotkey(seq)
        if not parsed:
            return False
        hid = self._next
        if not user32.RegisterHotKey(int(self.winId()), hid, parsed[0] | MOD_NOREPEAT, parsed[1]):
            return False
        self._next += 1
        self._ids[hid] = name
        return True

    def unregister_all(self) -> None:
        for hid in list(self._ids):
            user32.UnregisterHotKey(int(self.winId()), hid)
        self._ids.clear()

    def nativeEvent(self, eventType, message):
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == WM_HOTKEY and msg.wParam in self._ids:
            self.triggered.emit(self._ids[msg.wParam])
            return True, 0
        return super().nativeEvent(eventType, message)


def wait_modifiers_released(timeout: float = 1.5) -> None:
    """Warten, bis Ctrl/Alt/Shift/Win losgelassen sind - sonst wird aus Ctrl+C z. B. Ctrl+Alt+C."""
    end = time.time() + timeout
    while time.time() < end:
        if not any(user32.GetAsyncKeyState(k) & 0x8000 for k in (VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN)):
            return
        time.sleep(0.02)
    for k in (VK_SHIFT, VK_MENU, VK_LWIN, VK_RWIN):   # notfalls haengende Tasten loslassen
        if user32.GetAsyncKeyState(k) & 0x8000:
            user32.keybd_event(k, 0, KEYEVENTF_KEYUP, 0)


def send_ctrl(letter: str) -> None:
    """Ctrl+<Buchstabe> an das aktive Fenster senden (z. B. 'C' oder 'V')."""
    vk = ord(letter.upper())
    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)


def send_copy() -> None:
    send_ctrl("C")


def send_paste() -> None:
    send_ctrl("V")


def foreground_window() -> int:
    return int(user32.GetForegroundWindow() or 0)


def window_process_name(hwnd: int) -> str:
    """Programmdatei des Fensters in Kleinbuchstaben, z. B. 'winword.exe'. Leer bei Fehler."""
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return Path(buf.value).name.lower()
        return ""
    finally:
        kernel32.CloseHandle(h)


# ====================================================================
# Berechtigungen (unter Windows nicht noetig)
# ====================================================================
def missing_permissions() -> list[str]:
    return []


def request_permissions() -> None:
    pass


def open_permission_settings() -> None:
    pass


def activate_app() -> None:
    pass


# ====================================================================
# Word / Outlook: direkt im Dokument (Absatz fuer Absatz, Formatierung bleibt)
# ====================================================================
@dataclass
class OfficeJob:
    app: object                                     # Word.Application (fuer Rueckgaengig)
    ranges: list = field(default_factory=list)      # Word-Ranges der nicht leeren Absaetze
    texts: list[str] = field(default_factory=list)  # Originaltexte, gleiche Reihenfolge


def office_kind(hwnd: int) -> str:
    """'word', 'outlook' oder '' fuer das Fenster."""
    return {"winword.exe": "word", "outlook.exe": "outlook"}.get(window_process_name(hwnd), "")


def _office_selection(kind: str):
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    if kind == "word":
        return win32com.client.GetActiveObject("Word.Application").Selection
    ol = win32com.client.GetActiveObject("Outlook.Application")
    doc = None
    for get in (lambda: ol.ActiveInlineResponseWordEditor,            # nicht immer vorhanden
                lambda: ol.ActiveExplorer().ActiveInlineResponseWordEditor,
                lambda: ol.ActiveInspector().WordEditor):
        try:
            doc = get()
        except Exception:
            doc = None
        if doc is not None:
            break
    if doc is None:
        return None
    return doc.Windows.Item(1).Selection


def _trim_range(r):
    """Absatzzeichen, Tabellenzellen-Ende usw. am Schluss nicht mitnehmen."""
    while r.End > r.Start:
        t = r.Text or ""
        if t and t[-1] in "\r\n\x07":
            r.MoveEnd(1, -1)   # wdCharacter
        else:
            break
    return r


def office_collect(kind: str) -> OfficeJob | None:
    """Markierte Absaetze einsammeln. None = keine Markierung/kein Dokument -> Zwischenablage verwenden."""
    sel = _office_selection(kind)
    if sel is None or sel.Start == sel.End:
        return None
    if sel.Paragraphs.Count == 1:
        ranges = [_trim_range(sel.Range.Duplicate)]
    else:
        paras = sel.Paragraphs
        ranges = [_trim_range(paras.Item(i).Range.Duplicate) for i in range(1, paras.Count + 1)]
    job = OfficeJob(app=sel.Application)
    for r in ranges:
        t = r.Text or ""
        if t.strip():
            job.ranges.append(r)
            job.texts.append(t)
    return job


def office_apply(job: OfficeJob, results: list[str]) -> int:
    """Korrigierte Absaetze einsetzen. Absaetze, die sich inzwischen geaendert haben, bleiben unberuehrt.
    Rueckgabe: Anzahl uebersprungener (veraenderter) Absaetze."""
    skipped = 0
    try:
        job.app.UndoRecord.StartCustomRecord("Rechtschreibung")   # ein Schritt fuer Ctrl+Z
    except Exception:
        pass
    try:
        for r, old, new in zip(job.ranges, job.texts, results):
            new = new.replace("\r\n", "\v").replace("\n", "\v")   # Zeilenumbruch innerhalb des Absatzes
            if not new or new == old:
                continue
            if (r.Text or "") != old:          # Benutzer hat waehrend der Korrektur hier geschrieben
                skipped += 1
                continue
            # Nur die geaenderten Woerter ersetzen, damit Formatierung innerhalb des Absatzes
            # (fett, kursiv, Links) erhalten bleibt. Von hinten nach vorne, damit Positionen stimmen.
            for a, b, rep in word_edits(old, new):
                part = r.Duplicate
                part.SetRange(r.Start + a, r.Start + b)
                part.Text = rep
    finally:
        try:
            job.app.UndoRecord.EndCustomRecord()
        except Exception:
            pass
    return skipped


# ====================================================================
# Java / LanguageTool-Prozesse
# ====================================================================
def find_java() -> str | None:
    """javaw.exe (Java 17+ empfohlen) an den ueblichen Orten suchen."""
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    bases = [os.environ.get("JAVA_HOME", ""), os.path.join(pf, "Microsoft"), os.path.join(pf, "Eclipse Adoptium"),
             os.path.join(pf, "Java"), os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")]
    for base in bases:
        if base and os.path.isdir(base):
            for p in Path(base).rglob("javaw.exe"):
                return str(p)
    return shutil.which("javaw")


def kill_processes(cmdline_contains: str) -> int:
    """Beendet nur Java-Prozesse, deren Befehlszeile den Text enthaelt (keine anderen Java-Programme)."""
    n = 0
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        wmi = win32com.client.GetObject("winmgmts:")
        for p in wmi.ExecQuery("SELECT ProcessId, CommandLine FROM Win32_Process WHERE Name LIKE 'java%'"):
            if cmdline_contains in (p.CommandLine or ""):
                try:
                    os.kill(int(p.ProcessId), 9)
                    n += 1
                except OSError:
                    pass
    except Exception:
        pass
    return n


def run_in_terminal(args: list[str]) -> None:
    """Befehl sichtbar in einem eigenen Konsolenfenster starten (z. B. «claude auth login» im Assistenten)."""
    subprocess.Popen(args, creationflags=subprocess.CREATE_NEW_CONSOLE)


def path_with(path_value: str, folder: str) -> str | None:
    """PATH-Wert mit zusaetzlichem Ordner, None wenn er schon enthalten ist (Gross/Klein egal)."""
    parts = [p for p in (path_value or "").split(";") if p]
    if any(p.rstrip("\\").lower() == folder.rstrip("\\").lower() for p in parts):
        return None
    return ";".join(parts + [folder])


def add_user_path(folder: str) -> bool:
    """Ordner im Benutzer-PATH ergaenzen (HKCU\\Environment), damit «claude» im Terminal gefunden wird.
    Die Anwendung selbst findet claude.exe auch ohne. True = geaendert."""
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
        try:
            value, kind = winreg.QueryValueEx(k, "Path")
        except FileNotFoundError:
            value, kind = "", winreg.REG_EXPAND_SZ
        new = path_with(value, folder)
        if new is None:
            return False
        winreg.SetValueEx(k, "Path", 0, kind, new)
    # Andere Programme (Explorer, neue Terminals) ueber die Aenderung informieren
    HWND_BROADCAST, WM_SETTINGCHANGE, SMTO_ABORTIFHUNG = 0xFFFF, 0x1A, 0x2
    user32.SendMessageTimeoutW(HWND_BROADCAST, WM_SETTINGCHANGE, 0, "Environment", SMTO_ABORTIFHUNG, 2000, None)
    return True


# ====================================================================
# Autostart und Startmenue
# ====================================================================
def _programs_dir() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"


AUTOSTART_LNK = _programs_dir() / "Startup" / "Rechtschreibung.lnk"
MENU_LNK = _programs_dir() / "Rechtschreibung - Einstellungen.lnk"
OLD_MENU_LNK = _programs_dir() / "Rechtschreibung - Tastenkombinationen.lnk"   # v1


def _shortcut(lnk: Path, target: Path, args: str = "") -> None:
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    s = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(lnk))
    s.TargetPath = str(target)
    s.Arguments = args
    s.WorkingDirectory = str(target.parent)
    s.Save()


def _shortcut_target(lnk: Path) -> str:
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        s = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(lnk))
        return f"{s.TargetPath} {s.Arguments}".strip()
    except Exception:
        return ""


def set_autostart(enabled: bool, exe: Path) -> None:
    """Autostart-Verknuepfung setzen/entfernen. Ersetzt auch eine alte Verknuepfung auf Rechtschreibung.ahk (v1)."""
    if enabled:
        if _shortcut_target(AUTOSTART_LNK).lower() != str(exe).lower():
            AUTOSTART_LNK.parent.mkdir(parents=True, exist_ok=True)
            _shortcut(AUTOSTART_LNK, exe)
    elif AUTOSTART_LNK.exists():
        AUTOSTART_LNK.unlink()


def ensure_start_menu(exe: Path, enabled: bool = True) -> None:
    """Startmenue-Eintrag zum Oeffnen der Einstellungen setzen/entfernen; der Eintrag von v1 wird entfernt."""
    if not enabled:
        if MENU_LNK.exists():
            MENU_LNK.unlink()
    elif _shortcut_target(MENU_LNK).lower() != f"{exe} --settings".lower():
        _shortcut(MENU_LNK, exe, "--settings")
    if OLD_MENU_LNK.exists():
        OLD_MENU_LNK.unlink()


def selftest() -> dict:
    """Kurzpruefung der gebauten Anwendung (--selftest, ohne Fenster und ohne Tastendruck)."""
    return {"platform": PLATFORM, "hotkey": parse_hotkey("Ctrl+Alt+Q"), "java": bool(find_java())}
