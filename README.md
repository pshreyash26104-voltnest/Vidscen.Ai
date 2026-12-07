# VidscenAi

VidscenAi is a meeting and lecture assistant project. The repository contains a React + Vite frontend and a Python FastAPI backend.

## Project structure
- `src/` — React frontend
- `backend/` — FastAPI API, Whisper transcription and Mistral summarization foundation

## Frontend (local)
1. Install Node.js LTS.
2. Run `npm install` in the repository root.
3. Run `npm run dev`.
4. Open the Vite URL shown in the terminal.

## Backend (local)
1. Use Python 3.11 or newer.
2. Open the `backend` directory.
3. Install: `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and configure provider credentials.
5. Start: `uvicorn app.main:app --reload`.
6. API docs: `http://127.0.0.1:8000/docs`.

See [backend/README.md](backend/README.md) for API endpoints, deployment settings and current limitations.

## Deployment
- Frontend: Render Static Site; build command `npm install && npm run build`; publish directory `dist`.
- Backend: Render Web Service; root directory `backend`; build command `pip install -r requirements.txt`; start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

Configure `VITE_API_BASE_URL` on the frontend after the backend service URL exists. Configure secrets in Render environment settings; never commit real API keys.

## Prototype status
The backend currently has a process-memory session store and local service filesystem uploads. Authentication, PostgreSQL, durable file storage, background jobs, RAG/ChromaDB, Sarvam transcription and full frontend integration are still future work. Do not use this prototype for confidential recordings or public multi-user production yet.
