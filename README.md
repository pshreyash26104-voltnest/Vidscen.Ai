# VidscenAi

A responsive web frontend starter for an AI meeting and lecture assistant.

## Current features
- Responsive dashboard layout
- Dark/light appearance toggle
- Meeting/lecture workspace preview
- New session dialog with file and YouTube URL inputs

## Important
This is the frontend starter. AI transcription, summarization, authentication, database storage, RAG chat and exports are placeholders until the backend is connected.

## Run locally
1. Install Node.js (LTS).
2. Run `npm install`.
3. Run `npm run dev`.
4. Open the local URL printed by Vite.

## Build
Run `npm run build`. The production site is generated in `dist/`.

## Deploy frontend to Render
Create a **Static Site** connected to this repository:
- Build command: `npm install && npm run build`
- Publish directory: `dist`

## Next stages
1. FastAPI backend and health endpoint
2. Audio/video ingestion and transcription
3. Meeting summaries and action-item extraction
4. Secure storage and user accounts
5. Retrieval-based meeting chat and exports
