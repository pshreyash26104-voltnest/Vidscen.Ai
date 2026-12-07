from functools import lru_cache
from pathlib import Path

from faster_whisper import WhisperModel

from app.config import get_settings


@lru_cache(maxsize=1)
def _model() -> WhisperModel:
    settings = get_settings()
    return WhisperModel(
        settings.whisper_model,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )


def transcribe_file(path: Path) -> tuple[str, str]:
    """Transcribe an uploaded recording using faster-whisper.

    The model is loaded lazily on first use, so the API health check can start
    without downloading model weights.
    """
    model = _model()
    segments, info = model.transcribe(str(path), beam_size=5, vad_filter=True)
    text = " ".join(segment.text.strip() for segment in segments).strip()
    if not text:
        raise ValueError("No speech could be detected in this recording.")
    return text, info.language or "unknown"
