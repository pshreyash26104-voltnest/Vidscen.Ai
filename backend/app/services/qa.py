"""Service layer for timestamp-grounded transcript question answering."""

from __future__ import annotations

import asyncio
import re
from typing import Any

from app.config import get_settings
from app.services.meeting_intelligence import require_mistral_api_key
from app.store import update_session
from vidscen_core import rag

TIMESTAMP_PATTERN = re.compile(r"\[\d{2}:\d{2}(?::\d{2})?\]")


def extract_timestamps(text: str) -> list[str]:
    """Return unique [MM:SS] / [HH:MM:SS] timestamps in order of appearance."""
    seen: set[str] = set()
    ordered: list[str] = []
    for match in TIMESTAMP_PATTERN.findall(text):
        if match not in seen:
            seen.add(match)
            ordered.append(match)
    return ordered


def _run_rag_turn(
    api_key: str,
    question: str,
    chunks: list[str],
    vectors: list[list[float]],
    history: list[dict[str, str]],
    *,
    embed_model: str,
    chat_model: str,
    top_k: int,
) -> tuple[str, list[str]]:
    embeddings = rag.MistralAIEmbeddings(api_key=api_key, model=embed_model)
    query_vector = embeddings.embed_query(question)
    relevant_chunks = rag.retrieve_relevant_chunks(
        query_vector,
        chunks,
        vectors,
        top_k=top_k,
    )
    messages = rag.build_qa_messages(question, relevant_chunks, history)
    response = rag.ChatMistralAI(
        api_key=api_key,
        model_name=chat_model,
        temperature=0.2,
    ).invoke(messages)
    if not isinstance(response.content, str):
        raise TypeError("Mistral returned a non-text response.")
    return response.content, relevant_chunks


_EMBED_BATCH_SIZE = 32


def _create_embeddings_batched(
    api_key: str,
    chunks: list[str],
    *,
    model: str,
) -> list[list[float]]:
    if len(chunks) <= _EMBED_BATCH_SIZE:
        return rag.create_embeddings(api_key, chunks, model=model)
    vectors: list[list[float]] = []
    for start in range(0, len(chunks), _EMBED_BATCH_SIZE):
        batch = chunks[start : start + _EMBED_BATCH_SIZE]
        vectors.extend(rag.create_embeddings(api_key, batch, model=model))
    return vectors


async def answer_session_question(
    session: dict[str, Any],
    question: str,
    *,
    history: list[dict[str, str]] | None = None,
    top_k: int | None = None,
) -> dict[str, Any]:
    """Answer a question grounded in a session's timestamped transcript."""
    cleaned_question = question.strip()
    if not cleaned_question:
        raise ValueError("Question must not be empty.")

    transcript = str(session.get("transcript") or "").strip()
    if not transcript:
        raise ValueError("Transcript must not be empty.")

    settings = get_settings()
    api_key = require_mistral_api_key()
    session_id = session["session_id"]

    chunks = session.get("transcript_chunks")
    if chunks is None:
        chunks = rag.chunk_transcript(
            transcript,
            size=settings.rag_chunk_size,
            overlap=settings.rag_chunk_overlap,
        )
        if not chunks:
            raise ValueError("Transcript has no searchable content.")
        update_session(session_id, transcript_chunks=chunks)

    vectors = session.get("transcript_vectors")
    if vectors is None:
        vectors = await asyncio.to_thread(
            _create_embeddings_batched,
            api_key,
            chunks,
            model=settings.mistral_embed_model,
        )
        update_session(session_id, transcript_vectors=vectors)

    active_history = (
        list(history) if history is not None else list(session.get("qa_history") or [])
    )
    effective_top_k = top_k if top_k is not None else settings.rag_top_k

    answer, relevant_chunks = await asyncio.to_thread(
        _run_rag_turn,
        api_key,
        cleaned_question,
        chunks,
        vectors,
        active_history,
        embed_model=settings.mistral_embed_model,
        chat_model=settings.mistral_model,
        top_k=effective_top_k,
    )

    updated_history = [
        *active_history,
        {"role": "user", "content": cleaned_question},
        {"role": "assistant", "content": answer},
    ]
    update_session(session_id, qa_history=updated_history)

    sources = [
        {"excerpt": chunk, "timestamps": extract_timestamps(chunk)}
        for chunk in relevant_chunks
    ]
    answer_timestamps = extract_timestamps(answer)
    if not answer_timestamps:
        answer_timestamps = extract_timestamps("\n".join(relevant_chunks))

    return {
        "session_id": session_id,
        "question": cleaned_question,
        "answer": answer,
        "timestamps": answer_timestamps,
        "sources": sources,
        "history": updated_history,
    }
