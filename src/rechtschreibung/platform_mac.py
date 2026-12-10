"""macOS-Sonderteil: Tastenkombinationen (Carbon RegisterEventHotKey), Cmd+C/V senden (Quartz CGEvent),
aktives Programm/Fenster, Berechtigung Bedienungshilfen, Java/LanguageTool-Prozesse, Autostart (LaunchAgent).

Gleiche Namen wie platform_win (Liste in sysplat.REQUIRED). Nicht direkt importieren: from .sysplat import plat

Berechtigungen:
 - Tastenkombinationen ueber RegisterEventHotKey brauchen KEINE Berechtigung (keine Eingabeueberwachung).
 - Cmd+C/V senden braucht «Bedienungshilfen» (Accessibility). Ohne sie kommen die Tastendruecke nicht an.

Word/Outlook fuer Mac: in v2.1 ueber die Zwischenablage wie alle anderen Programme (office_kind -> "").

Die macOS-Bibliotheken (Carbon per ctypes, pyobjc) werden erst beim Aufruf geladen. So bleiben die reinen
Funktionen (parse_hotkey, launch_agent_plist) auch unter Windows testbar."""

import ctypes
import os
import plistlib
import shlex
import stat
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject, Signal

PLATFORM = "macos"   # Schluessel in update.json (Release-Manifest)
NO_WINDOW = 0
HTML_FRAGMENT_MARKERS = False   # macOS-Zwischenablage (public.html) hat keine StartFragment-Marken
BUNDLE_ID = "ch.saaeeem.rechtschreibung"
LAUNCH_AGENT = Path.home() / "Library" / "LaunchAgents" / f"{BUNDLE_ID}.plist"
AX_SETTINGS_URL = "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"

# Carbon-Modifier (Events.h)
CMD_KEY, SHIFT_KEY, OPTION_KEY, CONTROL_KEY = 0x0100, 0x0200, 0x0800, 0x1000
# Qt-Schreibweise auf dem Mac: 'Ctrl' = Cmd, 'Meta' = Control, 'Alt' = Option
_QT_MODS = {"CTRL": CMD_KEY, "META": CONTROL_KEY, "ALT": OPTION_KEY, "SHIFT": SHIFT_KEY,
            "CMD": CMD_KEY, "WIN": CMD_KEY}

# Virtuelle Tastencodes (HIToolbox/Events.h, Position der US-Tastatur)
_ANSI = {"A": 0x00, "S": 0x01, "D": 0x02, "F": 0x03, "H": 0x04, "G": 0x05, "Z": 0x06, "X": 0x07, "C": 0x08,
         "V": 0x09, "B": 0x0B, "Q": 0x0C, "W": 0x0D, "E": 0x0E, "R": 0x0F, "Y": 0x10, "T": 0x11, "1": 0x12,
         "2": 0x13, "3": 0x14, "4": 0x15, "6": 0x16, "5": 0x17, "9": 0x19, "7": 0x1A, "8": 0x1C, "0": 0x1D,
         "O": 0x1F, "U": 0x20, "I": 0x22, "P": 0x23, "L": 0x25, "J": 0x26, "K": 0x28, "N": 0x2D, "M": 0x2E}
_NAMED_KEYS = {"SPACE": 0x31, "BACKSPACE": 0x33, "DEL": 0x75, "DELETE": 0x75, "HOME": 0x73, "END": 0x77,
               "PGUP": 0x74, "PGDOWN": 0x79, "LEFT": 0x7B, "RIGHT": 0x7C, "DOWN": 0x7D, "UP": 0x7E}
_F_KEYS = [0x7A, 0x78, 0x63, 0x76, 0x60, 0x61, 0x62, 0x64, 0x65, 0x6D, 0x67, 0x6F,
           0x69, 0x6B, 0x71, 0x6A, 0x40, 0x4F, 0x50, 0x5A]   # F1 .. F20
KC_C, KC_V = 0x08, 0x09


