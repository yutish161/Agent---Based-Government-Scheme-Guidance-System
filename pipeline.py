import json
import re
import sqlite3
import chromadb
from sentence_transformers import SentenceTransformer
from groq import Groq
import os
from dotenv import load_dotenv

load_dotenv()

# ───────────────── INIT ─────────────────

print("Loading models...")
embedder = SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
chroma     = chromadb.PersistentClient(path="./chromadb_store")
collection = chroma.get_collection("schemes")
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
print("Ready!\n")

# ───────────────── UTILS ─────────────────

def safe_json(val, default=None):
    if val in [None, "", "[]"]:
        return default if default is not None else []
    try:
        return json.loads(val)
    except:
        return default if default is not None else []

def get_db():
    conn = sqlite3.connect("schemes.db")
    conn.row_factory = sqlite3.Row
    return conn

# ───────────────── NORMALIZATION ─────────────────

def normalize_profile(p):

    caste_map = {
        "sc": "sc", "scheduled caste": "sc",
        "st": "st", "scheduled tribe": "st",
        "obc": "obc", "bc": "obc", "mbc": "obc",
        "general": "general", "gen": "general",
        "ews": "ews", "minority": "minority"
    }

    if p.get("caste"):
        c = str(p["caste"]).lower().strip()
        p["caste"] = caste_map.get(c, c)

    if p.get("gender"):
        p["gender"] = str(p["gender"]).lower()

    if p.get("state"):
        s = str(p["state"]).lower()
        if "tamil" in s or "chennai" in s:
            p["state"] = "Tamil Nadu"
        elif "rajasthan" in s:
            p["state"] = "Rajasthan"
        elif "maharashtra" in s:
            p["state"] = "Maharashtra"
        else:
            p["state"] = p["state"].title()

    if p.get("occupations"):
        occ_map = {
            "student": "student", "farmer": "farmer",
            "unemployed": "unemployed", "worker": "worker"
        }
        p["occupations"] = [
            occ_map.get(o.lower(), o.lower())
            for o in p["occupations"]
        ]

    return p

# ───────────────── QUICK ENTITY PARSER ─────────────────

def parse_quick_entities(text, profile):
    t = text.lower().strip()
    caste_vals = {
        "sc": "sc", "st": "st", "obc": "obc", "bc": "obc",
        "mbc": "obc", "general": "general", "gen": "general",
        "ews": "ews", "minority": "minority"
    }
    if t in caste_vals:
        profile["caste"] = caste_vals[t]
    if "lakh" in t:
        num = re.findall(r"\d+", t)
        if num:
            profile["income_annual"] = int(num[0]) * 100000
    if re.fullmatch(r"\d{4,}", t):
        profile["income_annual"] = int(t)
    return profile

# ───────────────── PROFILE + INTENT EXTRACTION ─────────────────

