from fastapi import FastAPI
from pydantic import BaseModel
from langdetect import detect, LangDetectException

from pipeline import find_schemes
from translator import to_english, translate_text, translate_schemes

# ── App ──────────────────────────────────────────────────────
app = FastAPI()

# ── Session memory ───────────────────────────────────────────
session_profiles: dict = {}
session_lang:     dict = {}

# ── Supported languages (ISO 639-1) ─────────────────────────
SUPPORTED_LANGS = {
    "en", "hi", "ta", "te", "kn", "ml", "mr", "gu", "bn", "pa", "or", "as", "ur"
}

# ── Request models ───────────────────────────────────────────
class ChatRequest(BaseModel):
    message:    str
    session_id: str | None = "default"

class LangRequest(BaseModel):
    session_id: str | None = "default"
    lang:       str = "en"

# ── Safe language detection ──────────────────────────────────
def detect_language_safe(text: str) -> str:
    """
    Detect language on every message — do NOT cache across turns.
    Falls back to 'en' for very short text or unsupported scripts.
    """
    text = text.strip()
    if len(text) < 5:
        return "en"
    try:
        lang = detect(text)
    except LangDetectException:
        return "en"
    return lang if lang in SUPPORTED_LANGS else "en"

# ── /set-lang  (called by UI language selector) ───────────────
@app.post("/set-lang")
def set_lang(req: LangRequest):
    """Manually lock the session to a specific language."""
    session_id = req.session_id or "default"
    lang = req.lang if req.lang in SUPPORTED_LANGS else "en"
    session_lang[session_id] = lang
    return {"status": "ok", "lang": lang}

# ── /reset ────────────────────────────────────────────────────
@app.post("/reset")
def reset(req: ChatRequest):
    """Clear session profile and language lock."""
    session_id = req.session_id or "default"
    session_profiles.pop(session_id, None)
    session_lang.pop(session_id, None)
    return {"status": "reset"}

# ── /chat ─────────────────────────────────────────────────────
@app.post("/chat")
def chat(req: ChatRequest):

    session_id = req.session_id or "default"
    text       = req.message.strip()

    # ── 1. Determine response language ──────────────────────
    # Priority: manually set via /set-lang  >  auto-detect per message
    if session_id in session_lang:
        # User pinned a language via the UI selector — respect it
        lang = session_lang[session_id]
    else:
        # Auto-detect on EVERY message so switching language mid-chat works
        lang = detect_language_safe(text)

    # ── 2. Translate input → English for the pipeline ───────
    # This is the critical fix: pipeline only works well with English input.
    english_text = to_english(text)

    # ── 3. Run pipeline with English text ───────────────────
    profile, resp = find_schemes(
        english_text,
        session_profiles.get(session_id, {})
    )
    session_profiles[session_id] = profile

    # ── 4. Translate output → user's language ───────────────
    if resp["type"] in ("clarification", "no_result"):
        resp["message"] = translate_text(resp["message"], lang)

    elif resp["type"] == "result":
        resp["primary"]   = translate_schemes(resp["primary"],   lang)
        resp["secondary"] = translate_schemes(resp["secondary"], lang)

    resp["lang"] = lang
    return resp