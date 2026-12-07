from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yt_dlp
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


def verify_ytdlp_runtime(
    *,
    js_runtime: str = "deno",
    deno_path: str = "",
    remote_components: tuple[str, ...] | list[str] | None = DEFAULT_REMOTE_COMPONENTS,
) -> dict[str, Any]:
    """Verify Deno binary execution, EJS solver loading, and yt-dlp JS runtime detection."""
    runtime_options = build_ytdlp_runtime_options(
        js_runtime=js_runtime,
        deno_path=deno_path,
        remote_components=remote_components,
    )
    resolved_deno = resolve_deno_path(deno_path)
    deno_version: str | None = None
    deno_executable = False
    deno_error: str | None = None

    if resolved_deno:
        try:
            proc = subprocess.run(
                [resolved_deno, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                check=True,
            )
            deno_executable = True
            first_line = (proc.stdout or "").strip().splitlines()[0:1]
            deno_version = first_line[0] if first_line else "unknown"
        except (OSError, subprocess.SubprocessError) as exc:
            deno_error = str(exc)
    else:
        deno_error = "Deno executable not found on PATH or in bundled deno package."

    ejs_loaded = False
    ejs_version: str | None = None
    ejs_error: str | None = None
    try:
        import yt_dlp_ejs
        import yt_dlp_ejs.yt.solver  # noqa: F401

        ejs_loaded = True
        ejs_version = getattr(yt_dlp_ejs, "__version__", "installed")
    except Exception as exc:  # pragma: no cover - defensive runtime check
        ejs_error = str(exc)

    yt_dlp_runtime_supported = False
    yt_dlp_runtime_version: str | None = None
    yt_dlp_runtime_path: str | None = None
    runtime_name = (js_runtime or "deno").strip().lower() or "deno"
    try:
        probe = YoutubeDL({"quiet": True, "no_warnings": True, **runtime_options})
        rt = getattr(probe, "_js_runtimes", {}).get(runtime_name)
        info = getattr(rt, "info", None) if rt is not None else None
        if info is not None:
            yt_dlp_runtime_supported = bool(getattr(info, "supported", False))
            yt_dlp_runtime_version = getattr(info, "version", None)
            yt_dlp_runtime_path = getattr(info, "path", None)
    except Exception as exc:  # pragma: no cover - defensive runtime check
        if not deno_error:
            deno_error = str(exc)

    return {
        "yt_dlp_version": getattr(yt_dlp.version, "__version__", "unknown"),
        "js_runtime": runtime_name,
        "deno_path": resolved_deno,
        "deno_executable": deno_executable,
        "deno_version": deno_version,
        "deno_error": deno_error,
        "ejs_loaded": ejs_loaded,
        "ejs_version": ejs_version,
        "ejs_error": ejs_error,
        "yt_dlp_runtime_supported": yt_dlp_runtime_supported,
        "yt_dlp_runtime_version": yt_dlp_runtime_version,
        "yt_dlp_runtime_path": yt_dlp_runtime_path,
        "remote_components": list(runtime_options.get("remote_components", [])),
    }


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
    logger: Any = None,
    verbose: bool = False,
) -> Path:
    """Download the best available audio stream for a YouTube URL into destination."""
    validated_url = validate_youtube_url(url)
    runtime_options = build_ytdlp_runtime_options()
    options: dict[str, Any] = {
        "format": "bestaudio/best",
        "outtmpl": str(destination / "source.%(ext)s"),
        "noplaylist": True,
        "quiet": not verbose,
        "no_warnings": not verbose,
        "js_runtimes": (
            js_runtimes if js_runtimes is not None else runtime_options["js_runtimes"]
        ),
    }
    if verbose:
        options["verbose"] = True
    if logger is not None:
        options["logger"] = logger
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
