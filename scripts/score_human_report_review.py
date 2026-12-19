"""Validate manually reviewed reports and aggregate results by blinded version."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def read(path: Path) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    by_id = {r["review_id"]: r for r in rows}
    if len(by_id) != len(rows) or not all(by_id):
        raise ValueError("编号缺失或重复")
    return by_id


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worksheet", type=Path)
    parser.add_argument("completed", type=Path)
    parser.add_argument("private_key", type=Path)
    args = parser.parse_args()
    try:
        original, reviewed = read(args.worksheet), read(args.completed)
        key = json.loads(args.private_key.read_text(encoding="utf-8"))
        if not original or set(original) != set(reviewed) or set(original) != {r["review_id"] for r in key}:
            raise ValueError("复核文件或盲审映射未覆盖原表全部编号")
        if len(key) != len(original):
            raise ValueError("盲审映射存在重复编号")
        totals = defaultdict(lambda: dict(reports=0, fallback_reports=0, sentences=0, unsupported=0))
        for item in key:
            rid = item["review_id"]
            before, after = original[rid], reviewed[rid]
            if any(before[col] != after[col] for col in ("case_id", "facts", "report")):
                raise ValueError(f"{rid} 的答题事实或报告原文发生变化")
            n = int(after["fact_sentence_count"])
            unsupported = int(after["unsupported_sentence_count"])
            if not 0 <= unsupported <= n or (
                unsupported and not after["unsupported_quotes_and_reasons"].strip()
            ):
                raise ValueError(f"{rid} 的句数或无依据说明无效")
            counts = totals[item["version"]]
            counts["reports"] += 1
            counts["fallback_reports"] += not item["generated"]
            counts["sentences"] += n
            counts["unsupported"] += unsupported
        for counts in totals.values():
            n = counts["sentences"]
            counts["unsupported_fraction"] = counts["unsupported"] / n if n else None
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as error:
        parser.error(str(error))
    print(json.dumps(totals, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