def extract_profile(query: str, session_profile: dict = None):
    """
    Extract demographic profile AND intent from ANY conversational input style.
    Handles: full sentences, partial info, comma-separated values, follow-ups,
    single words, numbers-only (income), caste codes, topic keywords, etc.
    """
    session_context = ""
    if session_profile:
        ctx_parts = []
        if session_profile.get("state"):       ctx_parts.append(f"state={session_profile['state']}")
        if session_profile.get("occupations"): ctx_parts.append(f"occupation={session_profile['occupations']}")
        if session_profile.get("income_annual") is not None: ctx_parts.append(f"income={session_profile['income_annual']}")
        if session_profile.get("caste"):       ctx_parts.append(f"caste={session_profile['caste']}")
        if ctx_parts:
            session_context = f"\nExisting user profile so far: {', '.join(ctx_parts)}"

    prompt = f"""You are a smart parser for an Indian government scheme chatbot.
Extract ALL available information from the user message below. Users type informally — handle ALL styles.{session_context}

User message: "{query}"

Return ONLY valid JSON:
{{
  "age": null or integer,
  "gender": null or "male" or "female",
  "state": null or Indian state name string,
  "caste": null or one of: "sc", "st", "obc", "general", "ews", "minority",
  "income_annual": null or integer (annual income in rupees),
  "occupations": [] or list like ["farmer"], ["student"], ["unemployed"], etc.,
  "marital_status": null or "married"/"unmarried"/"widow"/"widower"/"divorced",
  "disability": false or true,
  "show_all": false or true (true if user says "show all", "give all schemes", "list all", etc.),
  "query_intent": "brief topic phrase if user asked for something specific, else empty string",
  "intent_keywords": []
}}

Parsing rules — be VERY liberal:
- "10000,sc" → income_annual=10000, caste="sc"
- "10000" alone → income_annual=10000
- "sc" or "obc" alone → caste="sc"/"obc"
- "pest control" → query_intent="pest control", intent_keywords=["pest","control","pesticide","crop protection"]
- "all schemes" / "show all" / "give everything" → show_all=true
- "1.5 lakh" → income_annual=150000
- "₹50,000" or "rs 50000" → income_annual=50000
- "I'm a farmer" → occupations=["farmer"]
- Numbers like 25 or 30 that seem like age → age=25
- State names in any language or abbreviation → normalise to English state name
- intent_keywords: expand the topic with related synonyms (e.g. "pest" → ["pest","pesticide","crop protection","plant protection","insecticide"])
- If query is just providing missing info (e.g. answering a clarification question), extract whatever is there; leave everything else null/false/[]
"""
    res = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=400,
    )
    text = re.sub(r"```(?:json)?|```", "", res.choices[0].message.content).strip()
    try:
        return json.loads(text)
    except:
        return {
            "age": None, "gender": None, "state": None,
            "caste": None, "income_annual": None,
            "occupations": [], "marital_status": None,
            "disability": False,
            "query_intent": query,
            "intent_keywords": query.lower().split()
        }

# ───────────────── MERGE PROFILES ─────────────────

# Keys that belong to the current query only — never persist across turns
_EPHEMERAL_KEYS = {"query_intent", "intent_keywords"}

def merge_profiles(old, new):
    # Start from old profile but strip ephemeral keys so they don't bleed between turns
    merged = {k: v for k, v in old.items() if k not in _EPHEMERAL_KEYS}
    for k, v in new.items():
        if v not in [None, "", [], False]:
            merged[k] = v
    return merged

# ───────────────── CLARIFICATION CHECK ─────────────────

def detect_missing(profile: dict) -> list[str]:

    has_state      = bool(profile.get("state"))
    has_occupation = bool(profile.get("occupations"))
    has_income     = profile.get("income_annual") is not None
    has_caste      = profile.get("caste") is not None
    has_gender     = bool(profile.get("gender"))
    has_marital    = bool(profile.get("marital_status"))

    show_all       = profile.get("show_all", False)
    intent_text    = profile.get("query_intent", "").strip().lower()

    meaningful_intent = (
        intent_text
        and intent_text not in ["male", "female", "widow", "widower"]
    )

    # If user asked show all
    if show_all:
        return []

    # If user has NOT given occupation yet → always ask
    if not has_occupation:
        return ["your occupation (farmer, student, unemployed, worker, etc.)"]

    # If user has NOT given state yet → ask
    if not has_state:
        return ["your state (Tamil Nadu, Maharashtra, Rajasthan, etc.)"]

    # If user gave occupation + state but nothing else,
    # then ask income and caste progressively
    if not has_income:
        return ["your annual family income (e.g. 50000 or 1.5 lakh)"]

    if not has_caste:
        return ["your caste category (SC / ST / OBC / General / EWS / Minority)"]

    return []

# ───────────────── SEMANTIC SEARCH ─────────────────

