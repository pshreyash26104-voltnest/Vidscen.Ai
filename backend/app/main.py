import asyncio
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import intelligence, qa, youtube
from app.routers._deps import serialize_session
from app.schemas import SessionOut, TranscriptOut, SummaryOut
from app.store import create_session, get_session, list_sessions, update_session
from app.services.transcription import transcribe_file
from app.services.summarization import summarize_transcript

settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="API for the VidscenAi meeting and lecture assistant.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

ALLOWED_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac",
    ".mp4", ".mov", ".mkv", ".webm", ".mpeg", ".mpga",
}


@app.get("/")
def root():
    return {"name": get_settings().app_name, "docs": "/docs", "health": "/health"}


@app.get("/health")
def health():
    return {"status": "ok", "service": "vidscenai-backend", "version": "0.1.0"}


@app.get("/api/v1/sessions", response_model=list[SessionOut])
def sessions():
    return [serialize_session(item) for item in list_sessions()]


@app.post("/api/v1/sessions/upload", response_model=SessionOut)
async def upload_session(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported file type. Upload a supported audio or video file.")

    current_settings = get_settings()
    upload_dir = Path(current_settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    session_id = str(uuid4())
    target = upload_dir / f"{session_id}{suffix}"
    max_bytes = current_settings.max_upload_mb * 1024 * 1024
    total = 0

    try:
        with target.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds the {current_settings.max_upload_mb} MB upload limit.",
                    )
                output.write(chunk)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    if total == 0:
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    item = create_session(session_id, file.filename or target.name, target)
    return serialize_session(item)


@app.post("/api/v1/sessions/{session_id}/transcribe", response_model=TranscriptOut)
async def transcribe(session_id: str):
    item = get_session(session_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    timeout_seconds = get_settings().transcription_timeout_seconds
    coro = asyncio.to_thread(transcribe_file, Path(item["file_path"]))
    try:
        if timeout_seconds > 0:
            transcript, language = await asyncio.wait_for(coro, timeout=timeout_seconds)
        else:
            transcript, language = await coro
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (TimeoutError, asyncio.TimeoutError) as exc:
        raise HTTPException(
            status_code=504,
            detail="Transcription timed out while processing this recording.",
        ) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {exc}") from exc
    update_session(session_id, transcript=transcript, language=language, status="transcribed")
    return {"session_id": session_id, "language": language, "text": transcript}


@app.post("/api/v1/sessions/{session_id}/summarize", response_model=SummaryOut)
async def summarize(session_id: str):
    item = get_session(session_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    if not item.get("transcript"):
        raise HTTPException(status_code=409, detail="Transcribe this session before requesting a summary.")
    try:
        summary = await summarize_transcript(item["transcript"])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Summary provider error: {exc}") from exc
    update_session(session_id, summary=summary, status="summarized")
    return {"session_id": session_id, **summary}


app.include_router(youtube.router)
app.include_router(intelligence.router)
app.include_router(qa.router)
