"""Oberflaeche: Darkmode, Einstellungsfenster, Hinweis neben dem Text, Meldungen."""


from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QIcon, QKeySequence, QPainter, QPalette, QPixmap, QFont
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout,
                               QKeySequenceEdit, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget)

from . import APP_NAME, APP_TITLE
from . import languagetool as lt
from .claude import find_claude
from .config import DEFAULT_HK_CLAUDE, DEFAULT_HK_LT, DEFAULT_HK_TASK, Settings, check_hotkeys
from .i18n import tr
from .languages import CORR_LANGS, UI_LANGS, lang_name
from .paths import is_installed_copy


def hk_label(seq: str) -> str:
    """Tastenkombination fuer die Anzeige: Windows 'Ctrl+Alt+Q', macOS '⌃⌥Q'."""
    return QKeySequence(seq).toString(QKeySequence.NativeText) if seq else ""


def ask(text: str, parent: QWidget | None = None) -> bool:
    """Ja/Nein-Frage, True bei Ja."""
    box = QMessageBox(QMessageBox.Question, APP_TITLE, text, QMessageBox.Yes | QMessageBox.No, parent)
    box.setDefaultButton(QMessageBox.Yes)
    box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
    return box.exec() == QMessageBox.Yes

def system_accent(default: str = "#4C8DFF") -> str:
    """Akzentfarbe von Windows (Einstellungen > Personalisierung > Farben), sonst Blau."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as k:
            v = winreg.QueryValueEx(k, "AccentColor")[0]   # Format 0xAABBGGRR
        return f"#{v & 0xFF:02X}{(v >> 8) & 0xFF:02X}{(v >> 16) & 0xFF:02X}"
    except (OSError, ImportError):
        return default


# Fest Blau (Wunsch des Benutzers). Die Windows-Akzentfarbe waere system_accent(), ist aber nicht ueberall blau.
ACCENT = "#3A86FF"


def _check_png() -> str:
    """Haekchen-Grafik fuer die Checkboxen (Qt-Stylesheets brauchen eine Datei).
    PNG statt SVG: In der gebauten .exe fehlt das SVG-Modul von Qt, das Haekchen war dort unsichtbar.
    check@2x.png verwendet Qt automatisch bei hoher Bildschirmaufloesung."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QPen
    from .config import CONFIG_DIR
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    for name, scale in (("check.png", 1), ("check@2x.png", 2)):
        pm = QPixmap(16 * scale, 16 * scale)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("white"), 2 * scale, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.scale(scale, scale)
        p.drawPolyline([QPointF(3.5, 8.5), QPointF(6.5, 11.5), QPointF(12.5, 4.5)])
        p.end()
        pm.save(str(CONFIG_DIR / name), "PNG")
    return (CONFIG_DIR / "check.png").as_posix()


def apply_dark(app: QApplication) -> None:
    """Einheitlicher Darkmode auf allen Systemen (Fusion-Stil + dunkle Palette)."""
    app.setStyle("Fusion")
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)   # dunkle Titelleiste (Qt 6.8+)
    except AttributeError:
        pass
    p = QPalette()
    bg, base, text, dim = QColor("#202020"), QColor("#2B2B2B"), QColor("#E8E8E8"), QColor("#8A8A8A")
    for role, col in ((QPalette.Window, bg), (QPalette.WindowText, text), (QPalette.Base, base),
                      (QPalette.AlternateBase, bg), (QPalette.ToolTipBase, base), (QPalette.ToolTipText, text),
                      (QPalette.Text, text), (QPalette.Button, QColor("#333333")), (QPalette.ButtonText, text),
                      (QPalette.Highlight, QColor(ACCENT)), (QPalette.HighlightedText, QColor("#FFFFFF")),
                      (QPalette.PlaceholderText, dim), (QPalette.Link, QColor(ACCENT))):
        p.setColor(role, col)
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, dim)
    app.setPalette(p)
    app.setStyleSheet(f"""
        QToolTip {{ color: #E8E8E8; background: #2B2B2B; border: 1px solid #444; }}
        QGroupBox {{ border: 1px solid #3A3A3A; border-radius: 6px; margin-top: 10px; padding: 10px 8px 6px 8px; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #BBBBBB; }}
        QPushButton {{ padding: 5px 14px; border-radius: 4px; border: 1px solid #4A4A4A; background: #333; }}
        QPushButton:hover {{ background: #3D3D3D; }}
        QPushButton:default {{ border: 1px solid {ACCENT}; }}
        QMenu {{ background: #2B2B2B; color: #E8E8E8; border: 1px solid #444; }}
        QMenu::item:selected {{ background: {ACCENT}; }}
        QCheckBox {{ spacing: 8px; }}
        QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid #6A6A6A; background: #2B2B2B; }}
        QCheckBox::indicator:hover {{ border: 1px solid {ACCENT}; }}
        QCheckBox::indicator:checked {{ background: {ACCENT}; border: 1px solid {ACCENT}; image: url({_check_png()}); }}
        QCheckBox::indicator:disabled {{ border: 1px solid #444; background: #252525; }}
    """)


