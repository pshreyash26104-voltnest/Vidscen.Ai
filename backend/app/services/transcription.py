from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from app.config import get_settings
from vidscen_core.transcription import format_transcript, transcribe_audio

if TYPE_CHECKING:
    from faster_whisper import WhisperModel


@lru_cache(maxsize=1)
def _model() -> WhisperModel:
    from faster_whisper import WhisperModel

    settings = get_settings()
    return WhisperModel(
        settings.whisper_model,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )


def _transcribe_with_faster_whisper(path: Path) -> tuple[str, str]:
    model = _model()
    segments, info = model.transcribe(str(path), beam_size=5, vad_filter=True)
    segment_dicts = [
        {"start": float(getattr(segment, "start", 0.0)), "text": segment.text}
        for segment in segments
    ]
    duration = getattr(info, "duration", None) or 0
    include_hours = bool(
        (segment_dicts and segment_dicts[-1]["start"] >= 3600) or duration >= 3600
    )
    text = format_transcript({"segments": segment_dicts}, include_hours=include_hours)
    if not text:
        raise ValueError("No speech could be detected in this recording.")
    language = getattr(info, "language", None) or "unknown"
    return text, language


def transcribe_file(path: Path) -> tuple[str, str]:
    """Transcribe an uploaded recording into a timestamped Whisper transcript.

    Supports faster-whisper (default) and openai-whisper via vidscen_core,
    formatting segments into [MM:SS] / [HH:MM:SS] lines for downstream
    meeting intelligence and timestamp-grounded Q&A.
    """
    settings = get_settings()
    backend = settings.whisper_backend.strip().lower()
    if backend == "faster-whisper":
        return _transcribe_with_faster_whisper(path)
    if backend in {"whisper", "openai-whisper"}:
        transcript = transcribe_audio(path, settings.whisper_model)
        return transcript, "unknown"
    raise ValueError(f"Unsupported Whisper backend: {settings.whisper_backend}")
