from __future__ import annotations

from vidscen_core.meeting_intelligence.base import invoke_structured_extraction
from vidscen_core.meeting_intelligence.schemas import ActionItem, ActionItemsResult
from vidscen_core.rag import DEFAULT_CHAT_MODEL

ACTION_ITEMS_INSTRUCTION = (
    "You are an AI meeting assistant. Extract all concrete follow-up action items "
    "and commitments from the meeting transcript, including assignee, due date, "
    "priority, and timestamp only when supported by the transcript."
)


def extract_action_items(
    api_key: str,
    transcript: str,
    *,
    model: str = DEFAULT_CHAT_MODEL,
    temperature: float = 0.1,
) -> list[ActionItem]:
    """Extract follow-up action items from a meeting transcript."""
    result = invoke_structured_extraction(
        api_key=api_key,
        transcript=transcript,
        schema=ActionItemsResult,
        instruction=ACTION_ITEMS_INSTRUCTION,
        model=model,
        temperature=temperature,
    )
    return result.action_items
