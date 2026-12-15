"""Load and cache YAML knowledge: roles, questions, IP characters, config."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import ValidationError

from .expr import ExprError, compile_expr
from .schema import Config, IPCharacter, Question, Role

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


class KnowledgeError(ValueError):
    pass


def _load_yaml(path: Path) -> object:
    try:
        with path.open(encoding="utf-8") as f:
            return yaml.safe_load(f)
    except (OSError, yaml.YAMLError) as e:
        raise KnowledgeError(f"{path}: cannot read YAML: {e}") from e


def _parse(model: type, raw: object, where: str):
    try:
        return model.model_validate(raw)
    except ValidationError as e:
        raise KnowledgeError(f"{where}: {e}") from e


@dataclass(frozen=True)
class KnowledgeBase:
    roles: dict[str, Role]
    questions: dict[str, Question]
    ips: dict[str, IPCharacter]
    config: Config
    role_order: tuple[str, ...] = field(default=())

    def role_list(self) -> list[Role]:
        return [self.roles[r] for r in self.role_order]

    def questions_where(self, **kw: object) -> list[Question]:
        out = []
        for q in self.questions.values():
            if all(getattr(q, k) == v for k, v in kw.items()):
                out.append(q)
        return out


def load_config(path: Path | None = None) -> Config:
    p = path or ROOT / "config.yaml"
    raw = _load_yaml(p) if p.exists() else {}
    return _parse(Config, raw or {}, str(p))


def load_kb(data_dir: Path | None = None, config_path: Path | None = None) -> KnowledgeBase:
    d = data_dir or DATA
    roles: dict[str, Role] = {}
    for p in sorted((d / "roles").glob("*.yaml")):
        r = _parse(Role, _load_yaml(p), str(p))
        if r.id in roles:
            raise KnowledgeError(f"duplicate role id {r.id}")
        if p.stem != r.id:
            raise KnowledgeError(f"{p}: file name must equal role id {r.id}")
        for rule in [*r.gates, *r.feasibility, *r.bonus]:
            try:
                compile_expr(rule.if_)
            except ExprError as e:
                raise KnowledgeError(f"{p}: {e}") from e
        roles[r.id] = r
    questions: dict[str, Question] = {}
    for p in sorted((d / "questions").glob("*.yaml")):
        raw = _load_yaml(p) or []
        if not isinstance(raw, list):
            raise KnowledgeError(f"{p}: expected a list of questions")
        for i, item in enumerate(raw):
            q = _parse(Question, item, f"{p}[{i}]")
            if q.id in questions:
                raise KnowledgeError(f"duplicate question id {q.id}")
            questions[q.id] = q
    ips: dict[str, IPCharacter] = {}
    for p in sorted((d / "ip").glob("*.yaml")):
        ip = _parse(IPCharacter, _load_yaml(p), str(p))
        if p.stem != ip.id:
            raise KnowledgeError(f"{p}: file name must equal ip id {ip.id}")
        ips[ip.id] = ip
    order = tuple(sorted(roles, key=lambda k: roles[k].tiebreak_priority))
    return KnowledgeBase(roles, questions, ips, load_config(config_path), order)


@lru_cache(maxsize=1)
def default_kb() -> KnowledgeBase:
    return load_kb()
