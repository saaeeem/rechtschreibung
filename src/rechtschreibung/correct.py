"""Korrektur unabhaengig von Plattform und Oberflaeche: Text, HTML-Fragment oder Word-Absaetze
mit Claude oder LanguageTool. Laeuft im Hintergrund-Thread. Rueckgabe immer (Ergebnis, Fehleranzahl)."""

import re

from . import languagetool as lt
from .textdiff import word_edits  # noqa: F401  (fuer Tests/Aufrufer)
from .claude import (TASK_EFFORT, TASK_TIMEOUT, ClaudeError, build_prompt, build_task_prompt, call_claude,
                     call_claude_image, extract_result, split_length)

_SECTION = re.compile(r"(?s)<<<(\d+)>>>\r?\n?(.*?)(?=\r?\n?<<<\d+>>>|$)")


def text(engine: str, s: str, corr_lang: str, on_wait=None) -> tuple[str, int]:
    if engine == "lt":
        return lt.correct_text(s, corr_lang, on_wait)
    return extract_result(call_claude(s, build_prompt(corr_lang, " Keep all line breaks and blank lines exactly.")))


def solve(task: str, corr_lang: str) -> tuple[str, int]:
    r"""«Aufgabe an Claude» (Testmodus): Aufgabenstellung in der Korrektursprache loesen, Rueckgabe (Loesung, -1).
    Laengenangaben (\S2, \W50) kommen in den Prompt statt in die Aufgabe."""
    task, length = split_length(task)
    res, _ = extract_result(call_claude(task, build_task_prompt(corr_lang, length), timeout=TASK_TIMEOUT, effort=TASK_EFFORT))
    if not res.strip():
        raise ClaudeError("task-empty")
    return res, -1


def solve_image(png: bytes, corr_lang: str, length: dict[str, int] | None = None) -> tuple[str, int]:
    """Wie solve, die Aufgabe steht auf einem Bild (PNG)."""
    res, _ = extract_result(call_claude_image(png, build_task_prompt(corr_lang, length, image=True),
                                              TASK_TIMEOUT, TASK_EFFORT))
    if not res.strip():
        raise ClaudeError("task-empty")
    return res, -1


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
    # Umbrueche/Leerzeichen am Anfang und Ende eines Absatzes gar nicht senden und danach unveraendert
    # wieder anhaengen: Claude und das Auswerten der Marker verlieren sie sonst (z. B. Shift+Enter am Absatzende).
    parts = [split_edges(t) for t in texts]
    # Zeilenumbruch innerhalb eines Absatzes (Shift+Enter) liefert Word als \v -> als \n senden,
    # sonst geht er bei Claude verloren. Zurueck in \v wandelt office_apply.
    inp = "".join(f"<<<{i}>>>\n{core.replace(chr(11), chr(10))}\n" for i, (_, core, _) in enumerate(parts, 1))
    prompt = build_prompt(corr_lang, " The text consists of sections starting with <<<n>>>. Correct each section "
                                     "separately, keep all markers <<<n>>> unchanged in the same order and do not "
                                     "merge sections. Keep all line breaks inside a section exactly.")
    out, count = extract_result(call_claude(inp, prompt))
    found = {int(m.group(1)): m.group(2).rstrip("\r\n") for m in _SECTION.finditer(out)}
    if sorted(found) != list(range(1, len(texts) + 1)):
        raise ClaudeError("para-mismatch")
    out_texts = []
    for i, (lead, core, trail) in enumerate(parts, 1):
        res = found[i].strip(_EDGE)
        out_texts.append(lead + res + trail if res else texts[i - 1])   # leere Antwort -> Absatz unveraendert
    return out_texts, count


_EDGE = " \t\r\n\v"


def split_edges(t: str) -> tuple[str, str, str]:
    """'\\vText\\v\\v' -> ('\\v', 'Text', '\\v\\v'): Rand aus Leerzeichen und Umbruechen, Kern, Rand."""
    core = t.strip(_EDGE)
    if not core:
        return t, "", ""
    start = len(t) - len(t.lstrip(_EDGE))
    return t[:start], core, t[start + len(core):]