# Occupation-to-domain mapping — used to enrich the semantic query
# so ChromaDB retrieves occupation-appropriate documents from the start
_OCC_DOMAIN = {
    "student":          "scholarship education training stipend merit award study",
    "farmer":           "agriculture crop seed irrigation subsidy kisan soil",
    "unemployed":       "employment job skill training placement livelihood",
    "worker":           "labour wage construction welfare scheme workers",
    "self_employed":    "business loan startup enterprise entrepreneur mudra",
    "artisan":          "craft handicraft weaver tool subsidy artisan award",
    "fisherman":        "fishing boat net marine coastal aquaculture",
    "construction":     "construction building worker safety welfare",
    "domestic_worker":  "domestic worker household maid welfare support",
    "driver":           "transport driver vehicle welfare scheme",
    "differently_abled":"disability divyang pwd assistive rehabilitation",
    "ex_serviceman":    "veteran armed forces ex serviceman pension welfare",
    "sportsperson":     "sports athlete prize medal incentive",
    "street_vendor":    "vendor hawker petty shop loan licence",
    "bpl":              "below poverty line poor subsidy ration benefit",
}

def semantic_search(query, intent, profile, top_k=80):
    """
    Build an occupation-first, intent-aware embedding query.
    Returns (ids, distances) so we can apply a similarity threshold.
    """
    occupations = profile.get("occupations") or ["general public"]
    state       = profile.get("state") or "India"
    keywords    = profile.get("intent_keywords") or []
    kw_str      = " ".join(keywords)

    # Build occupation domain terms to anchor the embedding
    occ_domains = " ".join(
        _OCC_DOMAIN.get(occ, occ) for occ in occupations
    )

    # Query structure: intent first, then occupation domain, then demographics
    semantic_query = (
        f"{intent} {kw_str} "
        f"government welfare scheme for {' '.join(occupations)} "
        f"{occ_domains} "
        f"in {state}. {query}"
    )

    emb = embedder.encode(semantic_query).tolist()
    res = collection.query(
        query_embeddings=[emb],
        n_results=top_k,
        include=["distances"]
    )
    ids       = res["ids"][0]
    distances = res["distances"][0]          # cosine distance (lower = more similar)
    return ids, distances

# ───────────────── RULE FILTER ─────────────────

def rule_filter(candidate_ids, profile):

    if not candidate_ids:
        return []

    conn = get_db()
    placeholders = ",".join("?" * len(candidate_ids))
    rows = conn.execute(
        f"SELECT * FROM schemes WHERE id IN ({placeholders})",
        candidate_ids
    ).fetchall()
    conn.close()

    matched = []
    seen    = set()

    for row in rows:

        if row["scheme_name"] in seen:
            continue
        seen.add(row["scheme_name"])

        # Gender
        if row["gender"] not in ["all", None, ""]:
            if not profile.get("gender") or profile["gender"] != row["gender"]:
                continue

        # Age
        min_age = row["min_age"]
        max_age = row["max_age"]
        if min_age or max_age:
            if not profile.get("age"):
                continue
            if min_age and profile["age"] < min_age:
                continue
            if max_age and profile["age"] > max_age:
                continue

        # State
        if profile.get("state") and row["state"] != "all":
            if profile["state"].lower() != row["state"].lower():
                continue

        # Income  ← NEW
        income_limit = row["income_limit_annual"]
        if income_limit and profile.get("income_annual"):
            if profile["income_annual"] > income_limit:
                continue

        # Caste
        caste_list = safe_json(row["caste_eligibility"])
        if caste_list and "all" not in caste_list:
            if not profile.get("caste") or profile["caste"] not in caste_list:
                continue

        # Marital
        marital_list = safe_json(row["marital_status"])
        if marital_list and "any" not in marital_list:
            if not profile.get("marital_status") or profile["marital_status"] not in marital_list:
                continue

        # Occupation
        occ_list = safe_json(row["occupation"])
        if occ_list and "general_public" not in occ_list:
            if not profile.get("occupations"):
                continue
            if not any(o in occ_list for o in profile["occupations"]):
                continue

        # Disability
        disability_list = safe_json(row["disability"])
        if disability_list:
            if not profile.get("disability"):
                continue

        matched.append(dict(row))

    return matched

