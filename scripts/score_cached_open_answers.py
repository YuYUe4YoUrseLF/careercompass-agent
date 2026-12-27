"""Compare a private annotation file with cached parser predictions (no API calls)."""

import argparse
import csv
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


def load_d4_review(path: Path, labeled: list[dict]) -> dict[str, str]:
    """Read a second review of initially blank D4 labels and verify each original answer."""
    blanks = {r["id"]: r for r in labeled if "D4" not in r["labels"]}
    reviewed = {}
    corrections = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"id", "question_id", "text", "D4", "review_reason", "evidence_quote"}
        if set(reader.fieldnames or ()) != required or len(reader.fieldnames or ()) != len(required):
            raise ValueError("D4 复核表字段无效")
        for number, row in enumerate(reader, 2):
            if set(row) != required or any(v is None for v in row.values()):
                raise ValueError(f"D4 复核表第 {number} 行字段无效")
            identifier = row["id"]
            original = blanks.get(identifier)
            if (
                identifier in reviewed
                or original is None
                or any(row[key].strip() != original[key] for key in ("question_id", "text"))
            ):
                raise ValueError(f"D4 复核表第 {number} 行未匹配原留空记录")
            direction, reason, quote = (row[key].strip() for key in ("D4", "review_reason", "evidence_quote"))
            if direction:
                if direction not in ("-1", "1") or not quote or quote not in original["text"]:
                    raise ValueError(f"D4 复核表第 {number} 行方向或引文无效")
                corrections[identifier] = int(direction)
                reviewed[identifier] = "direction"
            elif reason in ("证据不足", "双向冲突"):
                reviewed[identifier] = reason
            else:
                raise ValueError(f"D4 复核表第 {number} 行缺少有效留空理由")
    if set(reviewed) != set(blanks):
        raise ValueError("D4 复核表须覆盖全部原留空记录")
    for identifier, direction in corrections.items():
        blanks[identifier]["labels"]["D4"] = direction
    return reviewed


def summarize(labeled: list[dict], predictions: list[dict], d4_review: dict[str, str] | None = None) -> dict:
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
    reviewed_blank = {"no_evidence": 0, "conflict": 0, "direction_predicted": 0, "abstained": 0, "failed": 0}
    d4_failed_items = 0
    for row in labeled:
        identifier = row["id"]
        cached = by_id.get(identifier)
        if cached is None or cached["fingerprint"] != fingerprint(row["question_id"], row["text"]):
            raise ValueError(f"记录 {identifier} 缺少与当前题号和原文匹配的预测")
        reason = (d4_review or {}).get(identifier)
        if reason in ("证据不足", "双向冲突"):
            reviewed_blank["no_evidence" if reason == "证据不足" else "conflict"] += 1
            if cached["failed"]:
                reviewed_blank["failed"] += 1
            elif "D4" in cached["dimensions"]:
                reviewed_blank["direction_predicted"] += 1
            else:
                reviewed_blank["abstained"] += 1
        if cached["failed"]:
            d4_failed_items += "D4" in row["labels"]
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
    result = {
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
    if d4_review is not None:
        d4 = outcomes["D4"]
        d4_annotated = d4["annotated"] + d4_failed_items
        predictions_on_reviewed = (
            d4["matched"] + d4["wrong_direction"] + reviewed_blank["direction_predicted"]
        )
        result["d4_review"] = {
            "rows": len(d4_review),
            "blank_outcomes": reviewed_blank,
            "directional_precision": d4["matched"] / predictions_on_reviewed
            if predictions_on_reviewed
            else None,
            "directional_recall": d4["matched"] / d4_annotated if d4_annotated else None,
            "maximum_all_item_agreement_if_only_d4_changes": (
                (matched - d4["matched"] + d4_annotated) / (total + failed_items)
            ),
        }
    return result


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
    parser.add_argument("--d4-review", type=Path, help="完整的 D4 留空人工复核 CSV")
    parser.add_argument(
        "--explicit-fill", action="store_true", help="Diagnostic lexical fill on cached outputs"
    )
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
        if args.explicit_fill:
            from careercompass.llm.explicit import explicit_signals

            signals = {fingerprint(r["question_id"], r["text"]): explicit_signals(r["text"]) for r in labeled}
            for prediction in predictions:
                if not prediction["failed"] and not prediction.get("flags"):
                    for dim, (direction, _) in signals.get(prediction["fingerprint"], {}).items():
                        prediction["dimensions"].setdefault(dim, direction)
        review = load_d4_review(args.d4_review, labeled) if args.d4_review else None
        result = summarize(labeled, predictions, review)
    except (ValueError, TypeError, KeyError, OSError) as error:
        parser.error(str(error))
    print(
        json.dumps(
            {
                "reference": args.reference,
                "explicit_fill": args.explicit_fill,
                "supplemental_d4": bool(args.supplemental_d4),
                **result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
