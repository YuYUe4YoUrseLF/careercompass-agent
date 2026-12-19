"""Structured outputs for LLM calls (AGENTS.md B9)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class NarrationOut(BaseModel):
    transition: str = ""
    flavors: dict[str, str] = {}


class DimEvidence(BaseModel):
    quote: str
    dimension: Literal["D1", "D2", "D3", "D4", "D5", "D6"]
    direction: Literal[-1, 1]
    strength: float = Field(ge=0, le=1)


class InterestEvidence(BaseModel):
    quote: str
    domain: Literal[
        "ai", "systems", "product_web", "data", "security", "game", "finance", "public", "research"
    ]
    strength: float = Field(ge=0, le=1)


class OpenParseOut(BaseModel):
    evidence: list[DimEvidence] = []
    interests: list[InterestEvidence] = []
    flags: list[str] = []


class ReportSelection(BaseModel):
    skill_ids: list[int] = Field(min_length=1, max_length=3)
    action_ids: list[int] = Field(min_length=1, max_length=4)


class PersonaOut(BaseModel):
    degree: Literal["ug_low", "ug_high", "master", "phd"]
    persona: str


class PersonaAnswersOut(BaseModel):
    answers: dict[str, int | str | list[str]]


class Unsupported(BaseModel):
    sentence: str
    reason: str = ""


class JudgeOut(BaseModel):
    total_sentences: int = Field(ge=0)
    unsupported: list[Unsupported] = []
