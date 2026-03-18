"""
PHASE 3 — profile_extractor.py
Extracts structured user profile from free-text input (any language,
after translation).  Uses regex + keyword heuristics — no LLM needed.
"""

import re

# ── State name lookup ──────────────────────────────────────────────────────
INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka",
    "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram",
    "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli",
    "Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep",
    "Puducherry",
]

CATEGORY_KEYWORDS = {
    "widow":        "Widow",
    "widowed":      "Widow",
    "student":      "Student",
    "farmer":       "Farmer",
    "agriculture":  "Farmer",
    "disabled":     "Differently Abled",
    "disability":   "Differently Abled",
    "differently abled": "Differently Abled",
    "sc":           "SC",
    "scheduled caste": "SC",
    "st":           "ST",
    "scheduled tribe": "ST",
    "obc":          "OBC",
    "other backward": "OBC",
    "bpl":          "BPL",
    "below poverty": "BPL",
    "minority":     "Minority",
    "senior":       "Senior Citizen",
    "elderly":      "Senior Citizen",
    "pregnant":     "Pregnant Woman",
    "maternity":    "Pregnant Woman",
    "unemployed":   "Unemployed",
    "self.employ":  "Self Employed",
    "entrepreneur": "Entrepreneur",
    "girl child":   "Girl Child",
    "girl":         "Girl Child",
}


def extract_profile(text: str) -> dict:
    """
    Parse free text → profile dict.

    Returns dict with any of:
        age, gender, state, income, category, keyword
    """
    profile: dict = {}
    t = text.lower()

    # ── Age ────────────────────────────────────────────────────────────────
    age_patterns = [
        r'(\d+)\s*(?:year|yr)s?\s*old',
        r'aged?\s*(\d+)',
        r'age[:\s]+(\d+)',
        r'i\s*am\s*(\d+)',
        r'(\d+)\s*(?:year|yr)s?\s*of\s*age',
    ]
    for pat in age_patterns:
        m = re.search(pat, t)
        if m:
            profile["age"] = int(m.group(1))
            break

    # ── Gender ─────────────────────────────────────────────────────────────
    female_words = ["female", "woman", "women", "girl", "wife", "mother",
                    "widow", "she", "her", "bride", "daughter"]
    male_words   = ["male", "man", "men", "boy", "husband", "father",
                    "widower", "he", "his", "son"]

    if any(w in t for w in female_words):
        profile["gender"] = "Female"
    elif any(w in t for w in male_words):
        profile["gender"] = "Male"

    # ── State ──────────────────────────────────────────────────────────────
    for state in INDIAN_STATES:
        if state.lower() in t:
            profile["state"] = state
            break

    # ── Income ─────────────────────────────────────────────────────────────
    income_patterns = [
        (r'(\d+(?:\.\d+)?)\s*lakh(?:\s*per\s*year)?', lambda m: float(m.group(1)) * 100_000),
        (r'(\d+(?:\.\d+)?)\s*(?:lac|lakhs)',           lambda m: float(m.group(1)) * 100_000),
        (r'(?:rs\.?|₹|inr)\s*([\d,]+)',               lambda m: float(m.group(1).replace(",", ""))),
        (r'income\s*(?:of\s*)?(?:rs\.?|₹)?\s*([\d,]+)', lambda m: float(m.group(1).replace(",", ""))),
        (r'earning\s*(?:rs\.?|₹)?\s*([\d,]+)',         lambda m: float(m.group(1).replace(",", ""))),
        (r'salary\s*(?:of\s*)?(?:rs\.?|₹)?\s*([\d,]+)',lambda m: float(m.group(1).replace(",", ""))),
    ]
    for pat, converter in income_patterns:
        m = re.search(pat, t)
        if m:
            try:
                profile["income"] = converter(m)
                break
            except Exception:
                pass

    # ── Category ───────────────────────────────────────────────────────────
    for keyword, category in CATEGORY_KEYWORDS.items():
        if keyword in t:
            profile["category"] = category
            break

    # ── Keyword (for fuzzy scheme search) ──────────────────────────────────
    # Grab the most meaningful noun phrase as a search keyword
    intent_keywords = [
        "marriage", "education", "scholarship", "loan", "housing", "health",
        "pension", "employment", "startup", "business", "maternity", "skill",
        "training", "insurance", "medical", "food", "ration", "land",
        "toilet", "electricity", "water", "sanitation",
    ]
    for kw in intent_keywords:
        if kw in t:
            profile["keyword"] = kw
            break

    return profile


def missing_fields(profile: dict) -> list[str]:
    """Return list of required fields not yet in profile."""
    required = ["age", "state", "income"]
    return [f for f in required if f not in profile]


def profile_summary(profile: dict) -> str:
    parts = []
    if "age"      in profile: parts.append(f"Age: {profile['age']}")
    if "gender"   in profile: parts.append(f"Gender: {profile['gender']}")
    if "state"    in profile: parts.append(f"State: {profile['state']}")
    if "income"   in profile: parts.append(f"Income: ₹{profile['income']:,.0f}/year")
    if "category" in profile: parts.append(f"Category: {profile['category']}")
    if "keyword"  in profile: parts.append(f"Interest: {profile['keyword']}")
    return ", ".join(parts) if parts else "No profile extracted yet"


if __name__ == "__main__":
    tests = [
        "I am a 52 year old widow from Tamil Nadu earning 1.5 lakh per year",
        "25 year old male farmer from Maharashtra, income 80000",
        "Female student aged 19 from Kerala, BPL family",
        "I need scholarship for my education, I live in Delhi",
    ]
    for t in tests:
        p = extract_profile(t)
        print(f"\nInput : {t}")
        print(f"Profile: {p}")
        print(f"Missing: {missing_fields(p)}")