# ====================================================================
# Tastaturbelegung: welcher Tastencode erzeugt welches Zeichen (Schweizer/deutsche/franzoesische Tastatur)
# ====================================================================
def _layout_map() -> dict[str, int]:
    """Zeichen -> Tastencode der aktuellen Tastaturbelegung (UCKeyTranslate). Leer bei Fehler -> US-Positionen."""
    try:
        carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
        cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        carbon.TISCopyCurrentKeyboardLayoutInputSource.restype = ctypes.c_void_p
        carbon.TISGetInputSourceProperty.restype = ctypes.c_void_p
        carbon.TISGetInputSourceProperty.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        carbon.LMGetKbdType.restype = ctypes.c_uint8
        cf.CFDataGetBytePtr.restype = ctypes.c_void_p
        cf.CFDataGetBytePtr.argtypes = [ctypes.c_void_p]
        cf.CFRelease.argtypes = [ctypes.c_void_p]
        prop = ctypes.c_void_p.in_dll(carbon, "kTISPropertyUnicodeKeyLayoutData")
        src = carbon.TISCopyCurrentKeyboardLayoutInputSource()
        if not src:
            return {}
        try:
            data = carbon.TISGetInputSourceProperty(src, prop)
            if not data:
                return {}
            layout = cf.CFDataGetBytePtr(data)
            ukt = carbon.UCKeyTranslate
            ukt.restype = ctypes.c_int32
            ukt.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint32, ctypes.c_uint32,
                            ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_ulong,
                            ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_uint16)]
            kbd = carbon.LMGetKbdType()
            out: dict[str, int] = {}
            for code in range(0x00, 0x33):   # Zeichentasten
                dead, length = ctypes.c_uint32(0), ctypes.c_ulong(0)
                buf = (ctypes.c_uint16 * 4)()   # UniChar = UTF-16
                # 3 = kUCKeyActionDisplay, Option 1 = kUCKeyTranslateNoDeadKeysMask
                if ukt(layout, code, 3, 0, kbd, 1, ctypes.byref(dead), 4, ctypes.byref(length), buf) == 0 \
                        and length.value == 1:
                    ch = chr(buf[0]).upper()
                    if ch and ch not in out:
                        out[ch] = code
            return out
        finally:
            cf.CFRelease(src)
    except Exception:
        return {}


def parse_hotkey(seq: str, layout: dict[str, int] | None = None) -> tuple[int, int] | None:
    """'Meta+Alt+Q' (Qt-Schreibweise) -> (Carbon-Modifier, Tastencode). None, wenn nicht unterstuetzt.
    layout: Zeichen -> Tastencode der aktuellen Belegung (sonst US-Positionen)."""
    if not seq:
        return None
    parts = seq.split("+")
    key = parts[-1].strip().upper() if parts[-1] else "+"
    mods = 0
    for p in parts[:-1]:
        mods |= _QT_MODS.get(p.strip().upper(), 0)
    code = None
    if len(key) == 1:
        code = (layout or {}).get(key, _ANSI.get(key))
    elif key.startswith("F") and key[1:].isdigit() and 1 <= int(key[1:]) <= len(_F_KEYS):
        code = _F_KEYS[int(key[1:]) - 1]
    elif key in _NAMED_KEYS:
        code = _NAMED_KEYS[key]
    return (mods, code) if code is not None else None


# ---------- Carbon per ctypes ----------
class _EventTypeSpec(ctypes.Structure):
    _fields_ = [("eventClass", ctypes.c_uint32), ("eventKind", ctypes.c_uint32)]


class _EventHotKeyID(ctypes.Structure):
    _fields_ = [("signature", ctypes.c_uint32), ("id", ctypes.c_uint32)]


def _fourcc(s: str) -> int:
    return int.from_bytes(s.encode("ascii"), "big")


_HANDLER_PROC = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
_carbon = None