# ───────────────── INTENT RELEVANCE SCORE ─────────────────  ← NEW

def intent_relevance(scheme: dict, keywords: list[str]) -> int:
    """
    Score how well a scheme matches the user's specific topic keywords.
    Checks scheme_name, brief_description, benefits, eligibility, tags, category.
    Returns a count of keyword hits (0 = no match at all).
    """
    if not keywords:
        return 1   # no keywords → don't penalise

    # Build a single searchable blob (lowercase)
    blob = " ".join(filter(None, [
        scheme.get("scheme_name", ""),
        scheme.get("brief_description", ""),
        scheme.get("benefits", ""),
        scheme.get("eligibility", ""),
        scheme.get("category", ""),
        " ".join(safe_json(scheme.get("tags"), [])),
    ])).lower()

    hits = sum(1 for kw in keywords if kw.lower() in blob)
    return hits

# ───────────────── RANK ─────────────────

def rank_schemes(matched: list, profile: dict, distances: dict):
    """
    Scoring weights:
      intent_keywords match  → up to 10 pts  (NEW — highest weight)
      semantic similarity    →  0-4 pts       (NEW — from ChromaDB distance)
      state match            →    4 pts
      occupation match       →    4 pts
      caste match            →    2 pts
      disability match       →    3 pts

    Thresholds:
      primary   ≥ 8
      secondary ≥ 3
      discarded  < 3  (no real intent match at all)
    """
    primary   = []
    secondary = []
    keywords  = profile.get("intent_keywords") or []

    for s in matched:
        score = 0

        # ── Intent keyword relevance ──
        # Only apply keyword gate when user asked for a specific topic.
        # If keywords is empty the user just described their profile → score all schemes.
        if keywords:
            hits = intent_relevance(s, keywords)
            if hits == 0:
                continue          # off-topic → skip
            score += min(hits * 2, 10)
        else:
            score += 2            # small base score so demographic points can promote to primary

        # ── Semantic similarity from ChromaDB (distance → score) ──
        dist = distances.get(s["id"], 1.0)   # cosine distance 0-1
        if dist < 0.3:
            score += 4
        elif dist < 0.5:
            score += 2
        elif dist < 0.7:
            score += 1

        # ── Demographic matching ──
        if profile.get("state") and s["state"].lower() == profile["state"].lower():
            score += 4

        occ_list = safe_json(s["occupation"])
        user_occs = profile.get("occupations") or []
        if occ_list and "general_public" not in occ_list:
            if user_occs and any(o in occ_list for o in user_occs):
                score += 6   # strong occupation match
            else:
                # Occupation mismatch — this scheme is for a different group
                # Demote heavily: only include as secondary if everything else is great
                score -= 8
        elif user_occs and any(o in occ_list for o in user_occs):
            score += 3   # general_public scheme but occupation mentioned

        if profile.get("disability") and safe_json(s["disability"]):
            score += 3

        caste_list = safe_json(s["caste_eligibility"])
        if profile.get("caste") and profile["caste"] in caste_list:
            score += 2

        s["_score"] = score

        if score >= 6:
            primary.append(s)
        elif score >= 2:
            secondary.append(s)

    # Sort each tier by score descending
    primary.sort(key=lambda x: x["_score"], reverse=True)
    secondary.sort(key=lambda x: x["_score"], reverse=True)

    return primary[:10], secondary[:10]

# ───────────────── FORMAT OUTPUT ─────────────────

def format_schemes(primary, secondary):

    def build(s):
        return {
            "scheme_name":        s.get("scheme_name", ""),
            "about_scheme":       s.get("brief_description") or s.get("description") or "",
            "eligibility_criteria": s.get("eligibility") or "",
            "benefits_of_scheme": s.get("benefits") or "",
            "steps_to_avail":     s.get("application_process") or s.get("how_to_apply") or "",
            "source_url":         s.get("url") or ""
        }

    return {
        "primary_schemes":   [build(s) for s in primary],
        "secondary_schemes": [build(s) for s in secondary]
    }

