"""Unterschiede zwischen Original und Korrektur auf Wortebene (ohne Abhaengigkeiten)."""

import difflib
import re

_TOKEN = re.compile(r"\w+|\s+|[^\w\s]", re.UNICODE)


def _u16(s: str) -> int:
    """Laenge in UTF-16-Einheiten (so zaehlt Word Positionen; Emoji zaehlen doppelt)."""
    return len(s.encode("utf-16-le")) // 2


def word_edits(old: str, new: str) -> list[tuple[int, int, str]]:
    """Unterschiede auf Wortebene als [(Start, Ende, Ersatz)] in UTF-16-Positionen von old,
    von hinten nach vorne sortiert. So kann jede Aenderung einzeln eingesetzt werden,
    ohne den Rest (und dessen Formatierung) anzufassen."""
    a, b = _TOKEN.findall(old), _TOKEN.findall(new)
    pos = [0]
    for t in a:
        pos.append(pos[-1] + _u16(t))
    edits = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            edits.append((pos[i1], pos[i2], "".join(b[j1:j2])))
    return edits[::-1]
