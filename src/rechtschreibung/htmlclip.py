"""HTML aus der Zwischenablage (Browser, Web-Editoren): Fragment lesen, fuer das Einfuegen aufbereiten."""

import html as _html
import re

_FRAG = re.compile(r"(?s)<!--StartFragment-->(.*)<!--EndFragment-->")


def fragment(full_html: str) -> str:
    """Markierter Teil aus dem HTML der Zwischenablage. Leer, wenn keine Fragment-Marken vorhanden sind."""
    m = _FRAG.search(full_html or "")
    return m.group(1) if m else ""


def fragment_any(full_html: str, markers: bool = True) -> str:
    """Wie fragment(). markers=False (macOS): HTML ohne Marken -> Inhalt von <body> ohne
    <meta>/<html>/<head>-Rahmen. Mit Marken gilt immer der markierte Teil."""
    if markers or _FRAG.search(full_html or ""):
        return fragment(full_html)
    s = full_html or ""
    m = re.search(r"(?is)<body[^>]*>(.*)</body>", s)
    if m:
        s = m.group(1)
    s = re.sub(r"(?is)<head\b.*?</head>|<meta\b[^>]*>|</?html\b[^>]*>|</?body\b[^>]*>", "", s)
    return s.strip()


def wrap(frag: str) -> str:
    """Fragment als vollstaendiges HTML mit Marken (Qt erzeugt daraus das Windows-Format 'HTML Format')."""
    return f"<html><body><!--StartFragment-->{frag}<!--EndFragment--></body></html>"


def to_inline(result: str) -> str:
    """Alle Absaetze in Zeilenumbrueche umwandeln -> reiner Inline-Inhalt, der Editor baut keine Bloecke um."""
    # <br> am Ende eines Blocks ist ueberzaehlig, sobald das Blockende selbst zum <br> wird.
    # Sonst wird aus einer Leerzeile <div><br></div> (Outlook, Gmail) eine doppelte.
    result = re.sub(r"(?is)<br\s*/?>\s*(</(p|div)>)", r"\1", result)
    result = re.sub(r"(?is)</(p|div)>\s*<(p|div)\b[^>]*>", "<br />", result)
    result = re.sub(r"(?is)^\s*<(p|div)\b[^>]*>", "", result)
    return re.sub(r"(?is)</(p|div)>\s*$", "", result)


def to_plain(frag: str) -> str:
    """Sichtbarer Text des Fragments (fuer das Textformat der Zwischenablage und die Pruefung)."""
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\r\n", frag)
    s = re.sub(r"<[^>]+>", "", s)
    return _html.unescape(s).replace("\xa0", " ")


def entity(text: str) -> str:
    """'&amp;' -> '&'; unbekannte Entitaeten -> '?' (wie v1)."""
    out = _html.unescape(text)
    return "?" if out == text else out


def escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
