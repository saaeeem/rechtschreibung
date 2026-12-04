"""Korrektur unabhaengig von Plattform und Oberflaeche: Text, HTML-Fragment oder Word-Absaetze
mit Claude oder LanguageTool. Laeuft im Hintergrund-Thread. Rueckgabe immer (Ergebnis, Fehleranzahl)."""

import re

from . import languagetool as lt
from .textdiff import word_edits  # noqa: F401  (fuer Tests/Aufrufer)
from .claude import ClaudeError, build_prompt, call_claude, extract_result

_SECTION = re.compile(r"(?s)<<<(\d+)>>>\r?\n?(.*?)(?=\r?\n?<<<\d+>>>|$)")


def text(engine: str, s: str, corr_lang: str, on_wait=None) -> tuple[str, int]:
    if engine == "lt":
        return lt.correct_text(s, corr_lang, on_wait)
    return extract_result(call_claude(s, build_prompt(corr_lang, " Keep all line breaks and blank lines exactly.")))


def html(engine: str, frag: str, corr_lang: str, on_wait=None) -> tuple[str, int]:
    """Formatierter Text (Browser, Web-Editoren): nur sichtbaren Text korrigieren, Tags unveraendert lassen."""
    if engine == "lt":
        return lt.correct_html(frag, corr_lang, on_wait)
    return extract_result(call_claude(frag, build_prompt(
        corr_lang, " The text is an HTML fragment. Correct only the visible text. All HTML tags, attributes, "
                   "blank lines, <br> and &nbsp; must stay exactly unchanged. Output only the corrected HTML.")))


def paragraphs(engine: str, texts: list[str], corr_lang: str, on_wait=None) -> tuple[list[str], int]:
    """Word/Outlook: alle Absaetze in einem Aufruf. Claude bekommt sie mit Markern <<<n>>> getrennt."""
    if engine == "lt":
        return lt.correct_paragraphs(texts, corr_lang, on_wait)
    # Zeilenumbruch innerhalb eines Absatzes (Shift+Enter) liefert Word als \v -> als \n senden,
    # sonst geht er bei Claude verloren. Zurueck in \v wandelt office_apply.
    inp = "".join(f"<<<{i}>>>\n{t.replace(chr(11), chr(10))}\n" for i, t in enumerate(texts, 1))
    prompt = build_prompt(corr_lang, " The text consists of sections starting with <<<n>>>. Correct each section "
                                     "separately, keep all markers <<<n>>> unchanged in the same order and do not "
                                     "merge sections. Keep all line breaks inside a section exactly.")
    out, count = extract_result(call_claude(inp, prompt))
    found = {int(m.group(1)): m.group(2).rstrip("\r\n") for m in _SECTION.finditer(out)}
    if sorted(found) != list(range(1, len(texts) + 1)):
        raise ClaudeError("para-mismatch")
    return [found[i] for i in range(1, len(texts) + 1)], count
