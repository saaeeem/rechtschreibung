"""Korrektursprachen: Code -> Anzeigenamen, LanguageTool-Code und Regel fuer den Claude-Prompt."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CorrLang:
    code: str
    name_de: str
    name_en: str
    lt_code: str
    rule: str  # fuer den Prompt, Englisch


CORR_LANGS = [
    CorrLang("en-US", "Englisch (USA)", "English (US)", "en-US", "American English spelling (e.g. color, organize)."),
    CorrLang("en-GB", "Englisch (Grossbritannien)", "English (UK)", "en-GB", "British English spelling (e.g. colour, organise)."),
    CorrLang("de-CH", "Deutsch (Schweiz)", "German (Switzerland)", "de-CH", "Swiss Standard German: always write ss instead of Eszett."),
    CorrLang("de-DE", "Deutsch (Deutschland)", "German (Germany)", "de-DE", "Standard German as used in Germany, with Eszett where required."),
    CorrLang("de-AT", "Deutsch (Österreich)", "German (Austria)", "de-AT", "Austrian Standard German, with Eszett where required; Austrian words such as Jaenner are correct."),
    CorrLang("fr-CH", "Französisch (Schweiz)", "French (Switzerland)", "fr", "Swiss French: septante, huitante and nonante are correct."),
    CorrLang("fr-FR", "Französisch (Frankreich)", "French (France)", "fr", "French as used in France."),
    CorrLang("it-IT", "Italienisch", "Italian", "it", "Standard Italian."),
    CorrLang("es-ES", "Spanisch", "Spanish", "es", "Standard Spanish (Spain)."),
]
BY_CODE = {l.code: l for l in CORR_LANGS}

UI_LANGS = [("en", "English"), ("de", "Deutsch")]


def lang_name(code: str, ui_lang: str) -> str:
    l = BY_CODE[code]
    return l.name_de if ui_lang == "de" else l.name_en
