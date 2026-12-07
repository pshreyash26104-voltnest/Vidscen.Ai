from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import whisper

SUPPORTED_MODELS = ("tiny", "base", "small", "medium")


def _get_whisper() -> Any:
    """Lazily import openai-whisper only when the openai-whisper backend is invoked."""
    cached = globals().get("whisper")
    if cached is not None:
        return cached
    try:
        import whisper as whisper_module
    except ImportError as exc:
        raise RuntimeError(
            "The 'openai-whisper' package is required when using the openai-whisper backend. "
            "Install 'openai-whisper' or use WHISPER_BACKEND=faster-whisper."
        ) from exc
    globals()["whisper"] = whisper_module
    return whisper_module


def __getattr__(name: str) -> Any:
    if name == "whisper":
        return _get_whisper()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def format_timestamp(seconds: float | int, *, include_hours: bool = False) -> str:
    """Format a second offset as [MM:SS] or [HH:MM:SS]."""
    total_seconds = max(0, int(float(seconds)))
    if include_hours:
        hours, remainder = divmod(total_seconds, 3600)
        minutes, secs = divmod(remainder, 60)
        return f"[{hours:02d}:{minutes:02d}:{secs:02d}]"
    minutes, secs = divmod(total_seconds, 60)
    return f"[{minutes:02d}:{secs:02d}]"


def format_transcript(
    result: dict[str, object], *, include_hours: bool = False
) -> str:
    """Format Whisper transcription output into timestamped transcript lines."""
    segments = result.get("segments")
    if isinstance(segments, list) and segments:
        lines: list[str] = []
        for segment in segments:
            if not isinstance(segment, dict):
                continue
            text = str(segment.get("text", "")).strip()
            if not text:
                continue
            timestamp = format_timestamp(
                segment.get("start", 0), include_hours=include_hours
            )
            speaker = str(segment.get("speaker", "")).strip()
            if speaker:
                lines.append(f"{timestamp} {speaker}: {text}")
            else:
                lines.append(f"{timestamp} {text}")
        if lines:
            return "\n".join(lines)
    return str(result.get("text", "")).strip()


def load_whisper_model(model_name: str) -> whisper.Whisper:
    """Load a supported local Whisper transcription model."""
    if model_name not in SUPPORTED_MODELS:
        raise ValueError(f"Unsupported Whisper model: {model_name}")
    return _get_whisper().load_model(model_name)


def transcribe_audio(
    audio_path: Path,
    model_name: str,
    *,
    model_loader: Callable[[str], Any] | None = None,
    audio_loader: Callable[[str], Any] | None = None,
    include_hours: bool = False,
) -> str:
    """Decode an audio/video file and return a formatted Whisper transcript."""
    decode_audio = audio_loader or _get_whisper().load_audio
    load_model = model_loader or load_whisper_model

    audio = decode_audio(str(audio_path))
    if audio.size == 0:
        raise ValueError(
            "No audio samples could be decoded from this media. "
            "Check that the file is not empty and contains an audio track."
        )

    result = load_model(model_name).transcribe(audio, fp16=False)
    transcript = format_transcript(result, include_hours=include_hours)
    if not transcript:
        raise RuntimeError("Whisper did not produce a transcript for this media.")
    return transcript