# ───────────────── INPUT DIAGNOSIS ─────────────────

# Pure keyboard-mash patterns — no real words possible
_PURE_GIBBERISH_RE = re.compile(
    r"^[^aeiou\s\d,./\-]{5,}$"   # 5+ consonants with no vowels, spaces, or numbers
    r"|(.){4,}"                  # same char repeated 5+ times
    r"|^[!@#$%^&*()+=\[\]{}|<>?`~\"']{2,}$",  # only special chars
    re.IGNORECASE
)

# Patterns that are actually valid short inputs in a scheme chatbot context
_VALID_SHORT_RE = re.compile(
    r"^\d[\d,.\s]*$"              # pure numbers / income like "10000" or "10,000"
    r"|^(sc|st|obc|ews|bpl|mbc|general|minority)$"  # caste codes
    r"|^\d+\s*,\s*(sc|st|obc|ews|general|minority)$"  # "10000,sc"
    r"|^(sc|st|obc|ews|general|minority)\s*,\s*\d+$",  # "sc,10000"
    re.IGNORECASE
)

def classify_input(text: str, session_profile: dict) -> dict | None:
    """
    Lightweight gate: only blocks true garbage. Everything else goes to the pipeline.
    The pipeline's LLM extractor is much better at understanding context than rules.

    Blocks:
      - Truly empty input
      - Pure keyboard mashing (no vowels, no digits, no spaces)
      - Obvious completely off-topic questions (via LLM, only when confident)
    Passes through:
      - ANY numeric input (income)
      - Caste codes (sc, obc, etc.)
      - Short topic words (pest control, loan, etc.)
      - Greetings (pipeline handles them gracefully)
      - Partial profile info
      - Comma-separated values (10000,sc)
      - Anything the user has already started a conversation about
    """
    t = text.strip()

    # ── Truly empty ──
    if not t:
        return {
            "type": "clarification",
            "message": "Please type something — describe yourself or what kind of scheme you're looking for."
        }

    # ── Valid short inputs — pass immediately without any further checks ──
    if _VALID_SHORT_RE.match(t):
        return None

    # ── Pure keyboard mash ──
    if _PURE_GIBBERISH_RE.search(t):
        return {
            "type": "clarification",
            "message": "I couldn't understand that. You can type things like:\n"
                       "• Your profile: \"I'm a 28-year-old SC farmer in Tamil Nadu\"\n"
                       "• Just your income: \"12000\" or \"1.5 lakh\"\n"
                       "• A topic: \"pest control\", \"housing loan\", \"scholarship\"\n"
                       "• Or simply: \"show all schemes\" to see everything for your profile."
        }

    # ── If user already has a session profile, be very lenient — they're in a conversation ──
    has_context = bool(
        session_profile.get("state") or
        session_profile.get("occupations") or
        session_profile.get("income_annual") is not None
    )
    if has_context:
        return None   # trust the context; let the pipeline figure it out

    # ── Greetings with no info — give a helpful onboarding message ──
    greetings = {"hi", "hello", "hey", "helo", "hii", "yo", "sup", "namaste",
                 "vanakkam", "good morning", "good evening", "good afternoon"}
    tl = t.lower()
    if tl in greetings or any(tl == g for g in greetings):
        return {
            "type": "clarification",
            "message": "Hello! 👋 I'm here to help you find government schemes you're eligible for.\n\n"
                       "You can tell me in any way you like — for example:\n"
                       "• \"I'm a 30-year-old SC farmer in Tamil Nadu with ₹1.2L income\"\n"
                       "• \"farmer, Tamil Nadu, 10000, sc\"\n"
                       "• Just the topic: \"pest control schemes\" or \"housing loan\"\n"
                       "• Or: \"show all schemes\" to see everything you're eligible for."
        }

    # ── LLM check only for clearly off-topic content ──
    # Keep the prompt very strict — only flag things that are OBVIOUSLY unrelated
    prompt = f"""A user sent this message to an Indian government scheme finder chatbot.
Is this message COMPLETELY unrelated to government schemes, welfare, or the user's personal profile?

Message: "{text}"

Reply with ONLY one word: "related" or "unrelated".
When in doubt, say "related". Short inputs, numbers, caste codes, scheme topics = related.
Only say "unrelated" for things like sports scores, movie questions, coding help, weather."""

    try:
        res = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=5,
        )
        verdict = res.choices[0].message.content.strip().lower()
        if "unrelated" in verdict:
            return {
                "type": "clarification",
                "message": "I can only help with government scheme information. "
                           "Please tell me about yourself or what kind of scheme you're looking for."
            }
    except Exception:
        pass   # if LLM fails, always let through

    return None