def _carbon_lib():
    global _carbon
    if _carbon is None:
        c = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
        c.GetApplicationEventTarget.restype = ctypes.c_void_p
        c.InstallEventHandler.restype = ctypes.c_int32
        c.InstallEventHandler.argtypes = [ctypes.c_void_p, _HANDLER_PROC, ctypes.c_ulong,
                                          ctypes.POINTER(_EventTypeSpec), ctypes.c_void_p,
                                          ctypes.POINTER(ctypes.c_void_p)]
        c.RegisterEventHotKey.restype = ctypes.c_int32
        c.RegisterEventHotKey.argtypes = [ctypes.c_uint32, ctypes.c_uint32, _EventHotKeyID, ctypes.c_void_p,
                                          ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
        c.UnregisterEventHotKey.restype = ctypes.c_int32
        c.UnregisterEventHotKey.argtypes = [ctypes.c_void_p]
        c.GetEventParameter.restype = ctypes.c_int32
        c.GetEventParameter.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                        ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
        _carbon = c
    return _carbon


_SIGNATURE = _fourcc("RsHk")


class HotkeyWindow(QObject):
    """Globale Tastenkombinationen ueber Carbon RegisterEventHotKey (ohne Berechtigung).
    Gleiche Schnittstelle wie unter Windows: register(name, seq), unregister_all(), Signal triggered(name)."""
    triggered = Signal(str)

    def __init__(self):
        super().__init__()
        self._ids: dict[int, str] = {}
        self._refs: dict[int, ctypes.c_void_p] = {}
        self._next = 1
        self._layout = _layout_map()
        c = _carbon_lib()
        self._proc = _HANDLER_PROC(self._on_event)   # Referenz behalten, sonst raeumt Python den Callback weg
        spec = _EventTypeSpec(_fourcc("keyb"), 5)    # kEventClassKeyboard, kEventHotKeyPressed
        self._handler = ctypes.c_void_p()
        c.InstallEventHandler(c.GetApplicationEventTarget(), self._proc, 1, ctypes.byref(spec), None,
                              ctypes.byref(self._handler))

    def _on_event(self, _call_ref, event, _user):
        try:
            hk = _EventHotKeyID()
            # kEventParamDirectObject '----', typeEventHotKeyID 'hkid'
            if _carbon_lib().GetEventParameter(event, _fourcc("----"), _fourcc("hkid"), None,
                                               ctypes.sizeof(hk), None, ctypes.byref(hk)) == 0 \
                    and hk.signature == _SIGNATURE and hk.id in self._ids:
                self.triggered.emit(self._ids[hk.id])
                return 0
        except Exception:
            pass
        return -9874   # eventNotHandledErr

    def register(self, name: str, seq: str) -> bool:
        parsed = parse_hotkey(seq, self._layout)
        if not parsed:
            return False
        hid, ref = self._next, ctypes.c_void_p()
        c = _carbon_lib()
        if c.RegisterEventHotKey(parsed[1], parsed[0], _EventHotKeyID(_SIGNATURE, hid),
                                 c.GetApplicationEventTarget(), 0, ctypes.byref(ref)) != 0:
            return False
        self._next += 1
        self._ids[hid] = name
        self._refs[hid] = ref
        return True

    def unregister_all(self) -> None:
        c = _carbon_lib()
        for hid, ref in list(self._refs.items()):
            c.UnregisterEventHotKey(ref)
        self._ids.clear()
        self._refs.clear()


# ====================================================================
# Tasten senden, aktives Programm
# ====================================================================
def _quartz():
    import Quartz   # pyobjc-framework-Quartz
    return Quartz


def wait_modifiers_released(timeout: float = 1.5) -> None:
    """Warten, bis Cmd/Control/Option/Shift losgelassen sind (keine Berechtigung noetig)."""
    q = _quartz()
    mask = (q.kCGEventFlagMaskCommand | q.kCGEventFlagMaskControl | q.kCGEventFlagMaskAlternate
            | q.kCGEventFlagMaskShift)
    end = time.time() + timeout
    while time.time() < end:
        if not q.CGEventSourceFlagsState(q.kCGEventSourceStateHIDSystemState) & mask:
            return
        time.sleep(0.02)


def _send_cmd(keycode: int) -> None:
    q = _quartz()
    for down in (True, False):
        ev = q.CGEventCreateKeyboardEvent(None, keycode, down)
        q.CGEventSetFlags(ev, q.kCGEventFlagMaskCommand)   # nur Cmd, gedrueckte Tasten nicht mitnehmen
        q.CGEventPost(q.kCGHIDEventTap, ev)
        time.sleep(0.01)


def send_copy() -> None:
    _send_cmd(KC_C)


def send_paste() -> None:
    _send_cmd(KC_V)


def _frontmost_app():
    from AppKit import NSWorkspace   # pyobjc-framework-Cocoa
    return NSWorkspace.sharedWorkspace().frontmostApplication()


def foreground_window() -> int:
    """Kennung des vordersten Fensters (Fensternummer), sonst Prozessnummer des aktiven Programms.
    Dient der Sicherheitspruefung vor dem Einfuegen: gleiches Fenster wie beim Kopieren?"""
    try:
        app = _frontmost_app()
        pid = int(app.processIdentifier()) if app else 0
    except Exception:
        return 0
    try:
        q = _quartz()
        wins = q.CGWindowListCopyWindowInfo(q.kCGWindowListOptionOnScreenOnly | q.kCGWindowListExcludeDesktopElements,
                                            q.kCGNullWindowID) or []
        for w in wins:   # von vorne nach hinten
            if int(w.get("kCGWindowOwnerPID", -1)) == pid and int(w.get("kCGWindowLayer", 1)) == 0:
                return int(w.get("kCGWindowNumber", 0)) << 20 | (pid & 0xFFFFF)
    except Exception:
        pass
    return pid


def window_process_name(hwnd: int = 0) -> str:
    """Bundle-ID des aktiven Programms in Kleinbuchstaben, z. B. 'com.microsoft.word'. Leer bei Fehler."""
    try:
        app = _frontmost_app()
        return str(app.bundleIdentifier() or "").lower() if app else ""
    except Exception:
        return ""


# ====================================================================
# Berechtigungen
# ====================================================================
def _ax_trusted(prompt: bool = False) -> bool:
    try:
        from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
        return bool(AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: prompt}))
    except Exception:
        try:
            from ApplicationServices import AXIsProcessTrusted
            return bool(AXIsProcessTrusted())
        except Exception:
            return True   # nicht pruefbar -> nicht blockieren, Fehler zeigt sich im Protokoll


