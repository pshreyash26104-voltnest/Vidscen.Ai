"""Additive FastAPI routes for Mistral-powered meeting intelligence."""

from __future__ import annotations

from fastapi import APIRouter

from app.routers._deps import (
    require_session,
    require_transcribed_session,
    run_provider_call,
    serialize_session,
)
from app.schemas import (
    ActionItemsOut,
    DecisionsOut,
    MeetingInsightsOut,
    MeetingSummaryOut,
    OpenQuestionsOut,
    SessionOut,
)
from app.services.meeting_intelligence import (
    insights_to_summary_dict,
    run_action_items,
    run_decisions,
    run_meeting_analysis,
    run_open_questions,
    run_summary,
)
from app.store import update_session

router = APIRouter(prefix="/api/v1/sessions", tags=["meeting-intelligence"])


@router.get("/{session_id}", response_model=SessionOut)
def get_session_detail(session_id: str):
    item = require_session(session_id)
    return serialize_session(item)


@router.post("/{session_id}/analyze", response_model=MeetingInsightsOut)
async def analyze_session(session_id: str):
    item = require_transcribed_session(session_id, "running meeting analysis")
    insights = await run_provider_call(
        lambda: run_meeting_analysis(item["transcript"]),
        error_prefix="Meeting analysis provider error",
    )
    update_session(
        session_id,
        insights=insights.model_dump(),
        summary=insights_to_summary_dict(insights),
        status="summarized",
    )
    return {"session_id": session_id, **insights.model_dump()}


@router.post("/{session_id}/summary", response_model=MeetingSummaryOut)
async def generate_session_summary(session_id: str):
    item = require_transcribed_session(session_id, "generating a summary")
    summary = await run_provider_call(
        lambda: run_summary(item["transcript"]),
        error_prefix="Summary provider error",
    )
    return {"session_id": session_id, **summary.model_dump()}


@router.post("/{session_id}/decisions", response_model=DecisionsOut)
async def extract_session_decisions(session_id: str):
    item = require_transcribed_session(session_id, "extracting decisions")
    decisions = await run_provider_call(
        lambda: run_decisions(item["transcript"]),
        error_prefix="Decisions provider error",
    )
    return {
        "session_id": session_id,
        "decisions": [decision.model_dump() for decision in decisions],
    }


@router.post("/{session_id}/action-items", response_model=ActionItemsOut)
async def extract_session_action_items(session_id: str):
    item = require_transcribed_session(session_id, "extracting action items")
    action_items = await run_provider_call(
        lambda: run_action_items(item["transcript"]),
        error_prefix="Action items provider error",
    )
    return {
        "session_id": session_id,
        "action_items": [action.model_dump() for action in action_items],
    }


@router.post("/{session_id}/open-questions", response_model=OpenQuestionsOut)
async def extract_session_open_questions(session_id: str):
    item = require_transcribed_session(session_id, "extracting open questions")
    open_questions = await run_provider_call(
        lambda: run_open_questions(item["transcript"]),
        error_prefix="Open questions provider error",
    )
    return {
        "session_id": session_id,
        "open_questions": [question.model_dump() for question in open_questions],
    }
