"""Einrichtungsassistent (ab v2.1.3): Auswahl, Installation mit Fortschritt, Zusammenfassung.

Aufruf: Rechtschreibung --setup (Einrichten.ps1/.sh), beim ersten Start und ueber das Tray-Menue
«Komponenten verwalten …». Die Schritte laufen im Hintergrund-Thread, das Fenster bleibt bedienbar:
 - Claude Code CLI: offizielles Installationsprogramm (install.ps1 / install.sh) als Unterprozess ohne Fenster
 - Anmeldung bei Claude: «claude auth login» sichtbar in einer Konsole bzw. im Terminal, der Assistent
   wartet, bis «claude auth status» die Anmeldung meldet
 - LanguageTool: Java 17 (falls keines vorhanden: Eclipse Temurin JRE nach LanguageTool\\jre, ohne
   Administratorrechte) und LanguageTool-stable.zip, beides mit Fortschritt
Die reinen Funktionen oben (ohne Fenster und Netzwerk) sind in tests/test_logic.py getestet."""

import json
import os
import platform
import re
import shutil
import subprocess
import tarfile
import tempfile
import threading
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QPlainTextEdit, QProgressBar, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from . import APP_NAME, APP_TITLE
from . import languagetool as lt
from .claude import find_claude
from .config import DEFAULT_HK_CLAUDE, DEFAULT_HK_LT, Settings
from .i18n import set_lang, tr
from .languages import CORR_LANGS, UI_LANGS, lang_name
from .paths import LT_DIR, SYSTEM, is_installed_copy
from .sysplat import plat
from .ui import app_icon

LT_URL = "https://languagetool.org/download/LanguageTool-stable.zip"
CLAUDE_INSTALL = {
    "windows": ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                "irm https://claude.ai/install.ps1 | iex"],
    "macos": ["/bin/bash", "-c", "curl -fsSL https://claude.ai/install.sh | bash"],
}
LOGIN_TIMEOUT = 600   # Sekunden, die der Assistent auf die Anmeldung im Browser wartet
STEPS = ("claude_install", "claude_login", "lt_install", "lt_remove", "apply")
STEP_TEXT = {"claude_install": "stepClaudeInstall", "claude_login": "stepClaudeLogin",
             "lt_install": "stepLtInstall", "lt_remove": "stepLtRemove", "apply": "stepApply"}
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


# ====================================================================
# Reine Logik (getestet)
# ====================================================================
@dataclass
class Choice:
    claude: bool = True
    lt: bool = False
    remove_lt: bool = False
    autostart: bool = True
    start_menu: bool = True
    ui_lang: str = "en"
    corr_lang: str = "en-US"


@dataclass
class State:
    """Was auf dem Geraet schon vorhanden ist. logged_in: None = unbekannt."""
    claude_path: str | None = None
    logged_in: bool | None = None
    lt_installed: bool = False


@dataclass
class Result:
    """Ergebnis eines Schritts: ok, skipped, failed, cancelled (+ Fehlertext)."""
    step: str
    status: str
    detail: str = ""


def validate(c: Choice) -> str:
    """'' = in Ordnung, sonst Schluessel des Fehlertexts."""
    return "" if (c.claude or c.lt) else "wizNeedOne"


def plan_steps(c: Choice, st: State) -> list[str]:
    """Schritte in der Reihenfolge der Ausfuehrung. 'apply' (Einstellungen speichern) kommt immer zuletzt."""
    steps = []
    if c.claude:
        if not st.claude_path:
            steps += ["claude_install", "claude_login"]
        elif st.logged_in is not True:
            steps.append("claude_login")
    if c.lt and not st.lt_installed:
        steps.append("lt_install")
    if not c.lt and c.remove_lt and st.lt_installed:
        steps.append("lt_remove")
    steps.append("apply")
    return steps


