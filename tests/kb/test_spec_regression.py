"""Full regression against the tables in AGENTS.md (B5.1, B5.2, B6.4, B10.4).

Deliberate deviations made during calibration are listed in OVERRIDES and must also be
recorded in DECISIONS.md -- the test checks both.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from careercompass.kb.expr import evaluate
from careercompass.kb.loader import ROOT, default_kb

SPEC = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
DECISIONS = (ROOT / "DECISIONS.md").read_text(encoding="utf-8")
KB = default_kb()

# role -> {dim: value actually used}; each one is explained in DECISIONS.md
OVERRIDES: dict[str, dict[str, float]] = {
    "research_assistant": {"D1": -0.6, "D2": -0.6},
    "systems": {"D3": -0.6, "D4": -0.8, "D5": -0.6},
    "llm_algo": {"D1": 0.4, "D3": -0.6, "D4": -0.3},
    "industry_researcher": {"D1": 0.1, "D2": -0.7, "D3": -0.2, "D4": 0.0},
    "security": {"D1": 0.4, "D3": -0.7, "D5": -0.7},
}
INTEREST_OVERRIDES: dict[str, dict[str, float]] = {
    "gamedev": {"game": 1.0, "product_web": 0.6},
    "security": {"security": 1.0, "systems": 0.7},
}


def _section(title: str, nxt: str) -> str:
    start = SPEC.index(title)
    return SPEC[start : SPEC.index(nxt, start)]


def _rows(block: str) -> list[list[str]]:
    rows = []
    for line in block.splitlines():
        if line.startswith("| `"):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows


def _num(s: str) -> float:
    return float(s.replace("−", "-"))


B51 = {r[0].strip("`"): r for r in _rows(_section("### B5.1", "### B5.2"))}
B52 = {r[0].strip("`"): r for r in _rows(_section("### B5.2", "### B5.3"))}


def test_tables_parsed():
    assert len(B51) == 22 and len(B52) == 22


@pytest.mark.parametrize("rid", sorted(B51))
def test_b51_targets_and_key_dims(rid):
    row = B51[rid]
    spec = {f"D{i}": _num(row[i]) for i in range(1, 7)}
    spec.update(OVERRIDES.get(rid, {}))
    role = KB.roles[rid]
    assert role.trait_target == pytest.approx(spec)
    keys = {k.strip() for k in row[7].split(",")}
    assert {d for d, w in role.trait_weight.items() if w == 1.4} == keys
    assert all(w == 1.0 for d, w in role.trait_weight.items() if d not in keys)


@pytest.mark.parametrize("rid", sorted(set(OVERRIDES) | set(INTEREST_OVERRIDES)))
def test_overrides_are_documented(rid):
    assert f"`{rid}`" in DECISIONS, f"override for {rid} missing from DECISIONS.md"


@pytest.mark.parametrize("rid", sorted(B52))
def test_b52_interests_and_priority(rid):
    row = B52[rid]
    weights = {k: float(v) for k, v in re.findall(r"(\w+) ([\d.]+)", row[1])}
    assert KB.roles[rid].interest_weight == INTEREST_OVERRIDES.get(rid, weights)
    assert KB.roles[rid].tiebreak_priority == int(row[4])


ALL_C = {
    "C1": ["ug_low", "ug_high", "master", "phd"],
    "C2": ["none", "project", "paper", "top_paper"],
    "C3": ["none", "personal", "intern1", "intern2"],
    "C4": ["weak", "ok", "solid", "contest"],
    "C5": ["preparing", "serious", "maybe", "never"],
    "C6": ["decided", "hesitant", "lean_no", "never", "in_phd"],
}


def _spec_gate(rid: str, c: dict[str, str]) -> bool:
    return {
        "civil_service": c["C5"] == "never",
        "phd": c["C6"] in ("never", "in_phd") or c["C1"] == "phd",
        "research_assistant": c["C1"] == "phd",
        "faculty_postdoc": c["C1"] != "phd",
    }.get(rid, False)


def test_gates_equivalent_on_all_condition_combinations():
    import itertools

    keys = list(ALL_C)
    for combo in itertools.product(*ALL_C.values()):
        c = dict(zip(keys, combo, strict=True))
        for rid, role in KB.roles.items():
            got = any(evaluate(g.if_, c) for g in role.gates)
            assert got == _spec_gate(rid, c), (rid, c)


def test_core_statements_verbatim():
    block = _section("### B6.4", "### B6.5")
    for qid, q in KB.questions.items():
        if not q.core or q.type == "condition":
            continue
        assert q.statement in block, f"{qid} statement not verbatim in B6.4"
        if q.author == "spec":
            assert q.flavor in block, f"{qid} flavor not verbatim in B6.4"
        for o in q.options:
            if q.type == "scenario":
                assert o.label in block, f"{qid} option {o.label}"


def test_condition_option_labels_match_b43():
    block = _section("### B4.3", "## B5.")
    for q in KB.questions.values():
        if q.type == "condition":
            for o in q.options:
                assert f"`{o.value}` {o.label}" in block, (q.id, o.value, o.label)


# props reworded so they read as noun phrases after "with ... as its signature prop" (DECISIONS.md 2026-12-15)
PROP_OVERRIDES = {
    "shell": "a shell shaped like a multi-layer server tower with tiny lights",
    "exploit": "spines shaped like tiny keys and a padlock",
}


def test_ip_table_matches_b104():
    block = _section("### B10.4", "### B10.5")
    rows = {r[0].strip("`"): r for r in _rows(block)}
    assert set(rows) == set(KB.ips)
    for iid, ip in KB.ips.items():
        r = rows[iid]
        assert r[2] == ip.name and r[3] == ip.subject and r[4] == ip.pose
        assert ip.prop == PROP_OVERRIDES.get(iid, r[5])
        assert r[6] == f"{ip.main_color} / {ip.accent_color}"
        assert r[7] == f"「{ip.catchphrase}」"
        assert r[8] == (" / ".join(ip.skills) if ip.skills else "—")


def test_prop_overrides_are_documented():
    decisions = (ROOT / "DECISIONS.md").read_text(encoding="utf-8")
    assert all(p in decisions for p in PROP_OVERRIDES.values())


def test_role_sources_match_documented_evidence():
    evidence = (ROOT / "docs" / "career-sources.md").read_text(encoding="utf-8")
    urls = dict(re.findall(r"^\| ([a-z_]+) \| \[.*?\]\((https://[^) ]+)\) \|", evidence, re.M))
    assert set(urls) == set(KB.roles)
    for role in KB.roles.values():
        assert role.knowledge.sources == [urls[role.id]]


def test_no_unspecified_thresholds():
    with_spec = {
        "llm_algo",
        "industry_researcher",
        "quant_dev",
        "civil_service",
        "soe_tech",
        "bank_tech",
        "phd",
        "faculty_postdoc",
        "research_assistant",
    }
    for rid, r in KB.roles.items():
        assert bool(r.knowledge.thresholds) == (rid in with_spec), rid


def test_repo_files_exist():
    for f in ("PROGRESS.md", "DECISIONS.md", "config.yaml", ".env.example"):
        assert Path(ROOT / f).exists(), f
