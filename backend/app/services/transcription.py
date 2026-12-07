from __future__ import annotations

import gc
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from app.config import get_settings
from vidscen_core.transcription import format_transcript, transcribe_audio

if TYPE_CHECKING:
    from faster_whisper import WhisperModel

_TARGET_SAMPLE_RATE = 16000


@lru_cache(maxsize=1)
def _model() -> WhisperModel:
    from faster_whisper import WhisperModel

    settings = get_settings()
    return WhisperModel(
        settings.whisper_model,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )


def iter_audio_chunks(
    path: Path,
    *,
    chunk_seconds: int = 600,
    sampling_rate: int = _TARGET_SAMPLE_RATE,
) -> Iterator[tuple[float, np.ndarray]]:
    """Stream-decode audio in bounded-memory chunks so long recordings avoid RAM spikes."""
    import av

    effective_chunk_seconds = max(1, chunk_seconds)
    max_samples = effective_chunk_seconds * sampling_rate
    max_bytes = max_samples * 2  # int16 mono = 2 bytes/sample

    resampler = av.audio.resampler.AudioResampler(
        format="s16",
        layout="mono",
        rate=sampling_rate,
    )
    buffer = bytearray()
    emitted_samples = 0

    try:
        with av.open(str(path), mode="r") as container:
            if not container.streams.audio:
                raise ValueError("No audio stream found in this media file.")
            for frame in container.decode(audio=0):
                for resampled in resampler.resample(frame):
                    pcm = resampled.to_ndarray().tobytes()
                    buffer.extend(pcm)
                    while len(buffer) >= max_bytes:
                        chunk_bytes = bytes(buffer[:max_bytes])
                        del buffer[:max_bytes]
                        chunk_audio = (
                            np.frombuffer(chunk_bytes, dtype=np.int16).astype(np.float32)
                            / 32768.0
                        )
                        offset_seconds = emitted_samples / sampling_rate
                        emitted_samples += chunk_audio.size
                        yield offset_seconds, chunk_audio

            # Flush resampler tail frames at EOF.
            for resampled in resampler.resample(None):
                buffer.extend(resampled.to_ndarray().tobytes())
    finally:
        del resampler
        gc.collect()

    if buffer:
        chunk_audio = (
            np.frombuffer(bytes(buffer), dtype=np.int16).astype(np.float32) / 32768.0
        )
        offset_seconds = emitted_samples / sampling_rate
        emitted_samples += chunk_audio.size
        yield offset_seconds, chunk_audio


def _transcribe_with_faster_whisper(path: Path) -> tuple[str, str]:
    settings = get_settings()
    model = _model()
    threshold_bytes = max(0, settings.transcription_stream_threshold_mb) * 1024 * 1024
    file_size = path.stat().st_size if path.is_file() else 0

    if threshold_bytes > 0 and file_size <= threshold_bytes:
        segments, info = model.transcribe(str(path), beam_size=5, vad_filter=True)
        segment_dicts = [
            {"start": float(getattr(segment, "start", 0.0)), "text": segment.text}
            for segment in segments
        ]
        duration = getattr(info, "duration", None) or 0
        language = getattr(info, "language", None) or "unknown"
    else:
        segment_dicts = []
        detected_language: str | None = None
        duration = 0.0
        for offset_seconds, chunk_audio in iter_audio_chunks(
            path,
            chunk_seconds=settings.transcription_chunk_seconds,
        ):
            if chunk_audio.size == 0:
                continue
            segments, info = model.transcribe(
                chunk_audio,
                beam_size=5,
                vad_filter=True,
                language=detected_language,
            )
            if not detected_language:
                detected_language = getattr(info, "language", None) or None
            for segment in segments:
                segment_dicts.append(
                    {
                        "start": offset_seconds + float(getattr(segment, "start", 0.0)),
                        "text": segment.text,
                    }
                )
            duration = max(duration, offset_seconds + (chunk_audio.size / _TARGET_SAMPLE_RATE))
        language = detected_language or "unknown"

    include_hours = bool(
        (segment_dicts and segment_dicts[-1]["start"] >= 3600) or duration >= 3600
    )
    text = format_transcript({"segments": segment_dicts}, include_hours=include_hours)
    if not text:
        raise ValueError("No speech could be detected in this recording.")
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