def missing_permissions() -> list[str]:
    """Fehlende Berechtigungen: 'accessibility' (Bedienungshilfen, fuer Cmd+C/V)."""
    return [] if _ax_trusted(False) else ["accessibility"]


def request_permissions() -> None:
    """System-Abfrage zeigen; traegt die Anwendung in die Liste der Bedienungshilfen ein."""
    _ax_trusted(True)


def open_permission_settings() -> None:
    subprocess.Popen(["open", AX_SETTINGS_URL])


def activate_app() -> None:
    """Eigenes Fenster nach vorne holen (Menueleisten-Programme werden sonst hinter anderen geoeffnet)."""
    try:
        from AppKit import NSApplication
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
    except Exception:
        pass


# ====================================================================
# Word / Outlook: in v2.1 ueber die Zwischenablage (siehe README)
# ====================================================================
@dataclass
class OfficeJob:
    app: object = None
    ranges: list = field(default_factory=list)
    texts: list[str] = field(default_factory=list)


def office_kind(hwnd: int) -> str:
    return ""


def office_collect(kind: str) -> OfficeJob | None:
    return None


def office_apply(job: OfficeJob, results: list[str]) -> int:
    return 0


# ====================================================================
# Java / LanguageTool-Prozesse
# ====================================================================
def find_java() -> str | None:
    """Java 17+: JAVA_HOME, von LanguageTool-Installieren.command geladene Laufzeit, /usr/libexec/java_home.
    /usr/bin/java nur, wenn java_home ein Java kennt (sonst oeffnet macOS einen Installationsdialog)."""
    jh = os.environ.get("JAVA_HOME", "")
    if jh and Path(jh, "bin", "java").exists():
        return str(Path(jh, "bin", "java"))
    from .paths import LT_DIR
    jre = LT_DIR / "jre"
    if jre.is_dir():
        for p in sorted(jre.glob("*/Contents/Home/bin/java")):
            return str(p)
    try:
        r = subprocess.run(["/usr/libexec/java_home", "-v", "17+"], capture_output=True, text=True, timeout=10)
        if r.returncode == 0 and r.stdout.strip() and Path(r.stdout.strip(), "bin", "java").exists():
            return str(Path(r.stdout.strip(), "bin", "java"))
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def kill_processes(cmdline_contains: str) -> int:
    """Beendet nur Java-Prozesse, deren Befehlszeile den Text enthaelt (keine anderen Java-Programme)."""
    n = 0
    try:
        out = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return 0
    for line in out.splitlines():
        pid, _, cmd = line.strip().partition(" ")
        if cmdline_contains in cmd and "java" in cmd.split(" ")[0].lower() and pid.isdigit():
            try:
                os.kill(int(pid), 9)
                n += 1
            except OSError:
                pass
    return n


