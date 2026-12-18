"""Read and validate human annotation datasets before using them in evaluation."""

import json
from pathlib import Path

from careercompass.kb.loader import KnowledgeBase
from careercompass.kb.schema import DIMENSIONS, INTERESTS

FIELDS = {"id", "question_id", "text", "labels", "interests"}


def validate_rows(rows: list[dict], kb: KnowledgeBase) -> None:
    open_ids = {q.id for q in kb.questions.values() if q.type == "open"}
    ids: set[str] = set()
    answers: set[tuple[str, str]] = set()
    for number, row in enumerate(rows, 1):
        if not isinstance(row, dict) or set(row) != FIELDS:
            raise ValueError(f"记录 {number}：字段必须是 {', '.join(sorted(FIELDS))}")
        if any(not isinstance(row[k], str) or not row[k].strip() for k in ("id", "question_id", "text")):
            raise ValueError(f"记录 {number}：ID、题号和回答必须是非空字符串")
        identifier, question = row["id"].strip(), row["question_id"]
        if question not in open_ids:
            raise ValueError(f"记录 {number}：未知开放题题号")
        answer = question, " ".join(row["text"].split()).casefold()
        if identifier in ids or answer in answers:
            raise ValueError(f"记录 {number}：ID 或同题回答重复")
        ids.add(identifier)
        answers.add(answer)
        labels = row["labels"]
        if not isinstance(labels, dict) or any(
            k not in DIMENSIONS or type(v) is not int or v not in (-1, 1) for k, v in labels.items()
        ):
            raise ValueError(f"记录 {number}：维度必须为 D1–D6，方向必须是整数 -1 或 1")
        interests = row["interests"]
        if (
            not isinstance(interests, list)
            or any(i not in INTERESTS for i in interests)
            or len(set(interests)) != len(interests)
        ):
            raise ValueError(f"记录 {number}：兴趣领域非法或重复")


def read_labels(path: Path, kb: KnowledgeBase) -> list[dict]:
    rows = []
    if path.is_file():
        for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    raise ValueError(f"第 {number} 行：JSON 格式错误") from None
    validate_rows(rows, kb)
    return rows
