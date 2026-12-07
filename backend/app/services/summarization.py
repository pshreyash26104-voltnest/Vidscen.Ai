import json
import httpx

from app.config import get_settings


async def summarize_transcript(transcript: str) -> dict:
    settings = get_settings()
    if not settings.mistral_api_key:
        raise RuntimeError("MISTRAL_API_KEY is not configured on the backend.")

    prompt = (
        "You are VidscenAi, an accurate meeting and lecture assistant. "
        "Use only information supported by the transcript. Do not invent names, "
        "owners, deadlines, decisions, or facts. Return valid JSON with keys: "
        "title (string), overview (string), key_points (array of strings), "
        "action_items (array of strings), decisions (array of strings), "
        "open_questions (array of strings). If an owner or deadline is not stated, "
        "say it is not specified.\n\nTRANSCRIPT:\n" + transcript
    )
    payload = {
        "model": settings.mistral_model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Return only a JSON object matching the requested schema."},
            {"role": "user", "content": prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {settings.mistral_api_key}"}
    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            "https://api.mistral.ai/v1/chat/completions",
            json=payload,
            headers=headers,
        )
        response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content)
    return json.loads(content)
