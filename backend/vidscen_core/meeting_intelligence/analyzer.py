from __future__ import annotations

from vidscen_core.meeting_intelligence.base import invoke_structured_extraction
from vidscen_core.meeting_intelligence.schemas import MeetingInsights
from vidscen_core.rag import DEFAULT_CHAT_MODEL

ANALYZE_MEETING_INSTRUCTION = (
    "You are an AI meeting assistant. Analyze the meeting transcript and extract "
    "a structured executive summary, all explicit key decisions, all concrete "
    "action items, and all unresolved open questions."
)


def analyze_meeting(
    api_key: str,
    transcript: str,
    *,
    model: str = DEFAULT_CHAT_MODEL,
    temperature: float = 0.1,
) -> MeetingInsights:
    """Run full meeting intelligence extraction (summary, decisions, action items, open questions)."""
    return invoke_structured_extraction(
        api_key=api_key,
        transcript=transcript,
        schema=MeetingInsights,
        instruction=ANALYZE_MEETING_INSTRUCTION,
        model=model,
        temperature=temperature,
    )
