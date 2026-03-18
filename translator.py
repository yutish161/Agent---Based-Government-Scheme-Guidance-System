import time
from deep_translator import GoogleTranslator
from langdetect import detect, LangDetectException

def detect_lang(text: str) -> str:
    try:
        text = text.strip()
        if len(text) < 4:
            return "en"
        return detect(text)
    except (LangDetectException, Exception):
        return "en"

def _translate(text: str, source: str, target: str, retries: int = 2) -> str:
    if not text or not text.strip():
        return text
    if source == target:
        return text
    for attempt in range(retries):
        try:
            result = GoogleTranslator(source=source, target=target).translate(text)
            return result if result else text
        except Exception:
            if attempt < retries - 1:
                time.sleep(0.5)
    return text

def to_english(text: str) -> str:
    if not text or not text.strip():
        return text
    lang = detect_lang(text)
    if lang == "en":
        return text
    return _translate(text, source=lang, target="en")

def from_english(text: str, target_lang: str) -> str:
    if not text or not text.strip():
        return text
    if target_lang == "en":
        return text
    return _translate(text, source="en", target=target_lang)

def translate_text(text: str, target_lang: str) -> str:
    return from_english(text, target_lang)

_TRANSLATE_FIELDS = {
    "scheme_name", "about_scheme", "eligibility_criteria",
    "benefits_of_scheme", "steps_to_avail"
}

def translate_schemes(schemes: list, lang: str) -> list:
    if lang == "en" or not schemes:
        return schemes
    translated = []
    for s in schemes:
        ts = {}
        for k, v in s.items():
            if k in _TRANSLATE_FIELDS and isinstance(v, str) and v.strip():
                ts[k] = from_english(v, lang)
            else:
                ts[k] = v
        translated.append(ts)
    return translated