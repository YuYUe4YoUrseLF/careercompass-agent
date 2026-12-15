"""Pydantic schemas for roles, questions, IP characters and config."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DIMENSIONS: tuple[str, ...] = ("D1", "D2", "D3", "D4", "D5", "D6")
INTERESTS: tuple[str, ...] = (
    "ai",
    "systems",
    "product_web",
    "data",
    "security",
    "game",
    "finance",
    "public",
    "research",
)
CONDITIONS: tuple[str, ...] = ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8")
MODES: tuple[str, ...] = ("quick", "standard", "deep")

# Letters for the gene code: (negative pole, positive pole)
POLE_LETTERS: dict[str, tuple[str, str]] = {
    "D1": ("S", "V"),
    "D2": ("R", "A"),
    "D3": ("M", "H"),
    "D4": ("B", "T"),
    "D5": ("D", "W"),
    "D6": ("O", "F"),
}

DIMENSION_LABELS: dict[str, tuple[str, str, str]] = {
    "D1": ("稳·闯", "稳定", "闯荡"),
    "D2": ("研·用", "研究", "应用"),
    "D3": ("机·人", "机器", "人"),
    "D4": ("底·顶", "底层", "顶层"),
    "D5": ("专·广", "专精", "广博"),
    "D6": ("序·变", "秩序", "变化"),
}

INTEREST_LABELS: dict[str, tuple[str, str]] = {  # (name, label in the field-ranking question)
    "ai": ("AI 与大模型", "人工智能与大模型"),
    "systems": ("系统与性能", "系统与基础设施"),
    "product_web": ("产品与用户体验", "产品、交互与前端"),
    "data": ("数据与商业分析", "数据与分析"),
    "security": ("安全与攻防", "网络安全"),
    "game": ("游戏与图形", "游戏"),
    "finance": ("金融与交易", "金融科技"),
    "public": ("公共事务与社会价值", "公共服务与政务"),
    "research": ("学术研究", "学术研究"),
}

TRACKS: dict[str, dict[str, str]] = {
    "A": {"name": "私企 AI 技术", "color": "#7C3AED"},
    "B": {"name": "私企工程技术", "color": "#2563EB"},
    "C": {"name": "私企专项技术", "color": "#0D9488"},
    "D": {"name": "私企产品与方案", "color": "#EA580C"},
    "E": {"name": "体制内", "color": "#DC2626"},
    "F": {"name": "学术科研", "color": "#3730A3"},
}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


def _check_dims(v: dict[str, float]) -> dict[str, float]:
    for k in v:
        if k not in DIMENSIONS:
            raise ValueError(f"unknown dimension {k!r}")
    return v


def _check_interests(v: dict[str, float]) -> dict[str, float]:
    for k in v:
        if k not in INTERESTS:
            raise ValueError(f"unknown interest {k!r}")
    return v


# --------------------------------------------------------------------------- roles


class Rule(_Strict):
    if_: str = Field(alias="if")
    factor: float = Field(gt=0, le=1)
    advice: str = ""


class Bonus(_Strict):
    if_: str = Field(alias="if")
    value: float = Field(gt=0, le=0.05)


class Gate(_Strict):
    if_: str = Field(alias="if")
    reason: str = ""


class Knowledge(_Strict):
    summary: str
    daily_work: list[str]
    core_skills: list[str]
    growth_path: list[str]
    thresholds: list[str] = []
    starter_quests: list[str]
    updated_at: str
    sources: list[str] = []


class Role(_Strict):
    id: str
    name: str
    track: Literal["A", "B", "C", "D", "E", "F"]
    track_name: str
    subfields: str
    portrait: str
    ip: str
    trait_target: dict[str, float]
    trait_weight: dict[str, float]
    interest_weight: dict[str, float]
    gates: list[Gate] = []
    feasibility: list[Rule] = []
    bonus: list[Bonus] = []
    tiebreak_priority: int
    knowledge: Knowledge

    _v_t = field_validator("trait_target", "trait_weight")(_check_dims)
    _v_i = field_validator("interest_weight")(_check_interests)

    @model_validator(mode="after")
    def _complete(self) -> Role:
        if set(self.trait_target) != set(DIMENSIONS) or set(self.trait_weight) != set(DIMENSIONS):
            raise ValueError("trait_target and trait_weight must define all six dimensions")
        for d, t in self.trait_target.items():
            if not -1 <= t <= 1:
                raise ValueError(f"trait_target[{d}]={t} out of [-1, 1]")
        if not self.interest_weight or any(w <= 0 for w in self.interest_weight.values()):
            raise ValueError("interest_weight must be non-empty with positive weights")
        if TRACKS[self.track]["name"] != self.track_name:
            raise ValueError(f"track_name {self.track_name!r} does not match track {self.track}")
        return self


# --------------------------------------------------------------------------- questions

QuestionType = Literal["condition", "likert7", "scenario", "rank", "open"]


class Option(_Strict):
    value: str
    label: str
    loadings: dict[str, float] = {}
    interest_loadings: dict[str, float] = {}
    score: int | None = None  # for C8: contributes as a likert answer

    _v_l = field_validator("loadings")(_check_dims)
    _v_i = field_validator("interest_loadings")(_check_interests)


class Question(_Strict):
    id: str
    chapter: Literal["prologue", "guild", "library", "tavern", "forge", "fate", "trial", "followup"]
    type: QuestionType
    flavor: str
    statement: str
    loadings: dict[str, float] = {}
    interest_loadings: dict[str, float] = {}
    reverse: bool = False
    options: list[Option] = []
    condition_id: str | None = None
    discriminates: list[str] = []
    core: bool = False
    modes: list[Literal["quick", "standard", "deep"]] = ["standard", "deep"]
    author: Literal["spec", "agent", "human"] = "spec"

    _v_l = field_validator("loadings")(_check_dims)
    _v_i = field_validator("interest_loadings")(_check_interests)

    @model_validator(mode="after")
    def _shape(self) -> Question:
        t = self.type
        if t == "condition":
            if self.condition_id not in CONDITIONS or not self.options:
                raise ValueError(f"{self.id}: condition question needs condition_id and options")
        elif t == "likert7":
            if not self.loadings and not self.interest_loadings:
                raise ValueError(f"{self.id}: likert7 needs loadings or interest_loadings")
            if self.options:
                raise ValueError(f"{self.id}: likert7 must not define options")
        elif t == "scenario":
            if len(self.options) < 2:
                raise ValueError(f"{self.id}: scenario needs >= 2 options")
            if any(not o.loadings and not o.interest_loadings for o in self.options):
                raise ValueError(f"{self.id}: every scenario option needs loadings")
        elif t == "rank":
            if {o.value for o in self.options} != set(INTERESTS):
                raise ValueError(f"{self.id}: rank options must be exactly the nine interests")
        elif t == "open" and self.options:
            raise ValueError(f"{self.id}: open question must not define options")
        values = [o.value for o in self.options]
        if len(values) != len(set(values)):
            raise ValueError(f"{self.id}: duplicate option values")
        return self


# --------------------------------------------------------------------------- IP


class IPCharacter(_Strict):
    id: str
    role: str | None  # None for the NPC
    name: str
    subject: str
    pose: str
    prop: str
    main_color: str
    accent_color: str
    catchphrase: str
    skills: list[str]
    persona: str
    track_color: str
    glyph: str = Field(min_length=1, max_length=1)  # one character used by placeholder art
    abilities: list[str] = []  # real-world ability behind each skill, same order as ``skills``

    @model_validator(mode="after")
    def _abilities(self) -> IPCharacter:
        if len(self.abilities) != len(self.skills):
            raise ValueError(f"IP {self.id}: abilities must pair one-to-one with skills")
        return self

    @field_validator("main_color", "accent_color", "track_color")
    @classmethod
    def _hex(cls, v: str) -> str:
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", v):
            raise ValueError(f"not a #RRGGBB color: {v}")
        return v

    def image_prompt(self) -> str:
        """B10.3 template with the B10.2 proportions added (see DECISIONS.md, 2026-12-15).

        ``with {PROP} as its signature prop`` instead of ``holding {PROP}`` because several poses already hold
        something; colour names follow the hex codes because most image models ignore bare hex values.
        """
        return (
            f"A refined, minimal 3D character figure of {self.subject}, {self.pose}, "
            f"with {self.prop} as its signature prop, "
            "about 2.5 heads tall, large calm eyes, friendly confident expression, "
            f"main color {color_name(self.main_color)} ({self.main_color}), "
            f"accent color {color_name(self.accent_color)} ({self.accent_color}), "
            "smooth matte material like soft clay or frosted resin, simplified forms, restrained muted palette, "
            "soft diffused studio lighting from top-left, gentle rim light, premium product-photo look, "
            "3/4 front view, eye-level camera, 50mm lens, full body, centered, "
            "figure fills 70% of frame height, "
            "plain solid light gray background #F5F5F7, no ground plane, no cast shadow, square 1:1, "
            "high detail, clean silhouette, original character design, no text, no logo, no watermark"
        )


_COLOR_NAMES = {
    "black": (17, 24, 39),
    "charcoal gray": (55, 65, 81),
    "slate gray": (100, 116, 139),
    "silver gray": (203, 213, 225),
    "off-white": (248, 250, 252),
    "cream": (255, 247, 237),
    "red": (220, 38, 38),
    "crimson": (190, 18, 60),
    "coral": (228, 87, 46),
    "orange": (234, 88, 12),
    "tangerine": (251, 146, 60),
    "amber": (217, 119, 6),
    "golden yellow": (250, 204, 21),
    "pale yellow": (253, 230, 138),
    "brown": (120, 53, 15),
    "olive green": (101, 163, 13),
    "green": (22, 163, 74),
    "mint": (134, 239, 172),
    "teal": (13, 148, 136),
    "cyan": (34, 211, 238),
    "sky blue": (56, 189, 248),
    "blue": (37, 99, 235),
    "navy": (30, 58, 138),
    "indigo": (55, 48, 163),
    "purple": (124, 58, 237),
    "lavender": (196, 181, 253),
    "magenta": (192, 38, 211),
    "pink": (236, 72, 153),
    "light pink": (251, 207, 232),
    "dark green": (6, 95, 70),
    "light blue": (147, 197, 253),
    "light cyan": (165, 243, 252),
    "peach": (253, 186, 116),
    "lime green": (132, 204, 22),
    "deep indigo": (49, 46, 129),
}


def color_name(hex_color: str) -> str:
    """Nearest plain colour name for a #RRGGBB value (for image prompts)."""
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    return min(
        _COLOR_NAMES, key=lambda n: sum((a - c) ** 2 for a, c in zip(_COLOR_NAMES[n], (r, g, b), strict=True))
    )