def parse_auth_status(out: str) -> bool | None:
    """Ausgabe von «claude auth status» (JSON, aeltere Versionen Text) -> angemeldet ja/nein/unbekannt."""
    out = (out or "").strip()
    try:
        d = json.loads(out)
        if isinstance(d, dict) and "loggedIn" in d:
            return bool(d["loggedIn"])
    except ValueError:
        pass
    m = re.search(r'"loggedIn"\s*:\s*(true|false)', out)
    if m:
        return m.group(1) == "true"
    low = out.lower()
    if "not logged in" in low or "not authenticated" in low:
        return False
    if "logged in" in low:
        return True
    return None


def java_major(version_output: str) -> int:
    """'openjdk version "17.0.9"' -> 17, 'java version "1.8.0_391"' -> 8, unbekannt -> 0."""
    m = re.search(r'version "(\d+)(?:\.(\d+))?', version_output or "")
    if not m:
        return 0
    major = int(m.group(1))
    return int(m.group(2) or 0) if major == 1 else major


def jre_url(system: str, machine: str) -> str:
    """Eclipse Temurin JRE 17 (Adoptium-API): Zip fuer Windows, tar.gz fuer macOS."""
    arch = "aarch64" if machine.lower() in ("arm64", "aarch64") else "x64"
    osname = "windows" if system == "windows" else "mac"
    return f"https://api.adoptium.net/v3/binary/latest/17/ga/{osname}/{arch}/jre/hotspot/normal/eclipse"


def java_in(jre_dir: Path, system: str) -> Path | None:
    """Java-Programm in einer entpackten Temurin-JRE: Windows javaw.exe, macOS Contents/Home/bin/java."""
    if not jre_dir.is_dir():
        return None
    pattern = "*/bin/javaw.exe" if system == "windows" else "*/Contents/Home/bin/java"
    for p in sorted(jre_dir.glob(pattern)):
        return p
    return None


def console_java(java: str) -> str:
    """javaw.exe gibt keine Version aus: dafuer java.exe im selben Ordner verwenden."""
    p = Path(java)
    if p.name.lower() == "javaw.exe" and (p.parent / "java.exe").exists():
        return str(p.parent / "java.exe")
    return java


def first_choice(s: Settings, first: bool, st: State, env: dict | None = None) -> Choice:
    """Vorbelegung: beim ersten Start Claude an (ausser RS_NO_CLAUDE), sonst die gespeicherten Einstellungen."""
    env = os.environ if env is None else env
    if first:
        claude = not env.get("RS_NO_CLAUDE")
        lt_on = st.lt_installed or not claude
    else:
        claude, lt_on = s.claude_active, s.lt_active
    return Choice(claude=claude, lt=lt_on, autostart=s.autostart, start_menu=s.start_menu,
                  ui_lang=s.ui_lang, corr_lang=s.corr_lang)


def apply_choice(s: Settings, c: Choice, claude_ready: bool, lt_ready: bool) -> Settings:
    """Auswahl in die Einstellungen uebernehmen. Eine Engine wird nur aktiv, wenn sie auch bereit ist."""
    s.ui_lang, s.corr_lang = c.ui_lang, c.corr_lang
    s.claude_active = c.claude and claude_ready
    s.lt_active = c.lt and lt_ready
    if s.claude_active and not s.hk_claude:
        s.hk_claude = DEFAULT_HK_CLAUDE
    if s.lt_active and not s.hk_lt:
        s.hk_lt = DEFAULT_HK_LT
    s.autostart, s.start_menu = c.autostart, c.start_menu
    return s


# ====================================================================
# Pruefen und Installieren (laeuft im Hintergrund-Thread)
# ====================================================================
class Cancelled(Exception):
    pass


def _run(args: list[str], timeout: float = 30) -> tuple[int, str]:
    r = subprocess.run(args, capture_output=True, timeout=timeout, creationflags=plat.NO_WINDOW)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def auth_status(exe: str) -> bool | None:
    try:
        _, out = _run([exe, "auth", "status"], timeout=30)
        return parse_auth_status(out)
    except Exception:
        return None


def detect() -> State:
    exe = find_claude()
    return State(claude_path=exe, logged_in=auth_status(exe) if exe else None, lt_installed=lt.installed())


