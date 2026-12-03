"""Steuerung: Tray-Symbol, Tastenkombinationen, Ablauf der Korrektur ueber die Zwischenablage."""

import sys
import threading
import time

from PySide6.QtCore import QLockFile, QMimeData, QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import APP_NAME, APP_TITLE
from . import config
from .claude import ClaudeError, build_prompt, call_claude, extract_result
from .i18n import set_lang, tr
from .languages import lang_name
from .platform_win import HotkeyWindow, foreground_window, send_ctrl, wait_modifiers_released
from .ui import SettingsDialog, TipWindow, app_icon, apply_dark, message


def log(msg: str) -> None:
    """Kurzes Protokoll fuer die Fehlersuche (ohne Textinhalte): %APPDATA%\\saaeeem-rechtschreibung\\log.txt"""
    try:
        f = config.CONFIG_DIR / "log.txt"
        if f.exists() and f.stat().st_size > 200_000:
            f.unlink()
        with f.open("a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass


def clip_norm(s: str) -> str:
    """Text fuer Vergleiche normalisieren (Zeilenenden, geschuetzte Leerzeichen, Raender)."""
    return s.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").strip(" \t\r\n")


class Worker(QObject):
    done = Signal(str, int, str)   # Ergebnis, Anzahl, Fehlertext


class App(QObject):
    def __init__(self, qapp: QApplication):
        super().__init__()
        self.qapp = qapp
        self.settings, is_new = config.load()
        set_lang(self.settings.ui_lang)
        self.busy = False
        self.tip = TipWindow()
        self.hotkeys = HotkeyWindow()
        # Queued: Korrektur erst nach dem Windows-Ereignis starten, nicht mitten darin
        self.hotkeys.triggered.connect(self.on_hotkey, Qt.QueuedConnection)
        self._retry = QTimer(self, interval=5000, timeout=self._retry_hotkeys)
        self._failed: list[tuple[str, str]] = []
        self.worker = Worker()
        self.worker.done.connect(self._finish)

        self.tray = QSystemTrayIcon(app_icon())
        self.tray.activated.connect(lambda r: self.show_settings() if r == QSystemTrayIcon.DoubleClick else None)
        self._build_menu()
        self.tray.show()
        self.apply_settings()
        if is_new or "/einstellungen" in sys.argv or "--settings" in sys.argv:
            QTimer.singleShot(300, self.show_settings)

    # ---------- Einstellungen ----------
    def _build_menu(self):
        m = QMenu()
        m.addAction(tr("menuSettings"), self.show_settings)
        m.addSeparator()
        m.addAction(tr("menuExit"), self.qapp.quit)
        self._menu = m
        self.tray.setContextMenu(m)

    def apply_settings(self):
        s = self.settings
        set_lang(s.ui_lang)
        self._build_menu()
        self.hotkeys.unregister_all()
        self._failed = []
        for name, active, seq in (("claude", s.claude_active, s.hk_claude), ("lt", s.lt_active, s.hk_lt)):
            if active and seq:
                ok = self.hotkeys.register(name, seq)
                log(f"Tastenkombination {name} {seq}: {'ok' if ok else 'BELEGT'}")
                if not ok:
                    self._failed.append((name, seq))
        if self._failed:
            message(tr("hkFail", "\n".join(f"{n}: {q}" for n, q in self._failed)), "warn", wait=False)
            self._retry.start()   # z. B. laeuft noch die alte Version -> automatisch erneut versuchen
        else:
            self._retry.stop()
        self.tray.setToolTip(f"{APP_NAME}\nClaude: {s.hk_claude if s.claude_active else tr('notUsed')}\n"
                             f"LanguageTool: {s.hk_lt if s.lt_active else tr('notUsed')}\n"
                             f"{tr('language')}: {s.corr_lang}")

    def _retry_hotkeys(self):
        still = []
        for name, seq in self._failed:
            if self.hotkeys.register(name, seq):
                log(f"Tastenkombination {name} {seq}: jetzt ok")
                self.notify(f"{seq} ✓")
            else:
                still.append((name, seq))
        self._failed = still
        if not still:
            self._retry.stop()

    def show_settings(self):
        if getattr(self, "_dlg", None) and self._dlg.isVisible():
            self._dlg.activateWindow()
            return
        self._dlg = SettingsDialog(self.settings)
        if self._dlg.exec():
            self.apply_settings()
            s = self.settings
            self.notify(f"Claude: {s.hk_claude if s.claude_active else tr('notUsed')}\n"
                        f"LanguageTool: {s.hk_lt if s.lt_active else tr('notUsed')}\n"
                        f"{tr('language')}: {lang_name(s.corr_lang, s.ui_lang)}", tr("saved"))

    # ---------- Einblendungen ----------
    def notify(self, msg: str, title: str = APP_TITLE):
        if self.settings.show_tray:
            self.tray.showMessage(title, msg, app_icon(), 4000)

    def show_tip(self, msg: str, ms: int = 0):
        if self.settings.show_tip:
            self.tip.show_text(msg, ms)

    def show_count(self, count: int):
        msg = tr("cntDone") if count < 0 else tr("cntNone") if count == 0 else tr("cntOne") if count == 1 else tr("cntMany", count)
        self.notify(msg)
        self.show_tip(msg, 3000)

    # ---------- Zwischenablage ----------
    def _clip_backup(self) -> QMimeData:
        src, copy = self.qapp.clipboard().mimeData(), QMimeData()
        for fmt in src.formats():
            copy.setData(fmt, src.data(fmt))
        return copy

    def _wait_clip_text(self, timeout: float = 1.0) -> str:
        end = time.time() + timeout
        while time.time() < end:
            self.qapp.processEvents()
            t = self.qapp.clipboard().text()
            if t:
                return t
            time.sleep(0.03)
        return ""

    def _copy_selection(self) -> str:
        self.qapp.clipboard().clear()
        self.qapp.processEvents()
        send_ctrl("C")
        return self._wait_clip_text()

    # ---------- Korrektur ----------
    def on_hotkey(self, engine: str):
        log(f"Tastenkombination ausgeloest: {engine} (busy={self.busy})")
        if self.busy:
            return
        if engine == "lt":
            return message(tr("ltSoon"))
        self.busy = True
        wait_modifiers_released()
        self._saved = self._clip_backup()
        self._hwnd = foreground_window()
        self._text = self._copy_selection()
        log(f"Markierung kopiert: {len(self._text)} Zeichen")
        if not self._text:
            self.qapp.clipboard().setMimeData(self._saved)
            self.show_tip(tr("noSel"), 1500)
            self.busy = False
            return
        self.show_tip(tr("correcting", "Claude"))
        prompt = build_prompt(self.settings.corr_lang, " Keep all line breaks and blank lines exactly.")
        threading.Thread(target=self._run_claude, args=(self._text, prompt), daemon=True).start()

    def _run_claude(self, text: str, prompt: str):
        try:
            res, count = extract_result(call_claude(text, prompt))
            self.worker.done.emit(res, count, "")
        except ClaudeError as e:
            self.worker.done.emit("", -1, tr("claudeMissing") if str(e) == "claude-missing" else str(e))
        except Exception as e:   # z. B. Timeout
            self.worker.done.emit("", -1, str(e))

    def _finish(self, result: str, count: int, error: str):
        log(f"Ergebnis: {len(result)} Zeichen, Fehler={count}, Problem={error[:200]!r}")
        try:
            self.tip.hide()
            cb = self.qapp.clipboard()
            if error:
                cb.setMimeData(self._saved)
                message(tr("engineErr", "Claude", error), "warn")
                return
            if not result.strip():
                cb.setMimeData(self._saved)
                return
            # Keine Aenderung -> gar nicht einfuegen
            if result.strip(" \t\r\n") == self._text.strip(" \t\r\n"):
                cb.setMimeData(self._saved)
                self.show_count(0)
                return
            if self._text.endswith("\n"):
                result += "\r\n"
            # Sicherheitspruefung: dasselbe Fenster aktiv und noch exakt derselbe Text markiert?
            unchanged = foreground_window() == self._hwnd and clip_norm(self._copy_selection()) == clip_norm(self._text)
            time.sleep(0.3)   # Quellprogramm die Zwischenablage fertig schreiben lassen
            ok = False
            for _ in range(5):   # nie eine leere/falsche Zwischenablage einfuegen
                cb.setText(result)
                self.qapp.processEvents()
                time.sleep(0.15)
                if clip_norm(cb.text()) == clip_norm(result) and clip_norm(result):
                    ok = True
                    break
                time.sleep(0.2)
            if not ok:
                cb.setMimeData(self._saved)
                message(tr("clipFail"), "warn")
                return
            if not unchanged:
                message(tr("selChanged"), "warn")   # korrigierter Text bleibt in der Zwischenablage
                return
            send_ctrl("V")
            QTimer.singleShot(400, lambda saved=self._saved: cb.setMimeData(saved))
            self.show_count(count)
        finally:
            self.busy = False


def main():
    qapp = QApplication(sys.argv)
    qapp.setQuitOnLastWindowClosed(False)
    qapp.setApplicationName(APP_TITLE)
    lock = QLockFile(str(config.CONFIG_DIR / "app.lock"))
    config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not lock.tryLock(100):
        return 0
    apply_dark(qapp)
    qapp.setWindowIcon(app_icon())
    app = App(qapp)   # noqa: F841 - muss leben, solange die Anwendung laeuft
    return qapp.exec()
