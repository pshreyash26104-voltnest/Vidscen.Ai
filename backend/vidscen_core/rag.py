from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_mistralai import ChatMistralAI, MistralAIEmbeddings

DEFAULT_CHUNK_SIZE = 1200
DEFAULT_CHUNK_OVERLAP = 200
DEFAULT_TOP_K = 5
DEFAULT_EMBED_MODEL = "mistral-embed"
DEFAULT_CHAT_MODEL = "mistral-small-latest"
DEFAULT_QA_SYSTEM_PROMPT = (
    "You are an assistant that answers questions about one video or meeting recording. "
    "Use only the transcript excerpts provided below. If they do not contain "
    "the answer, say so plainly. Cite supporting transcript timestamps in "
    "[MM:SS] or [HH:MM:SS] format when available."
)


def _require_api_key(api_key: str) -> str:
    cleaned = api_key.strip()
    if not cleaned:
        raise ValueError("A non-empty Mistral API key is required.")
    return cleaned


def chunk_transcript(
    transcript: str,
    size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """Split a transcript into overlapping character chunks along newline boundaries."""
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("Chunk size must be positive and overlap smaller than chunk size.")
    text = transcript.strip()
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = text.rfind("\n", start + size // 2, end)
            if boundary > start:
                end = boundary
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start = max(start + 1, end - overlap)
    return [chunk for chunk in chunks if chunk]


def retrieve_relevant_chunks(
    query_vector: Sequence[float],
    chunks: Sequence[str],
    vectors: Sequence[Sequence[float]],
    top_k: int = DEFAULT_TOP_K,
) -> list[str]:
    """Return the top_k transcript chunks with highest cosine similarity to query_vector."""
    if top_k <= 0:
        raise ValueError("top_k must be a positive integer.")
    if not chunks or len(chunks) != len(vectors):
        raise ValueError("Transcript chunks and their embeddings must have matching entries.")

    embeddings = np.asarray(vectors, dtype=np.float32)
    query_embedding = np.asarray(query_vector, dtype=np.float32)
    if (
        embeddings.ndim != 2
        or query_embedding.ndim != 1
        or embeddings.shape[1] != query_embedding.size
    ):
        raise ValueError("Embedding dimensions do not match.")

    norms = np.linalg.norm(embeddings, axis=1) * np.linalg.norm(query_embedding)
    scores = np.divide(
        embeddings @ query_embedding,
        norms,
        out=np.zeros_like(norms),
        where=norms != 0,
    )
    selected = np.argsort(scores)[::-1][: min(top_k, len(chunks))]
    return [chunks[int(index)] for index in selected]


def create_embeddings(
    api_key: str,
    chunks: list[str],
    *,
    model: str = DEFAULT_EMBED_MODEL,
) -> list[list[float]]:
    """Generate Mistral embedding vectors for a list of transcript chunks."""
    if not chunks:
        return []
    key = _require_api_key(api_key)
    return MistralAIEmbeddings(api_key=key, model=model).embed_documents(chunks)


def build_qa_messages(
    question: str,
    relevant_chunks: Sequence[str],
    history: Sequence[dict[str, str]] | None = None,
    *,
    system_prompt: str = DEFAULT_QA_SYSTEM_PROMPT,
    max_history: int = 8,
) -> list[BaseMessage]:
    """Build LangChain chat messages grounded in retrieved transcript chunks."""
    excerpts = "\n".join(relevant_chunks)
    messages: list[BaseMessage] = [
        SystemMessage(
            content=f"{system_prompt}\n\nRelevant transcript excerpts:\n{excerpts}"
        )
    ]
    if history and max_history > 0:
        for item in history[-max_history:]:
            role = item.get("role", "")
            content = item.get("content", "")
            if role == "user":
                messages.append(HumanMessage(content=content))
            else:
                messages.append(AIMessage(content=content))
    messages.append(HumanMessage(content=question))
    return messages


def answer_question(
    api_key: str,
    question: str,
    transcript_chunks: list[str],
    transcript_vectors: list[list[float]],
    history: list[dict[str, str]] | None = None,
    *,
    embed_model: str = DEFAULT_EMBED_MODEL,
    chat_model: str = DEFAULT_CHAT_MODEL,
    top_k: int = DEFAULT_TOP_K,
    temperature: float = 0.2,
    max_history: int = 8,
    system_prompt: str = DEFAULT_QA_SYSTEM_PROMPT,
) -> str:
    """Answer a question grounded in transcript chunks using Mistral embeddings and chat."""
    key = _require_api_key(api_key)
    cleaned_question = question.strip()
    if not cleaned_question:
        raise ValueError("Question must not be empty.")

    embeddings = MistralAIEmbeddings(api_key=key, model=embed_model)
    query_vector = embeddings.embed_query(cleaned_question)
    relevant_chunks = retrieve_relevant_chunks(
        query_vector, transcript_chunks, transcript_vectors, top_k=top_k
    )
    messages = build_qa_messages(
        cleaned_question,
        relevant_chunks,
        history,
        system_prompt=system_prompt,
        max_history=max_history,
    )
    response = ChatMistralAI(
        api_key=key,
        model_name=chat_model,
        temperature=temperature,
    ).invoke(messages)
    if not isinstance(response.content, str):
        raise TypeError("Mistral returned a non-text response.")
    return response.content