def terminal_script(args: list[str]) -> str:
    """Inhalt der .command-Datei fuer run_in_terminal (Argumente sicher maskiert)."""
    return "#!/bin/bash\n" + shlex.join(args) + "\n"


def run_in_terminal(args: list[str]) -> None:
    """Befehl sichtbar im Terminal starten (z. B. «claude auth login» im Assistenten)."""
    tmp = Path(tempfile.gettempdir()) / "rechtschreibung-befehl.command"
    tmp.write_text(terminal_script(args), encoding="utf-8")
    tmp.chmod(tmp.stat().st_mode | stat.S_IXUSR | stat.S_IRUSR)
    subprocess.Popen(["open", "-a", "Terminal", str(tmp)])


def add_user_path(folder: str) -> bool:
    """Nur Windows noetig: Das Installationsprogramm von Claude Code richtet den PATH auf dem Mac selbst ein."""
    return False


# ====================================================================
# Autostart (LaunchAgent), kein Startmenue
# ====================================================================
def launch_agent_plist(exe: Path) -> bytes:
    """Inhalt der LaunchAgent-Datei: startet die Anwendung bei der Anmeldung, einmal (kein Neustart bei Ende)."""
    return plistlib.dumps({
        "Label": BUNDLE_ID,
        "ProgramArguments": [str(exe)],
        "RunAtLoad": True,
        "KeepAlive": False,
        "ProcessType": "Interactive",
        "LimitLoadToSessionType": "Aqua",
    })


def set_autostart(enabled: bool, exe: Path) -> None:
    """LaunchAgent ~/Library/LaunchAgents/ch.saaeeem.rechtschreibung.plist setzen/entfernen.
    exe = Programmdatei in Rechtschreibung.app/Contents/MacOS. Wirkt ab der naechsten Anmeldung."""
    if enabled:
        data = launch_agent_plist(exe)
        if not LAUNCH_AGENT.exists() or LAUNCH_AGENT.read_bytes() != data:
            LAUNCH_AGENT.parent.mkdir(parents=True, exist_ok=True)
            LAUNCH_AGENT.write_bytes(data)
    elif LAUNCH_AGENT.exists():
        LAUNCH_AGENT.unlink()


def ensure_start_menu(exe: Path, enabled: bool = True) -> None:
    """Kein Startmenue auf macOS: Einstellungen ueber das Symbol in der Menueleiste."""


def selftest() -> dict:
    """Kurzpruefung der gebauten Anwendung (--selftest, ohne Fenster und ohne Tastendruck):
    laedt Carbon, Quartz, AppKit und ApplicationServices."""
    c = _carbon_lib()
    q = _quartz()
    from AppKit import NSWorkspace  # noqa: F401
    import ApplicationServices  # noqa: F401
    return {"platform": PLATFORM, "carbon": bool(c.GetApplicationEventTarget()),
            "quartz": bool(q.CGEventSourceFlagsState(q.kCGEventSourceStateHIDSystemState) >= 0),
            "hotkey": parse_hotkey("Meta+Alt+Q", _layout_map()), "accessibility": not missing_permissions(),
            "frontmost": window_process_name(), "java": bool(find_java())}
