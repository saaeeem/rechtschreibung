"""Tests der reinen Logik (ohne Fenster, Tastendruecke, Netzwerk oder LanguageTool-Server).
Start im Repository-Hauptordner:  .venv\\Scripts\\python.exe -m unittest discover -s tests"""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rechtschreibung import correct, htmlclip, updater  # noqa: E402
from rechtschreibung import languagetool as lt  # noqa: E402
from rechtschreibung.claude import ClaudeError, extract_result  # noqa: E402
from rechtschreibung.config import Settings, ahk_to_qt, default_hotkeys, first_run_defaults  # noqa: E402
from rechtschreibung import app, claude, config, i18n, paths, platform_mac, sysplat, wizard  # noqa: E402


def lt_match(offset, length, rep, cat="TYPOS", issue="misspelling"):
    return {"offset": offset, "length": length, "replacements": [{"value": rep}],
            "rule": {"category": {"id": cat}, "issueType": issue}}


class HtmlClip(unittest.TestCase):
    def test_fragment(self):
        full = "<html><body><!--StartFragment--><b>Hallo</b> Welt<!--EndFragment--></body></html>"
        self.assertEqual(htmlclip.fragment(full), "<b>Hallo</b> Welt")
        self.assertEqual(htmlclip.fragment("<p>ohne Marken</p>"), "")
        self.assertEqual(htmlclip.fragment(htmlclip.wrap("x<br>y")), "x<br>y")

    def test_inline_and_plain(self):
        res = htmlclip.to_inline("<p>Eins</p><p>Zwei &amp; drei</p>")
        self.assertEqual(res, "Eins<br />Zwei &amp; drei")
        self.assertEqual(htmlclip.to_plain(res), "Eins\r\nZwei & drei")

    def test_inline_empty_line_stays_single(self):
        res = htmlclip.to_inline("<div>Hallo,</div><div><br></div><div>Ich bin da.</div>")
        self.assertEqual(res, "Hallo,<br /><br />Ich bin da.")


class LanguageToolFilter(unittest.TestCase):
    def run_check(self, text, matches, lang="de-CH"):
        with mock.patch.object(lt, "ensure_server"), mock.patch.object(lt, "_post", return_value={"matches": matches}):
            return lt.check(text, lang)

    def test_filters(self):
        text = "Das ist gross. LAT8 Fehler - hier. Strasse"
        m = [lt_match(8, 5, "groß"),                              # de-CH: ß -> ss -> keine Aenderung
             lt_match(15, 4, "LATE"),                             # Abkuerzung/Code
             lt_match(25, 1, "–", cat="PUNCTUATION", issue=""),   # Strich
             lt_match(0, 3, "Dies", cat="STYLE", issue="style"),  # Stilregel
             lt_match(35, 7, "Strassen", cat="GRAMMAR", issue="grammar")]
        self.assertEqual(self.run_check(text, m), [(35, 7, "Strassen")])

    def test_de_de_keeps_eszett(self):
        self.assertEqual(self.run_check("gross", [lt_match(0, 5, "groß")], "de-DE"), [(0, 5, "groß")])

    def test_utf16_offsets(self):
        text = "😀 Fehlr"   # Emoji = 2 UTF-16-Einheiten
        self.assertEqual(self.run_check(text, [lt_match(3, 5, "Fehler")]), [(2, 5, "Fehler")])

    def test_apply_overlap(self):
        self.assertEqual(lt.apply("abc def", [(0, 3, "ABC"), (4, 3, "DEF"), (2, 3, "X")]), ("ABC DEF", 2))

    def test_paragraphs(self):
        texts = ["Ein Fehlr", "Zwei Fehlr"]
        # joined = "Ein Fehlr\n\nZwei Fehlr\n\n"
        with mock.patch.object(lt, "check", return_value=[(4, 5, "Fehler"), (16, 5, "Fehler")]):
            self.assertEqual(lt.correct_paragraphs(texts, "de-CH"), (["Ein Fehler", "Zwei Fehler"], 2))

    def test_html_keeps_tags(self):
        html = "Ein <b>Fehlr</b> &amp; no<i>ch</i> einer"
        # plain = "Ein Fehlr & noch einer"
        with mock.patch.object(lt, "check", return_value=[(4, 5, "Fehler"), (12, 4, "nach")]):
            out, n = lt.correct_html(html, "de-CH")
        # "noch" geht ueber ein Tag hinweg -> wird nicht veraendert
        self.assertEqual((out, n), ("Ein <b>Fehler</b> &amp; no<i>ch</i> einer", 1))

    def test_html_entity_and_escape(self):
        with mock.patch.object(lt, "check", return_value=[(0, 4, "a < b")]):
            self.assertEqual(lt.correct_html("a&nbsp;&lt;b", "de-CH"), ("a &lt; b", 1))


