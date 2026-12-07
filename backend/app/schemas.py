from typing import Literal

from pydantic import BaseModel, Field

from vidscen_core.meeting_intelligence.schemas import (
    ActionItem,
    KeyDecision,
    MeetingSummary,
    OpenQuestion,
)


class SessionOut(BaseModel):
    session_id: str
    filename: str
    status: str
    created_at: str
    duration_seconds: float | None = None
    transcript: str | None = None
    summary: dict | None = None


class YouTubeIngestRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)
    authorized: bool = True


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


class MeetingSummaryOut(MeetingSummary):
    session_id: str


class DecisionsOut(BaseModel):
    session_id: str
    decisions: list[KeyDecision] = Field(default_factory=list)


class ActionItemsOut(BaseModel):
    session_id: str
    action_items: list[ActionItem] = Field(default_factory=list)


class OpenQuestionsOut(BaseModel):
    session_id: str
    open_questions: list[OpenQuestion] = Field(default_factory=list)


class MeetingInsightsOut(BaseModel):
    session_id: str
    summary: MeetingSummary
    decisions: list[KeyDecision] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    open_questions: list[OpenQuestion] = Field(default_factory=list)


class QAMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1)


class QARequest(BaseModel):
    question: str = Field(..., min_length=1)
    history: list[QAMessage] | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)


class TranscriptSourceOut(BaseModel):
    excerpt: str
    timestamps: list[str] = Field(default_factory=list)


class QAResponse(BaseModel):
    session_id: str
    question: str
    answer: str
    timestamps: list[str] = Field(default_factory=list)
    sources: list[TranscriptSourceOut] = Field(default_factory=list)
    history: list[QAMessage] = Field(default_factory=list)


class QAHistoryOut(BaseModel):
    session_id: str
    history: list[QAMessage] = Field(default_factory=list)
