"""Export consented standard sessions and summarize real-user matching and retest."""

import argparse
import csv
import json
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from careercompass import store  # noqa: E402
from careercompass.graph.state import SessionState  # noqa: E402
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


def read_session_map(path: Path) -> dict[tuple[str, str], str]:
    result = {}
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["participant_id", "round", "session_id"]:
            raise ValueError("会话补录表字段与模板不符")
        for number, row in enumerate(reader, 2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"会话补录表第 {number} 行列数不符")
            pid, round_id, sid = (row[name].strip() for name in reader.fieldnames)
            key = (pid, round_id)
            if not pid or round_id not in ("1", "2") or key in result or sid in seen:
                raise ValueError(f"会话补录表第 {number} 行参与者、轮次或会话无效或重复")
            if not re.fullmatch(r"[a-f0-9]{32}", sid):
                raise ValueError(f"会话补录表第 {number} 行需要结果页末尾的完整会话编号")
            result[key] = sid
            seen.add(sid)
    return result


def load_session(database: Path, sid: str) -> SessionState | None:
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        row = db.execute("SELECT state FROM sessions WHERE id = ?", (sid,)).fetchone()
    return SessionState.model_validate_json(row[0]) if row else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feedback", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--database", type=Path, help="生成答卷的测评实例所用 SQLite 文件")
    parser.add_argument("--session-map", type=Path, help="参与者编号、轮次及实际会话编号的补录表")
    args = parser.parse_args()
    database = args.database or store.db_path()
    if not database.is_file():
        parser.error("找不到测评实例的会话数据库")
    try:
        session_map = read_session_map(args.session_map) if args.session_map else {}
    except (OSError, ValueError) as error:
        parser.error(str(error))
    mapped_keys = set()
    unlinked = []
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
            key = (pid, round_id)
            if key in session_map:
                sid = session_map[key]
                mapped_keys.add(key)
            if not pid or round_id not in ("1", "2") or not sid or sid in seen or round_id in pairs[pid]:
                parser.error(f"第 {number} 行缺少或重复参与者、轮次或会话")
            if expected_name in ("", "不确定"):
                expected = None
            else:
                expected = by_name.get(expected_name, expected_name)
                if expected not in kb.roles:
                    parser.error(f"第 {number} 行的首选职业不在项目方向表中")
            seen.add(sid)
            if not re.fullmatch(r"[a-f0-9]{32}", sid):
                unlinked.append(number)
                continue
            try:
                session = load_session(database, sid)
            except (OSError, sqlite3.Error, ValueError):
                parser.error("会话数据库无法读取或格式不符")
            if session is None or not session.done or session.mode != "standard" or not session.answers:
                unlinked.append(number)
                continue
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
    if mapped_keys != set(session_map):
        parser.error("会话补录表包含回收表中不存在或未同意的参与者轮次")
    if unlinked:
        rows = "、".join(map(str, unlinked[:5]))
        parser.error(
            f"{len(unlinked)} 条同意答卷未匹配已完成的标准模式会话（首次出现于行 {rows}）。请核对原实例数据库和完整会话编号"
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