class ClaudeParsing(unittest.TestCase):
    def test_extract(self):
        self.assertEqual(extract_result("<<<TEXT>>>\nHallo\n<<<ENDE>>>\nErklaerung\n<<<FEHLER:2>>>"), ("Hallo", 2))

    def test_paragraphs(self):
        out = "<<<TEXT>>>\n<<<1>>>\nEins\n<<<2>>>\nZwei\nZeile\n<<<ENDE>>>\n<<<FEHLER:3>>>"
        with mock.patch.object(correct, "call_claude", return_value=out):
            self.assertEqual(correct.paragraphs("claude", ["eins", "zwei"], "de-CH"), (["Eins", "Zwei\nZeile"], 3))

    def test_paragraph_keeps_edge_breaks(self):
        # Word: Absatz endet mit zwei Shift+Enter (\v\v); Claude laesst Umbrueche am Rand weg
        out = "<<<TEXT>>>\n<<<1>>>\nHallo, ich bin Sam.\n<<<2>>>\nIch liebe Schokolade.\n<<<ENDE>>>\n<<<FEHLER:4>>>"
        sent = []
        with mock.patch.object(correct, "call_claude", side_effect=lambda t, p: sent.append(t) or out):
            res, n = correct.paragraphs("claude", ["Hallo ich bin sam\v\v", "\vIch liebe scxhokolade"], "de-CH")
        self.assertEqual(res, ["Hallo, ich bin Sam.\v\v", "\vIch liebe Schokolade."])
        self.assertNotIn("sam\n\n", sent[0])   # Rand wird gar nicht erst gesendet
        self.assertEqual(correct.split_edges(" \vText a\vb \v"), (" \v", "Text a\vb", " \v"))

    def test_paragraph_mismatch(self):
        with mock.patch.object(correct, "call_claude", return_value="<<<1>>>\nEins und zwei\n<<<FEHLER:1>>>"):
            with self.assertRaises(ClaudeError):
                correct.paragraphs("claude", ["eins", "zwei"], "de-CH")


class TestModeConfig(unittest.TestCase):
    def test_off_by_default_and_task_key_only_in_test_mode(self):
        s = Settings(lt_active=True)
        self.assertFalse(s.test_mode)
        self.assertEqual([n for n, _ in config.active_hotkeys(s)], ["claude", "lt"])
        s.test_mode = True
        self.assertEqual(config.active_hotkeys(s)[-1], ("task", config.DEFAULT_HK_TASK))
        s.hk_task = ""   # leeres Feld = Taste aus
        self.assertEqual([n for n, _ in config.active_hotkeys(s)], ["claude", "lt"])

    def test_check_hotkeys(self):
        s = Settings(hk_claude="Ctrl+Alt+Q", lt_active=True, hk_lt="Ctrl+Alt+W", hk_task="Ctrl+Alt+Q")
        self.assertIsNone(config.check_hotkeys(s))              # Testmodus aus: hk_task zaehlt nicht
        s.test_mode = True
        self.assertEqual(config.check_hotkeys(s), ("diffKeys", ""))
        s.hk_task = "Ctrl+Alt+A"
        self.assertIsNone(config.check_hotkeys(s))
        s.hk_task = "A"
        self.assertEqual(config.check_hotkeys(s), ("needMod", "A"))
        s.hk_task, s.claude_active, s.lt_active = "Ctrl+Alt+A", False, False
        self.assertEqual(config.check_hotkeys(s), ("needOne", ""))

    def test_default_keys_differ(self):
        self.assertIsNone(config.check_hotkeys(Settings(lt_active=True, test_mode=True)))


