import json
import re
import html
from tqdm import tqdm

with open("myscheme_all.json", encoding="utf-8") as f:
    data = json.load(f)

# ─── CLEANER ────────────────────────────────────────────────

def clean_text(text):
    if not text:
        return ""
    text = html.unescape(text)
    text = re.sub(r'<[^>]+>', '', text)
    return text.strip().lower()

# ─── EXTRACTORS ─────────────────────────────────────────────

def extract_age(text):
    min_age, max_age = None, None

    match = re.search(r'(\d+)\s*(?:to|-|and)\s*(\d+)\s*year', text)
    if match:
        min_age, max_age = int(match.group(1)), int(match.group(2))
        return min_age, max_age

    match = re.search(r'(?:above|minimum|atleast|at least|completed|more than)[^\d]*(\d+)\s*year', text)
    if match:
        min_age = int(match.group(1))

    match = re.search(r'(\d+)\s*years?\s*(?:and\s*)?above', text)
    if match:
        min_age = int(match.group(1))

    match = re.search(r'(?:below|not exceed|upto|up to|maximum|less than)[^\d]*(\d+)\s*year', text)
    if match:
        max_age = int(match.group(1))

    match = re.search(r'(\d+)\s*years?\s*(?:and\s*)?below', text)
    if match:
        max_age = int(match.group(1))

    if min_age and min_age > 100: min_age = None
    if max_age and max_age > 100: max_age = None

    return min_age, max_age


def extract_age_group(min_age, max_age):
    groups = []
    if min_age is None and max_age is None:
        return ["all_ages"]
    mn = min_age or 0
    mx = max_age or 100

    if mn < 18:               groups.append("child")
    if mn < 26 and mx >= 18:  groups.append("youth")
    if mn < 36 and mx >= 26:  groups.append("young_adult")
    if mn < 60 and mx >= 36:  groups.append("adult")
    if mx >= 60:              groups.append("senior")
    if mn < 18 and mx >= 60:  groups = ["all_ages"]

    return groups if groups else ["all_ages"]


def extract_gender(text):
    # Use word boundaries to avoid "men" matching inside "women"
    female_patterns = [
        r'\bwidow\b', r'\bwidows\b', r'\bwoman\b', r'\bwomen\b',
        r'\bgirl\b', r'\bgirls\b', r'\bfemale\b', r'\bwife\b',
        r'\bwives\b', r'\bmother\b', r'\bmaternity\b', r'\bpregnant\b',
        r'\blactating\b', r'\bsister\b', r'\bdaughter\b',
        r'\bbeti\b', r'\bmahila\b'
    ]
    male_patterns = [
        r'\bwidower\b', r'\bman\b', r'\bmen\b', r'\bbox\b',
        r'\bmale\b', r'\bfather\b', r'\bbrother\b', r'\bson\b',
        r'\bboys\b', r'\bpatriarch\b'
    ]

    is_female = any(re.search(p, text) for p in female_patterns)
    is_male   = any(re.search(p, text) for p in male_patterns)

    if is_female and not is_male: return "female"
    if is_male and not is_female: return "male"
    if is_female and is_male:     return "all"  # both mentioned = open to all
    return "all"


def extract_caste(text):
    castes = []
    if re.search(r'\bsc\b|scheduled caste', text):          castes.append("sc")
    if re.search(r'\bst\b|scheduled tribe', text):          castes.append("st")
    if re.search(r'\bobc\b|other backward class', text):    castes.append("obc")
    if re.search(r'\bgeneral\b|unreserved', text):          castes.append("general")
    if re.search(r'\bminority\b|minorities', text):         castes.append("minority")
    if re.search(r'\bews\b|economically weaker', text):     castes.append("ews")
    return castes if castes else ["all"]


def extract_occupation(text):
    occupations = []

    occupation_map = {
        "farmer":              ["farmer", "agricultur", "kisan", "cultivat"],
        "student":             ["student", "scholar", "pupil", "pursuing course", "studying"],
        "unemployed":          ["unemployed", "job seeker", "seeking employment"],
        "self_employed":       ["self-employed", "self employed", "entrepreneur", "own business"],
        "worker":              ["worker", "labour", "labor", "labourer", "laborer", "wage"],
        "artisan":             ["artisan", "craftsman", "craftsmen", "weaver", "potter",
                                "carpenter", "blacksmith", "goldsmith", "cobbler"],
        "fisherman":           ["fisherman", "fishermen", "fisher", "fishing"],
        "construction":        ["construction worker", "building worker", "mason", "plumber",
                                "electrician", "brick"],
        "domestic_worker":     ["domestic worker", "household worker", "maid", "cook",
                                "housekeeper"],
        "street_vendor":       ["street vendor", "hawker", "vendor", "petty shop"],
        "driver":              ["driver", "auto driver", "taxi driver", "transport worker"],
        "gig_worker":          ["gig worker", "platform worker", "delivery"],
        "bpl":                 ["below poverty line", "bpl"],
        "government_employee": ["government employee", "govt employee", "civil servant",
                                "public servant"],
        "sportsperson":        ["sportsperson", "athlete", "sports person", "player"],
        "artist":              ["artist", "musician", "performer", "cultural"],
        "differently_abled":   ["disabled", "disability", "handicap", "divyang", "pwd",
                                "differently abled"],
        "ex_serviceman":       ["ex-serviceman", "ex serviceman", "veteran", "armed forces"],
        "journalist":          ["journalist", "press", "media"],
        "nri":                 ["nri", "non-resident indian"],
    }

    for category, keywords in occupation_map.items():
        if any(kw in text for kw in keywords):
            occupations.append(category)

    return occupations if occupations else ["general_public"]


