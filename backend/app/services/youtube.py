"""Service layer for safe, limit-enforced YouTube audio ingestion."""

from __future__ import annotations

import tempfile
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from app.config import get_settings
from app.store import create_session
from vidscen_core.media import (
    build_ytdlp_runtime_options,
    download_youtube_audio,
    validate_youtube_url,
)

_IN_FLIGHT_LOCK = threading.Lock()
_IN_FLIGHT_URLS: set[str] = set()

_UNAVAILABLE_KEYWORDS = (
    "unavailable",
    "private",
    "removed",
    "deleted",
    "drm",
    "protected",
    "copyright",
    "blocked",
    "sign in",
    "members-only",
    "members only",
    "age",
    "not available",
    "geo",
)


class YouTubeValidationError(ValueError):
    """Raised when a supplied YouTube URL or stream type is unsupported."""


class YouTubeAuthorizationError(PermissionError):
    """Raised when the caller has not confirmed authorization to process the video."""


class YouTubeDuplicateInFlightError(RuntimeError):
    """Raised when the same YouTube URL is already being ingested concurrently."""


class YouTubeLimitError(ValueError):
    """Raised when a video exceeds configured download size limits."""


class YouTubeTimeoutError(TimeoutError):
    """Raised when inspecting or downloading YouTube audio times out."""


class YouTubeUnavailableError(RuntimeError):
    """Raised when a YouTube video is unavailable, private, or restricted."""


class YouTubeDownloadError(RuntimeError):
    """Raised when downloading audio from YouTube fails unexpectedly."""


def validate_youtube_video_url(url: str) -> str:
    """Validate an HTTPS YouTube URL and ensure it references a single video."""
    try:
        cleaned = validate_youtube_url(url)
    except ValueError as exc:
        raise YouTubeValidationError(str(exc)) from exc

    parsed = urlparse(cleaned)
    if parsed.port is not None:
        raise YouTubeValidationError("YouTube URLs with custom ports are not allowed.")

    host = (parsed.hostname or "").lower()
    path = parsed.path or ""

    if host == "youtu.be":
        video_id = path.strip("/")
        if not video_id or "/" in video_id:
            raise YouTubeValidationError("Enter a valid youtu.be video link.")
        return cleaned

    if path == "/watch":
        video_ids = parse_qs(parsed.query).get("v", [])
        if not video_ids or not video_ids[0].strip():
            raise YouTubeValidationError("YouTube watch URL must include a video ID (?v=...).")
        return cleaned

    for prefix in ("/shorts/", "/live/", "/embed/"):
        if path.startswith(prefix):
            segment = path[len(prefix) :].strip("/")
            if segment and "/" not in segment:
                return cleaned

    raise YouTubeValidationError(
        "Enter a direct HTTPS YouTube video link (watch, youtu.be, shorts, or live)."
    )


def _classify_ytdlp_error(exc: Exception) -> Exception:
    if isinstance(exc, (YouTubeLimitError, YouTubeTimeoutError)):
        return exc
    cause = getattr(exc, "__cause__", None)
    if isinstance(cause, (YouTubeLimitError, YouTubeTimeoutError)):
        return cause
    message = str(exc).strip()
    lowered = message.lower()
    if "timed out" in lowered or "timeout" in lowered:
        return YouTubeTimeoutError("Timed out while downloading audio from YouTube.")
    if "failed to extract any player response" in lowered:
        return YouTubeDownloadError(
            "YouTube did not return a playable video response. "
            "Check that yt-dlp, yt-dlp-ejs, and the Deno JavaScript runtime are available, or try another video."
        )
    if "javascript runtime" in lowered or "ejs" in lowered:
        return YouTubeDownloadError(
            "YouTube challenge solving failed because no compatible JavaScript runtime/EJS solver was available."
        )
    if any(keyword in lowered for keyword in _UNAVAILABLE_KEYWORDS):
        return YouTubeUnavailableError(
            "This YouTube video is unavailable, private, or restricted and cannot be processed."
        )
    return YouTubeDownloadError(f"Could not fetch audio from YouTube: {message or 'download failed'}")


def _sanitize_title(raw_title: Any) -> str:
    text = str(raw_title or "").strip()
    if not text:
        return "YouTube video"
    cleaned = " ".join(text.split())
    return cleaned[:160]


def _get_runtime_options_from_settings() -> dict[str, Any]:
    settings = get_settings()
    remote_parts = [
        item.strip()
        for item in settings.youtube_remote_components.split(",")
        if item.strip()
    ]
    return build_ytdlp_runtime_options(
        js_runtime=settings.youtube_js_runtime,
        deno_path=settings.youtube_deno_path,
        remote_components=remote_parts,
    )