class TaskClaude(unittest.TestCase):
    def call_args(self, fn):
        """Argumente des Claude-Aufrufs, ohne Claude zu starten."""
        done = mock.Mock(returncode=0, stdout=b"<<<TEXT>>>\n42\n<<<ENDE>>>", stderr=b"")
        with mock.patch.object(claude, "find_claude", return_value="claude"), \
                mock.patch.object(claude.subprocess, "run", return_value=done) as run:
            res = fn()
        return res, run.call_args.args[0], run.call_args.kwargs

    def test_solve(self):
        res, args, kw = self.call_args(lambda: correct.solve("Was ist 6 mal 7? \\S2", "de-CH"))
        self.assertEqual(res, ("42", -1))
        self.assertEqual(args[2], claude.build_task_prompt("de-CH", {"S": 2}))
        self.assertEqual(args[args.index("--effort") + 1], "medium")
        self.assertEqual(args[args.index("--tools") + 1], "")    # Claude darf nichts ausfuehren
        self.assertEqual(kw["timeout"], 300)
        self.assertEqual(kw["input"], "Was ist 6 mal 7?".encode())
        self.assertNotIn("6 mal 7", " ".join(args))              # Text nur ueber stdin

    def test_correction_call_unchanged(self):
        _, args, kw = self.call_args(lambda: correct.text("claude", "Tset", "de-CH"))
        self.assertEqual(args[3:], ["--model", "sonnet", "--effort", "low", "--tools", "", "--strict-mcp-config",
                                    "--setting-sources", "", "--no-session-persistence"])
        self.assertEqual(kw["timeout"], 120)

    def test_prompt(self):
        p = claude.build_task_prompt("de-CH")
        self.assertIn("German (Switzerland) (de-CH)", p)
        self.assertIn("always write ss", p)
        self.assertNotIn("must be about", p)                     # ohne Angabe keine Laengenvorgabe
        self.assertIn("about 1 sentence long", claude.build_task_prompt("fr-CH", {"S": 1}))
        self.assertIn("about 2 sentences and about 50 words long", claude.build_task_prompt("en-US", {"S": 2, "W": 50}))
        for part in ("<<<TEXT>>>", "<<<ENDE>>>", "only the solution", "no explanations"):
            self.assertIn(part, p)
        self.assertNotIn("FEHLER", p)
        self.assertNotIn("\n", p)

    def test_solve_image(self):
        import base64
        import json
        out = '{"type":"system"}\nkein json\n' + json.dumps(
            {"type": "result", "subtype": "success", "is_error": False, "result": "<<<TEXT>>>\n42\n<<<ENDE>>>"}) + "\n"
        done = mock.Mock(returncode=0, stdout=out.encode(), stderr=b"")
        with mock.patch.object(claude, "find_claude", return_value="claude"), \
                mock.patch.object(claude.subprocess, "run", return_value=done) as run:
            self.assertEqual(correct.solve_image(b"PNG", "de-CH"), ("42", -1))
        args, kw = run.call_args.args[0], run.call_args.kwargs
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertEqual(kw["timeout"], 300)
        text, img = json.loads(kw["input"])["message"]["content"]
        self.assertIn("attached image", text["text"])
        self.assertEqual(base64.b64decode(img["source"]["data"]), b"PNG")

    def test_parse_stream_errors(self):
        for out in ("", '{"type":"assistant"}', '{"type":"result","is_error":true,"result":"Limit"}',
                    '{"type":"result","is_error":false,"result":""}'):
            with self.assertRaises(ClaudeError):
                claude.parse_stream(out)

    def test_split_length(self):
        for task, want in ((r"Was ist Strom? \S2", ("Was ist Strom?", {"S": 2})),
                           (r"\w50 Was ist Strom?", ("Was ist Strom?", {"W": 50})),
                           ("Was ist Strom?\n\\S3\nKurz.", ("Was ist Strom?\n\nKurz.", {"S": 3})),
                           (r"Was \S2 ist \S4 Strom? \W30", ("Was ist Strom?", {"S": 4, "W": 30})),
                           (r"Was ist Strom?\W5", ("Was ist Strom?", {"W": 5})),      # klebt am Satzzeichen
                           ("Was ist Strom\\w5\r\n", ("Was ist Strom", {"W": 5})),    # am Textende auch am Wort
                           (r"Was ist Strom? \5W", ("Was ist Strom?", {"W": 5})),
                           (r"Was ist Strom? \W 5", ("Was ist Strom?", {"W": 5})),
                           ("Was ist Strom? /w5", ("Was ist Strom?", {"W": 5})),
                           (r"Was ist Strom?\S2\W30", ("Was ist Strom?", {"S": 2, "W": 30})),
                           ("\\W5\r\n", ("", {"W": 5}))):                             # nur Laenge (fuer ein Bild)
            self.assertEqual(claude.split_length(task), want, task)
        for task in (r"Pfad C:\S2\x und C:\W50", r"\S2\x", r"\S0", r"\S", r"\S2x", r"\Z2", " Text ", r"C:\a\S2",
                     r"Ordner daten\S2 kopieren", "Beschleunigung in m/s2", r"\S2\Windows", "Taste W5", "https://x.ch/w5"):
            self.assertEqual(claude.split_length(task), (task, {}))   # unveraendert

    def test_explanations_dropped_and_empty_is_error(self):
        out = "Gerne:\n<<<TEXT>>>\nZeile 1\n\nZeile 2\n<<<ENDE>>>\nErklaerung"
        with mock.patch.object(correct, "call_claude", return_value=out):
            self.assertEqual(correct.solve("x", "de-CH")[0], "Zeile 1\n\nZeile 2")
        with mock.patch.object(correct, "call_claude", return_value="<<<TEXT>>>\n<<<ENDE>>>"):
            with self.assertRaises(ClaudeError):
                correct.solve("x", "de-CH")


