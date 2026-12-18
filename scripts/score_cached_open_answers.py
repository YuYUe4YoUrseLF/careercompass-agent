"""Compare a private annotation file with cached parser predictions (no API calls)."""

import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from careercompass.evaluation.open_labels import validate_rows  # noqa: E402
from careercompass.kb.loader import default_kb  # noqa: E402
from scripts.open_labels import import_csv  # noqa: E402


def fingerprint(question_id: str, text: str) -> str:
    return sha256(f"{question_id}\0{text}".encode()).hexdigest()


def summarize(labeled: list[dict], predictions: list[dict]) -> dict:
    by_id: dict[str, dict] = {}
    for prediction in predictions:
        identifier = prediction["id"]
        prior = by_id.get(identifier)
        if prior is None or not prediction["failed"]:
            by_id[identifier] = prediction
    dimensions = {"matched": 0, "total": 0}
    interests = {"matched": 0, "total": 0}
    failed = 0
    failed_items = 0
    for row in labeled:
        identifier = row["id"]
        cached = by_id.get(identifier)
        if cached is None or cached["fingerprint"] != fingerprint(row["question_id"], row["text"]):
            raise ValueError(f"记录 {identifier} 缺少与当前题号和原文匹配的预测")
        if cached["failed"]:
            failed += 1
            failed_items += len(row["labels"]) + len(row["interests"])
            continue
        dimensions["total"] += len(row["labels"])
        dimensions["matched"] += sum(
            cached["dimensions"].get(key) == value for key, value in row["labels"].items()
        )
        interests["total"] += len(row["interests"])
        interests["matched"] += sum(item in cached["interests"] for item in row["interests"])
    total = dimensions["total"] + interests["total"]
    if not total:
        raise ValueError("没有可比较的标注项")
    matched = dimensions["matched"] + interests["matched"]
    return {
        "responses": len(labeled),
        "failed_responses": failed,
        "failed_items": failed_items,
        "dimensions": dimensions,
        "interests": interests,
        "matched": matched,
        "compared": total,
        "agreement": matched / total,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotations", type=Path, help="逐条标注的 CSV")
    parser.add_argument("predictions", type=Path, help="已缓存的模型预测 JSONL")
    parser.add_argument("--reference", choices=["draft", "human-reviewed"], required=True)
    args = parser.parse_args()
    try:
        labeled = import_csv(args.annotations)
        validate_rows(labeled, default_kb())
        if args.reference == "human-reviewed" and len(labeled) < 60:
            raise ValueError("正式评测至少需要 60 条人工复核记录")
        predictions = [
            json.loads(line) for line in args.predictions.read_text(encoding="utf-8").splitlines() if line
        ]
        result = summarize(labeled, predictions)
    except (ValueError, TypeError, KeyError, OSError) as error:
        parser.error(str(error))
    print(json.dumps({"reference": args.reference, **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
