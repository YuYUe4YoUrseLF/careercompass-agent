"""Coverage & consistency checks for the knowledge base (AGENTS.md B6.6)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .expr import referenced_values
from .loader import KnowledgeBase
from .schema import DIMENSIONS, INTERESTS, TRACKS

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
MIN_PAIR_POWER = 0.3  # a tagged item only counts for a pair if its B7.5 power reaches this
NPC_COLOR = "#FB923C"
C8_SCORES = {"regular": -2, "some": 0, "intense": 2}


def _direction(q, d: str) -> int:
    """+1 if agreeing pushes towards the positive pole of d, -1 otherwise."""
    w = q.loadings.get(d, 0.0)
    return (1 if w > 0 else -1) * (-1 if q.reverse else 1)


def _primary(q) -> str | None:
    if q.type != "likert7" or not q.loadings:
        return None
    d, w = max(q.loadings.items(), key=lambda kv: abs(kv[1]))
    return d if abs(w) >= 0.5 else None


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
    pool_dir: dict[str, list[int]] = defaultdict(list)
    for q in qs.values():
        d = _primary(q)
        if d is None:
            continue
        all_cnt[d] += 1
        if q.core:
            core_cnt[d] += 1
            core_rev[d] += int(_direction(q, d) < 0)
        else:
            pool_dir[d].append(_direction(q, d))
    rep.info.append("dimension coverage (core / core-reverse / all):")
    for d in DIMENSIONS:
        rep.info.append(f"  {d}: {core_cnt[d]} / {core_rev[d]} / {all_cnt[d]}")
        if core_cnt[d] < 3:
            rep.errors.append(f"{d}: only {core_cnt[d]} core items (need >= 3)")
        if core_rev[d] < 1:
            rep.errors.append(f"{d}: no reverse-keyed core item")
        if all_cnt[d] < 9:
            rep.errors.append(f"{d}: only {all_cnt[d]} items in total (need >= 9)")
        if len(pool_dir[d]) < 6 or pool_dir[d].count(1) != pool_dir[d].count(-1):
            rep.errors.append(
                f"{d}: pool needs >= 6 likert items split evenly between poles, got {pool_dir[d]}"
            )
    n_scen = sum(1 for q in qs.values() if not q.core and q.type == "scenario")
    if n_scen < 3:
        rep.errors.append(f"pool has {n_scen} scenario items (need >= 3)")

    # --- interest coverage: every interest needs >= 1 confirmation item
    for k in INTERESTS:
        n = sum(1 for q in qs.values() if q.type == "likert7" and q.interest_loadings.get(k, 0) > 0)
        if n < 1:
            rep.errors.append(f"interest {k}: no confirmation item")

    # --- condition option values referenced by rules must exist
    valid: dict[str, set[str]] = {
        q.condition_id: {o.value for o in q.options}
        for q in qs.values()
        if q.type == "condition" and q.condition_id
    }
    for r in roles.values():
        for rule in [*r.gates, *r.feasibility, *r.bonus]:
            for var, lit in referenced_values(rule.if_):
                if lit not in valid.get(var, set()):
                    rep.errors.append(f"role {r.id}: rule {rule.if_!r} uses unknown value {lit!r} for {var}")
        if sum(b.value for b in r.bonus) > kb.config.scoring.bonus_cap + 1e-9:
            rep.errors.append(f"role {r.id}: bonuses sum above bonus_cap")
    c8 = next((q for q in qs.values() if q.type == "condition" and q.condition_id == "C8"), None)
    if c8 is not None:
        if {o.value: o.score for o in c8.options} != C8_SCORES or c8.loadings != {"D1": 0.8}:
            rep.errors.append("C8 must score regular -2 / some 0 / intense +2 with loadings {D1: 0.8}")

    # --- interest confirmation items must be positively keyed
    for q in qs.values():
        if q.interest_loadings and q.type == "likert7":
            if q.reverse or any(m <= 0 for m in q.interest_loadings.values()):
                rep.errors.append(
                    f"question {q.id}: interest items must not be reverse-keyed or negatively loaded"
                )

    # --- every combination of condition answers leaves at least 2 eligible roles
    import itertools

    from .expr import evaluate

    cond_vars = sorted({v for r in roles.values() for g in r.gates for v, _ in referenced_values(g.if_)})
    if cond_vars and all(v in valid for v in cond_vars):
        for combo in itertools.product(*(sorted(valid[v]) for v in cond_vars)):
            env = dict(zip(cond_vars, combo, strict=True))
            alive = [r.id for r in roles.values() if not any(evaluate(g.if_, env) for g in r.gates)]
            if len(alive) < 2:
                rep.errors.append(f"conditions {env} leave fewer than 2 eligible roles")
                break

    # --- IP track colors
    for ip in ips.values():
        want = (
            NPC_COLOR
            if ip.role is None
            else TRACKS[roles[ip.role].track]["color"]
            if ip.role in roles
            else None
        )
        if want and ip.track_color.upper() != want.upper():
            rep.errors.append(f"IP {ip.id}: track_color {ip.track_color} should be {want}")

    # --- role pair discrimination: tagged AND actually discriminating (B7.5 power)
    from careercompass.scoring.adaptive import _pair_power  # local import avoids a cycle

    rep.info.append(f"required role-pair discriminators (tagged / tagged with power >= {MIN_PAIR_POWER}):")
    for a, b in REQUIRED_PAIRS:
        if a not in roles or b not in roles:
            rep.errors.append(f"pair {a}/{b}: unknown role")
            continue
        tagged = [q for q in qs.values() if not q.core and a in q.discriminates and b in q.discriminates]
        eff = [
            q
            for q in tagged
            if _pair_power(q.model_copy(update={"discriminates": []}), a, b, kb) >= MIN_PAIR_POWER
        ]
        rep.info.append(f"  {a} / {b}: {len(tagged)} / {len(eff)}")
        if len(eff) < 2:
            rep.errors.append(
                f"pair {a}/{b}: only {len(eff)} effective discriminating pool items (need >= 2)"
            )

    # --- every role reachable by at least one discriminator
    for rid in roles:
        if not any(rid in q.discriminates for q in qs.values()):
            rep.errors.append(f"role {rid}: never appears in any question's discriminates")

    rep.info.append(
        f"totals: roles={len(roles)} ips={len(ips)} questions={len(qs)} "
        f"(core={len(qs) - len(pool)}, pool={len(pool)})"
    )
    return rep
