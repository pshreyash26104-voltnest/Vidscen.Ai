from __future__ import annotations

from vidscen_core.meeting_intelligence.base import invoke_structured_extraction
from vidscen_core.meeting_intelligence.schemas import OpenQuestion, OpenQuestionsResult
from vidscen_core.rag import DEFAULT_CHAT_MODEL

OPEN_QUESTIONS_INSTRUCTION = (
    "You are an AI meeting assistant. Extract all unresolved questions, "
    "ambiguities, and open blockers raised in the meeting transcript, along with "
    "context, follow-up owner if stated, and timestamp."
)


def extract_open_questions(
    api_key: str,
    transcript: str,
    *,
    model: str = DEFAULT_CHAT_MODEL,
    temperature: float = 0.1,
) -> list[OpenQuestion]:
    """Extract unresolved questions and open issues from a meeting transcript."""
    result = invoke_structured_extraction(
        api_key=api_key,
        transcript=transcript,
        schema=OpenQuestionsResult,
        instruction=OPEN_QUESTIONS_INSTRUCTION,
        model=model,
        temperature=temperature,
    )
    return result.open_questions
