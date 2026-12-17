"""Steuerung: Tray-Symbol, Tastenkombinationen, Ablauf der Korrektur, LanguageTool-Server, Autostart, Update.

Ablauf einer Korrektur:
 - Word/Outlook: Absatz fuer Absatz direkt im Dokument ersetzen (COM), damit Aufzaehlungen,
   Absatzformate und Layout erhalten bleiben.
 - Ueberall sonst: kopieren -> (HTML oder Text) korrigieren -> pruefen -> einfuegen.
 - «Aufgabe an Claude» (nur Testmodus): kopieren -> loesen -> Loesung nur in die Zwischenablage, nie einfuegen.
Die Korrektur selbst laeuft im Hintergrund-Thread, alles mit Fenstern/Zwischenablage/COM im Haupt-Thread."""

import os
import sys
import threading
import time

# Qt meldet sonst auf der Konsole jedes Mal, wenn ein anderes Programm die Zwischenablage kurz belegt
os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.mime=false")

from PySide6.QtCore import QBuffer, QLockFile, QMimeData, QObject, QProcess, Qt, QTimer, Signal  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon  # noqa: E402

from . import APP_NAME, APP_TITLE  # noqa: E402
from . import config, correct, htmlclip, updater  # noqa: E402
from . import languagetool as lt  # noqa: E402
from .claude import ClaudeError, find_claude, split_length  # noqa: E402
from .i18n import set_lang, tr  # noqa: E402
from .languages import BY_CODE, lang_name  # noqa: E402
from .paths import DATA_DIR, SYSTEM, is_installed_copy, own_exe, own_target  # noqa: E402
from .sysplat import plat  # noqa: E402
from .ui import DoneMark, SettingsDialog, TipWindow, app_icon, apply_dark, ask, hk_label, message  # noqa: E402

UPDATE_DELAY_MS = 20_000   # nach dem Start, damit das Netzwerk bereit ist


