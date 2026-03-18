# Agent-Based Government Scheme Guidance System

An AI-powered conversational system that recommends eligible Indian government welfare schemes to citizens based on their personal profile — in their own language.

## Features

- Conversational chat interface built with Streamlit
- Supports 13 Indian languages (Tamil, Hindi, Telugu, Kannada, Malayalam, Bengali, Marathi, and more)
- 7-step custom agent pipeline for intelligent scheme matching
- Hybrid retrieval using ChromaDB (vector search) + SQLite (rule-based filtering)
- Profile extraction using Groq LLaMA 3.3 70B
- Progressive clarification — asks one question at a time to build user profile
- Multilingual input/output via Google Translate

## Tech Stack

| Component | Technology |
|---|---|
| Frontend | Streamlit |
| Backend API | FastAPI |
| LLM | Groq API — LLaMA 3.3 70B |
| Vector Store | ChromaDB |
| Relational DB | SQLite |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) |
| Translation | deep-translator (Google Translate) |
| Language Detection | langdetect |

## Project Structure

```
├── api.py              # FastAPI backend server
├── pipeline.py         # 7-step agent pipeline
├── ui.py               # Streamlit chat interface
├── translator.py       # Translation and language detection
├── Load_db.py          # Builds ChromaDB and SQLite from dataset
├── data_enrich.py      # Enriches raw scheme JSON data
├── requirements.txt    # Python dependencies
└── .env                # API keys (not committed)
```

## Setup Instructions

### 1. Clone the repository
```bash
git clone https://github.com/yutish161/Agent---Based-Government-Scheme-Guidance-System.git
cd Agent---Based-Government-Scheme-Guidance-System
```

### 2. Create and activate virtual environment
```bash
python -m venv venv
venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set up environment variables
Create a `.env` file in the project root:
```
GROQ_API_KEY=your_groq_api_key_here
```

### 5. Build the databases
Run this once to build ChromaDB and SQLite from the scheme dataset:
```bash
python Load_db.py
```

### 6. Run the application
Open two terminals, activate venv in both, then:

**Terminal 1 — Backend:**
```bash
uvicorn api:app --reload
```

**Terminal 2 — Frontend:**
```bash
streamlit run ui.py
```

Then open your browser at `http://localhost:8501`

## How It Works

1. User types their profile in any Indian language
2. Input is translated to English
3. The 7-step agent pipeline processes the query:
   - **Classify** — filters gibberish and off-topic input
   - **Extract** — LLM extracts age, state, occupation, income, caste
   - **Merge** — combines with session profile from previous turns
   - **Clarify** — asks for one missing field at a time
   - **Semantic Search** — queries ChromaDB for top 80 candidate schemes
   - **Rule Filter** — applies hard eligibility filters via SQLite
   - **Rank** — scores and ranks schemes by relevance
4. Results are translated back to the user's language
5. Primary and secondary scheme recommendations are displayed

## Dataset

- 4,624 Indian government welfare schemes
- Sourced from the official MyScheme government repository
- Enriched with structured eligibility attributes via `data_enrich.py`

## Authors

- B.S. Yutish Ram — SRM Institute of Science and Technology
- Shurvesh E G — SRM Institute of Science and Technology

## Supervisor

- S. Godfrey Winster — SRM Institute of Science and Technology