def extract_income(text):
    # ₹1,00,000 or Rs 1,00,000
    match = re.search(r'(?:rs\.?|₹)\s*([\d,]+)', text)
    if match:
        cleaned = match.group(1).replace(",", "").strip()
        if not cleaned:
            return None
        try:
            amount = int(cleaned)
        except ValueError:
            return None
        if "per month" in text[match.start():match.start()+30]:
            amount *= 12
        return amount

    # "X lakh per annum/year"
    match = re.search(r'(\d+(?:\.\d+)?)\s*lakh', text)
    if match:
        try:
            return int(float(match.group(1)) * 100000)
        except ValueError:
            return None

    return None


def extract_marital_status(text):
    statuses = []
    if "widow" in text and "widower" not in text: statuses.append("widow")
    if "widower" in text:                          statuses.append("widower")
    if "deserted" in text:                         statuses.append("deserted")
    if "divorced" in text:                         statuses.append("divorced")
    if "unmarried" in text or "single" in text:    statuses.append("unmarried")
    if "married" in text:                          statuses.append("married")
    return statuses if statuses else ["any"]


def extract_residence(text, state_field):
    return {
        "state": state_field.strip() if state_field else "all",
        "domicile_required": any(w in text for w in
            ["domicile", "resident of", "residing in", "native of",
             "permanent resident", "local resident"]),
        "rural_urban": "rural" if "rural" in text else
                       "urban" if "urban" in text else "both"
    }


def extract_education(text):
    education_levels = []
    edu_map = {
        "no_formal_education": ["illiterate", "no formal education", "non-literate"],
        "primary":             ["primary school", "class 5", "5th standard"],
        "secondary":           ["secondary", "class 8", "8th standard", "middle school"],
        "matriculation":       ["matric", "10th", "class 10", "sslc", "high school"],
        "higher_secondary":    ["12th", "class 12", "+2", "intermediate", "hsc", "puc"],
        "graduate":            ["graduate", "degree", "bachelor", "ug"],
        "post_graduate":       ["post graduate", "postgraduate", "master", "pg"],
        "diploma":             ["diploma", "iti", "polytechnic"],
        "phd":                 ["phd", "doctorate", "research scholar"],
    }
    for level, keywords in edu_map.items():
        if any(kw in text for kw in keywords):
            education_levels.append(level)
    return education_levels if education_levels else ["any"]


def extract_disability(text):
    types = []
    if any(w in text for w in ["disabled", "disability", "handicap", "divyang", "pwd",
                                "differently abled"]):
        types.append("any_disability")
    if "visual" in text or "blind" in text:        types.append("visual")
    if "hearing" in text or "deaf" in text:        types.append("hearing")
    if "locomotor" in text or "orthopedic" in text: types.append("locomotor")
    if "intellectual" in text or "mental" in text: types.append("intellectual")
    return types


def extract_scheme_type(category, text):
    types = []
    type_map = {
        "scholarship":      ["scholarship", "stipend", "educational assistance"],
        "pension":          ["pension", "monthly assistance", "monthly allowance"],
        "loan":             ["loan", "credit", "financing", "mudra"],
        "subsidy":          ["subsidy", "subsidized", "concession"],
        "training":         ["training", "skill development", "capacity building"],
        "insurance":        ["insurance", "coverage", "protection scheme"],
        "employment":       ["employment", "job", "placement", "apprentice"],
        "housing":          ["housing", "house", "home", "shelter", "awas"],
        "health":           ["health", "medical", "hospital", "treatment", "ayushman"],
        "food":             ["food", "ration", "nutrition", "meal", "rice", "grain"],
        "startup":          ["startup", "entrepreneurship", "incubation", "venture"],
        "infrastructure":   ["infrastructure", "equipment", "tool", "toolkit"],
        "cash_transfer":    ["cash transfer", "direct benefit", "dbt", "financial assistance"],
        "award":            ["award", "prize", "recognition", "honor"],
    }
    combined = (category + " " + text).lower()
    for t, keywords in type_map.items():
        if any(kw in combined for kw in keywords):
            types.append(t)
    return types if types else ["other"]


