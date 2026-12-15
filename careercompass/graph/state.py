"""Session state (AGENTS.md B8)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from careercompass.llm.usage import Usage
from careercompass.scoring.types import Answer, Evidence

Mode = Literal["quick", "standard", "deep"]


class Pending(BaseModel):
    kind: Literal["core", "clarify", "followup"]
    question_id: str
    chapter: str
    transition: str | None = None  # chapter transition text shown before this question
    flavor: str = ""


class SessionState(BaseModel):
    session_id: str
    mode: Mode
    requested_mode: Mode
    answers: list[Answer] = []
    evidence: list[Evidence] = []
    pending: Pending | None = None
    narration: dict[str, str] = {}  # question id -> narrated flavor
    transitions: dict[str, str] = {}  # chapter -> narrated transition line
    chapters_seen: list[str] = []
    trait_scores: dict[str, float] = {}
    interest_scores: dict[str, float] = {}
    ranking: list[tuple[str, float]] = []
    gated_roles: list[str] = []
    margin: float = 0.0
    followups_used: int = 0
    clarifications_used: int = 0
    result_role: str | None = None
    gene_code: str | None = None
    fit_percent: int | None = None
    confidence: str | None = None
    single_response_style: bool = False
    report_md: str | None = None
    trace: list[str] = []
    notices: list[str] = []
    llm_enabled: bool = False
    usage: Usage = Field(default_factory=Usage)

    @property
    def done(self) -> bool:
        return self.result_role is not None
