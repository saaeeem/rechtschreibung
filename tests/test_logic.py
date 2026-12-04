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
from rechtschreibung.config import ahk_to_qt  # noqa: E402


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

    def test_paragraph_mismatch(self):
        with mock.patch.object(correct, "call_claude", return_value="<<<1>>>\nEins und zwei\n<<<FEHLER:1>>>"):
            with self.assertRaises(ClaudeError):
                correct.paragraphs("claude", ["eins", "zwei"], "de-CH")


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


if __name__ == "__main__":
    unittest.main()
