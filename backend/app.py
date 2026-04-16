import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv()

from .ingest import run_ingestion_check
from .prompts import build_system_prompt
from .rag import retrieve
from .session import load_session, save_session

app = FastAPI(title="Meditation Guide")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_anthropic = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

PROFILE_FIELDS = {"intention", "tradition_familiarity", "time_available", "experience_level", "notes"}


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    message: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.post("/chat")
async def chat(request: ChatRequest, x_session_id: str = Header(None)):
    session_id = x_session_id or str(uuid.uuid4())
    session = load_session(session_id)

    # Retrieve relevant context
    chunks = retrieve(request.message)

    # Build prompt
    system_prompt = build_system_prompt(session["profile"], chunks)

    # Construct message history for Claude (history already excludes current message)
    messages = session["history"] + [{"role": "user", "content": request.message}]

    # Call Claude
    response = _anthropic.messages.create(
        model="claude-opus-4-6",
        max_tokens=2048,
        system=system_prompt,
        messages=messages,
    )
    assistant_text: str = response.content[0].text

    # Extract and strip profile update block
    profile_update: dict = {}
    match = re.search(r"<profile_update>(.*?)</profile_update>", assistant_text, re.DOTALL)
    if match:
        try:
            profile_update = json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
        assistant_text = re.sub(
            r"\s*<profile_update>.*?</profile_update>", "", assistant_text, flags=re.DOTALL
        ).strip()

    # Apply profile update
    for key, value in profile_update.items():
        if key not in PROFILE_FIELDS:
            continue
        if key == "notes":
            if isinstance(value, list):
                session["profile"]["notes"].extend(value)
            elif value:
                session["profile"]["notes"].append(value)
        else:
            session["profile"][key] = value

    # Persist conversation turn
    session["history"].append({"role": "user", "content": request.message})
    session["history"].append({"role": "assistant", "content": assistant_text})
    save_session(session)

    return {
        "response": assistant_text,
        "session_id": session_id,
        "sources_used": len(chunks) > 0,
    }


@app.post("/ingest/trigger")
async def trigger_ingest():
    run_ingestion_check()
    return {"status": "ingestion check complete"}


@app.get("/session/{session_id}")
async def get_session(session_id: str):
    return load_session(session_id)


# ---------------------------------------------------------------------------
# Serve frontend
# ---------------------------------------------------------------------------

FRONTEND_DIR = Path("frontend")

@app.get("/")
async def serve_index():
    return FileResponse(FRONTEND_DIR / "index.html")

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


# ---------------------------------------------------------------------------
# Background ingestion thread
# ---------------------------------------------------------------------------

def _ingestion_loop():
    # Initial run on startup
    try:
        run_ingestion_check()
    except Exception as e:
        print(f"[ingest] Startup check failed: {e}")
    while True:
        time.sleep(60)
        try:
            run_ingestion_check()
        except Exception as e:
            print(f"[ingest] Background check failed: {e}")


threading.Thread(target=_ingestion_loop, daemon=True).start()
