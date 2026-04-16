# Meditation Guide App — Build Spec

## Stack
- **Backend:** Python, FastAPI, ChromaDB, sentence-transformers, BeautifulSoup4, pypdf
- **Frontend:** Single `index.html`, vanilla JS, no framework
- **Embeddings:** `all-MiniLM-L6-v2` via sentence-transformers (local, no API key)
- **Generation:** Anthropic API (Claude)
- **Sessions:** JSON files keyed by anonymous UUID stored in browser localStorage

---

## File Structure

```
meditation-guide/
├── backend/
│   ├── app.py              # FastAPI app, chat endpoint, session management
│   ├── rag.py              # Embed query, retrieve from Chroma
│   ├── ingest.py           # PDF, plain text, web ingestion
│   ├── prompts.py          # System prompt with RAG + profile injection
│   ├── session.py          # Load/save session JSON
│   └── requirements.txt
├── frontend/
│   └── index.html          # Chat UI, talks to FastAPI via fetch
├── data/
│   ├── chroma/             # Persisted vector DB (auto-created)
│   └── sessions/           # One JSON file per session UUID
└── sources/
    ├── (drop PDFs here)
    ├── (drop .txt files here)
    └── urls.txt            # One URL per line; prefix with "crawl:" for full site
```

---

## Ingestion (`ingest.py`)

- **PDFs:** extract text with `pypdf`, chunk into ~400 word overlapping segments
- **Plain text:** chunk the same way
- **Web — single page:** fetch with `requests`, parse with `BeautifulSoup`, extract body text, chunk
- **Web — full site crawl:** same as above but follow all internal links up to configurable depth (default depth 2), stay within same domain, skip PDFs and binary files
- **urls.txt format:**
  ```
  https://example.com/single-page
  crawl:https://example.com/whole-site
  ```
- **Ongoing ingestion:** on app startup, a background thread checks `sources/` every 60 seconds for new files or changes to `urls.txt`. Already-ingested sources are tracked in a simple `ingested.json` manifest so nothing gets re-processed unnecessarily.
- Each chunk stored in Chroma with metadata: `source`, `page` (for PDFs), `url` (for web), `chunk_index`

---

## RAG (`rag.py`)

- Embed incoming user message with `all-MiniLM-L6-v2`
- Query Chroma for top 5 most semantically similar chunks
- Return chunks with source metadata for prompt injection

---

## Session Management (`session.py`)

- Session ID is a UUID generated in the browser on first visit, stored in `localStorage`, sent as a header with every request
- Backend loads session JSON on each request, appends new turn, saves back
- Session JSON structure:
  ```json
  {
    "id": "uuid",
    "created_at": "iso timestamp",
    "updated_at": "iso timestamp",
    "profile": {
      "intention": null,
      "tradition_familiarity": null,
      "time_available": null,
      "experience_level": null,
      "notes": []
    },
    "history": [
      {"role": "user", "content": "..."},
      {"role": "assistant", "content": "..."}
    ]
  }
  ```
- Profile object is updated by Claude as conversation reveals relevant details (Claude is instructed to return profile updates as a structured aside alongside its response)

---

## System Prompt (`prompts.py`)

The system prompt should:
- Establish Claude as a warm, experienced, ecumenical contemplative guide
- Instruct it to gather context through natural open-ended conversation, not a rigid questionnaire
- Inject the current profile state so it knows what it already knows about the user
- Inject the top RAG chunks as source material: *"Draw on the following passages from your library when relevant..."*
- Instruct it to generate practices as concrete, followable scripts when the user is ready
- Instruct it to update the user profile by returning a JSON block at the end of each response (stripped before display) in the format: `<profile_update>{"field": "value"}</profile_update>`

---

## API Endpoints (`app.py`)

```
POST /chat
  headers: X-Session-ID: <uuid>
  body: { "message": "user text" }
  returns: { "response": "assistant text", "session_id": "uuid" }

POST /ingest/trigger
  Manually trigger ingestion check (for dev convenience)

GET /session/{session_id}
  Returns full session JSON (for debugging)
```

---

## Frontend (`index.html`)

- Clean, minimal chat interface — calm aesthetic appropriate to the subject matter
- On load: check localStorage for session ID, generate UUID if none exists
- Send messages to `POST /chat` with session ID header
- Render assistant responses with basic markdown support (bold, italic, line breaks — meditation scripts benefit from formatting)
- A subtle "Sources" indicator when RAG chunks were used
- No login, no signup, just opens and works

---

## Environment

```
# .env
ANTHROPIC_API_KEY=sk-ant-...
```

---

## To Start the App

```bash
pip install -r requirements.txt
uvicorn backend.app:app --reload
# open http://localhost:8000
```

---

## Claude Code Prompt

Paste this into Claude Code followed by this entire spec:

> Build a RAG-powered contemplative meditation guide app using this spec. Start with the backend: FastAPI app, ChromaDB vector store with local sentence-transformers embeddings, ingestion pipeline for PDFs/plain text/web pages with optional full-site crawling, and session management with JSON files. Then build the single-page frontend. Use the .env file for the Anthropic API key. Follow the file structure and endpoint design in the spec exactly.