def log(msg: str) -> None:
    """Kurzes Protokoll fuer die Fehlersuche (ohne Textinhalte): log.txt im Einstellungsordner
    (Windows %APPDATA%\\saaeeem-rechtschreibung, macOS ~/Library/Application Support/saaeeem-rechtschreibung)."""
    try:
        f = DATA_DIR / "log.txt"
        if f.exists() and f.stat().st_size > 200_000:
            f.unlink()
        with f.open("a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass


def clip_norm(s: str) -> str:
    """Text fuer Vergleiche normalisieren (Zeilenenden, geschuetzte Leerzeichen, Raender)."""
    return s.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").strip(" \t\r\n")


QT_IMAGE = "application/x-qt-image"
MAX_IMAGE = 2000   # laengere Seite in Pixeln, groessere Bilder werden fuer Claude verkleinert


def mime_copy(src: QMimeData) -> QMimeData:
    """Kopie des Inhalts der Zwischenablage. Bilder separat: Ueber data() liefert Qt dafuer 0 Bytes,
    ein kopierter Screenshot waere nach dem Wiederherstellen weg."""
    copy = QMimeData()
    for fmt in src.formats():
        if fmt != QT_IMAGE:
            copy.setData(fmt, src.data(fmt))
    if src.hasImage():
        copy.setImageData(src.imageData())
    return copy


def mime_png(md: QMimeData | None) -> bytes:
    """Bild aus der Zwischenablage als PNG, b"" wenn keines vorhanden ist."""
    img = md.imageData() if md and md.hasImage() else None
    if not isinstance(img, QImage) or img.isNull():
        return b""
    if max(img.width(), img.height()) > MAX_IMAGE:
        img = img.scaled(MAX_IMAGE, MAX_IMAGE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    buf = QBuffer()
    buf.open(QBuffer.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def engine_name(engine: str) -> str:
    return "LanguageTool" if engine == "lt" else "Claude"


def error_text(e: Exception) -> str:
    key = str(e)
    return {"claude-missing": tr("claudeMissing"), "para-mismatch": tr("paraMismatch"),
            "task-empty": tr("taskEmpty"),
            "lt-missing": tr("ltMissing"), "lt-nostart": tr("ltNoStart", lt.PORT)}.get(key, key)


class Worker(QObject):
    """Signale aus dem Hintergrund-Thread in den Haupt-Thread."""
    done = Signal(object)    # dict mit result/count/error
    status = Signal(str)     # Hinweis anzeigen (z. B. "LanguageTool wird gestartet")
    update = Signal(str)     # neue Version installiert -> neu starten
    message = Signal(str)    # Meldung aus dem Hintergrund-Thread (z. B. Vorabversion fehlgeschlagen)


class App(QObject):
    def __init__(self, qapp: QApplication):
        super().__init__()
        self.qapp = qapp
        self.settings, is_new = config.load()
        self.is_new = is_new
        if is_new:   # Erster Start ohne Claude Code: LanguageTool vorschlagen statt Claude
            config.first_run_defaults(self.settings, claude_installed=bool(find_claude()))
        set_lang(self.settings.ui_lang)
        self.busy = False
        self.job: dict = {}
        self.tip = TipWindow()
        self.done_mark = DoneMark()
        self.hotkeys = plat.HotkeyWindow()
        # Queued: Korrektur erst nach dem Windows-Ereignis starten, nicht mitten darin
        self.hotkeys.triggered.connect(self.on_hotkey, Qt.QueuedConnection)
        self._retry = QTimer(self, interval=5000, timeout=self._retry_hotkeys)
        self._failed: list[tuple[str, str]] = []
        self.worker = Worker()
        self.worker.done.connect(self._finish)
        self.worker.status.connect(lambda m: self.show_tip(m) if m else self.tip.hide())
        self.worker.update.connect(self._restart_after_update)
        self.worker.message.connect(lambda m: message(m, "warn", wait=False))

        self.tray = QSystemTrayIcon(app_icon())
        self.tray.activated.connect(lambda r: self.show_settings() if r == QSystemTrayIcon.DoubleClick else None)
        self._build_menu()
        self.tray.show()
        log(f"Start {APP_NAME} ({'installiert' if is_installed_copy() else 'Entwicklung'}, {SYSTEM})")
        self.apply_settings(starting=True)
        if is_installed_copy():
            updater.cleanup(own_target())
            self._integrate()
            QTimer.singleShot(UPDATE_DELAY_MS, self._check_update)
        if "--updated" in sys.argv:
            self.notify(tr("updOk", APP_NAME))
        # Einrichten (Einrichten.ps1/.sh) und erster Start: Assistent, sonst auf Wunsch die Einstellungen
        if is_new or "--setup" in sys.argv:
            QTimer.singleShot(300, lambda: self.show_setup(first=True))
        elif "/einstellungen" in sys.argv or "--settings" in sys.argv:
            QTimer.singleShot(300, self.show_settings)
        if plat.missing_permissions():   # macOS: Bedienungshilfen fuer Cmd+C/V
            log(f"Berechtigung fehlt: {plat.missing_permissions()}")
            QTimer.singleShot(1500, self.ask_permissions)

    def ask_permissions(self) -> None:
        """Fehlende Berechtigung erklaeren und auf Wunsch die Systemeinstellungen oeffnen (nur macOS)."""
        plat.request_permissions()   # traegt die Anwendung in die Liste ein (System-Abfrage)
        plat.activate_app()
        if ask(tr("axNeeded")):
            plat.open_permission_settings()

    # ---------- Einstellungen ----------
    def _build_menu(self):
        m = QMenu()
        m.addAction(tr("menuSettings"), self.show_settings)
        m.addAction(tr("menuComponents"), self.show_setup)
        m.addSeparator()
        m.addAction(tr("menuExit"), self.qapp.quit)
        self._menu = m
        self.tray.setContextMenu(m)

    def apply_settings(self, starting: bool = False):
        s = self.settings
        set_lang(s.ui_lang)
        self._build_menu()
        self.hotkeys.unregister_all()
        self._failed = []
        for name, seq in config.active_hotkeys(s):
            ok = self.hotkeys.register(name, seq)
            log(f"Tastenkombination {name} {seq}: {'ok' if ok else 'BELEGT'}")
            if not ok:
                self._failed.append((name, seq))
        if self._failed:
            self.warn(tr("hkFail", "\n".join(f"{n}: {q}" for n, q in self._failed)))
            self._retry.start()   # z. B. laeuft noch die alte Version -> automatisch erneut versuchen
        else:
            self._retry.stop()
        # LanguageTool-Server im Hintergrund vorwaermen bzw. abgewaehlt -> RAM freigeben
        if s.lt_active and s.hk_lt:
            if lt.installed():
                lt.warm_up(BY_CODE[s.corr_lang].lt_code)
        elif not starting:
            threading.Thread(target=lt.stop_server, daemon=True).start()
        if not starting and is_installed_copy():
            self._integrate()
        self._update_tooltip()

    def _update_tooltip(self):
        """Tooltip des Tray-Symbols. Im Testmodus zusaetzlich eine Zeile dafuer und ✗ bei belegten Tasten,
        weil dort keine Meldung erscheint. Windows zeigt hoechstens 127 Zeichen."""
        s = self.settings
        failed = {name for name, _ in self._failed} if s.test_mode else set()
        mark = lambda name: " ✗" if name in failed else ""
        test = f"{tr('testMode')}: {hk_label(s.hk_task)}{mark('task')}\n" if s.test_mode else ""
        self.tray.setToolTip(
            f"{APP_NAME}\nClaude: {hk_label(s.hk_claude) if s.claude_active else tr('notUsed')}{mark('claude')}\n"
            f"LanguageTool: {hk_label(s.hk_lt) if s.lt_active else tr('notUsed')}{mark('lt')}\n"
            f"{test}{tr('language')}: {s.corr_lang}")

    def _integrate(self):
        """Autostart und Startmenue-Eintrag (ersetzt die Verknuepfungen von v1)."""
        try:
            plat.set_autostart(self.settings.autostart, own_exe())
            plat.ensure_start_menu(own_exe(), self.settings.start_menu)
        except Exception as e:
            log(f"Autostart/Startmenue: {e}")

    def _retry_hotkeys(self):
        still = []
        for name, seq in self._failed:
            if self.hotkeys.register(name, seq):
                log(f"Tastenkombination {name} {seq}: jetzt ok")
                self.notify(f"{hk_label(seq)} ✓")
            else:
                still.append((name, seq))
        self._failed = still
        self._update_tooltip()
        if not still:
            self._retry.stop()

    def show_settings(self):
        if getattr(self, "_dlg", None) and self._dlg.isVisible():
            self._dlg.activateWindow()
            return
        if getattr(self, "_wiz", None) and self._wiz.isVisible():
            self._wiz.activateWindow()
            return
        self._dlg = SettingsDialog(self.settings, open_setup=self.show_setup,
                                   on_prerelease=self.install_prerelease, on_restart=self.restart)
        plat.activate_app()   # macOS: Fenster sonst hinter anderen Programmen
        if self._dlg.exec():
            self.apply_settings()
            s = self.settings
            self.notify(f"Claude: {hk_label(s.hk_claude) if s.claude_active else tr('notUsed')}\n"
                        f"LanguageTool: {hk_label(s.hk_lt) if s.lt_active else tr('notUsed')}\n"
                        f"{tr('language')}: {lang_name(s.corr_lang, s.ui_lang)}", tr("saved"))

    def show_setup(self, first: bool = False):
        """Einrichtungsassistent: Komponenten installieren/entfernen, Sprachen, Autostart, Startmenue.
        first=True (nach Einrichten.ps1/.sh oder beim ersten Start): danach das Einstellungsfenster
        fuer die Tastenkombinationen oeffnen."""
        from .wizard import SetupWizard
        if getattr(self, "_wiz", None) and self._wiz.isVisible():
            self._wiz.activateWindow()
            return
        if getattr(self, "_dlg", None) and self._dlg.isVisible():
            self._dlg.reject()
        self._wiz = SetupWizard(self.settings, first=first)
        plat.activate_app()
        ok = self._wiz.exec()
        log(f"Einrichten: {'fertig' if ok else 'abgebrochen'} "
            + ", ".join(f"{r.step}={r.status}" for r in self._wiz.results))
        if ok:
            self.is_new = False
            self.apply_settings()
            if first and (self.settings.claude_active or self.settings.lt_active):
                QTimer.singleShot(300, self.show_settings)
        else:
            set_lang(self.settings.ui_lang)   # Sprache im Assistenten nur angesehen, nicht gespeichert

    # ---------- Update ----------
    def _check_update(self):
        def run():
            try:
                found = updater.latest(plat.PLATFORM)
                if not found:
                    return
                tag, url, sha = found
                log(f"Update gefunden: {tag}")
                if updater.download_and_swap(url, sha, own_target()):
                    self.worker.update.emit(tag)
                else:
                    log("Update verworfen (Pruefsumme falsch)")
            except Exception as e:   # offline / GitHub nicht erreichbar -> still nichts tun
                log(f"Update-Pruefung: {e.__class__.__name__}")
        threading.Thread(target=run, daemon=True).start()

    def _restart_after_update(self, tag: str):
        if self.busy:   # laufende Korrektur nicht abbrechen
            QTimer.singleShot(5000, lambda: self._restart_after_update(tag))
            return
        log(f"Neustart nach Update auf {tag}")
        self._relaunch(["--updated"])

    def restart(self):
        """Knopf «Neu starten» im Einstellungsfenster: Anwendung beenden und neu starten."""
        if self.busy:
            QTimer.singleShot(2000, self.restart)
            return
        log("Neustart auf Wunsch")
        self._relaunch(["--restarted"])

    def _relaunch(self, args: list[str]):
        """Neue Instanz starten (wartet bis 15 s auf die Sperre) und diese beenden."""
        self.hotkeys.unregister_all()
        self._lock.unlock()
        exe = own_exe()
        if exe:
            # Neue Version als eigenstaendigen Prozess starten: ohne diese Variable uebernimmt sie den entpackten
            # Temp-Ordner (_MEI...) der alten, und beim Beenden erscheint "Failed to remove temporary directory".
            os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
            QProcess.startDetached(str(exe), args)
        else:   # aus dem Quellcode: python -m rechtschreibung im Ordner src
            src = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            QProcess.startDetached(sys.executable, ["-m", "rechtschreibung", *args], src)
        self.qapp.quit()

    def install_prerelease(self):
        """Knopf «Vorabversion installieren …»: neuste Pre-release suchen, nach Rueckfrage laden, Pruefsumme
        kontrollieren, einsetzen und neu starten. Das automatische Update bleibt bei «latest»."""
        if not is_installed_copy():
            message(tr("preDevOnly"), "warn")
            return
        try:
            found = updater.latest_prerelease(plat.PLATFORM)
        except Exception as e:
            log(f"Vorabversion suchen: {e!r}")
            message(tr("preErr", e.__class__.__name__), "warn")
            return
        if not found:
            message(tr("preNone", updater.APP_VERSION))
            return
        tag, url, sha = found
        if not ask(tr("preAsk", tag, updater.APP_VERSION)):
            return
        log(f"Vorabversion {tag} wird installiert")
        self.show_tip(tr("preLoading", tag))

        def run():
            try:
                if updater.download_and_swap(url, sha, own_target()):
                    self.worker.update.emit(tag)
                    return
                msg = tr("preBad")
            except Exception as e:
                msg = tr("preErr", f"{e.__class__.__name__}: {e}")
            log(f"Vorabversion {tag}: {msg}")
            self.worker.status.emit("")
            self.worker.message.emit(msg)
        threading.Thread(target=run, daemon=True).start()

    # ---------- Einblendungen (im Testmodus alle aus, Fehler stehen nur im Protokoll) ----------
    def notify(self, msg: str, title: str = APP_TITLE):
        if self.settings.show_tray and not self.settings.test_mode:
            self.tray.showMessage(title, msg, app_icon(), 4000)

    def warn(self, msg: str):
        """Fehler/Warnung unten rechts (Windows-Benachrichtigung), mit «Meldungen unten rechts» abschaltbar.
        Wird immer ins Protokoll geschrieben."""
        log("Meldung: " + msg.replace("\n", " | ")[:300])
        self.tip.hide()
        if self.settings.show_tray and not self.settings.test_mode:
            self.tray.showMessage(APP_TITLE, msg, QSystemTrayIcon.Warning, 10000)

    def show_tip(self, msg: str, ms: int = 0):
        if self.settings.show_tip and not self.settings.test_mode:
            self.tip.show_text(msg, ms)

    def show_count(self, count: int):
        msg = tr("cntDone") if count < 0 else tr("cntNone") if count == 0 else tr("cntOne") if count == 1 else tr("cntMany", count)
        self.notify(msg)
        self.show_tip(msg, 3000)

    # ---------- Zwischenablage ----------
    def _clip_backup(self) -> QMimeData:
        return mime_copy(self.qapp.clipboard().mimeData())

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
        plat.send_copy()
        return self._wait_clip_text()

    def _clip_html(self) -> str:
        md = self.qapp.clipboard().mimeData()
        return htmlclip.fragment_any(md.html(), plat.HTML_FRAGMENT_MARKERS) if md and md.hasHtml() else ""

    def _set_clip(self, plain: str, html: str = "") -> bool:
        """Zwischenablage setzen und pruefen (bis zu 5 Versuche) - nie eine leere/falsche Zwischenablage einfuegen."""
        cb = self.qapp.clipboard()
        for _ in range(5):
            md = QMimeData()
            if html:
                md.setHtml(htmlclip.wrap(html))
            md.setText(plain)
            cb.setMimeData(md)
            self.qapp.processEvents()
            time.sleep(0.15)
            if clip_norm(cb.text()) == clip_norm(plain) and clip_norm(plain):
                return True
            time.sleep(0.2)
        return False

    # ---------- Korrektur ----------
    def on_hotkey(self, engine: str):
        log(f"Tastenkombination ausgeloest: {engine} (busy={self.busy})")
        if self.busy or (engine == "task" and not self.settings.test_mode):
            return
        if plat.missing_permissions():   # macOS ohne Bedienungshilfen: Cmd+C/V kaemen nicht an
            log(f"Berechtigung fehlt: {plat.missing_permissions()}")
            self.warn(tr("axMissing"))
            if not self.settings.test_mode:   # Testmodus: nur beim Start fragen
                self.ask_permissions()
            return
        self.busy = True
        try:
            plat.wait_modifiers_released()
            if engine == "task":
                self._start_task()
                return
            hwnd = plat.foreground_window()
            kind = plat.office_kind(hwnd)
            if kind and self._start_office(engine, kind):
                return
            self._start_clipboard(engine, hwnd)
        except Exception as e:
            log(f"Fehler beim Start der Korrektur: {e!r}")
            self.tip.hide()
            self.busy = False
            self.warn(tr("corrErr", e))

    def _start_office(self, engine: str, kind: str) -> bool:
        """Word/Outlook direkt im Dokument. False -> normaler Modus ueber die Zwischenablage."""
        try:
            job = plat.office_collect(kind)
        except Exception as e:
            log(f"{kind}: COM-Fehler {e!r}")
            self.warn(tr("wordFail", e))
            return False
        if job is None:
            return False
        log(f"{kind}: {len(job.texts)} Absaetze")
        if not job.texts:
            self.busy = False
            return True
        self.job = {"mode": "office", "engine": engine, "office": job}
        self.show_tip(tr("correctingP", engine_name(engine), len(job.texts)))
        lang = self.settings.corr_lang
        self._run(lambda: correct.paragraphs(engine, job.texts, lang, self._lt_wait))
        return True

    def _start_clipboard(self, engine: str, hwnd: int):
        saved = self._clip_backup()
        text = self._copy_selection()
        html = self._clip_html() if text else ""
        log(f"Markierung kopiert: {len(text)} Zeichen, HTML={'ja' if html else 'nein'}")
        if not text:
            self.qapp.clipboard().setMimeData(saved)
            self.show_tip(tr("noSel"), 1500)
            self.busy = False
            return
        self.job = {"mode": "clip", "engine": engine, "saved": saved, "hwnd": hwnd, "text": text, "html": html}
        self.show_tip(tr("correcting", engine_name(engine)))
        lang = self.settings.corr_lang
        if html:
            self._run(lambda: correct.html(engine, html, lang, self._lt_wait))
        else:
            self._run(lambda: correct.text(engine, text, lang, self._lt_wait))

    def _start_task(self):
        """«Aufgabe an Claude»: Markierung kopieren und die Zwischenablage sofort wiederherstellen,
        damit sie bei einem Fehler unveraendert ist. Auch in Word/Outlook ueber die Zwischenablage.
        Reihenfolge: markierter Text, sonst markiertes Bild, sonst Bild aus der Zwischenablage (Screenshot).
        Ist nur eine Laengenangabe markiert (z. B. \\W5), gilt sie fuer das Bild."""
        saved = self._clip_backup()
        png = old_png = b""
        length = {}
        try:
            text = self._copy_selection()
            time.sleep(0.3)   # Quellprogramm die Zwischenablage fertig schreiben lassen
            task, length = split_length(text)
            if not task.strip():
                png = mime_png(self.qapp.clipboard().mimeData())
                old_png = b"" if png else mime_png(saved)
        finally:
            self.qapp.clipboard().setMimeData(saved)
        source = "Markierung" if png else "Zwischenablage" if old_png else "keines"
        png = png or old_png
        log(f"Aufgabe kopiert: {len(text)} Zeichen, Bild: {source} ({len(png) // 1024} KB), Laenge: {length or 'frei'}")
        if not task.strip() and not png:
            self.busy = False
            return
        self.job = {"mode": "task", "engine": "task"}
        lang = self.settings.corr_lang
        self._run((lambda: correct.solve_image(png, lang, length)) if png else (lambda: correct.solve(text, lang)))

    def _finish_task(self, r: dict):
        """Loesung nur in die Zwischenablage legen, nie einfuegen. Bei Fehlern bleibt die Zwischenablage, wie sie ist."""
        if r["error"]:
            self.warn(tr("engineErr", engine_name("task"), r["error"]))
            return
        saved = self._clip_backup()
        if self._set_clip(r["result"]):
            log(f"Aufgabe: Loesung in der Zwischenablage ({len(r['result'])} Zeichen)")
            if self.settings.show_done:
                self.done_mark.flash()
        else:
            self.qapp.clipboard().setMimeData(saved)
            self.warn(tr("clipFail"))

    def _lt_wait(self):
        self.worker.status.emit(tr("ltStarting"))

    def _run(self, fn):
        def target():
            try:
                res, count = fn()
                self.worker.done.emit({"result": res, "count": count, "error": ""})
            except (ClaudeError, lt.LTError) as e:
                self.worker.done.emit({"result": None, "count": -1, "error": error_text(e)})
            except Exception as e:   # z. B. Timeout, Netzwerk
                self.worker.done.emit({"result": None, "count": -1, "error": f"{e.__class__.__name__}: {e}"})
        threading.Thread(target=target, daemon=True).start()

    def _finish(self, r: dict):
        job = self.job
        log(f"Ergebnis ({job.get('mode')}/{job.get('engine')}): Fehler={r['count']}, Problem={r['error'][:200]!r}")
        try:
            self.tip.hide()
            if job.get("mode") == "office":
                self._finish_office(job, r)
            elif job.get("mode") == "task":
                self._finish_task(r)
            else:
                self._finish_clip(job, r)
        except Exception as e:
            log(f"Fehler beim Einsetzen: {e!r}")
            self.warn(tr("corrErr", e))
        finally:
            self.job = {}
            self.busy = False

    def _finish_office(self, job: dict, r: dict):
        if r["error"]:
            self.warn(tr("engineErr", engine_name(job["engine"]), r["error"]))
            return
        skipped = plat.office_apply(job["office"], r["result"])
        if skipped:
            self.warn(tr("paraSkipped", skipped))
        self.show_count(r["count"])

    def _finish_clip(self, job: dict, r: dict):
        cb = self.qapp.clipboard()
        saved, text, html = job["saved"], job["text"], job["html"]
        result, count = r["result"], r["count"]
        if r["error"]:
            cb.setMimeData(saved)
            self.warn(tr("engineErr", engine_name(job["engine"]), r["error"]))
            return
        if not result or not result.strip():
            cb.setMimeData(saved)
            return
        # Keine Aenderung -> gar nicht einfuegen (nichts kann kaputtgehen)
        if result.strip(" \t\r\n") == (html or text).strip(" \t\r\n"):
            cb.setMimeData(saved)
            self.show_count(0)
            return
        # Sicherheitspruefung: dasselbe Fenster aktiv und noch exakt derselbe Text markiert?
        unchanged = plat.foreground_window() == job["hwnd"] and clip_norm(self._copy_selection()) == clip_norm(text)
        time.sleep(0.3)   # Quellprogramm die Zwischenablage fertig schreiben lassen
        if html:
            frag = htmlclip.to_inline(result)
            plain = htmlclip.to_plain(frag)
        else:
            frag, plain = "", result + ("\r\n" if text.endswith("\n") else "")
        if not self._set_clip(plain, frag):
            cb.setMimeData(saved)
            self.warn(tr("clipFail"))
            return
        if not unchanged:
            self.warn(tr("selChanged"))   # korrigierter Text bleibt in der Zwischenablage
            return
        plat.send_paste()
        QTimer.singleShot(400, lambda: cb.setMimeData(saved))
        self.show_count(count)



def selftest() -> int:
    """--selftest: Plattformteil laden und pruefen, ohne Fenster und ohne Tastendruck (Pruefung im Build)."""
    try:
        from . import wizard
        print(f"{APP_NAME} selftest: {plat.selftest() | wizard.selftest()}", flush=True)
        return 0
    except Exception as e:
        print(f"{APP_NAME} selftest FEHLER: {e!r}", flush=True)
        return 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    qapp = QApplication(sys.argv)
    qapp.setQuitOnLastWindowClosed(False)
    qapp.setApplicationName(APP_TITLE)
    config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(config.CONFIG_DIR / "app.lock"))
    # nach einem Update kurz warten, bis die alte Version beendet ist
    if not lock.tryLock(15000 if ("--updated" in sys.argv or "--restarted" in sys.argv) else 100):
        return 0
    apply_dark(qapp)
    qapp.setWindowIcon(app_icon())
    app = App(qapp)
    app._lock = lock
    return qapp.exec()

