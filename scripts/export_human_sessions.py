"""Export consented standard sessions and summarize real-user matching and retest."""

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from careercompass import store  # noqa: E402
from careercompass.kb.loader import default_kb  # noqa: E402

FIELDS = (
    "participant_id",
    "round",
    "consent",
    "expected_role",
    "session_id",
    "recommendation_accepted",
    "satisfaction_1to5",
    "feedback",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feedback", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    kb = default_kb()
    by_name = {r.name: r.id for r in kb.roles.values()}
    records = []
    pairs = defaultdict(dict)
    seen = set()
    matched = defaultdict(int)
    with args.feedback.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != list(FIELDS):
            parser.error("回收表字段与模板不符")
        for number, row in enumerate(reader, 2):
            if None in row or any(v is None for v in row.values()):
                parser.error(f"第 {number} 行列数与模板不符")
            if row["consent"].strip() != "是":
                continue
            pid, round_id, expected_name, sid = (
                row[name].strip() for name in ("participant_id", "round", "expected_role", "session_id")
            )
            if not pid or round_id not in ("1", "2") or not sid or sid in seen or round_id in pairs[pid]:
                parser.error(f"第 {number} 行缺少或重复参与者、轮次或会话")
            if expected_name in ("", "不确定"):
                expected = None
            else:
                expected = by_name.get(expected_name, expected_name)
                if expected not in kb.roles:
                    parser.error(f"第 {number} 行的首选职业不在项目方向表中")
            session = store.load(sid)
            if session is None or not session.done or session.mode != "standard" or not session.answers:
                parser.error(f"第 {number} 行需要本机已完成的标准模式会话")
            accepted = row["recommendation_accepted"].strip()
            rating = row["satisfaction_1to5"].strip()
            if accepted not in ("", "是", "否") or rating not in ("", "1", "2", "3", "4", "5"):
                parser.error(f"第 {number} 行反馈值无效")
            winner = session.result_role
            ranking = [winner, *(r for r, _ in session.ranking if r != winner)][:3]
            if round_id == "1" and expected:
                matched["n"] += 1
                matched["top1"] += expected == winner
                matched["top3"] += expected in ranking
                matched["expected_gated"] += expected in session.gated_roles
            pairs[pid][round_id] = winner
            seen.add(sid)
            records.append(
                dict(
                    participant_id=pid,
                    round=int(round_id),
                    expected_role=expected,
                    answers=[a.model_dump(mode="json") for a in session.answers],
                    top3=ranking,
                    recommendation_accepted=accepted or None,
                    satisfaction=int(rating) if rating else None,
                    feedback=row["feedback"].strip(),
                )
            )
    if not records:
        parser.error("没有已同意且可分析的答卷")
    two_rounds = [r for r in pairs.values() if set(r) == {"1", "2"}]
    with args.output.open("x", encoding="utf-8") as out:
        for record in records:
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(
        json.dumps(
            dict(
                responses=len(records),
                participants=len(pairs),
                first_round_known_target=dict(matched),
                retest_pairs=len(two_rounds),
                retest_top1_equal=sum(r["1"] == r["2"] for r in two_rounds),
            ),
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