def extract_tags(scheme):
    tags = set()

    if scheme["gender"] != "all":
        tags.add(scheme["gender"])

    for c in scheme["caste_eligibility"]:
        if c != "all": tags.add(c)

    for o in scheme["occupation"]:
        tags.add(o)

    for ag in scheme["age_group"]:
        tags.add(ag)

    for ms in scheme["marital_status"]:
        if ms != "any": tags.add(ms)

    for st in scheme["scheme_type"]:
        tags.add(st)

    for ed in scheme["education_required"]:
        if ed != "any": tags.add(ed)

    for d in scheme["disability"]:
        tags.add(d)

    if scheme["income_limit_annual"]:
        tags.add("income_based")
    if scheme["residence"]["domicile_required"]:
        tags.add("domicile_required")
    if scheme["residence"]["rural_urban"] == "rural":
        tags.add("rural")
    if scheme["residence"]["rural_urban"] == "urban":
        tags.add("urban")

    return list(tags)


# ─── MAIN LOOP ───────────────────────────────────────────────

enriched = []

for i, scheme in enumerate(tqdm(data, desc="Enriching schemes")):

    eligibility_raw = clean_text(scheme.get("eligibility", ""))
    description_raw = clean_text(scheme.get("description", ""))
    benefits_raw    = clean_text(scheme.get("benefits", ""))
    category_raw    = scheme.get("category", "")

    full_text = f"{eligibility_raw} {description_raw} {benefits_raw} {category_raw.lower()}"

    min_age, max_age = extract_age(full_text)
    age_group        = extract_age_group(min_age, max_age)
    gender           = extract_gender(full_text)
    caste            = extract_caste(full_text)
    occupation       = extract_occupation(full_text)
    income           = extract_income(eligibility_raw)
    marital          = extract_marital_status(full_text)
    disability       = extract_disability(full_text)
    education        = extract_education(full_text)
    residence        = extract_residence(full_text, scheme.get("state", ""))
    scheme_type      = extract_scheme_type(category_raw, full_text)

    enriched_scheme = {
        "id":                   f"scheme_{str(i+1).zfill(4)}",
        "scheme_name":          scheme.get("scheme_name", ""),
        "slug":                 scheme.get("slug", ""),
        "url":                  scheme.get("url", ""),
        "state":                residence["state"],
        "ministry":             scheme.get("ministry", ""),
        "category":             category_raw,
        "brief_description":    scheme.get("brief_description", ""),
        "description":          html.unescape(scheme.get("description", "")),
        "benefits":             scheme.get("benefits", ""),
        "eligibility":          scheme.get("eligibility", ""),
        "application_process":  scheme.get("application_process", ""),
        "min_age":              min_age,
        "max_age":              max_age,
        "age_group":            age_group,
        "gender":               gender,
        "caste_eligibility":    caste,
        "occupation":           occupation,
        "income_limit_annual":  income,
        "marital_status":       marital,
        "disability":           disability,
        "education_required":   education,
        "residence":            residence,
        "scheme_type":          scheme_type,
        "tags":                 []
    }

    enriched_scheme["tags"] = extract_tags(enriched_scheme)
    enriched.append(enriched_scheme)

with open("myscheme_enriched.json", "w", encoding="utf-8") as f:
    json.dump(enriched, f, indent=2, ensure_ascii=False)

print(f"\n✅ Done! {len(enriched)} schemes saved to myscheme_enriched.json")

# ─── AUDIT ───────────────────────────────────────────────────

from collections import Counter

total = len(enriched)
print(f"\n{'='*40}")
print(f"📊 AUDIT REPORT")
print(f"{'='*40}")
print(f"Total schemes     : {total}")
print(f"Age extracted     : {sum(1 for s in enriched if s['min_age'] or s['max_age'])}")
print(f"Gender female     : {sum(1 for s in enriched if s['gender'] == 'female')}")
print(f"Gender male       : {sum(1 for s in enriched if s['gender'] == 'male')}")
print(f"Gender all        : {sum(1 for s in enriched if s['gender'] == 'all')}")
print(f"Has income limit  : {sum(1 for s in enriched if s['income_limit_annual'])}")
print(f"Has caste filter  : {sum(1 for s in enriched if s['caste_eligibility'] != ['all'])}")
print(f"Has disability    : {sum(1 for s in enriched if s['disability'])}")
print(f"Has education req : {sum(1 for s in enriched if s['education_required'] != ['any'])}")

all_occ = [o for s in enriched for o in s["occupation"]]
print(f"\n🧑‍💼 Top Occupations:")
for occ, count in Counter(all_occ).most_common(10):
    print(f"  {occ:<25} {count}")

all_types = [t for s in enriched for t in s["scheme_type"]]
print(f"\n📋 Top Scheme Types:")
for t, count in Counter(all_types).most_common(10):
    print(f"  {t:<25} {count}")

all_ages = [s["age_group"] for s in enriched]
flat_ages = [a for grp in all_ages for a in grp]
print(f"\n👶 Age Groups:")
for ag, count in Counter(flat_ages).most_common():
    print(f"  {ag:<25} {count}")