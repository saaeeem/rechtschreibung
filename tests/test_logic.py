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
from rechtschreibung import claude, i18n, paths, platform_mac, sysplat  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
