from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from yt_dlp import YoutubeDL

ALLOWED_YOUTUBE_HOSTS = frozenset(
    {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
)


def validate_youtube_url(url: str) -> str:
    """Validate and normalize an HTTPS YouTube or youtu.be URL."""
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in ALLOWED_YOUTUBE_HOSTS
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("Enter a valid HTTPS link from YouTube or youtu.be.")
    return cleaned


def download_youtube_audio(
    url: str,
    destination: Path,
    *,
    max_filesize: int | None = None,
    socket_timeout: float | None = 20,
    progress_hook: Callable[[dict[str, Any]], None] | None = None,
) -> Path:
    """Download the best available audio stream for a YouTube URL into destination."""
    validated_url = validate_youtube_url(url)
    options: dict[str, Any] = {
        "format": "bestaudio/best",
        "outtmpl": str(destination / "source.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    if max_filesize is not None:
        options["max_filesize"] = max_filesize
    if socket_timeout is not None:
        options["socket_timeout"] = socket_timeout
    if progress_hook is not None:
        options["progress_hooks"] = [progress_hook]

    with YoutubeDL(options) as downloader:
        info = downloader.extract_info(validated_url, download=True)
        if not info:
            raise RuntimeError("YouTube did not return video information.")
        audio_path = Path(downloader.prepare_filename(info))
    if not audio_path.is_file():
        raise FileNotFoundError("The downloaded audio file could not be found.")
    return audio_path
