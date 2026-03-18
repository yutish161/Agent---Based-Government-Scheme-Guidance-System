import json
import sqlite3
import chromadb
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

# ─── LOAD DATA ───────────────────────────────────────────────

print("📂 Loading enriched schemes...")
with open("myscheme_enriched.json", encoding="utf-8") as f:
    schemes = json.load(f)
print(f"   {len(schemes)} schemes loaded\n")

# ─── SQLITE SETUP ────────────────────────────────────────────

print("🗄️  Setting up SQLite...")
conn = sqlite3.connect("schemes.db")
cursor = conn.cursor()

cursor.execute("DROP TABLE IF EXISTS schemes")

cursor.execute("""
CREATE TABLE schemes (
    id                  TEXT PRIMARY KEY,
    scheme_name         TEXT,
    state               TEXT,
    category            TEXT,
    ministry            TEXT,
    gender              TEXT,
    min_age             INTEGER,
    max_age             INTEGER,
    income_limit_annual INTEGER,
    caste_eligibility   TEXT,
    occupation          TEXT,
    marital_status      TEXT,
    disability          TEXT,
    education_required  TEXT,
    scheme_type         TEXT,
    age_group           TEXT,
    tags                TEXT,
    rural_urban         TEXT,
    domicile_required   INTEGER,
    brief_description   TEXT,
    benefits            TEXT,
    eligibility         TEXT,
    application_process TEXT,
    url                 TEXT
)
""")

for s in tqdm(schemes, desc="Loading SQLite"):
    cursor.execute("""
        INSERT INTO schemes VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
    """, (
        s["id"],
        s["scheme_name"],
        s["state"],
        s["category"],
        s["ministry"],
        s["gender"],
        s["min_age"],
        s["max_age"],
        s["income_limit_annual"],
        json.dumps(s["caste_eligibility"]),
        json.dumps(s["occupation"]),
        json.dumps(s["marital_status"]),
        json.dumps(s["disability"]),
        json.dumps(s["education_required"]),
        json.dumps(s["scheme_type"]),
        json.dumps(s["age_group"]),
        json.dumps(s["tags"]),
        s["residence"]["rural_urban"],
        int(s["residence"]["domicile_required"]),
        s["brief_description"],
        s["benefits"],
        s["eligibility"],
        s["application_process"],
        s["url"],
    ))

conn.commit()
conn.close()
print(f"   ✅ SQLite ready → schemes.db\n")

# ─── CHROMADB SETUP ──────────────────────────────────────────

print("🔍 Loading embedding model...")
embedder = SentenceTransformer("all-MiniLM-L6-v2")
print("   ✅ Model loaded\n")

print("📦 Setting up ChromaDB...")
client = chromadb.PersistentClient(path="./chromadb_store")

# Delete existing collection if re-running
try:
    client.delete_collection("schemes")
except:
    pass

collection = client.create_collection(
    name="schemes",
    metadata={"hnsw:space": "cosine"}
)

# Build text for embedding — richer text = better semantic search
def build_embed_text(s):
    return f"""
    {s['scheme_name']}.
    {s['brief_description']}.
    Category: {s['category']}.
    Benefits: {s['benefits'][:300]}.
    Eligibility: {s['eligibility'][:300]}.
    Tags: {' '.join(s['tags'])}.
    State: {s['state']}.
    """.strip()

# ChromaDB works best in batches of 100
BATCH_SIZE = 100
total = len(schemes)

print(f"⚡ Embedding {total} schemes in batches of {BATCH_SIZE}...")

for start in tqdm(range(0, total, BATCH_SIZE), desc="Embedding"):
    batch = schemes[start:start + BATCH_SIZE]

    ids        = [s["id"] for s in batch]
    texts      = [build_embed_text(s) for s in batch]
    embeddings = embedder.encode(texts, show_progress_bar=False).tolist()
    metadatas  = [{
        "scheme_name": s["scheme_name"],
        "state":       s["state"],
        "gender":      s["gender"],
        "min_age":     s["min_age"] or 0,
        "max_age":     s["max_age"] or 999,
        "category":    s["category"],
        "url":         s["url"],
    } for s in batch]

    collection.add(
        ids=ids,
        embeddings=embeddings,
        documents=texts,
        metadatas=metadatas
    )

print(f"\n✅ ChromaDB ready → ./chromadb_store")
print(f"   Total vectors indexed: {collection.count()}")

# ─── QUICK TEST ──────────────────────────────────────────────

print("\n🧪 Running quick search test...")

test_query = "schemes for unemployed women in Tamil Nadu"
test_embed  = embedder.encode(test_query).tolist()

results = collection.query(
    query_embeddings=[test_embed],
    n_results=3
)

print(f"\nQuery: '{test_query}'")
print("Top 3 results:")
for i, meta in enumerate(results["metadatas"][0]):
    print(f"  {i+1}. {meta['scheme_name']} ({meta['state']})")

print("\n🎉 ALL DONE! Both databases are ready.")
print("   → schemes.db        (SQLite for rule filtering)")
print("   → chromadb_store/   (ChromaDB for semantic search)")