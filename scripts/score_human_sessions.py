"""Validate and score a private, de-identified export of standard-mode human sessions."""

import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from careercompass.graph.session import Runtime, new_session, submit  # noqa: E402
from careercompass.kb.loader import default_kb  # noqa: E402

REQUIRED = {"participant_id", "round", "expected_role", "answers", "top3"}
ALLOWED = REQUIRED | {"recommendation_accepted", "satisfaction", "feedback", "schema_version", "is_mock"}


def load_records(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8-sig") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                raise ValueError(f"第 {line_number} 行 JSON 格式不符") from None
            if not isinstance(row, dict):
                raise ValueError(f"第 {line_number} 行不是答卷对象")
            rows.append(row)
    if not rows:
        raise ValueError("导出文件没有答卷")
    mock = sum(
        row.get("is_mock") is True or "mock" in str(row.get("schema_version", "")).lower() for row in rows
    )
    if mock:
        raise ValueError(f"文件含 {mock}/{len(rows)} 条模拟记录，不能进入真人计分")
    return rows


def score_records(rows: list[dict], feedback_path: Path) -> dict:
    kb = default_kb()
    runtime = Runtime(kb=kb)
    by_name = {role.name: role.id for role in kb.roles.values()}
    with feedback_path.open(encoding="utf-8-sig", newline="") as handle:
        consent = {}
        for row in csv.DictReader(handle):
            if row["consent"].strip() != "是":
                continue
            target = row["expected_role"].strip()
            key = (row["participant_id"].strip(), int(row["round"]))
            if not key[0] or key[1] not in (1, 2) or key in consent:
                raise ValueError("反馈表中有无效或重复的参加轮次")
            expected = None if target in ("", "不确定") else by_name.get(target, target)
            if expected is not None and expected not in kb.roles:
                raise ValueError("反馈表中有未知的首选职业")
            consent[key] = expected
    if not consent:
        raise ValueError("反馈表没有已同意的参与者")

    matched = eligible = top1 = top3 = target_gated = 0
    seen = set()
    pairs = defaultdict(dict)
    for number, row in enumerate(rows, 1):
        if not REQUIRED <= row.keys() <= ALLOWED:
            raise ValueError(f"第 {number} 条不是项目导出的去标识化答卷格式")
        pid, round_id = row["participant_id"], row["round"]
        if not isinstance(pid, str) or type(round_id) is not int or round_id not in (1, 2):
            raise ValueError(f"第 {number} 条参与者或轮次无效")
        key = (pid, round_id)
        if key in seen or key not in consent:
            raise ValueError(f"第 {number} 条轮次重复或不存在于同意回收名单")
        if row["expected_role"] != consent[key]:
            raise ValueError(f"第 {number} 条首选职业与反馈表不一致")
        answers = row["answers"]
        if not isinstance(answers, list) or not answers:
            raise ValueError(f"第 {number} 条没有完整答题记录")
        session = new_session("standard", runtime, session_id="replay")
        for answer in answers:
            if not isinstance(answer, dict) or set(answer) != {"question_id", "value"}:
                raise ValueError(f"第 {number} 条答题字段不符")
            try:
                session = submit(session, answer["question_id"], answer["value"], runtime)
            except (ValueError, TypeError) as error:
                # The graph exception may contain private answer text.
                raise ValueError(f"第 {number} 条答题无法按当前题库重放") from error
        winner = session.result_role
        if not session.done or winner is None:
            raise ValueError(f"第 {number} 条未完成标准模式测评")
        replay_top3 = [winner, *(role for role, _ in session.ranking if role != winner)][:3]
        if row["top3"] != replay_top3:
            raise ValueError(f"第 {number} 条原始排名和重放不符，请核对原实例版本")
        seen.add(key)
        matched += 1
        pairs[pid][round_id] = winner
        expected = consent[key]
        if round_id == 1 and expected is not None:
            eligible += 1
            top1 += expected == winner
            top3 += expected in replay_top3
            target_gated += expected in session.gated_roles
    if seen != set(consent):
        raise ValueError(f"导出缺少 {len(set(consent) - seen)} 条同意答卷")
    paired = [rounds for rounds in pairs.values() if set(rounds) == {1, 2}]
    return {
        "validated_sessions": matched,
        "participants": len(pairs),
        "first_round_known_target": {"n": eligible, "top1": top1, "top3": top3, "target_gated": target_gated},
        "retest_pairs": len(paired),
        "retest_top1_equal": sum(rounds[1] == rounds[2] for rounds in paired),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sessions", type=Path)
    parser.add_argument("feedback", type=Path)
    args = parser.parse_args()
    os.environ["CAREERCOMPASS_TRACE"] = "0"
    try:
        result = score_records(load_records(args.sessions), args.feedback)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