def app_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(ACCENT))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)
    p.setPen(QColor("white"))
    p.setFont(QFont("Segoe UI", 30, QFont.Bold))
    p.drawText(pm.rect(), Qt.AlignCenter, "R")
    p.end()
    return QIcon(pm)


_open_boxes: list[QMessageBox] = []


def message(text: str, kind: str = "info", parent: QWidget | None = None, wait: bool = True) -> None:
    """Dunkle Meldung. wait=False: blockiert nicht (z. B. Hinweise beim Start)."""
    box = QMessageBox(parent)
    box.setWindowTitle(APP_TITLE)
    box.setText(text)
    box.setIcon({"warn": QMessageBox.Warning, "error": QMessageBox.Critical}.get(kind, QMessageBox.Information))
    box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
    if wait:
        box.exec()
        return
    box.setAttribute(Qt.WA_DeleteOnClose)
    _open_boxes.append(box)
    box.finished.connect(lambda *_: _open_boxes.remove(box) if box in _open_boxes else None)
    box.show()


class TipWindow(QLabel):
    """Kleiner Hinweis neben dem Mauszeiger, nimmt dem aktiven Fenster nie den Fokus weg."""

    def __init__(self):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet("QLabel { color: #E8E8E8; background: #2B2B2B; border: 1px solid #4A4A4A;"
                           " border-radius: 4px; padding: 4px 8px; }")
        self._timer = QTimer(self, singleShot=True, timeout=self.hide)

    def show_text(self, text: str, ms: int = 0) -> None:
        self.setText(text)
        self.adjustSize()
        pos = QCursor.pos()
        self.move(pos.x() + 16, pos.y() + 20)
        self.show()
        self._timer.stop()
        if ms:
            self._timer.start(ms)


class DoneMark(QWidget):
    """Kleines gruenes Kaestchen neben dem Mauszeiger: «Aufgabe an Claude» ist fertig (Testmodus).
    Nimmt weder Fokus noch Mausklicks und verschwindet von selbst."""
    SIZE, MS = 14, 2000

    def __init__(self):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(self.SIZE, self.SIZE)
        self._timer = QTimer(self, singleShot=True, interval=self.MS, timeout=self.hide)

    def paintEvent(self, _event) -> None:
        QPainter(self).fillRect(self.rect(), QColor("#2ECC40"))

    def flash(self) -> None:
        pos = QCursor.pos()
        x, y = pos.x() + 16, pos.y() + 20
        screen = QGuiApplication.screenAt(pos)
        if screen:   # am Bildschirmrand nicht ausserhalb anzeigen
            r = screen.geometry()
            x, y = min(x, r.right() - self.SIZE), min(y, r.bottom() - self.SIZE)
        self.move(x, y)
        self.show()
        self._timer.start()


