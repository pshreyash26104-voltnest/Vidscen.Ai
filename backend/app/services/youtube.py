"""Service layer for safe, limit-enforced YouTube audio ingestion and diagnostics."""

from __future__ import annotations

import logging
import re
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
    verify_ytdlp_runtime,
)

_LOGGER = logging.getLogger("vidscenai.youtube")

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

_NETWORK_KEYWORDS = (
    "getaddrinfo",
    "name or service not known",
    "failed to resolve",
    "temporary failure in name resolution",
    "connection refused",
    "connection reset",
    "connection aborted",
    "network is unreachable",
    "ssl:",
    "certificate verify failed",
    "tlsv1",
    "remote end closed connection",
    "unable to download webpage",
    "unable to download api page",
)

_RUNTIME_KEYWORDS = (
    "javascript runtime",
    "no supported javascript",
    "js runtime",
    "deno",
    "yt-dlp-ejs",
    "challenge solver",
    "ejs",
)

_PO_TOKEN_OR_FORMAT_KEYWORDS = (
    "po token",
    "po_token",
    "gvs po token",
    "requested format is not available",
    "no video formats found",
    "only images are available",
)

_HTTP_STATUS_RE = re.compile(r"\bHTTP\s+Error\s+(\d{3})\b", re.IGNORECASE)
_HEADER_SECRET_RE = re.compile(
    r"(?im)\b(cookie|set-cookie|authorization|proxy-authorization|x-api-key)\s*:\s*[^\r\n]+"
)
_BEARER_RE = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9\-._~+/]+=*")
_QUERY_SECRET_RE = re.compile(
    r"(?i)([?&](?:po_token|pot|token|access_token|api_key|apikey|key|sig|lsig|signature|s|cookie|cookies|password|pass|secret)=)([^&\s'\"]+)"
)
_URL_USERINFO_RE = re.compile(r"(https?://)([^/@\s:]+:[^/@\s]+)@")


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


class YouTubeRuntimeError(RuntimeError):
    """Raised when the JavaScript runtime (Deno) or EJS challenge solver fails."""


class YouTubeNetworkError(RuntimeError):
    """Raised when upstream network, DNS, or TLS connectivity to YouTube fails."""


class YouTubePoTokenOrFormatError(RuntimeError):
    """Raised when playable audio formats are unavailable or require a PO Token."""


class YouTubePlayerResponseError(RuntimeError):
    """Raised when YouTube player clients fail to return any usable player response."""


class YouTubeUnavailableError(RuntimeError):
    """Raised when a YouTube video is unavailable, private, or restricted."""


class YouTubeDownloadError(RuntimeError):
    """Raised when downloading audio from YouTube fails unexpectedly."""


def sanitize_log_message(message: str) -> str:
    """Redact cookies, auth headers, tokens, query secrets, and configured API keys."""
    cleaned = str(message)
    settings = get_settings()
    for secret in (settings.mistral_api_key, settings.sarvam_api_key):
        if secret and secret.strip():
            cleaned = cleaned.replace(secret.strip(), "[REDACTED]")
    cleaned = _HEADER_SECRET_RE.sub(lambda m: f"{m.group(1)}: [REDACTED]", cleaned)
    cleaned = _BEARER_RE.sub(lambda m: f"{m.group(1)} [REDACTED]", cleaned)
    cleaned = _QUERY_SECRET_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = _URL_USERINFO_RE.sub(r"\1[REDACTED]@", cleaned)
    return cleaned