# --------------------------------------------------------------------------- config


class ScoringConfig(_Strict):
    alpha: float = Field(0.6, ge=0, le=1)
    beta: float = Field(0.6, ge=0, le=1)
    epsilon: float = Field(0.03, ge=0, le=0.5)
    max_followups: dict[Literal["quick", "standard", "deep"], int] = {"quick": 3, "standard": 6, "deep": 6}
    max_clarifications: int = Field(2, ge=0, le=10)
    open_delta_cap: float = Field(0.15, ge=0, le=0.5)
    rank_weights: list[float] = Field([1.0, 0.7, 0.4], min_length=1, max_length=9)
    feasibility_floor: float = Field(0.6, ge=0, le=1)
    bonus_cap: float = Field(0.05, ge=0, le=0.2)
    discriminates_boost: float = Field(1.2, ge=1, le=3)


class LLMConfig(_Strict):
    enabled_if_key: bool = True
    temperature: dict[str, float] = {"narrator": 0.8, "parser": 0.0, "report": 0.7}
    max_tokens: dict[str, int] = {"narrator": 600, "parser": 500, "report": 1600}
    max_retries: int = 2
    timeout_s: float = 30


class BudgetConfig(_Strict):
    per_session_usd: float = Field(0.05, ge=0)
    daily_usd: float = Field(3.0, ge=0)
    rate_limit_per_ip_per_hour: int = Field(10, ge=1)


class Config(_Strict):
    scoring: ScoringConfig = ScoringConfig()
    llm: LLMConfig = LLMConfig()
    budget: BudgetConfig = BudgetConfig()
