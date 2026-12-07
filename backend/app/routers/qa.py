"""Additive FastAPI routes for timestamp-grounded transcript question answering."""

from __future__ import annotations

from fastapi import APIRouter

from app.routers._deps import (
    require_session,
    require_transcribed_session,
    run_provider_call,
)
from app.schemas import QAHistoryOut, QARequest, QAResponse
from app.services.qa import answer_session_question

router = APIRouter(prefix="/api/v1/sessions", tags=["transcript-qa"])


@router.post("/{session_id}/qa", response_model=QAResponse)
async def ask_session_question(session_id: str, payload: QARequest):
    item = require_transcribed_session(session_id, "asking questions")
    history = (
        [message.model_dump() for message in payload.history]
        if payload.history is not None
        else None
    )
    return await run_provider_call(
        lambda: answer_session_question(
            item,
            payload.question,
            history=history,
            top_k=payload.top_k,
        ),
        error_prefix="Transcript QA provider error",
    )


@router.get("/{session_id}/qa", response_model=QAHistoryOut)
def get_session_qa_history(session_id: str):
    item = require_session(session_id)
    return {"session_id": session_id, "history": list(item.get("qa_history") or [])}
