"""Temporary in-process store for the prototype.

Replace this module with PostgreSQL + durable object storage before public launch.
"""
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

_SESSIONS: dict[str, dict[str, Any]] = {}
_LOCK = Lock()


def create_session(session_id: str, filename: str, file_path: Path) -> dict[str, Any]:
    item = {
        "session_id": session_id,
        "filename": filename,
        "file_path": str(file_path),
        "status": "uploaded",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": None,
        "transcript": None,
        "language": None,
        "summary": None,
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
        item.update(values)
        return item