class SanitizingYtdlpLogger:
    """yt-dlp logger that sanitizes every message and summarizes player-client failures."""

    def __init__(self, *, emit_logs: bool = True) -> None:
        self.emit_logs = emit_logs
        self.debug_lines: list[str] = []
        self.warnings: list[str] = []
        self.errors: list[str] = []
        self.http_statuses: list[str] = []
        self.player_client_failures: list[str] = []
        self.pot_messages: list[str] = []
        self.runtime_messages: list[str] = []
        self.format_messages: list[str] = []

    def _record_categories(self, sanitized: str) -> None:
        lowered = sanitized.lower()
        for code in _HTTP_STATUS_RE.findall(sanitized):
            if code not in self.http_statuses:
                self.http_statuses.append(code)
        if any(
            token in lowered
            for token in (
                "player response",
                "player client",
                "android",
                "ios",
                "web_embedded",
                "web_safari",
                "tv",
                "mweb",
                "web:",
                "failed to extract",
                "skipping player responses",
            )
        ):
            if sanitized not in self.player_client_failures and len(self.player_client_failures) < 10:
                self.player_client_failures.append(sanitized[:220])
        if "po token" in lowered or "po_token" in lowered:
            if sanitized not in self.pot_messages and len(self.pot_messages) < 6:
                self.pot_messages.append(sanitized[:220])
        if any(kw in lowered for kw in _RUNTIME_KEYWORDS):
            if sanitized not in self.runtime_messages and len(self.runtime_messages) < 6:
                self.runtime_messages.append(sanitized[:220])
        if "format" in lowered and ("not available" in lowered or "skipped" in lowered or "no video" in lowered):
            if sanitized not in self.format_messages and len(self.format_messages) < 6:
                self.format_messages.append(sanitized[:220])

    def debug(self, msg: str) -> None:
        sanitized = sanitize_log_message(msg)
        if len(self.debug_lines) < 50:
            self.debug_lines.append(sanitized[:240])
        self._record_categories(sanitized)
        if self.emit_logs and (
            "[youtube]" in sanitized.lower()
            or "http error" in sanitized.lower()
            or "ejs" in sanitized.lower()
            or "deno" in sanitized.lower()
            or "po token" in sanitized.lower()
        ):
            _LOGGER.info("yt-dlp debug: %s", sanitized[:240])

    def warning(self, msg: str) -> None:
        sanitized = sanitize_log_message(msg)
        if len(self.warnings) < 25:
            self.warnings.append(sanitized[:240])
        self._record_categories(sanitized)
        if self.emit_logs:
            _LOGGER.warning("yt-dlp warning: %s", sanitized[:240])

    def error(self, msg: str) -> None:
        sanitized = sanitize_log_message(msg)
        if len(self.errors) < 25:
            self.errors.append(sanitized[:240])
        self._record_categories(sanitized)
        if self.emit_logs:
            _LOGGER.error("yt-dlp error: %s", sanitized[:240])

    def summarize(self) -> dict[str, Any]:
        return {
            "http_statuses": list(self.http_statuses),
            "player_client_failures": list(self.player_client_failures),
            "pot_messages": list(self.pot_messages),
            "runtime_messages": list(self.runtime_messages),
            "format_messages": list(self.format_messages),
            "warnings_count": len(self.warnings),
            "errors_count": len(self.errors),
        }

    def format_diagnostic_hint(self) -> str:
        parts: list[str] = []
        if self.http_statuses:
            parts.append(f"HTTP statuses observed: {', '.join(self.http_statuses)}")
        if self.pot_messages:
            parts.append(f"PO Token/format notices: {len(self.pot_messages)}")
        if self.player_client_failures:
            parts.append(f"Client detail: {self.player_client_failures[-1]}")
        return "; ".join(parts)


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


def classify_ytdlp_error(
    exc: Exception,
    diag_logger: SanitizingYtdlpLogger | None = None,
) -> Exception:
    """Classify yt-dlp exceptions into runtime, network, player-response, PO-token/format, or restriction errors."""
    if isinstance(exc, (YouTubeLimitError, YouTubeTimeoutError)):
        return exc
    cause = getattr(exc, "__cause__", None)
    if isinstance(cause, (YouTubeLimitError, YouTubeTimeoutError)):
        return cause

    sanitized_msg = sanitize_log_message(str(exc)).strip()
    lowered = sanitized_msg.lower()
    combined_context = lowered
    if diag_logger is not None:
        combined_context = " ".join(
            [
                lowered,
                *(w.lower() for w in diag_logger.warnings),
                *(e.lower() for e in diag_logger.errors),
            ]
        )

    if "timed out" in lowered or "timeout" in lowered:
        return YouTubeTimeoutError("Timed out while communicating with YouTube.")

    if any(keyword in combined_context for keyword in _RUNTIME_KEYWORDS) and (
        "no supported javascript" in combined_context
        or "failed" in combined_context
        or "not found" in combined_context
        or "unable to" in combined_context
    ):
        return YouTubeRuntimeError(
            "YouTube JavaScript runtime/EJS challenge solver failed. "
            "Verify Deno and yt-dlp-ejs are available at runtime."
        )

    if any(keyword in lowered for keyword in _NETWORK_KEYWORDS):
        return YouTubeNetworkError(
            f"Network failure while contacting YouTube: {sanitized_msg or 'connection error'}"
        )

    if any(keyword in lowered for keyword in _PO_TOKEN_OR_FORMAT_KEYWORDS) or (
        "failed to extract any player response" in lowered
        and diag_logger is not None
        and diag_logger.pot_messages
        and not diag_logger.http_statuses
    ):
        hint = diag_logger.format_diagnostic_hint() if diag_logger else ""
        suffix = f" ({hint})" if hint else ""
        return YouTubePoTokenOrFormatError(
            "YouTube did not provide a playable audio format or requires a PO Token"
            f"{suffix}."
        )

    if any(keyword in lowered for keyword in _UNAVAILABLE_KEYWORDS) or (
        "all player responses are invalid" in lowered
    ) or "sign in to confirm you're not a bot" in combined_context:
        hint = diag_logger.format_diagnostic_hint() if diag_logger else ""
        suffix = f" ({hint})" if hint else ""
        return YouTubeUnavailableError(
            "This YouTube video is unavailable, private, or restricted from this server"
            f"{suffix}."
        )

    if "failed to extract any player response" in lowered:
        hint = diag_logger.format_diagnostic_hint() if diag_logger else ""
        suffix = f" ({hint})" if hint else ""
        return YouTubePlayerResponseError(
            "YouTube did not return a playable player response"
            f"{suffix}."
        )

    if any(keyword in combined_context for keyword in _PO_TOKEN_OR_FORMAT_KEYWORDS):
        hint = diag_logger.format_diagnostic_hint() if diag_logger else ""
        suffix = f" ({hint})" if hint else ""
        return YouTubePoTokenOrFormatError(
            "YouTube audio format extraction failed or requires a PO Token"
            f"{suffix}."
        )

    return YouTubeDownloadError(
        f"Could not fetch audio from YouTube: {sanitized_msg or 'download failed'}"
    )