def java_version(java: str) -> int:
    try:
        return java_major(_run([console_java(java), "-version"], timeout=30)[1])
    except Exception:
        return 0


class Runner(QObject):
    """Fuehrt die Schritte nacheinander aus. Signale gehen in den Haupt-Thread (Qt stellt sie dort zu)."""
    step = Signal(str, str)        # Schritt, Zustand (run/ok/skipped/failed/cancelled)
    log = Signal(str)              # Zeile fuer das Protokollfeld
    progress = Signal(int)         # 0..100, -1 = unbestimmt
    finished = Signal(object)      # list[Result]

    def __init__(self, steps: list[str]):
        super().__init__()
        self.steps = [s for s in steps if s != "apply"]   # 'apply' macht das Fenster im Haupt-Thread
        self.cancel = threading.Event()
        self.skip_login = threading.Event()

    def start(self) -> None:
        threading.Thread(target=self._main, daemon=True).start()

    def _main(self) -> None:
        results = []
        for name in self.steps:
            if self.cancel.is_set():
                results.append(Result(name, "cancelled"))
                self.step.emit(name, "cancelled")
                continue
            self.step.emit(name, "run")
            self.progress.emit(-1)
            try:
                status = getattr(self, "_" + name)() or "ok"
                results.append(Result(name, status))
            except Cancelled:
                results.append(Result(name, "cancelled"))
            except Exception as e:
                msg = str(e) or e.__class__.__name__
                self.log.emit("✗ " + msg)
                results.append(Result(name, "failed", msg))
            self.step.emit(name, results[-1].status)
        self.progress.emit(100)
        self.finished.emit(results)

    # ---------- Hilfen ----------
    def _stream(self, args: list[str]) -> int:
        """Unterprozess ohne Fenster, Ausgabe zeilenweise ins Protokollfeld."""
        p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             creationflags=plat.NO_WINDOW)
        for raw in iter(p.stdout.readline, b""):
            line = _ANSI.sub("", raw.decode("utf-8", "replace")).strip()
            if line:
                self.log.emit(line)
            if self.cancel.is_set():
                p.kill()
                raise Cancelled()
        return p.wait()

    def _download(self, url: str, dest: Path, label: str) -> None:
        self.log.emit(f"{label}: {url}")
        with urllib.request.urlopen(url, timeout=60) as r, dest.open("wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done, last = 0, -1
            while True:
                if self.cancel.is_set():
                    raise Cancelled()
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                pct = int(done * 100 / total) if total else -1
                if pct != last:
                    last = pct
                    self.progress.emit(pct)
                    self.log.emit("\r" + tr("wizDownload", label, done // 1_048_576,
                                            total // 1_048_576 if total else "?"))

    # ---------- Schritte ----------
    def _claude_install(self) -> str:
        self.log.emit(tr("wizClaudeInstalling"))
        code = self._stream(CLAUDE_INSTALL[SYSTEM])
        exe = find_claude()
        if not exe:
            raise RuntimeError(tr("errClaudeInstall", code))
        self.log.emit(f"Claude Code: {exe}")
        # Der Befehl «claude» im Terminal: Installationsordner im Benutzer-PATH ergaenzen (nur Windows noetig)
        try:
            if plat.add_user_path(str(Path(exe).parent)):
                self.log.emit(tr("wizPathAdded", Path(exe).parent))
        except Exception as e:
            self.log.emit(f"PATH: {e}")
        return "ok"

    def _claude_login(self) -> str:
        exe = find_claude()
        if not exe:
            raise RuntimeError(tr("claudeMissing"))
        if auth_status(exe) is True:
            self.log.emit(tr("stLoggedIn"))
            return "ok"
        self.log.emit(tr("wizLoginHint"))
        plat.run_in_terminal([exe, "auth", "login"])
        end = time.time() + LOGIN_TIMEOUT
        while time.time() < end:
            for _ in range(6):   # alle 3 s pruefen, dazwischen auf Abbruch reagieren
                if self.cancel.is_set():
                    raise Cancelled()
                if self.skip_login.is_set():
                    return "skipped"
                time.sleep(0.5)
            if auth_status(exe) is True:
                self.log.emit(tr("stLoggedIn"))
                return "ok"
        raise RuntimeError(tr("errLoginTimeout"))

    def _find_java17(self) -> str | None:
        for cand in (lt.find_java(), java_in(LT_DIR / "jre", SYSTEM)):
            if cand and Path(cand).exists():
                v = java_version(str(cand))
                if v >= 17:
                    self.log.emit(tr("wizJavaFound", v, cand))
                    return str(cand)
        return None

    def _lt_install(self) -> str:
        LT_DIR.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="rs_setup_"))
        try:
            java = self._find_java17()
            if not java:
                jre = LT_DIR / "jre"
                shutil.rmtree(jre, ignore_errors=True)
                jre.mkdir(parents=True)
                archive = tmp / ("jre.zip" if SYSTEM == "windows" else "jre.tar.gz")
                self._download(jre_url(SYSTEM, platform.machine()), archive, "Java 17")
                self.log.emit(tr("wizExtract", "Java 17"))
                self.progress.emit(-1)
                if SYSTEM == "windows":
                    with zipfile.ZipFile(archive) as z:
                        z.extractall(jre)
                else:
                    with tarfile.open(archive) as t:
                        t.extractall(jre, filter="data")
                found = java_in(jre, SYSTEM)
                if not found or java_version(str(found)) < 17:
                    raise RuntimeError(tr("errJava"))
                java = str(found)
                self.log.emit(tr("wizJavaFound", 17, java))
            if not lt.find_jar():
                archive = tmp / "LanguageTool.zip"
                self._download(LT_URL, archive, "LanguageTool")
                self.log.emit(tr("wizExtract", "LanguageTool"))
                with zipfile.ZipFile(archive) as z:
                    names = z.namelist()
                    for i, n in enumerate(names):
                        if self.cancel.is_set():
                            raise Cancelled()
                        z.extract(n, LT_DIR)
                        if i % 200 == 0:
                            self.progress.emit(int(i * 100 / len(names)))
            (LT_DIR / "java.txt").write_text(java, encoding="utf-8")
            if not lt.installed():
                raise RuntimeError(tr("ltMissing"))
            self.log.emit(f"LanguageTool: {LT_DIR}")
            return "ok"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _lt_remove(self) -> str:
        lt.stop_server()
        time.sleep(1)   # Java-Prozess gibt die Dateien frei
        shutil.rmtree(LT_DIR)
        self.log.emit(tr("wizRemoved", LT_DIR))
        return "ok"


# ====================================================================
# Fenster
# ====================================================================
DIM = "color: #8A8A8A; font-size: 8pt;"
MARK = {"wait": "○", "run": "…", "ok": "✓", "skipped": "–", "failed": "✗", "cancelled": "–"}
COLOR = {"ok": "#5BC17E", "failed": "#E5484D", "run": "#3A86FF"}


class SetupWizard(QDialog):
    """first=True: Einrichten nach der Installation (Schlussknopf «Rechtschreibung starten»)."""

    def __init__(self, s: Settings, first: bool = False):
        super().__init__(None, Qt.WindowStaysOnTopHint)
        self.s, self.first = s, first
        self.state: State | None = None
        self.choice = first_choice(s, first, State(lt_installed=lt.installed()))
        self.results: list[Result] = []
        self.runner: Runner | None = None
        self.setWindowIcon(app_icon())
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack)
        self._build_choice()
        self._detected = _Signal()
        self._detected.done.connect(self._on_detected)
        threading.Thread(target=lambda: self._detected.done.emit(detect()), daemon=True).start()

    # ---------- Seite 1: Auswahl ----------
    def _build_choice(self) -> None:
        old = self.stack.widget(0)
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        self.setWindowTitle(f"{APP_TITLE} – {tr('wizTitle')}")
        intro = QLabel(tr("wizIntro"))
        intro.setWordWrap(True)
        lay.addWidget(intro)

        c = self.choice
        langs = QGroupBox(tr("language"))
        fl = QFormLayout(langs)
        self.ui_lang = QComboBox()
        for code, name in UI_LANGS:
            self.ui_lang.addItem(name, code)
        self.ui_lang.setCurrentIndex([code for code, _ in UI_LANGS].index(c.ui_lang))
        self.corr_lang = QComboBox()
        for l in CORR_LANGS:
            self.corr_lang.addItem(lang_name(l.code, c.ui_lang), l.code)
        self.corr_lang.setCurrentIndex([l.code for l in CORR_LANGS].index(c.corr_lang))
        fl.addRow(tr("uiLang") + ":", self.ui_lang)
        fl.addRow(tr("corrLang") + ":", self.corr_lang)
        lay.addWidget(langs)

        box = QGroupBox("Claude")
        bl = QVBoxLayout(box)
        self.cb_claude = QCheckBox(tr("wizClaude"))
        self.cb_claude.setChecked(c.claude)
        self.st_claude = QLabel()
        bl.addLayout(_row(self.cb_claude, self.st_claude))
        bl.addWidget(_dim(tr("wizClaudeInfo")))
        lay.addWidget(box)

        box = QGroupBox("LanguageTool")
        bl = QVBoxLayout(box)
        self.cb_lt = QCheckBox(tr("wizLt"))
        self.cb_lt.setChecked(c.lt)
        self.st_lt = QLabel()
        bl.addLayout(_row(self.cb_lt, self.st_lt))
        bl.addWidget(_dim(tr("wizLtInfo")))
        self.cb_remove = QCheckBox(tr("wizLtRemove"))
        self.cb_remove.setChecked(c.remove_lt)
        bl.addWidget(self.cb_remove)
        lay.addWidget(box)

        box = QGroupBox(tr("wizOptions"))
        bl = QVBoxLayout(box)
        self.cb_auto = QCheckBox(tr("autostart") + ("" if is_installed_copy() else "  " + tr("autostartDev")))
        self.cb_auto.setChecked(c.autostart)
        self.cb_auto.setEnabled(is_installed_copy())
        bl.addWidget(self.cb_auto)
        self.cb_menu = QCheckBox(tr("wizStartMenu") + ("" if is_installed_copy() else "  " + tr("autostartDev")))
        self.cb_menu.setChecked(c.start_menu)
        self.cb_menu.setEnabled(is_installed_copy())
        self.cb_menu.setVisible(SYSTEM == "windows")   # macOS: kein Startmenue
        bl.addWidget(self.cb_menu)
        lay.addWidget(box)

        self.err = QLabel()
        self.err.setStyleSheet("color: #E5484D;")
        lay.addWidget(self.err)
        btns = QHBoxLayout()
        go = QPushButton(tr("wizGo"))
        go.setDefault(True)
        cancel = QPushButton(tr("cancel"))
        btns.addStretch()
        btns.addWidget(go)
        btns.addWidget(cancel)
        lay.addLayout(btns)
        go.clicked.connect(self._start)
        cancel.clicked.connect(self.reject)
        self.ui_lang.currentIndexChanged.connect(self._lang_changed)
        self.cb_lt.toggled.connect(self._update_states)
        self.cb_claude.toggled.connect(lambda _: self.err.clear())

        if old is not None:
            self.stack.removeWidget(old)
            old.deleteLater()
        self.stack.insertWidget(0, page)
        self.stack.setCurrentIndex(0)
        self._update_states()

    def _read_choice(self) -> Choice:
        return Choice(claude=self.cb_claude.isChecked(), lt=self.cb_lt.isChecked(),
                      remove_lt=self.cb_remove.isChecked() and not self.cb_lt.isChecked(),
                      autostart=self.cb_auto.isChecked(), start_menu=self.cb_menu.isChecked(),
                      ui_lang=self.ui_lang.currentData(), corr_lang=self.corr_lang.currentData())

    def _lang_changed(self) -> None:
        self.choice = self._read_choice()
        set_lang(self.choice.ui_lang)
        self._build_choice()

    def _on_detected(self, st: State) -> None:
        self.state = st
        self._update_states()

    def _update_states(self, *_):
        st = self.state
        if st is None:
            self.st_claude.setText(tr("stChecking"))
            self.st_lt.setText(tr("stChecking"))
            self.cb_remove.setVisible(False)
            return
        if not st.claude_path:
            txt = tr("stMissing")
        else:
            txt = tr({True: "stLoggedIn", False: "stLoggedOut", None: "stUnknown"}[st.logged_in])
        self.st_claude.setText(txt)
        self.st_lt.setText(tr("stInstalled") if st.lt_installed else tr("stMissing"))
        self.cb_remove.setVisible(st.lt_installed and not self.cb_lt.isChecked())
        self.err.clear()

    # ---------- Seite 2: Fortschritt ----------
    def _start(self) -> None:
        c = self._read_choice()
        key = validate(c)
        if key:
            self.err.setText(tr(key))
            return
        if self.state is None:   # Pruefung laeuft noch: kurz synchron nachholen
            self.state = detect()
        self.choice = c
        steps = plan_steps(c, self.state)
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(QLabel(tr("wizProgress")))
        self.rows: dict[str, QLabel] = {}
        for name in steps:
            lab = QLabel()
            self.rows[name] = lab
            lay.addWidget(lab)
            self._set_row(name, "wait")
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.setStyleSheet("QProgressBar { border: 1px solid #3A3A3A; border-radius: 4px; background: #2B2B2B; }"
                               "QProgressBar::chunk { background: #3A86FF; border-radius: 3px; }")
        lay.addWidget(self.bar)
        self.logview = QPlainTextEdit()
        self.logview.setReadOnly(True)
        self.logview.setMaximumBlockCount(500)
        f = QFont("Consolas" if SYSTEM == "windows" else "Menlo")
        f.setPointSize(9)
        self.logview.setFont(f)
        self.logview.setMinimumHeight(180)
        lay.addWidget(self.logview, 1)
        btns = QHBoxLayout()
        self.btn_skip = QPushButton(tr("wizSkip"))
        self.btn_skip.setVisible(False)
        self.btn_cancel = QPushButton(tr("cancel"))
        btns.addWidget(self.btn_skip)
        btns.addStretch()
        btns.addWidget(self.btn_cancel)
        lay.addLayout(btns)
        self.stack.addWidget(page)
        self.stack.setCurrentWidget(page)

        self.runner = Runner(steps)
        self.runner.step.connect(self._on_step)
        self.runner.log.connect(self._on_log)
        self.runner.progress.connect(self._on_progress)
        self.runner.finished.connect(self._on_finished)
        self.btn_skip.clicked.connect(self.runner.skip_login.set)
        self.btn_cancel.clicked.connect(self._cancel)
        self.runner.start()

    def _set_row(self, name: str, status: str) -> None:
        color = COLOR.get(status, "#BBBBBB" if status == "wait" else "#8A8A8A")
        self.rows[name].setText(f"<span style='color:{color}'>{MARK[status]}</span>&nbsp;&nbsp;{tr(STEP_TEXT[name])}")

    def _on_step(self, name: str, status: str) -> None:
        self._set_row(name, status)
        self.btn_skip.setVisible(name == "claude_login" and status == "run")

    def _on_log(self, line: str) -> None:
        if line.startswith("\r"):   # Fortschrittszeile ersetzt die vorherige Fortschrittszeile
            cur = self.logview.textCursor()
            cur.movePosition(QTextCursor.End)
            cur.select(QTextCursor.BlockUnderCursor)
            if "MB" in cur.selectedText():
                cur.removeSelectedText()
            self.logview.appendPlainText(line[1:])
        else:
            self.logview.appendPlainText(line)
        self.logview.verticalScrollBar().setValue(self.logview.verticalScrollBar().maximum())

    def _on_progress(self, pct: int) -> None:
        if pct < 0:
            self.bar.setRange(0, 0)
        else:
            self.bar.setRange(0, 100)
            self.bar.setValue(pct)

    def _cancel(self) -> None:
        if self.runner:
            self.runner.cancel.set()
            self.btn_cancel.setEnabled(False)
            self._on_log(tr("wizCancelling"))

    def reject(self) -> None:
        if self.runner and self.stack.currentIndex() == 1:   # laeuft noch: erst abbrechen
            self._cancel()
            return
        if self.results:   # Zusammenfassung: Einstellungen sind gespeichert, Schliessen = fertig
            self.accept()
            return
        super().reject()

    # ---------- Seite 3: Zusammenfassung ----------
    def _on_finished(self, results: list[Result]) -> None:
        self.runner = None
        claude_ready = bool(find_claude())
        lt_ready = lt.installed()
        apply_choice(self.s, self.choice, claude_ready, lt_ready)
        set_lang(self.s.ui_lang)
        try:
            self.s.save()
            results.append(Result("apply", "ok"))
        except OSError as e:
            results.append(Result("apply", "failed", str(e)))
        if "apply" in self.rows:
            self._set_row("apply", results[-1].status)
        self.results = results

        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        title = QLabel(tr("wizSummary"))
        title.setStyleSheet("font-weight: bold;")
        lay.addWidget(title)
        lines = []
        for r in results:
            word = {"ok": tr("wizOk"), "skipped": tr("wizSkipped"), "cancelled": tr("wizCancelled"),
                    "failed": tr("wizFailed", r.detail)}[r.status]
            color = COLOR.get(r.status, "#8A8A8A")
            lines.append(f"<span style='color:{color}'>{MARK[r.status]}</span>&nbsp;&nbsp;"
                         f"{tr(STEP_TEXT[r.step])}: {_esc(word)}")
        s = self.s
        lines.append("")
        lines.append(f"Claude: {tr('wizActive') if s.claude_active else tr('notUsed')}")
        lines.append(f"LanguageTool: {tr('wizActive') if s.lt_active else tr('notUsed')}")
        if s.claude_active and any(r.step == "claude_login" and r.status != "ok" for r in results):
            lines.append(_esc(tr("wizLoginLater")))
        if not (s.claude_active or s.lt_active):
            lines.append(f"<span style='color:#E5484D'>{_esc(tr('wizNoEngine'))}</span>")
        if plat.missing_permissions() and tr("wizAxHint"):
            lines.append(_esc(tr("wizAxHint")))
        summary = QLabel("<br>".join(lines))
        summary.setWordWrap(True)
        summary.setTextFormat(Qt.RichText)
        lay.addWidget(summary)
        log = QPlainTextEdit(self.logview.toPlainText())
        log.setReadOnly(True)
        log.setFont(self.logview.font())
        log.setMaximumHeight(140)
        lay.addWidget(log)
        lay.addWidget(_dim(APP_NAME))
        btns = QHBoxLayout()
        done = QPushButton(tr("wizStartApp") if self.first else tr("wizClose"))
        done.setDefault(True)
        done.clicked.connect(self.accept)
        btns.addStretch()
        btns.addWidget(done)
        lay.addLayout(btns)
        self.stack.addWidget(page)
        self.stack.setCurrentWidget(page)


class _Signal(QObject):
    done = Signal(object)


def _row(cb: QCheckBox, status: QLabel) -> QHBoxLayout:
    status.setStyleSheet("color: #BBBBBB;")
    row = QHBoxLayout()
    row.addWidget(cb, 1)
    row.addWidget(status)
    return row


def _dim(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setStyleSheet(DIM)
    return lab


def _esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")


def selftest() -> dict:
    """Fuer --selftest: Assistent laden und die Schrittplanung pruefen (ohne Fenster)."""
    steps = plan_steps(Choice(claude=True, lt=True), State())
    return {"wizard": steps == ["claude_install", "claude_login", "lt_install", "apply"]}
