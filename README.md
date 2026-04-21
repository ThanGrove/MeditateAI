# Meditation Guide

A RAG-powered contemplative meditation guide. Drop in texts, PDFs, or websites as your knowledge base, then have a natural conversation with an AI guide that draws on them.

---

## How It Works

1. **Ingestion** — You place source material (PDFs, `.txt` files, URLs) in `sources/`. The app chunks each source into ~400-word overlapping segments and stores them as vector embeddings in ChromaDB. A background thread re-checks `sources/` every 60 seconds for new material.

2. **RAG retrieval** — When you send a message, the app embeds it with `all-MiniLM-L6-v2` (local, no API key needed) and retrieves the 5 most semantically relevant chunks from ChromaDB.

3. **Generation** — The retrieved chunks are injected into Claude's system prompt alongside your session profile. Claude responds as an ecumenical contemplative guide, drawing naturally on the library material.

4. **Session memory** — Each browser generates a UUID stored in `localStorage`. Every conversation turn is saved to `data/sessions/<uuid>.json`. Claude progressively builds a profile of your intention, experience level, and available time — extracted from the conversation and stored in the session file.

---

## File Structure

```
meditation-guide/
├── backend/
│   ├── app.py           # FastAPI app — endpoints, session wiring, background thread
│   ├── rag.py           # ChromaDB client, sentence-transformers embeddings, retrieval
│   ├── ingest.py        # PDF, plain text, and web ingestion + chunking
│   ├── prompts.py       # System prompt builder (profile + RAG injection)
│   ├── session.py       # Load/save session JSON files
│   └── requirements.txt
├── frontend/
│   └── index.html       # Single-page chat UI (vanilla JS, no framework)
├── data/
│   ├── chroma/          # Persisted vector database (auto-created)
│   ├── sessions/        # One JSON file per session UUID (auto-created)
│   └── ingested.json    # Manifest tracking what's already been ingested
├── sources/
│   ├── urls.txt         # URLs to ingest (see format below)
│   └── (drop PDFs and .txt files here)
├── .env                 # Your Anthropic API key
└── spec.md
```

---

## Setup

### 1. Install dependencies

```bash
cd /path/to/MeditateAI
pip install -r backend/requirements.txt
```

### 2. Add your Anthropic API key

Copy `.env.example` to `.env` and fill in your key:

```bash
cp .env.example .env
```

```
ANTHROPIC_API_KEY=sk-ant-your-key-here
```

### 3. Add source material (optional)

The guide works out of the box without any sources. To give it a knowledge base:

**PDFs** — Drop `.pdf` files into `sources/`.

**Plain text** — Drop `.txt` files into `sources/`.

**Web pages** — Edit `sources/urls.txt`:

```
# Single page
https://example.com/article

# Full site crawl (follows internal links, depth 2)
crawl:https://example.com/teachings
```

### 4. Run the app

```bash
uvicorn backend.app:app --reload
```

Then open [http://localhost:8000](http://localhost:8000).

The first startup will download the `all-MiniLM-L6-v2` model (~80 MB) if it isn't cached, then immediately run an ingestion pass over `sources/`.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/chat` | Send a message; returns assistant response |
| `POST` | `/ingest/trigger` | Manually trigger an ingestion check |
| `GET` | `/session/{id}` | Inspect a full session JSON (for debugging) |

`POST /chat` expects:
- Header: `X-Session-ID: <uuid>`
- Body: `{ "message": "your text" }`
- Returns: `{ "response": "...", "session_id": "...", "sources_used": true|false }`

---

## Session File Format

```json
{
  "id": "uuid",
  "created_at": "2026-01-01T00:00:00+00:00",
  "updated_at": "2026-01-01T00:00:00+00:00",
  "profile": {
    "intention": null,
    "tradition_familiarity": null,
    "time_available": null,
    "experience_level": null,
    "notes": []
  },
  "history": [
    { "role": "user", "content": "..." },
    { "role": "assistant", "content": "..." }
  ]
}
```

Claude updates the profile as the conversation reveals relevant details. The profile is injected into the system prompt on every turn so Claude always knows what it already knows about you.

---

## Adding Sources While the App Is Running

Just drop files into `sources/` or update `urls.txt` — the background thread picks them up within 60 seconds. Already-ingested sources are tracked in `data/ingested.json` (keyed by file hash for files, by URL for web sources), so nothing gets re-processed.

To trigger ingestion immediately without waiting:

```bash
curl -X POST http://localhost:8000/ingest/trigger
```
