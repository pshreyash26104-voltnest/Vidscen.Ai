"""Service layer wrapping vidscen_core meeting intelligence pipelines."""

from __future__ import annotations

import asyncio
from typing import Any

from app.config import get_settings
from vidscen_core.meeting_intelligence import (
    ActionItem,
    KeyDecision,
    MeetingInsights,
    MeetingSummary,
    OpenQuestion,
    analyze_meeting,
    extract_action_items,
    extract_key_decisions,
    extract_open_questions,
    generate_summary,
)


def require_mistral_api_key() -> str:
    """Return the configured Mistral API key from environment settings or raise RuntimeError."""
    api_key = get_settings().mistral_api_key.strip()
    if not api_key:
        raise RuntimeError("MISTRAL_API_KEY is not configured on the backend.")
    return api_key


def _format_entry(
    primary: str,
    *,
    timestamp: str | None = None,
    details: list[str] | None = None,
) -> str:
    prefix = f"{timestamp.strip()} " if timestamp and timestamp.strip() else ""
    cleaned_details = [item for item in (details or []) if item]
    suffix = f" ({'; '.join(cleaned_details)})" if cleaned_details else ""
    return f"{prefix}{primary.strip()}{suffix}"


def insights_to_summary_dict(insights: MeetingInsights) -> dict[str, Any]:
    """Adapt structured MeetingInsights into the legacy SummaryOut payload shape."""
    title = (
        insights.summary.topics[0].strip()
        if insights.summary.topics and insights.summary.topics[0].strip()
        else "Meeting Summary"
    )
    decisions = [
        _format_entry(
            item.decision,
            timestamp=item.timestamp,
            details=[f"Owner: {item.owner}" if item.owner else ""],
        )
        for item in insights.decisions
    ]
    action_items = [
        _format_entry(
            item.task,
            timestamp=item.timestamp,
            details=[
                f"Assignee: {item.assignee}" if item.assignee else "",
                f"Due: {item.due_date}" if item.due_date else "",
                f"Priority: {item.priority}" if item.priority else "",
            ],
        )
        for item in insights.action_items
    ]
    open_questions = [
        _format_entry(
            item.question,
            timestamp=item.timestamp,
            details=[f"Owner: {item.owner}" if item.owner else ""],
        )
        for item in insights.open_questions
    ]
    return {
        "title": title,
        "overview": insights.summary.overview,
        "key_points": list(insights.summary.key_points),
        "action_items": action_items,
        "decisions": decisions,
        "open_questions": open_questions,
    }


async def run_meeting_analysis(transcript: str) -> MeetingInsights:
    """Extract summary, decisions, action items, and open questions from a transcript."""
    settings = get_settings()
    api_key = require_mistral_api_key()
    return await asyncio.to_thread(
        analyze_meeting,
        api_key,
        transcript,
        model=settings.mistral_model,
    )


async def run_summary(transcript: str) -> MeetingSummary:
    """Generate a structured executive summary from a transcript."""
    settings = get_settings()
    api_key = require_mistral_api_key()
    return await asyncio.to_thread(
        generate_summary,
        api_key,
        transcript,
        model=settings.mistral_model,
    )


async def run_decisions(transcript: str) -> list[KeyDecision]:
    """Extract key decisions from a transcript."""
    settings = get_settings()
    api_key = require_mistral_api_key()
    return await asyncio.to_thread(
        extract_key_decisions,
        api_key,
        transcript,
        model=settings.mistral_model,
    )


async def run_action_items(transcript: str) -> list[ActionItem]:
    """Extract action items from a transcript."""
    settings = get_settings()
    api_key = require_mistral_api_key()
    return await asyncio.to_thread(
        extract_action_items,
        api_key,
        transcript,
        model=settings.mistral_model,
    )


async def run_open_questions(transcript: str) -> list[OpenQuestion]:
    """Extract unresolved open questions from a transcript."""
    settings = get_settings()
    api_key = require_mistral_api_key()
    return await asyncio.to_thread(
        extract_open_questions,
        api_key,
        transcript,
        model=settings.mistral_model,
    )
