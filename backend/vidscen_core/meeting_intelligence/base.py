from __future__ import annotations

from typing import TypeVar

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_mistralai import ChatMistralAI
from pydantic import BaseModel

from vidscen_core.rag import DEFAULT_CHAT_MODEL

SchemaT = TypeVar("SchemaT", bound=BaseModel)

GROUNDING_RULES = (
    "Use only facts explicitly supported by the meeting transcript. "
    "Do not invent attendees, deadlines, or decisions. "
    "Cite transcript timestamps in [MM:SS] or [HH:MM:SS] format when available. "
    "If no items exist for a category, return an empty list."
)


def validate_inputs(api_key: str, transcript: str) -> tuple[str, str]:
    """Validate API key and non-empty transcript for meeting intelligence tasks."""
    cleaned_key = api_key.strip()
    if not cleaned_key:
        raise ValueError("A non-empty Mistral API key is required.")
    cleaned_transcript = transcript.strip()
    if not cleaned_transcript:
        raise ValueError("Transcript must not be empty.")
    return cleaned_key, cleaned_transcript


def invoke_structured_extraction(
    api_key: str,
    transcript: str,
    schema: type[SchemaT],
    instruction: str,
    *,
    model: str = DEFAULT_CHAT_MODEL,
    temperature: float = 0.1,
) -> SchemaT:
    """Invoke Mistral with structured output and return a validated Pydantic model."""
    cleaned_key, cleaned_transcript = validate_inputs(api_key, transcript)
    llm = ChatMistralAI(
        api_key=cleaned_key,
        model_name=model,
        temperature=temperature,
    )
    structured_llm = llm.with_structured_output(schema)
    messages = [
        SystemMessage(content=f"{instruction}\n\n{GROUNDING_RULES}"),
        HumanMessage(content=f"Meeting transcript:\n{cleaned_transcript}"),
    ]
    result = structured_llm.invoke(messages)
    if isinstance(result, schema):
        return result
    if isinstance(result, dict):
        return schema.model_validate(result)
    raise TypeError(f"Expected {schema.__name__} or dict from Mistral, got {type(result).__name__}.")
