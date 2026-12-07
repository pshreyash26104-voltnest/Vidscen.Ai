# VidscenAi Backend

FastAPI backend foundation for the VidscenAi meeting and lecture assistant.

## Included endpoints
- `GET /health` health check
- `GET /api/v1/sessions` list sessions held by this running process
- `GET /api/v1/sessions/{session_id}` fetch metadata for a single session
- `POST /api/v1/sessions/upload` accept and temporarily store an audio/video file
- `POST /api/v1/sessions/youtube` validate an authorized YouTube video URL, download audio within size/timeout limits (no fixed duration cap), and create a session
- `GET /api/v1/sessions/youtube/diagnostics` verify Deno runtime, `yt-dlp-ejs` loading, and `yt-dlp` JS runtime detection (no secrets exposed)
- `POST /api/v1/sessions/{session_id}/transcribe` transcribe audio into a timestamped Whisper transcript
- `POST /api/v1/sessions/{session_id}/summarize` create a structured summary with Mistral
- `POST /api/v1/sessions/{session_id}/analyze` extract full structured meeting insights (summary, decisions, action items, open questions)
- `POST /api/v1/sessions/{session_id}/summary` generate structured executive summary with topics and timestamps
- `POST /api/v1/sessions/{session_id}/decisions` extract key decisions with owners and timestamps
- `POST /api/v1/sessions/{session_id}/action-items` extract action items with assignees, due dates, priorities, and timestamps
- `POST /api/v1/sessions/{session_id}/open-questions` extract unresolved open questions with owners and timestamps
- `POST /api/v1/sessions/{session_id}/qa` answer questions grounded in transcript excerpts and timestamps
- `GET /api/v1/sessions/{session_id}/qa` fetch Q&A conversation history for a session
- Interactive API documentation at `/docs`

## Local setup
1. Use Python 3.11 or newer.
2. Create and activate a virtual environment.
3. Install dependencies: `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and add your Mistral API key if you want summaries.
5. Start the API from this folder: `uvicorn app.main:app --reload`.
6. Open `http://127.0.0.1:8000/docs`.

Whisper requires FFmpeg to be available on the machine for many audio/video formats. By default `WHISPER_BACKEND=faster-whisper` is used so PyTorch and `openai-whisper` are not required for lightweight cloud deployments; install `openai-whisper` separately only if you set `WHISPER_BACKEND=openai-whisper`.

YouTube ingestion uses `yt-dlp[default,deno]`, which bundles `yt-dlp-ejs` and the `deno` runtime inside the Python environment so challenge solving works at runtime without relying on system-wide Deno installs.

## Render deployment
Create a Render **Web Service** with the repository root directory set to `backend`.
- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

`pip install -r requirements.txt` installs `yt-dlp[default,deno]` (`yt-dlp-ejs` + the `deno` executable inside the deployed Python environment), so Deno is available in the Render runtime container as well as during build. Optionally override `YOUTUBE_JS_RUNTIME`, `YOUTUBE_DENO_PATH`, or `YOUTUBE_REMOTE_COMPONENTS` via Render environment variables if using a custom runtime binary.

Set environment variables in Render rather than committing secrets. Start with:
- `ENVIRONMENT=production`
- `FRONTEND_ORIGINS=https://YOUR-FRONTEND.onrender.com`
- `MISTRAL_API_KEY=...`
- `MISTRAL_MODEL=mistral-small-latest`
- `WHISPER_MODEL=base`

## Current limitations — read before public launch
- Session metadata is stored in process memory and resets when the service restarts.
- Uploaded and YouTube-ingested audio files are stored on the service filesystem, which may be ephemeral on cloud hosting.
- YouTube ingestion has no fixed video-duration limit, but remains bounded by `MAX_YOUTUBE_DOWNLOAD_MB` (default `200` MB), `YOUTUBE_DOWNLOAD_TIMEOUT_SECONDS` (default `300`s), `YOUTUBE_SOCKET_TIMEOUT_SECONDS` (default `20`s), and `TRANSCRIPTION_TIMEOUT_SECONDS` (default `900`s).
- Large recordings above `TRANSCRIPTION_STREAM_THRESHOLD_MB` (default `25` MB) are stream-decoded in bounded-memory chunks (`TRANSCRIPTION_CHUNK_SECONDS`, default `600`s) using `faster-whisper`; `WHISPER_BACKEND=openai-whisper` still decodes full audio into memory.
- Live YouTube streams, playlists, private/age-restricted/DRM videos, and unauthorized content are rejected.
- This is a single-instance prototype, not yet suitable for multi-user production.
- Authentication, per-user access control, PostgreSQL, durable object storage, background jobs, persistent ChromaDB storage, PDF/TXT exports, and Sarvam Hindi/Hinglish transcription are not implemented yet.
- Do not put API keys in frontend code or commit real `.env` files.
- Configure a persistent storage solution and authentication before accepting private recordings from public users.

## API flow
1. Upload a recording using `POST /api/v1/sessions/upload`.
2. Copy the returned `session_id`.
3. Call `POST /api/v1/sessions/{session_id}/transcribe`.
4. Call `POST /api/v1/sessions/{session_id}/summarize`.
