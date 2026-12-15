"""Coverage & consistency checks for the knowledge base (AGENTS.md B6.6)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .loader import KnowledgeBase
from .schema import DIMENSIONS, INTERESTS

REQUIRED_PAIRS: tuple[tuple[str, str], ...] = (
    ("ai_pm", "pm"),
    ("agent_dev", "ai_pm"),
    ("llm_algo", "industry_researcher"),
    ("phd", "research_assistant"),
    ("phd", "industry_researcher"),
    ("soe_tech", "bank_tech"),
    ("soe_tech", "civil_service"),
    ("backend", "qa_sre"),
    ("ai_infra", "systems"),
    ("quant_dev", "ai_infra"),
    ("data_dev", "rec_algo"),
    ("security", "systems"),
    ("frontend", "gamedev"),
    ("pm", "solution_arch"),
    ("research_assistant", "soe_tech"),
)
EXPECTED_ROLES = 22
EXPECTED_IPS = 23
MIN_POOL = 48
MAX_STATEMENT_CHARS = 40


def statement_len(s: str) -> int:
    """Count visible characters, ignoring whitespace."""
    return sum(1 for ch in s if not ch.isspace())


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    info: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def validate(kb: KnowledgeBase) -> Report:
    rep = Report()
    roles, qs, ips = kb.roles, kb.questions, kb.ips

    # --- counts
    if len(roles) != EXPECTED_ROLES:
        rep.errors.append(f"expected {EXPECTED_ROLES} roles, found {len(roles)}")
    if len(ips) != EXPECTED_IPS:
        rep.errors.append(f"expected {EXPECTED_IPS} IP characters, found {len(ips)}")
    pool = [q for q in qs.values() if not q.core]
    if len(pool) < MIN_POOL:
        rep.errors.append(f"pool has {len(pool)} questions, need >= {MIN_POOL}")
    prios = [r.tiebreak_priority for r in roles.values()]
    if len(set(prios)) != len(prios):
        rep.errors.append("tiebreak_priority values must be unique")

    # --- roles <-> IP
    for r in roles.values():
        ip = ips.get(r.ip)
        if ip is None:
            rep.errors.append(f"role {r.id}: IP {r.ip!r} not found")
        elif ip.role != r.id:
            rep.errors.append(f"role {r.id}: IP {r.ip} points to role {ip.role!r}")
        elif len(ip.skills) != 3:
            rep.errors.append(f"IP {ip.id}: needs exactly 3 skills")
    npcs = [ip for ip in ips.values() if ip.role is None]
    if len(npcs) != 1:
        rep.errors.append(f"expected exactly 1 NPC IP, found {len(npcs)}")

    # --- question checks
    for q in qs.values():
        if q.type != "condition" and statement_len(q.statement) > MAX_STATEMENT_CHARS:
            rep.errors.append(
                f"question {q.id}: statement has {statement_len(q.statement)} chars (> {MAX_STATEMENT_CHARS})"
            )
        for rid in q.discriminates:
            if rid not in roles:
                rep.errors.append(f"question {q.id}: discriminates unknown role {rid!r}")
    cond_ids = {q.condition_id for q in qs.values() if q.type == "condition"}
    for c in ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8"):
        if c not in cond_ids:
            rep.errors.append(f"missing condition question for {c}")
    if not any(q.type == "rank" and q.core for q in qs.values()):
        rep.errors.append("missing core rank (treasure chest) question")

    # --- dimension coverage
    core_cnt: dict[str, int] = defaultdict(int)
    core_rev: dict[str, int] = defaultdict(int)
    all_cnt: dict[str, int] = defaultdict(int)
    for q in qs.values():
        if q.type != "likert7":
            continue
        for d, w in q.loadings.items():
            if abs(w) < 0.5:  # only count items whose primary target is this dimension
                continue
            all_cnt[d] += 1
            if q.core:
                core_cnt[d] += 1
                core_rev[d] += int(q.reverse)
    rep.info.append("dimension coverage (core / core-reverse / all):")
    for d in DIMENSIONS:
        rep.info.append(f"  {d}: {core_cnt[d]} / {core_rev[d]} / {all_cnt[d]}")
        if core_cnt[d] < 3:
            rep.errors.append(f"{d}: only {core_cnt[d]} core items (need >= 3)")
        if core_rev[d] < 1:
            rep.errors.append(f"{d}: no reverse-keyed core item")
        if all_cnt[d] < 9:
            rep.errors.append(f"{d}: only {all_cnt[d]} items in total (need >= 9)")

    # --- interest coverage: every interest needs >= 1 confirmation item
    for k in INTERESTS:
        n = sum(1 for q in qs.values() if q.type == "likert7" and q.interest_loadings.get(k, 0) > 0)
        if n < 1:
            rep.errors.append(f"interest {k}: no confirmation item")

    # --- role pair discrimination
    rep.info.append("required role-pair discriminators:")
    for a, b in REQUIRED_PAIRS:
        n = sum(1 for q in qs.values() if a in q.discriminates and b in q.discriminates)
        rep.info.append(f"  {a} / {b}: {n}")
        if n < 2:
            rep.errors.append(f"pair {a}/{b}: only {n} discriminating items (need >= 2)")

    # --- every role reachable by at least one discriminator
    for rid in roles:
        if not any(rid in q.discriminates for q in qs.values()):
            rep.errors.append(f"role {rid}: never appears in any question's discriminates")

    rep.info.append(
        f"totals: roles={len(roles)} ips={len(ips)} questions={len(qs)} "
        f"(core={len(qs) - len(pool)}, pool={len(pool)})"
    )
    return rep