class TestModeApp(unittest.TestCase):
    """Ablauf mit Attrappen: keine Fenster, keine Tasten, keine echte Zwischenablage."""

    def setUp(self):
        for target in (mock.patch.object(app, "log"), mock.patch.object(app, "app_icon"),
                       mock.patch.object(app.time, "sleep"), mock.patch.object(app, "plat")):
            target.start()
            self.addCleanup(target.stop)
        app.plat.missing_permissions.return_value = []
        self.a = mock.Mock(settings=Settings(test_mode=True), busy=False)
        for name in ("notify", "warn", "show_tip", "on_hotkey", "_start_task", "_finish_task"):
            setattr(self.a, name, getattr(app.App, name).__get__(self.a))
        self.clip = self.a.qapp.clipboard.return_value

    def test_no_messages_but_log(self):
        self.a.notify("n")
        self.a.show_tip("t")
        self.a.warn("Problem")
        self.a.tray.showMessage.assert_not_called()
        self.a.tip.show_text.assert_not_called()
        self.assertIn("Problem", app.log.call_args.args[0])

    def test_messages_without_test_mode(self):
        self.a.settings.test_mode = False
        self.a.notify("n")
        self.a.warn("w")
        self.a.show_tip("t")
        self.assertEqual(self.a.tray.showMessage.call_count, 2)
        self.a.tip.show_text.assert_called_once()

    def test_task_ignored_without_test_mode(self):
        self.a.settings.test_mode = False
        self.a.on_hotkey("task")
        self.a._copy_selection.assert_not_called()
        self.assertFalse(self.a.busy)

    def test_task_start_restores_clipboard(self):
        self.a._copy_selection.return_value = "Aufgabe"
        self.a.on_hotkey("task")
        self.clip.setMimeData.assert_called_once_with(self.a._clip_backup.return_value)
        self.a._run.assert_called_once()
        self.assertTrue(self.a.busy)
        app.plat.office_kind.assert_not_called()

    @staticmethod
    def mime(w=0, h=0):
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QImage
        md = QMimeData()
        if w:
            img = QImage(w, h, QImage.Format_RGB32)
            img.fill(0x112233)
            md.setImageData(img)
        return md

    def test_clipboard_backup_keeps_image_and_text(self):
        src = self.mime(40, 30)
        src.setText("abc")
        copy = app.mime_copy(src)
        self.assertEqual((copy.text(), copy.imageData().width()), ("abc", 40))
        self.assertFalse(app.mime_copy(self.mime()).hasImage())

    def test_png(self):
        from PySide6.QtGui import QImage
        self.assertEqual(app.mime_png(self.mime()), b"")
        self.assertEqual(app.mime_png(None), b"")
        img = QImage.fromData(app.mime_png(self.mime(4000, 1000)))
        self.assertEqual((img.width(), img.height()), (2000, 500))   # verkleinert

    def start_with(self, text, selected, saved):
        """Aufgabe starten; Rueckgabe: Breite des gesendeten Bildes, "Text" oder None (nichts gesendet)."""
        self.a.busy = False
        self.a._run.reset_mock()
        self.a._copy_selection.return_value = text
        self.clip.mimeData.return_value, self.a._clip_backup.return_value = selected, saved
        self.a.on_hotkey("task")
        if not self.a._run.called:
            return None
        with mock.patch.object(correct, "solve", return_value="Text"), \
                mock.patch.object(correct, "solve_image", side_effect=lambda png, lang, length: self.lengths.append(length) or png):
            res = self.a._run.call_args.args[0]()
        if res == "Text":
            return res
        from PySide6.QtGui import QImage
        return QImage.fromData(res).width()

    def test_task_source_order(self):
        none, sel, old = self.mime(), self.mime(50, 50), self.mime(70, 70)
        self.lengths = []
        self.assertEqual(self.start_with("\\W5\r\n", none, old), 70)     # nur Laenge markiert: gilt fuer das Bild
        self.assertEqual(self.lengths, [{"W": 5}])
        self.assertIsNone(self.start_with("\\W5", none, none))           # Laenge ohne Aufgabe und Bild
        self.assertEqual(self.start_with("Aufgabe", sel, old), "Text")   # Text geht vor
        self.assertEqual(self.start_with("", sel, old), 50)              # markiertes Bild
        self.assertEqual(self.start_with("", none, old), 70)             # Screenshot in der Zwischenablage
        self.assertIsNone(self.start_with("", none, none))

    def test_task_without_selection(self):
        self.a._copy_selection.return_value = ""
        self.clip.mimeData.return_value = self.a._clip_backup.return_value = self.mime()
        self.a.on_hotkey("task")
        self.a._run.assert_not_called()
        self.assertFalse(self.a.busy)

    def test_task_copy_error_restores_clipboard(self):
        self.a._copy_selection.side_effect = OSError("x")
        self.a.on_hotkey("task")
        self.clip.setMimeData.assert_called_once()
        self.assertFalse(self.a.busy)

    def test_task_success_keeps_solution_and_never_pastes(self):
        self.a._set_clip.return_value = True
        self.a._finish_task({"result": "42", "count": -1, "error": ""})
        self.a._set_clip.assert_called_once_with("42")
        self.clip.setMimeData.assert_not_called()
        app.plat.send_paste.assert_not_called()

    def test_done_mark_only_on_success_and_if_enabled(self):
        ok, bad = {"result": "42", "count": -1, "error": ""}, {"result": None, "count": -1, "error": "Timeout"}
        self.assertTrue(self.a.settings.show_done)
        self.a._set_clip.return_value = True
        self.a._finish_task(bad)
        self.a.done_mark.flash.assert_not_called()
        self.a._finish_task(ok)
        self.a.done_mark.flash.assert_called_once()
        self.a._set_clip.return_value = False      # Zwischenablage nicht gesetzt -> kein Kaestchen
        self.a._finish_task(ok)
        self.a._set_clip.return_value, self.a.settings.show_done = True, False
        self.a._finish_task(ok)
        self.a.done_mark.flash.assert_called_once()

    def test_task_error_leaves_clipboard(self):
        self.a._finish_task({"result": None, "count": -1, "error": "Timeout"})
        self.a._set_clip.assert_not_called()
        self.clip.setMimeData.assert_not_called()
        self.a.tray.showMessage.assert_not_called()

    def test_task_clipboard_failure_restores(self):
        self.a._set_clip.return_value = False
        self.a._finish_task({"result": "42", "count": -1, "error": ""})
        self.clip.setMimeData.assert_called_once_with(self.a._clip_backup.return_value)

    def test_missing_permission_asks_only_without_test_mode(self):
        app.plat.missing_permissions.return_value = ["accessibility"]
        self.a.on_hotkey("task")
        self.a.ask_permissions.assert_not_called()
        self.a.settings.test_mode = False
        self.a.on_hotkey("claude")
        self.a.ask_permissions.assert_called_once()


