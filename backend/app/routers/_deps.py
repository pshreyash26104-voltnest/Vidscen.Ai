"""Shared router dependencies and error mapping helpers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from fastapi import HTTPException

from app.schemas import SessionOut
from app.store import get_session

T = TypeVar("T")

_SESSION_OUT_FIELDS = tuple(SessionOut.model_fields.keys())


def serialize_session(item: dict[str, Any]) -> dict[str, Any]:
    """Return only public SessionOut fields for a stored session."""
    return {field: item.get(field) for field in _SESSION_OUT_FIELDS}


def require_session(session_id: str) -> dict[str, Any]:
    """Fetch a session or raise HTTP 404."""
    item = get_session(session_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    return item


def require_transcribed_session(session_id: str, action: str) -> dict[str, Any]:
    """Fetch a transcribed session or raise HTTP 404 / 409."""
    item = require_session(session_id)
    if not item.get("transcript"):
        raise HTTPException(
            status_code=409,
            detail=f"Transcribe this session before {action}.",
        )
    return item


async def run_provider_call(
    coro_fn: Callable[[], Awaitable[T]],
    *,
    error_prefix: str = "Mistral provider error",
) -> T:
    """Execute an async provider call and map errors to consistent HTTP status codes."""
    try:
        return await coro_fn()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"{error_prefix}: {exc}") from exc
