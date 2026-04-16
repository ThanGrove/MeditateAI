import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

SESSIONS_DIR = Path("data/sessions")


def _session_path(session_id: str) -> Path:
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    return SESSIONS_DIR / f"{session_id}.json"


def create_session(session_id: str) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    return {
        "id": session_id,
        "created_at": now,
        "updated_at": now,
        "profile": {
            "intention": None,
            "tradition_familiarity": None,
            "time_available": None,
            "experience_level": None,
            "notes": [],
        },
        "history": [],
    }


def load_session(session_id: str) -> dict:
    path = _session_path(session_id)
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return create_session(session_id)


def save_session(session: dict) -> None:
    session["updated_at"] = datetime.now(timezone.utc).isoformat()
    path = _session_path(session["id"])
    with open(path, "w") as f:
        json.dump(session, f, indent=2)