class WordEdits(unittest.TestCase):
    def apply(self, old, new):
        s = old
        for a, b, rep in correct.word_edits(old, new):   # von hinten nach vorne
            s = s[:a] + rep + s[b:]
        return s

    def test_only_changed_words(self):
        old = "Jej\v\vYesterday i went to the store becuase we needed"
        new = "Jej\v\vYesterday I went to the store because we needed"
        edits = correct.word_edits(old, new)
        self.assertEqual(edits, [(35, 42, "because"), (15, 16, "I")])
        self.assertEqual(self.apply(old, new), new)

    def test_roundtrip(self):
        for old, new in (("ich bin dummm.", "Ich bin dumm."), ("a , b", "a, b"), ("x", "y z"), ("", "neu")):
            self.assertEqual(self.apply(old, new), new)

    def test_emoji_positions_utf16(self):
        self.assertEqual(correct.word_edits("😀 Fehlr", "😀 Fehler"), [(3, 8, "Fehler")])


class Misc(unittest.TestCase):
    def test_versions(self):
        self.assertGreater(updater.version_tuple("v2.1"), updater.version_tuple("v2.0"))
        self.assertGreater(updater.version_tuple("v2.10"), updater.version_tuple("v2.9"))
        self.assertEqual(updater.version_tuple("saaeeem-rechtschreibung_v2.0-2026"), (2, 0))

    def test_manifest(self):
        sha = "a" * 64
        newer = {"version": "v9.1", "assets": {"windows": {"file": "Rechtschreibung.exe", "sha256": sha}}}
        self.assertEqual(updater.parse_manifest(newer, "windows"),
                         ("v9.1", "https://github.com/saaeeem/rechtschreibung/releases/download/v9.1/Rechtschreibung.exe", sha))
        self.assertIsNone(updater.parse_manifest(newer, "linux"))                       # andere Plattform
        self.assertIsNone(updater.parse_manifest({**newer, "version": "v2.0"}, "windows"))  # nicht neuer
        bad = {"version": "v9.1", "assets": {"windows": {"file": "../x.exe", "sha256": sha}}}
        self.assertIsNone(updater.parse_manifest(bad, "windows"))
        self.assertIsNone(updater.parse_manifest({"version": "v9.1", "assets": {"windows": {"file": "a.exe"}}}, "windows"))

    def test_ahk_hotkeys(self):
        self.assertEqual(ahk_to_qt("^!q"), "Ctrl+Alt+Q")
        self.assertEqual(ahk_to_qt("+#F9"), "Shift+Meta+F9")

    def test_manifest_macos(self):
        sha = "b" * 64
        m = {"version": "v9.1", "assets": {"windows": {"file": "Rechtschreibung.exe", "sha256": "a" * 64},
                                           "macos": {"file": "Rechtschreibung-macos.zip", "sha256": sha}}}
        self.assertEqual(updater.parse_manifest(m, "macos")[1],
                         "https://github.com/saaeeem/rechtschreibung/releases/download/v9.1/Rechtschreibung-macos.zip")
        self.assertEqual(updater.parse_manifest(m, "windows")[1][-19:], "Rechtschreibung.exe")

    def test_update_siblings(self):
        self.assertEqual(updater.sibling(Path("/x/Rechtschreibung.exe"), "old").name, "Rechtschreibung.old.exe")
        self.assertEqual(updater.sibling(Path("/x/Rechtschreibung.app"), "new").name, "Rechtschreibung.new.app")

    def test_pick_prerelease(self):
        def rel(tag, pre=True, draft=False, assets=("update.json", "Rechtschreibung.exe")):
            return {"tag_name": tag, "prerelease": pre, "draft": draft, "assets": [{"name": a} for a in assets]}
        rels = [rel("v9.0", pre=False),                  # normale Version: nicht hier
                rel("v9.2", draft=True),                 # Entwurf: nie
                rel("v9.3", assets=("x.zip",)),          # ohne update.json: nicht installierbar
                rel("v9.1"), rel("v9.1.1"), rel("v1.0")]  # v1.0 aelter als installiert
        self.assertEqual(updater.pick_prerelease(rels), "v9.1.1")
        self.assertIsNone(updater.pick_prerelease([rel("v1.0"), rel("v9.0", pre=False)]))
        self.assertIsNone(updater.pick_prerelease([]))
        self.assertIsNone(updater.pick_prerelease(None))

    def test_latest_prerelease_checks_manifest(self):
        sha = "c" * 64
        rels = [{"tag_name": "v9.1", "prerelease": True, "assets": [{"name": "update.json"}]}]
        man = {"version": "v9.1", "assets": {"windows": {"file": "Rechtschreibung.exe", "sha256": sha}}}
        import json as _j

        def fake(url, timeout):
            return _j.dumps(rels if "api.github.com" in url else man).encode()
        with mock.patch.object(updater, "_get", side_effect=fake):
            self.assertEqual(updater.latest_prerelease("windows")[0], "v9.1")
            self.assertIsNone(updater.latest_prerelease("linux"))
        man["version"] = "v9.0"   # update.json passt nicht zum Tag -> nichts installieren
        with mock.patch.object(updater, "_get", side_effect=fake):
            self.assertIsNone(updater.latest_prerelease("windows"))


