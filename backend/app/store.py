"""Temporary in-process store for the prototype.

Replace this module with PostgreSQL + durable object storage before public launch.
"""
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

_SESSIONS: dict[str, dict[str, Any]] = {}
_LOCK = Lock()


def create_session(
    session_id: str,
    filename: str,
    file_path: Path,
    *,
    duration_seconds: float | None = None,
) -> dict[str, Any]:
    item = {
        "session_id": session_id,
        "filename": filename,
        "file_path": str(file_path),
        "status": "uploaded",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": duration_seconds,
        "transcript": None,
        "language": None,
        "summary": None,
        "insights": None,
        "transcript_chunks": None,
        "transcript_vectors": None,
        "qa_history": [],
    }
    with _LOCK:
        _SESSIONS[session_id] = item
    return item


def get_session(session_id: str) -> dict[str, Any] | None:
    with _LOCK:
        return _SESSIONS.get(session_id)


def list_sessions() -> list[dict[str, Any]]:
    with _LOCK:
        return sorted(_SESSIONS.values(), key=lambda x: x["created_at"], reverse=True)


def update_session(session_id: str, **values: Any) -> dict[str, Any] | None:
    with _LOCK:
        item = _SESSIONS.get(session_id)
        if item is None:
            return None
        if "transcript" in values and values["transcript"] != item.get("transcript"):
            item["transcript_chunks"] = None
            item["transcript_vectors"] = None
            item["qa_history"] = []
        item.update(values)
        return item


def clear_sessions() -> None:
    """Clear all in-process sessions (intended for automated tests)."""
    with _LOCK:
        _SESSIONS.clear()