class SettingsDialog(QDialog):
    """open_setup: oeffnet den Einrichtungsassistenten (Komponenten installieren/entfernen)."""

    def __init__(self, s: Settings, open_setup=None, on_prerelease=None, on_restart=None):
        super().__init__(None, Qt.WindowStaysOnTopHint)
        self.s = s
        self.open_setup = open_setup
        self.on_prerelease, self.on_restart = on_prerelease, on_restart
        self.setWindowTitle(f"{APP_TITLE} – {tr('settings')}")
        self.setWindowIcon(app_icon())
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("intro")))

        # Sprachen
        langs = QGroupBox(tr("language"))
        fl = QFormLayout(langs)
        self.ui_lang = QComboBox()
        for code, name in UI_LANGS:
            self.ui_lang.addItem(name, code)
        self.ui_lang.setCurrentIndex([c for c, _ in UI_LANGS].index(s.ui_lang))
        self.corr_lang = QComboBox()
        for l in CORR_LANGS:
            self.corr_lang.addItem(lang_name(l.code, s.ui_lang), l.code)
        self.corr_lang.setCurrentIndex([l.code for l in CORR_LANGS].index(s.corr_lang))
        fl.addRow(tr("uiLang") + ":", self.ui_lang)
        fl.addRow(tr("corrLang") + ":", self.corr_lang)
        lay.addWidget(langs)

        # Engines
        self.cb_claude, self.hk_claude = self._engine(lay, "Claude", tr("useClaude"), s.claude_active, s.hk_claude)
        self.cb_lt, self.hk_lt = self._engine(lay, "LanguageTool", tr("useLt"), s.lt_active, s.hk_lt, tr("ltInfo"))

        # Einblendungen
        notif = QGroupBox(tr("notif"))
        nl = QVBoxLayout(notif)
        self.cb_tray = QCheckBox(tr("showTray"))
        self.cb_tray.setChecked(s.show_tray)
        self.cb_tip = QCheckBox(tr("showTip"))
        self.cb_tip.setChecked(s.show_tip)
        nl.addWidget(self.cb_tray)
        nl.addWidget(self.cb_tip)
        self.cb_auto = QCheckBox(tr("autostart") + ("" if is_installed_copy() else "  " + tr("autostartDev")))
        self.cb_auto.setChecked(s.autostart)
        self.cb_auto.setEnabled(is_installed_copy())
        nl.addWidget(self.cb_auto)
        lay.addWidget(notif)

        # Testmodus: keine Einblendungen, dafuer die Taste «Aufgabe an Claude»
        self.cb_test, self.hk_task = self._engine(lay, tr("testMode"), tr("useTest"), s.test_mode, s.hk_task,
                                                  tr("testInfo"), tr("taskKey"))
        self.cb_done = QCheckBox(tr("showDone"))
        self.cb_done.setChecked(s.show_done)
        self.cb_done.setEnabled(s.test_mode)
        self.cb_test.toggled.connect(self.cb_done.setEnabled)
        self.cb_test.parentWidget().layout().insertWidget(2, self.cb_done)   # unter das Tastenfeld
        for cb in (self.cb_tray, self.cb_tip):
            cb.setDisabled(s.test_mode)
            self.cb_test.toggled.connect(cb.setDisabled)

        info = QLabel(tr("privacy") + "\n\n" + APP_NAME)
        info.setStyleSheet("color: #8A8A8A; font-size: 8pt;")
        lay.addWidget(info)

        btns = QHBoxLayout()
        ok = QPushButton(tr("save"))
        ok.setDefault(True)
        reset = QPushButton(tr("defaults"))
        cancel = QPushButton(tr("cancel"))
        btns.addWidget(ok)
        btns.addWidget(reset)
        if open_setup:
            comp = QPushButton(tr("components"))
            comp.clicked.connect(self._to_setup)
            btns.addWidget(comp)
        btns.addStretch()
        btns.addWidget(cancel)
        lay.addLayout(btns)
        # Programm: Vorabversion und Neustart (ohne die Einstellungen zu speichern)
        if on_prerelease or on_restart:
            prog = QHBoxLayout()
            if on_prerelease:
                pre = QPushButton(tr("preBtn"))
                pre.setToolTip(tr("preTip"))
                pre.setEnabled(is_installed_copy())
                pre.clicked.connect(lambda: self._close_then(self.on_prerelease))
                prog.addWidget(pre)
            if on_restart:
                rs = QPushButton(tr("restartBtn"))
                rs.setToolTip(tr("restartTip"))
                rs.clicked.connect(lambda: self._close_then(self.on_restart))
                prog.addWidget(rs)
            prog.addStretch()
            lay.addLayout(prog)
        ok.clicked.connect(self._save)
        cancel.clicked.connect(self.reject)
        reset.clicked.connect(lambda: (self.hk_claude.setKeySequence(QKeySequence(DEFAULT_HK_CLAUDE)),
                                       self.hk_lt.setKeySequence(QKeySequence(DEFAULT_HK_LT)),
                                       self.hk_task.setKeySequence(QKeySequence(DEFAULT_HK_TASK))))
        self.setMinimumWidth(500)

    def _engine(self, lay, title, label, active, seq, extra="", key_label=""):
        box = QGroupBox(title)
        bl = QVBoxLayout(box)
        cb = QCheckBox(label)
        cb.setChecked(active)
        row = QHBoxLayout()
        hk = QKeySequenceEdit(QKeySequence(seq))
        hk.setMaximumSequenceLength(1)
        hk.setClearButtonEnabled(True)
        row.addWidget(QLabel((key_label or tr("hotkey")) + ":"))
        row.addWidget(hk, 1)
        bl.addWidget(cb)
        bl.addLayout(row)
        if extra:
            e = QLabel(extra)
            e.setWordWrap(True)
            e.setStyleSheet("color: #8A8A8A; font-size: 8pt;")
            e.ensurePolished()
            e.setMinimumHeight(e.heightForWidth(440))   # sonst wird mehrzeiliger Text abgeschnitten
            bl.addWidget(e)
        hk.setEnabled(active)
        cb.toggled.connect(hk.setEnabled)
        lay.addWidget(box)
        return cb, hk

    @staticmethod
    def _seq(edit: QKeySequenceEdit) -> str:
        return edit.keySequence().toString(QKeySequence.PortableText)

    def _save(self):
        use_cl, use_lt = self.cb_claude.isChecked(), self.cb_lt.isChecked()
        c, l = self._seq(self.hk_claude), self._seq(self.hk_lt)
        test, t = self.cb_test.isChecked(), self._seq(self.hk_task)
        problem = check_hotkeys(Settings(claude_active=use_cl, hk_claude=c, lt_active=use_lt, hk_lt=l,
                                         test_mode=test, hk_task=t))
        if problem:
            return message(tr(*problem), "warn", self)
        # Gewaehlt, aber nicht installiert -> Einrichtungsassistent anbieten, sonst bleibt die Engine aus
        if use_cl and not find_claude():
            if self.open_setup and ask(tr("claudeSetupAsk"), self):
                return self._to_setup()
            use_cl = False
            self.cb_claude.setChecked(False)
        if use_lt and not lt.installed():
            if self.open_setup and ask(tr("ltSetupAsk"), self):
                return self._to_setup()
            use_lt = False
            self.cb_lt.setChecked(False)
        if not (use_cl and c) and not (use_lt and l):
            return message(tr("needOne"), "warn", self)
        if test and t and not find_claude():   # im Testmodus kaeme spaeter keine Meldung -> jetzt hinweisen
            message(tr("taskNoClaude"), "warn", self)
        s = self.s
        s.test_mode, s.hk_task, s.show_done = test, t, self.cb_done.isChecked()
        s.ui_lang, s.corr_lang = self.ui_lang.currentData(), self.corr_lang.currentData()
        s.claude_active, s.hk_claude, s.lt_active, s.hk_lt = use_cl, c, use_lt, l
        s.show_tray, s.show_tip = self.cb_tray.isChecked(), self.cb_tip.isChecked()
        s.autostart = self.cb_auto.isChecked()
        s.save()
        self.accept()

    def _close_then(self, fn):
        """Fenster schliessen (ohne Speichern), dann fn im Haupt-Thread ausfuehren."""
        self.reject()
        QTimer.singleShot(0, fn)

    def _to_setup(self):
        """Einstellungsfenster schliessen (ohne Speichern) und den Assistenten oeffnen."""
        self.reject()
        QTimer.singleShot(0, self.open_setup)