# ====================================================================
# Plattformen (laufen auf Windows und macOS, ohne Tastendruck oder Fenster)
# ====================================================================
SRC = Path(__file__).resolve().parents[1] / "src" / "rechtschreibung"


def top_level_names(module_file: str) -> set[str]:
    """Namen auf oberster Ebene eines Moduls, ohne es zu importieren (platform_win laedt sonst user32)."""
    import ast
    tree = ast.parse((SRC / module_file).read_text(encoding="utf-8"))
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                for n in ast.walk(t):
                    if isinstance(n, ast.Name):
                        names.add(n.id)
    return names


class Platforms(unittest.TestCase):
    def test_module_choice(self):
        self.assertEqual(sysplat.module_name("win32"), "platform_win")
        self.assertEqual(sysplat.module_name("darwin"), "platform_mac")
        self.assertEqual(sysplat.module_name("linux"), "platform_linux")
        self.assertIn(sysplat.plat.PLATFORM, ("windows", "macos"))
        self.assertEqual(sysplat.plat.PLATFORM, paths.SYSTEM)

    def test_same_names_everywhere(self):
        for f in ("platform_win.py", "platform_mac.py"):
            missing = set(sysplat.REQUIRED) - top_level_names(f)
            self.assertFalse(missing, f"{f} fehlt: {missing}")

    def test_only_sysplat_imports_platform_modules(self):
        for f in SRC.glob("*.py"):
            if f.name in ("sysplat.py",) or f.name.startswith("platform_"):
                continue
            text = f.read_text(encoding="utf-8")
            self.assertNotIn("platform_win", text, f.name)
            self.assertNotIn("platform_mac", text, f.name)

    def test_mac_hotkeys(self):
        # Qt auf dem Mac: Ctrl = Cmd, Meta = Control, Alt = Option
        self.assertEqual(platform_mac.parse_hotkey("Meta+Alt+Q"), (platform_mac.CONTROL_KEY | platform_mac.OPTION_KEY, 0x0C))
        self.assertEqual(platform_mac.parse_hotkey("Ctrl+Shift+F5"), (platform_mac.CMD_KEY | platform_mac.SHIFT_KEY, 0x60))
        self.assertEqual(platform_mac.parse_hotkey("Meta+Alt+Space")[1], 0x31)
        self.assertIsNone(platform_mac.parse_hotkey(""))
        self.assertIsNone(platform_mac.parse_hotkey("Ctrl+Ä"))
        # Schweizer Tastatur: Z liegt dort, wo auf der US-Tastatur Y ist
        self.assertEqual(platform_mac.parse_hotkey("Meta+Alt+Z", {"Z": 0x10})[1], 0x10)
        self.assertEqual(platform_mac.parse_hotkey("Meta+Alt+Z")[1], 0x06)

    def test_launch_agent(self):
        import plistlib
        exe = Path("/Users/test/Applications/Rechtschreibung.app/Contents/MacOS/Rechtschreibung")
        d = plistlib.loads(platform_mac.launch_agent_plist(exe))
        self.assertEqual(d["Label"], "ch.saaeeem.rechtschreibung")
        self.assertEqual(d["ProgramArguments"], [str(exe)])
        self.assertTrue(d["RunAtLoad"])
        self.assertFalse(d["KeepAlive"])

    def test_paths(self):
        home = Path("/Users/test")
        self.assertEqual(paths.data_dir("macos", home, {}), home / "Library/Application Support/saaeeem-rechtschreibung")
        self.assertEqual(paths.install_target("macos", home, {}), home / "Applications/Rechtschreibung.app")
        self.assertEqual(paths.lt_dir("macos", home, {}).name, "LanguageTool")
        win = {"APPDATA": r"C:\U\AppData\Roaming", "LOCALAPPDATA": r"C:\U\AppData\Local"}
        self.assertEqual(paths.data_dir("windows", home, win), Path(r"C:\U\AppData\Roaming") / "saaeeem-rechtschreibung")
        self.assertEqual(paths.install_target("windows", home, win),
                         Path(r"C:\U\AppData\Local") / "Programs" / "Rechtschreibung" / "Rechtschreibung.exe")
        self.assertEqual(paths.lt_dir("windows", home, win), Path(r"C:\U\AppData\Local") / "Programs" / "LanguageTool")
        self.assertEqual(paths.system_name("win32"), "windows")
        self.assertEqual(paths.system_name("darwin"), "macos")

    def test_bundle_of(self):
        exe = Path("/Users/t/Applications/Rechtschreibung.app/Contents/MacOS/Rechtschreibung")
        self.assertEqual(paths.bundle_of(exe, "macos"), Path("/Users/t/Applications/Rechtschreibung.app"))
        self.assertEqual(paths.bundle_of(Path(r"C:\x\Rechtschreibung.exe"), "windows"), Path(r"C:\x\Rechtschreibung.exe"))

    def test_first_run_without_claude(self):
        s = first_run_defaults(Settings(), claude_installed=False)
        self.assertFalse(s.claude_active)
        self.assertTrue(s.lt_active)
        s = first_run_defaults(Settings(), claude_installed=True)   # mit Claude: unveraendert
        self.assertTrue(s.claude_active)
        self.assertFalse(s.lt_active)

    def test_default_hotkeys(self):
        self.assertEqual(default_hotkeys("windows"), ("Ctrl+Alt+Q", "Ctrl+Alt+W"))
        self.assertEqual(default_hotkeys("macos"), ("Meta+Alt+Q", "Meta+Alt+W"))

    def test_texts(self):
        for key, val in i18n.TEXTS.items():
            self.assertEqual(len(val), 2, key)                      # immer Deutsch und Englisch
            if "@" in key:
                self.assertIn(key.split("@")[0], i18n.TEXTS, key)  # Abweichung nur zu bestehendem Text
        self.assertIn("Cmd+V", i18n.tr("selChanged", system="macos"))
        self.assertIn("Ctrl+V", i18n.tr("selChanged", system="windows"))

    def test_claude_candidates(self):
        c = claude.claude_candidates(Path("/Users/t"), {})
        self.assertIn(Path("/opt/homebrew/bin/claude"), c)
        self.assertIn(Path("/Users/t/.local/bin/claude"), c)

    def test_html_without_markers(self):
        mac = "<meta charset='utf-8'><b>Hallo</b> Welt"
        self.assertEqual(htmlclip.fragment_any(mac, markers=False), "<b>Hallo</b> Welt")
        self.assertEqual(htmlclip.fragment_any("<html><body><p>x</p></body></html>", markers=False), "<p>x</p>")
        self.assertEqual(htmlclip.fragment_any(mac, markers=True), "")   # Windows unveraendert: ohne Marken leer
        win = "<html><body><!--StartFragment--><i>a</i><!--EndFragment--></body></html>"
        self.assertEqual(htmlclip.fragment_any(win, markers=False), "<i>a</i>")


