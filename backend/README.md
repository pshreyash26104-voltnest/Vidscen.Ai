# VidscenAi Backend

FastAPI backend foundation for the VidscenAi meeting and lecture assistant.

## Included in this first backend version
- `GET /health` health check
- `GET /api/v1/sessions` list sessions held by this running process
- `POST /api/v1/sessions/upload` accept and temporarily store an audio/video file
- `POST /api/v1/sessions/{session_id}/transcribe` transcribe audio with faster-whisper
- `POST /api/v1/sessions/{session_id}/summarize` create a structured summary with Mistral
- Interactive API documentation at `/docs`

## Local setup
1. Use Python 3.11 or newer.
2. Create and activate a virtual environment.
3. Install dependencies: `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and add your Mistral API key if you want summaries.
5. Start the API from this folder: `uvicorn app.main:app --reload`.
6. Open `http://127.0.0.1:8000/docs`.

Whisper requires FFmpeg to be available on the machine for many audio/video formats.

## Render deployment
Create a Render **Web Service** with the repository root directory set to `backend`.
- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

Set environment variables in Render rather than committing secrets. Start with:
- `ENVIRONMENT=production`
- `FRONTEND_ORIGINS=https://YOUR-FRONTEND.onrender.com`
- `MISTRAL_API_KEY=...`
- `MISTRAL_MODEL=mistral-small-latest`
- `WHISPER_MODEL=base`

## Current limitations — read before public launch
- Session metadata is stored in process memory and resets when the service restarts.
- Uploaded files are stored on the service filesystem, which may be ephemeral on cloud hosting.
- This is a single-instance prototype, not yet suitable for multi-user production.
- Authentication, per-user access control, PostgreSQL, durable object storage, background jobs, RAG/ChromaDB, PDF/TXT exports, and Sarvam Hindi/Hinglish transcription are not implemented yet.
- Do not put API keys in frontend code or commit real `.env` files.
- Configure a persistent storage solution and authentication before accepting private recordings from public users.

## API flow
1. Upload a recording using `POST /api/v1/sessions/upload`.
2. Copy the returned `session_id`.
3. Call `POST /api/v1/sessions/{session_id}/transcribe`.
4. Call `POST /api/v1/sessions/{session_id}/summarize`.
