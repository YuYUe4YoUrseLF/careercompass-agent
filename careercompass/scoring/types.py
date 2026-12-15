"""Value types shared by the scoring engine, the planner and the agent graph."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr

CLARIFY_PREFIX = "clarify:"

# value semantics by question type:
#   likert7   -> int in [-3, 3]
#   condition -> option value (str)
#   scenario  -> option value (str)
#   rank      -> list of 3 distinct interest ids (ordered)
#   open      -> free text (str)
#   clarify   -> id of the statement the user picked (question_id = "clarify:<qa>|<qb>")
AnswerValue = int | str | list[str]
_StrictValue = StrictInt | StrictStr | list[StrictStr]


class Answer(BaseModel):
    model_config = ConfigDict(frozen=True)
    question_id: StrictStr
    value: _StrictValue  # strict: True / 1.0 / "3" are rejected rather than coerced


class Evidence(BaseModel):
    """One piece of evidence extracted from an open answer (AGENTS.md B9.2)."""

    question_id: str
    quote: str
    kind: str  # "dimension" | "interest"
    target: str  # D1..D6 or interest id
    direction: int = 1  # -1 / +1 (dimensions only)
    strength: float  # 0..1


class RoleScore(BaseModel):
    role: str
    trait_fit: float  # T
    interest_fit: float  # I
    feasibility: float  # F
    bonus: float  # B
    total: float  # S
    advice: list[str] = []


class ScoreResult(BaseModel):
    conditions: dict[str, str]
    trait_scores: dict[str, float]
    interest_scores: dict[str, float]
    gated: list[str]
    ranking: list[RoleScore]  # non-gated roles, best first
    margin: float  # S1 - S2
    gene_code: str
    single_response_style: bool = False

    @property
    def top(self) -> RoleScore:
        return self.ranking[0]


def clarify_id(qa: str, qb: str) -> str:
    a, b = sorted((qa, qb))
    return f"{CLARIFY_PREFIX}{a}|{b}"


def parse_clarify_id(qid: str) -> tuple[str, str] | None:
    if not qid.startswith(CLARIFY_PREFIX):
        return None
    a, _, b = qid[len(CLARIFY_PREFIX) :].partition("|")
    return (a, b) if a and b else None
