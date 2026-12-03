"""Windows-Sonderteil: globale Tastenkombinationen (RegisterHotKey), Tasten senden, aktives Fenster."""

import ctypes
import time
from ctypes import wintypes

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

user32 = ctypes.WinDLL("user32", use_last_error=True)

WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN = 0x10, 0x11, 0x12, 0x5B, 0x5C
KEYEVENTF_KEYUP = 0x2

_NAMED_KEYS = {"SPACE": 0x20, "INS": 0x2D, "INSERT": 0x2D, "DEL": 0x2E, "DELETE": 0x2E, "HOME": 0x24, "END": 0x23,
               "PGUP": 0x21, "PGDOWN": 0x22, "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27, "DOWN": 0x28,
               "PAUSE": 0x13, "PRINT": 0x2C}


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
        self.winId()  # natives Fenster erzeugen

    def register(self, name: str, seq: str) -> bool:
        parsed = parse_hotkey(seq)
        if not parsed:
            return False
        hid = len(self._ids) + 1
        if not user32.RegisterHotKey(int(self.winId()), hid, parsed[0] | MOD_NOREPEAT, parsed[1]):
            return False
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


def foreground_window() -> int:
    return int(user32.GetForegroundWindow() or 0)
