"""Additive FastAPI route for YouTube audio ingestion."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException

from app.config import get_settings
from app.routers._deps import serialize_session
from app.schemas import SessionOut, YouTubeIngestRequest
from app.services.youtube import (
    YouTubeAuthorizationError,
    YouTubeDownloadError,
    YouTubeDuplicateInFlightError,
    YouTubeLimitError,
    YouTubeNetworkError,
    YouTubePlayerResponseError,
    YouTubePoTokenOrFormatError,
    YouTubeRuntimeError,
    YouTubeTimeoutError,
    YouTubeUnavailableError,
    YouTubeValidationError,
    get_youtube_diagnostics,
    ingest_youtube_video,
)

router = APIRouter(prefix="/api/v1/sessions", tags=["youtube-ingestion"])


@router.get("/youtube/diagnostics")
async def youtube_runtime_diagnostics():
    """Return secret-free runtime verification for yt-dlp, EJS, and Deno."""
    return await asyncio.to_thread(get_youtube_diagnostics)


@router.post("/youtube", response_model=SessionOut)
async def create_youtube_session(payload: YouTubeIngestRequest):
    timeout_seconds = get_settings().youtube_download_timeout_seconds
    coro = asyncio.to_thread(
        ingest_youtube_video,
        payload.url,
        authorized=payload.authorized,
    )
    try:
        if timeout_seconds > 0:
            item = await asyncio.wait_for(coro, timeout=timeout_seconds + 15)
        else:
            item = await coro
    except YouTubeAuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except YouTubeDuplicateInFlightError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except YouTubeLimitError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except (YouTubeTimeoutError, asyncio.TimeoutError) as exc:
        raise HTTPException(
            status_code=504,
            detail="YouTube audio download timed out. Try again or use a smaller stream.",
        ) from exc
    except YouTubeRuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except (
        YouTubeValidationError,
        YouTubeUnavailableError,
        YouTubePoTokenOrFormatError,
    ) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (YouTubeNetworkError, YouTubePlayerResponseError, YouTubeDownloadError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return serialize_session(item)
