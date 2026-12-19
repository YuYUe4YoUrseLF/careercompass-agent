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
    outcomes = {
        f"D{i}": {"annotated": 0, "matched": 0, "omitted": 0, "wrong_direction": 0, "predicted_on_blank": 0}
        for i in range(1, 7)
    }
    for row in labeled:
        identifier = row["id"]
        cached = by_id.get(identifier)
        if cached is None or cached["fingerprint"] != fingerprint(row["question_id"], row["text"]):
            raise ValueError(f"记录 {identifier} 缺少与当前题号和原文匹配的预测")
        if cached["failed"]:
            failed += 1
            failed_items += len(row["labels"]) + len(row["interests"])
            continue
        for key, counts in outcomes.items():
            expected = row["labels"].get(key)
            actual = cached["dimensions"].get(key)
            if expected is None:
                counts["predicted_on_blank"] += actual is not None
                continue
            counts["annotated"] += 1
            counts["matched"] += expected == actual
            counts["omitted"] += actual is None
            counts["wrong_direction"] += actual is not None and actual != expected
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
        "all_annotated_items_agreement": matched / (total + failed_items),
        "dimension_diagnostics": outcomes,
    }


def fill_missing_d4(baseline: list[dict], supplemental: list[dict]) -> list[dict]:
    """Combine caches for diagnostics without changing either underlying prediction."""
    by_answer = {
        (p["id"], p["fingerprint"]): p["dimensions"].get("D4") for p in supplemental if not p["failed"]
    }
    combined = []
    for prediction in baseline:
        dimensions = dict(prediction["dimensions"])
        candidate = by_answer.get((prediction["id"], prediction["fingerprint"]))
        if not prediction["failed"] and candidate in (-1, 1):
            dimensions.setdefault("D4", candidate)
        combined.append({**prediction, "dimensions": dimensions})
    return combined


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotations", type=Path, help="逐条标注的 CSV")
    parser.add_argument("predictions", type=Path, help="已缓存的模型预测 JSONL")
    parser.add_argument("--reference", choices=["draft", "human-reviewed"], required=True)
    parser.add_argument("--supplemental-d4", type=Path, help="exploratory second cache for missing D4 only")
    args = parser.parse_args()
    try:
        labeled = import_csv(args.annotations)
        validate_rows(labeled, default_kb())
        if args.reference == "human-reviewed" and len(labeled) < 60:
            raise ValueError("正式评测至少需要 60 条人工复核记录")
        predictions = [
            json.loads(line) for line in args.predictions.read_text(encoding="utf-8").splitlines() if line
        ]
        if args.supplemental_d4:
            supplemental = [
                json.loads(line)
                for line in args.supplemental_d4.read_text(encoding="utf-8").splitlines()
                if line
            ]
            predictions = fill_missing_d4(predictions, supplemental)
        result = summarize(labeled, predictions)
    except (ValueError, TypeError, KeyError, OSError) as error:
        parser.error(str(error))
    print(
        json.dumps(
            {"reference": args.reference, "supplemental_d4": bool(args.supplemental_d4), **result},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