def _sanitize_title(raw_title: Any) -> str:
    text = str(raw_title or "").strip()
    if not text:
        return "YouTube video"
    cleaned = " ".join(text.split())
    return cleaned[:160]


def _get_runtime_options_from_settings() -> tuple[dict[str, Any], str, str, list[str]]:
    settings = get_settings()
    remote_parts = [
        item.strip()
        for item in settings.youtube_remote_components.split(",")
        if item.strip()
    ]
    options = build_ytdlp_runtime_options(
        js_runtime=settings.youtube_js_runtime,
        deno_path=settings.youtube_deno_path,
        remote_components=remote_parts,
    )
    return options, settings.youtube_js_runtime, settings.youtube_deno_path, remote_parts


def get_youtube_diagnostics() -> dict[str, Any]:
    """Return secret-free runtime diagnostics for yt-dlp, EJS, and Deno."""
    settings = get_settings()
    remote_parts = [
        item.strip()
        for item in settings.youtube_remote_components.split(",")
        if item.strip()
    ]
    report = verify_ytdlp_runtime(
        js_runtime=settings.youtube_js_runtime,
        deno_path=settings.youtube_deno_path,
        remote_components=remote_parts,
    )
    report["verbose_logging_enabled"] = bool(settings.youtube_verbose_logs)
    return report


def _extract_video_metadata(
    validated_url: str,
    *,
    socket_timeout: float = 20,
    runtime_options: dict[str, Any] | None = None,
    diag_logger: SanitizingYtdlpLogger | None = None,
    verbose: bool = False,
) -> dict[str, Any]:
    options: dict[str, Any] = {
        "format": "bestaudio/best",
        "noplaylist": True,
        "quiet": not verbose,
        "no_warnings": not verbose,
        "socket_timeout": socket_timeout,
    }
    if verbose:
        options["verbose"] = True
    if diag_logger is not None:
        options["logger"] = diag_logger
    if runtime_options:
        options.update(runtime_options)

    try:
        with YoutubeDL(options) as downloader:
            info = downloader.extract_info(validated_url, download=False)
    except DownloadError as exc:
        raise classify_ytdlp_error(exc, diag_logger) from exc
    except Exception as exc:
        classified = classify_ytdlp_error(exc, diag_logger)
        if isinstance(classified, YouTubeDownloadError):
            raise YouTubeDownloadError(
                f"Could not inspect YouTube video metadata: {sanitize_log_message(str(exc))}"
            ) from exc
        raise classified from exc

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
    verbose_logs = bool(settings.youtube_verbose_logs)
    diag_logger = SanitizingYtdlpLogger(emit_logs=verbose_logs)

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    session_id = str(uuid4())
    target: Path | None = None

    runtime_options, js_rt, deno_path, remote_parts = _get_runtime_options_from_settings()
    if verbose_logs:
        runtime_probe = verify_ytdlp_runtime(
            js_runtime=js_rt,
            deno_path=deno_path,
            remote_components=remote_parts,
        )
        _LOGGER.info(
            "YouTube runtime check: yt-dlp=%s deno_exec=%s deno_ver=%s ejs_loaded=%s rt_supported=%s",
            runtime_probe["yt_dlp_version"],
            runtime_probe["deno_executable"],
            runtime_probe["deno_version"],
            runtime_probe["ejs_loaded"],
            runtime_probe["yt_dlp_runtime_supported"],
        )

    try:
        info = _extract_video_metadata(
            validated_url,
            socket_timeout=socket_timeout,
            runtime_options=runtime_options,
            diag_logger=diag_logger,
            verbose=verbose_logs,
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
                    logger=diag_logger,
                    verbose=verbose_logs,
                )
            except (YouTubeLimitError, YouTubeTimeoutError):
                raise
            except DownloadError as exc:
                raise classify_ytdlp_error(exc, diag_logger) from exc
            except (FileNotFoundError, RuntimeError) as exc:
                raise YouTubeDownloadError(sanitize_log_message(str(exc))) from exc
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
    except Exception as exc:
        if verbose_logs:
            summary = diag_logger.summarize()
            _LOGGER.warning(
                "YouTube ingestion failed (%s): %s | diagnostics=%s",
                type(exc).__name__,
                sanitize_log_message(str(exc)),
                summary,
            )
        if target is not None:
            target.unlink(missing_ok=True)
        raise
    finally:
        with _IN_FLIGHT_LOCK:
            _IN_FLIGHT_URLS.discard(validated_url)
