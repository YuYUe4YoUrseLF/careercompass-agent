"""Report building blocks shared by the offline template and the LLM report prompt."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from careerquest.kb.loader import KnowledgeBase
from careerquest.kb.schema import DIMENSION_LABELS, DIMENSIONS, Role
from careerquest.scoring.traits import effective_likert
from careerquest.scoring.types import Answer

TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
_ENV = Environment(
    loader=FileSystemLoader(TEMPLATES),
    undefined=StrictUndefined,
    autoescape=False,
    trim_blocks=True,
    lstrip_blocks=True,
)
LIKERT_LABELS = {
    -3: "完全不像我",
    -2: "不像我",
    -1: "有点不像我",
    0: "说不清",
    1: "有点像我",
    2: "像我",
    3: "完全就是我",
}
DEGREE_LABELS = {"ug_low": "本科大一大二", "ug_high": "本科大三大四", "master": "硕士在读", "phd": "博士在读"}
DISCLAIMER = "结果仅供参考，不构成职业建议。"


def condition_labels(answers: list[Answer], kb: KnowledgeBase) -> dict[str, str]:
    out = {}
    for a in answers:
        q = kb.questions.get(a.question_id)
        if q is not None and q.type == "condition" and q.condition_id:
            opt = next((o for o in q.options if o.value == a.value), None)
            if opt:
                out[q.condition_id] = opt.label
    return out


def top_evidence(answers: list[Answer], kb: KnowledgeBase, role: Role, n: int = 3) -> list[str]:
    """Answered items that push the user towards this role's profile the most (human-readable)."""
    scored: list[tuple[float, str, str]] = []
    likert = effective_likert(answers)
    for qid, a in likert.items():
        q = kb.questions.get(qid)
        if q is None or q.type != "likert7" or a == 0:
            continue
        s = -1 if q.reverse else 1
        c = sum(s * a * w * role.trait_target[d] * role.trait_weight[d] for d, w in q.loadings.items())
        c += sum(m * (a + 3) / 6 * role.interest_weight.get(k, 0) for k, m in q.interest_loadings.items())
        if c > 0:
            scored.append((c, qid, f"你对「{q.statement}」的回答是「{LIKERT_LABELS[a]}」"))
    for ans in answers:
        q = kb.questions.get(ans.question_id)
        if q is None or q.type != "scenario":
            continue
        opt = next((o for o in q.options if o.value == ans.value), None)
        if opt is None:
            continue
        c = sum(3 * w * role.trait_target[d] * role.trait_weight[d] for d, w in opt.loadings.items())
        c += sum(3 * m * role.interest_weight.get(k, 0) for k, m in opt.interest_loadings.items())
        if c > 0:
            scored.append((c, ans.question_id, f"在「{q.statement}」中，你选择了「{opt.label}」"))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [t[2] for t in scored[:n]]


def weak_dimensions(u: dict[str, float], role: Role, n: int = 2) -> list[str]:
    gaps = sorted(DIMENSIONS, key=lambda d: (-role.trait_weight[d] * abs(u[d] - role.trait_target[d]), d))
    out = []
    for d in gaps[:n]:
        name, neg, pos = DIMENSION_LABELS[d]
        you = pos if u[d] >= 0 else neg
        need = pos if role.trait_target[d] >= 0 else neg
        if you == need:
            out.append(f"「{name}」：你和这个职业都偏向{need}，但程度上还有差距")
        else:
            out.append(f"「{name}」：你更偏向{you}，而这个职业更常需要{need}")
    return out


def degree_quest(c1: str | None) -> str:
    return {
        "ug_low": "你还有时间：先完成一两个完整的项目，打好专业基础。",
        "ug_high": "临近求职或升学：整理作品集与简历，优先争取一段相关实习或科研经历。",
        "master": "把研究或项目经历整理成可展示的成果，并对照目标岗位查漏补缺。",
        "phd": "把研究方向和代表性成果讲成一个清晰的故事，评估学术与产业两条路径。",
    }.get(c1 or "", "整理你的项目与经历，对照目标岗位查漏补缺。")


def offline_report(
    *,
    kb: KnowledgeBase,
    role: Role,
    answers: list[Answer],
    u: dict[str, float],
    gene_code: str,
    advice: list[str],
) -> str:
    ip = kb.ips[role.ip]
    cond = {a.question_id: a.value for a in answers}
    quests = [*role.knowledge.starter_quests, *advice, degree_quest(str(cond.get("c1", "")))]
    return (
        _ENV.get_template("report.md.j2")
        .render(
            role=role,
            ip=ip,
            gene_code=gene_code,
            evidence=top_evidence(answers, kb, role),
            weak=weak_dimensions(u, role),
            quests=list(dict.fromkeys(quests))[:5],
            disclaimer=DISCLAIMER,
        )
        .strip()
        + "\n"
    )