class Wizard(unittest.TestCase):
    """Einrichtungsassistent (v2.1.3): Auswahl, Schrittplanung, Auswertungen. Ohne Fenster und Netzwerk."""

    def test_validate(self):
        self.assertEqual(wizard.validate(wizard.Choice(claude=False, lt=False)), "wizNeedOne")
        self.assertEqual(wizard.validate(wizard.Choice(claude=True, lt=False)), "")
        self.assertEqual(wizard.validate(wizard.Choice(claude=False, lt=True)), "")

    def test_plan_fresh_device(self):
        c, st = wizard.Choice(claude=True, lt=True), wizard.State()
        self.assertEqual(wizard.plan_steps(c, st), ["claude_install", "claude_login", "lt_install", "apply"])

    def test_plan_skips_what_exists(self):
        st = wizard.State(claude_path="/x/claude", logged_in=True, lt_installed=True)
        self.assertEqual(wizard.plan_steps(wizard.Choice(claude=True, lt=True), st), ["apply"])
        st.logged_in = False
        self.assertEqual(wizard.plan_steps(wizard.Choice(claude=True, lt=False), st), ["claude_login", "apply"])
        st.logged_in = None   # unbekannt -> Anmeldung pruefen (der Schritt erkennt eine bestehende Anmeldung)
        self.assertEqual(wizard.plan_steps(wizard.Choice(claude=True, lt=False), st), ["claude_login", "apply"])

    def test_plan_without_claude_never_touches_claude(self):
        steps = wizard.plan_steps(wizard.Choice(claude=False, lt=True), wizard.State())
        self.assertEqual(steps, ["lt_install", "apply"])

    def test_plan_remove_lt(self):
        st = wizard.State(claude_path="c", logged_in=True, lt_installed=True)
        self.assertEqual(wizard.plan_steps(wizard.Choice(claude=True, lt=False, remove_lt=True), st),
                         ["lt_remove", "apply"])
        # Entfernen nur, wenn LanguageTool abgewaehlt und installiert ist
        self.assertEqual(wizard.plan_steps(wizard.Choice(claude=True, lt=True, remove_lt=True), st), ["apply"])
        st.lt_installed = False
        self.assertEqual(wizard.plan_steps(wizard.Choice(claude=True, lt=False, remove_lt=True), st), ["apply"])

    def test_auth_status(self):
        self.assertTrue(wizard.parse_auth_status('{"loggedIn": true, "authMethod": "claude.ai"}'))
        self.assertFalse(wizard.parse_auth_status('{"loggedIn": false}'))
        self.assertTrue(wizard.parse_auth_status('Info\n{"loggedIn":true}\n'))
        self.assertFalse(wizard.parse_auth_status("Not logged in. Run claude auth login"))
        self.assertIsNone(wizard.parse_auth_status(""))
        self.assertIsNone(wizard.parse_auth_status("error: unknown command"))

    def test_java_major(self):
        self.assertEqual(wizard.java_major('openjdk version "17.0.9" 2023-10-17'), 17)
        self.assertEqual(wizard.java_major('openjdk version "21" 2023-09-19'), 21)
        self.assertEqual(wizard.java_major('java version "1.8.0_391"'), 8)
        self.assertEqual(wizard.java_major("command not found"), 0)

    def test_jre_url(self):
        self.assertTrue(wizard.jre_url("windows", "AMD64").endswith("/17/ga/windows/x64/jre/hotspot/normal/eclipse"))
        self.assertIn("/mac/aarch64/", wizard.jre_url("macos", "arm64"))
        self.assertIn("/windows/aarch64/", wizard.jre_url("windows", "ARM64"))

    def test_java_in(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            jre = Path(d)
            self.assertIsNone(wizard.java_in(jre, "windows"))
            w = jre / "jdk-17.0.9+9-jre" / "bin" / "javaw.exe"
            w.parent.mkdir(parents=True)
            w.write_bytes(b"")
            self.assertEqual(wizard.java_in(jre, "windows"), w)
            m = jre / "jdk-17.0.9+9-jre" / "Contents" / "Home" / "bin" / "java"
            m.parent.mkdir(parents=True)
            m.write_bytes(b"")
            self.assertEqual(wizard.java_in(jre, "macos"), m)
            self.assertIsNone(wizard.java_in(jre / "fehlt", "macos"))

    def test_first_choice(self):
        s = Settings()
        c = wizard.first_choice(s, True, wizard.State(), env={})
        self.assertTrue(c.claude)
        self.assertFalse(c.lt)
        c = wizard.first_choice(s, True, wizard.State(), env={"RS_NO_CLAUDE": "1"})
        self.assertFalse(c.claude)
        self.assertTrue(c.lt)   # ohne Claude: LanguageTool vorschlagen
        s.claude_active, s.lt_active = False, True
        c = wizard.first_choice(s, False, wizard.State(), env={})   # spaeter: gespeicherte Einstellungen
        self.assertFalse(c.claude)
        self.assertTrue(c.lt)

    def test_apply_choice(self):
        s = Settings(hk_lt="")
        c = wizard.Choice(claude=True, lt=True, autostart=False, start_menu=False, ui_lang="de", corr_lang="de-CH")
        wizard.apply_choice(s, c, claude_ready=False, lt_ready=True)
        self.assertFalse(s.claude_active)        # Installation fehlgeschlagen -> nicht aktiv
        self.assertTrue(s.lt_active)
        self.assertTrue(s.hk_lt)                 # leere Taste -> Standardtaste
        self.assertEqual((s.ui_lang, s.corr_lang, s.autostart, s.start_menu), ("de", "de-CH", False, False))

    def test_steps_have_texts(self):
        for step in wizard.STEPS:
            self.assertIn(wizard.STEP_TEXT[step], i18n.TEXTS)
            self.assertTrue(hasattr(wizard.Runner, "_" + step) or step == "apply", step)

    def test_wizard_texts_exist(self):
        src = (SRC / "wizard.py").read_text(encoding="utf-8") + (SRC / "ui.py").read_text(encoding="utf-8") \
            + (SRC / "app.py").read_text(encoding="utf-8")
        import re
        for key in set(re.findall(r'tr\("(\w+)"', src)):
            self.assertIn(key, i18n.TEXTS, key)

    def test_settings_start_menu_default(self):
        self.assertTrue(Settings().start_menu)

    def test_mac_terminal_script(self):
        s = platform_mac.terminal_script(["/Users/a b/.local/bin/claude", "auth", "login"])
        self.assertEqual(s, "#!/bin/bash\n'/Users/a b/.local/bin/claude' auth login\n")

    @unittest.skipUnless(sys.platform.startswith("win"), "nur Windows")
    def test_win_path_with(self):
        from rechtschreibung import sysplat as sp
        pw = sp.plat
        self.assertEqual(pw.path_with(r"C:\a;C:\b", r"C:\c"), r"C:\a;C:\b;C:\c")
        self.assertIsNone(pw.path_with(r"C:\a;C:\Users\X\.local\bin\\", r"c:\users\x\.local\bin"))
        self.assertEqual(pw.path_with("", r"C:\c"), r"C:\c")


if __name__ == "__main__":
    unittest.main()
