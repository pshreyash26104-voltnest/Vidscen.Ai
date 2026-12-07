from pydantic import BaseModel, Field


class SessionOut(BaseModel):
    session_id: str
    filename: str
    status: str
    created_at: str
    duration_seconds: float | None = None
    transcript: str | None = None
    summary: dict | None = None


class TranscriptOut(BaseModel):
    session_id: str
    language: str
    text: str


class SummaryOut(BaseModel):
    session_id: str
    title: str
    overview: str
    key_points: list[str] = Field(default_factory=list)
    action_items: list[str] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
