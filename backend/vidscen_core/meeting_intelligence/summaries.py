from __future__ import annotations

from vidscen_core.meeting_intelligence.base import invoke_structured_extraction
from vidscen_core.meeting_intelligence.schemas import MeetingSummary
from vidscen_core.rag import DEFAULT_CHAT_MODEL

SUMMARY_INSTRUCTION = (
    "You are an AI meeting assistant. Produce an accurate executive summary "
    "of the meeting transcript, including main discussion points, high-level topics, "
    "and supporting timestamps."
)


def generate_summary(
    api_key: str,
    transcript: str,
    *,
    model: str = DEFAULT_CHAT_MODEL,
    temperature: float = 0.2,
) -> MeetingSummary:
    """Generate a structured executive summary from a meeting transcript."""
    return invoke_structured_extraction(
        api_key=api_key,
        transcript=transcript,
        schema=MeetingSummary,
        instruction=SUMMARY_INSTRUCTION,
        model=model,
        temperature=temperature,
    )
