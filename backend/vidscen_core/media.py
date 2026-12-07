from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from yt_dlp import YoutubeDL

ALLOWED_YOUTUBE_HOSTS = frozenset(
    {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
)
DEFAULT_REMOTE_COMPONENTS = ("ejs:github",)


def resolve_deno_path(explicit_path: str = "") -> str | None:
    """Locate a Deno binary from explicit config, PATH, or the deno Python package."""
    cleaned = explicit_path.strip()
    if cleaned:
        return cleaned
    from_path = shutil.which("deno")
    if from_path:
        return from_path
    try:
        from deno import find_deno_bin

        bundled = find_deno_bin()
        if bundled:
            return str(bundled)
    except (ImportError, OSError):
        return None
    return None


def build_ytdlp_runtime_options(
    *,
    js_runtime: str = "deno",
    deno_path: str = "",
    remote_components: tuple[str, ...] | list[str] | None = DEFAULT_REMOTE_COMPONENTS,
) -> dict[str, Any]:
    """Build yt-dlp JS runtime and EJS remote component options."""
    runtime_name = (js_runtime or "deno").strip().lower() or "deno"
    runtime_config: dict[str, Any] = {}
    if runtime_name == "deno":
        resolved = resolve_deno_path(deno_path)
        if resolved:
            runtime_config["path"] = resolved

    options: dict[str, Any] = {"js_runtimes": {runtime_name: runtime_config}}
    if remote_components:
        cleaned_components = [
            item.strip() for item in remote_components if item and item.strip()
        ]
        if cleaned_components:
            options["remote_components"] = cleaned_components
    return options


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
    js_runtimes: dict[str, dict[str, Any]] | None = None,
    remote_components: list[str] | tuple[str, ...] | None = None,
) -> Path:
    """Download the best available audio stream for a YouTube URL into destination."""
    validated_url = validate_youtube_url(url)
    runtime_options = build_ytdlp_runtime_options()
    options: dict[str, Any] = {
        "format": "bestaudio/best",
        "outtmpl": str(destination / "source.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "js_runtimes": (
            js_runtimes if js_runtimes is not None else runtime_options["js_runtimes"]
        ),
    }
    effective_remote = (
        list(remote_components)
        if remote_components is not None
        else runtime_options.get("remote_components")
    )
    if effective_remote:
        options["remote_components"] = list(effective_remote)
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
