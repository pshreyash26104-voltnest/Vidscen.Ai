from __future__ import annotations

from vidscen_core.meeting_intelligence.base import invoke_structured_extraction
from vidscen_core.meeting_intelligence.schemas import KeyDecision, KeyDecisionsResult
from vidscen_core.rag import DEFAULT_CHAT_MODEL

DECISIONS_INSTRUCTION = (
    "You are an AI meeting assistant. Extract all explicit decisions agreed upon "
    "during the meeting, along with brief context, owner if stated, and timestamp."
)


def extract_key_decisions(
    api_key: str,
    transcript: str,
    *,
    model: str = DEFAULT_CHAT_MODEL,
    temperature: float = 0.1,
) -> list[KeyDecision]:
    """Extract key decisions made during a meeting from its transcript."""
    result = invoke_structured_extraction(
        api_key=api_key,
        transcript=transcript,
        schema=KeyDecisionsResult,
        instruction=DECISIONS_INSTRUCTION,
        model=model,
        temperature=temperature,
    )
    return result.decisions