def _extract_video_metadata(
    validated_url: str,
    *,
    socket_timeout: float = 20,
    runtime_options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    options: dict[str, Any] = {
        "format": "bestaudio/best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": socket_timeout,
    }
    if runtime_options:
        options.update(runtime_options)
    try:
        with YoutubeDL(options) as downloader:
            info = downloader.extract_info(validated_url, download=False)
    except DownloadError as exc:
        raise _classify_ytdlp_error(exc) from exc
    except Exception as exc:
        raise YouTubeDownloadError(f"Could not inspect YouTube video metadata: {exc}") from exc

    if not isinstance(info, dict):
        raise YouTubeUnavailableError("YouTube did not return video information.")
    return info


def _make_progress_hook(
    *,
    max_bytes: int,
    max_download_mb: int,
    deadline: float | None,
):
    def _hook(status: dict[str, Any]) -> None:
        if deadline is not None and time.monotonic() > deadline:
            raise YouTubeTimeoutError(
                "YouTube audio download exceeded the configured timeout."
            )
        downloaded = status.get("downloaded_bytes") or 0
        total = status.get("total_bytes") or status.get("total_bytes_estimate") or 0
        if downloaded > max_bytes or total > max_bytes:
            raise YouTubeLimitError(
                f"Audio stream exceeds the {max_download_mb} MB download limit."
            )

    return _hook


def ingest_youtube_video(url: str, *, authorized: bool = True) -> dict[str, Any]:
    """Validate, check size/timeout limits, download YouTube audio, and create a session."""
    if not authorized:
        raise YouTubeAuthorizationError(
            "Confirm you are authorized to process this video before continuing."
        )

    validated_url = validate_youtube_video_url(url)

    with _IN_FLIGHT_LOCK:
        if validated_url in _IN_FLIGHT_URLS:
            raise YouTubeDuplicateInFlightError(
                "This YouTube URL is already being processed. Please wait."
            )
        _IN_FLIGHT_URLS.add(validated_url)

    settings = get_settings()
    max_bytes = settings.max_youtube_download_mb * 1024 * 1024
    socket_timeout = max(1, settings.youtube_socket_timeout_seconds)
    download_timeout = settings.youtube_download_timeout_seconds
    deadline = time.monotonic() + download_timeout if download_timeout > 0 else None

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    session_id = str(uuid4())
    target: Path | None = None

    runtime_options = _get_runtime_options_from_settings()

    try:
        info = _extract_video_metadata(
            validated_url,
            socket_timeout=socket_timeout,
            runtime_options=runtime_options,
        )

        if info.get("is_live"):
            raise YouTubeValidationError(
                "Live YouTube streams are not supported. Use a completed video."
            )

        duration = info.get("duration")
        if duration is not None:
            try:
                duration_seconds = float(duration)
            except (TypeError, ValueError):
                duration_seconds = None
        else:
            duration_seconds = None

        reported_size = info.get("filesize") or info.get("filesize_approx")
        if reported_size is not None and int(reported_size) > max_bytes:
            raise YouTubeLimitError(
                f"Audio stream exceeds the {settings.max_youtube_download_mb} MB download limit."
            )

        progress_hook = _make_progress_hook(
            max_bytes=max_bytes,
            max_download_mb=settings.max_youtube_download_mb,
            deadline=deadline,
        )

        with tempfile.TemporaryDirectory(dir=upload_dir, prefix=f"{session_id}_yt_") as staging:
            try:
                downloaded_path = download_youtube_audio(
                    validated_url,
                    Path(staging),
                    max_filesize=max_bytes,
                    socket_timeout=socket_timeout,
                    progress_hook=progress_hook,
                    js_runtimes=runtime_options.get("js_runtimes"),
                    remote_components=runtime_options.get("remote_components"),
                )
            except (YouTubeLimitError, YouTubeTimeoutError):
                raise
            except DownloadError as exc:
                raise _classify_ytdlp_error(exc) from exc
            except (FileNotFoundError, RuntimeError) as exc:
                raise YouTubeDownloadError(str(exc)) from exc
            except ValueError as exc:
                raise YouTubeValidationError(str(exc)) from exc

            size_bytes = downloaded_path.stat().st_size
            if size_bytes == 0:
                raise YouTubeUnavailableError("Downloaded YouTube audio file is empty.")
            if size_bytes > max_bytes:
                raise YouTubeLimitError(
                    f"Downloaded audio exceeds the {settings.max_youtube_download_mb} MB download limit."
                )

            suffix = downloaded_path.suffix.lower() or ".m4a"
            target = upload_dir / f"{session_id}{suffix}"
            downloaded_path.replace(target)

        title = _sanitize_title(info.get("title"))
        return create_session(
            session_id,
            title,
            target,
            duration_seconds=duration_seconds,
        )
    except Exception:
        if target is not None:
            target.unlink(missing_ok=True)
        raise
    finally:
        with _IN_FLIGHT_LOCK:
            _IN_FLIGHT_URLS.discard(validated_url)