# ───────────────── PIPELINE ─────────────────

def find_schemes(query, session_profile):

    print("→ Diagnosing input")
    diagnosis = classify_input(query, session_profile)
    if diagnosis is not None:
        return session_profile, diagnosis   # return unchanged profile so context is preserved

    print("→ Extracting profile")
    new_profile = extract_profile(query, session_profile)
    new_profile = parse_quick_entities(query, new_profile)
    new_profile = normalize_profile(new_profile)
    profile     = merge_profiles(session_profile, new_profile)

    # Propagate show_all flag from new_profile into merged profile
    if new_profile.get("show_all"):
        profile["show_all"] = True

    missing = detect_missing(profile)
    if missing:
        what = " and ".join(missing)
        hints = {
            "your state": "e.g. Tamil Nadu, Maharashtra, Rajasthan",
            "your occupation (e.g. farmer, student, unemployed, worker)": "",
            "your occupation": "e.g. farmer, student, unemployed, worker",
        }
        hint_str = ""
        for m in missing:
            if hints.get(m):
                hint_str = f" ({hints[m]})"
                break
        return profile, {
            "type":    "clarification",
            "message": f"Could you tell me {what}{hint_str}? That will help me find the right schemes for you."
        }

    # intent fields are always taken from the CURRENT query, never from merged profile
    current_intent   = new_profile.get("query_intent", "")
    current_keywords = new_profile.get("intent_keywords") or []
    profile["query_intent"]   = current_intent
    profile["intent_keywords"] = current_keywords

    print("→ Semantic search")
    ids, raw_distances = semantic_search(query, current_intent, profile)

    # Build id→distance lookup for ranking
    dist_map = {id_: d for id_, d in zip(ids, raw_distances)}

    print("→ Rule filter")
    matched = rule_filter(ids, profile)

    # Attach distances to matched schemes for the ranker
    for s in matched:
        s["_dist"] = dist_map.get(s["id"], 1.0)

    print("→ Ranking")
    primary, secondary = rank_schemes(matched, profile, dist_map)

    if not primary and not secondary:
        return profile, {
            "type":    "no_result",
            "message": "No eligible government schemes found for your profile."
        }

    structured = format_schemes(primary, secondary)

    return profile, {
        "type":      "result",
        "primary":   structured["primary_schemes"],
        "secondary": structured["secondary_schemes"]
    }

# ───────────────── CHAT LOOP ─────────────────

if __name__ == "__main__":

    print("Scheme Guidance Chatbot Ready")
    print("Type 'exit' to quit\n")

    session_profile = {}

    while True:
        user = input("USER: ")
        if user.lower() == "exit":
            break

        session_profile, resp = find_schemes(user, session_profile)

        if resp["type"] == "clarification":
            print("AGENT:", resp["message"])

        elif resp["type"] == "no_result":
            print("AGENT:", resp["message"])

        else:
            print("\nPRIMARY SCHEMES:")
            for s in resp["primary"]:
                print(json.dumps(s, indent=2))
            print("\nSECONDARY SCHEMES:")
            for s in resp["secondary"]:
                print(json.dumps(s, indent=2))