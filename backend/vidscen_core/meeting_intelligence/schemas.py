from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class MeetingSummary(BaseModel):
    """Structured executive summary of a meeting transcript."""

    overview: str = Field(
        ...,
        description="Concise 2-4 sentence executive summary grounded strictly in the transcript.",
    )
    key_points: list[str] = Field(
        default_factory=list,
        description="Main discussion points covered during the meeting.",
    )
    topics: list[str] = Field(
        default_factory=list,
        description="High-level topic labels discussed in the meeting.",
    )
    timestamps: list[str] = Field(
        default_factory=list,
        description="Supporting transcript timestamps in [MM:SS] or [HH:MM:SS] format.",
    )


class KeyDecision(BaseModel):
    """A concrete decision agreed upon during the meeting."""

    decision: str = Field(..., description="Clear statement of what was decided.")
    context: str = Field(
        default="",
        description="Brief rationale or supporting context from the transcript.",
    )
    owner: str | None = Field(
        default=None,
        description="Person or team associated with the decision, if stated.",
    )
    timestamp: str | None = Field(
        default=None,
        description="Supporting transcript timestamp in [MM:SS] or [HH:MM:SS] format.",
    )


class ActionItem(BaseModel):
    """A follow-up task or commitment identified in the meeting."""

    task: str = Field(..., description="Specific, actionable follow-up task.")
    assignee: str | None = Field(
        default=None,
        description="Owner assigned to the task, if mentioned in the transcript.",
    )
    due_date: str | None = Field(
        default=None,
        description="Stated deadline or timeframe, if mentioned in the transcript.",
    )
    priority: Literal["low", "medium", "high"] | None = Field(
        default=None,
        description="Priority level if stated or clearly implied.",
    )
    timestamp: str | None = Field(
        default=None,
        description="Supporting transcript timestamp in [MM:SS] or [HH:MM:SS] format.",
    )


class OpenQuestion(BaseModel):
    """An unresolved question, ambiguity, or blocker raised in the meeting."""

    question: str = Field(..., description="The unresolved question or open issue.")
    context: str = Field(
        default="",
        description="Why it remains unresolved or what information is needed.",
    )
    owner: str | None = Field(
        default=None,
        description="Person expected to follow up or answer, if mentioned.",
    )
    timestamp: str | None = Field(
        default=None,
        description="Supporting transcript timestamp in [MM:SS] or [HH:MM:SS] format.",
    )


class KeyDecisionsResult(BaseModel):
    """Structured wrapper for extracted key decisions."""

    decisions: list[KeyDecision] = Field(default_factory=list)


class ActionItemsResult(BaseModel):
    """Structured wrapper for extracted action items."""

    action_items: list[ActionItem] = Field(default_factory=list)


class OpenQuestionsResult(BaseModel):
    """Structured wrapper for extracted open questions."""

    open_questions: list[OpenQuestion] = Field(default_factory=list)


class MeetingInsights(BaseModel):
    """Complete structured meeting intelligence bundle."""

    summary: MeetingSummary
    decisions: list[KeyDecision] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    open_questions: list[OpenQuestion] = Field(default_factory=list)
