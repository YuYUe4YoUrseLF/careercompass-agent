"""Convert a human-filled CSV to the project's private evaluation JSONL."""

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from careercompass.evaluation.open_labels import read_labels, validate_rows  # noqa: E402
from careercompass.kb.loader import default_kb  # noqa: E402
from careercompass.kb.schema import DIMENSIONS  # noqa: E402

HEADER = ("id", "question_id", "text", *DIMENSIONS, "interests")


def import_csv(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(HEADER):
            raise ValueError("CSV 表头与模板不一致")
        for entry in reader:
            if None in entry or any(value is None for value in entry.values()):
                raise ValueError(f"CSV 第 {reader.line_num} 行的列数与表头不符")
            if not any(entry.values()):
                continue
            dims = {}
            for key in DIMENSIONS:
                value = entry[key].strip()
                if value:
                    if value not in {"-1", "1"}:
                        raise ValueError(f"CSV 第 {reader.line_num} 行：方向只能是 -1 或 1")
                    dims[key] = int(value)
            rows.append(
                {
                    **{key: entry[key].strip() for key in ("id", "question_id", "text")},
                    "labels": dims,
                    "interests": entry["interests"].replace("，", ",").split(",")
                    if entry["interests"].strip()
                    else [],
                }
            )
            rows[-1]["interests"] = [value.strip() for value in rows[-1]["interests"]]
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, help="导入 CSV 时输出到新的 JSONL 文件")
    parser.add_argument("--require-60", action="store_true")
    args = parser.parse_args()
    kb = default_kb()
    try:
        if not args.source.is_file():
            raise ValueError("找不到输入文件")
        if args.source.suffix.lower() == ".csv":
            rows = import_csv(args.source)
            validate_rows(rows, kb)
        else:
            rows = read_labels(args.source, kb)
        print(f"校验通过：{len(rows)} 条")
        if args.require_60 and len(rows) < 60:
            raise ValueError("正式评测需要至少 60 条人工标注")
        if args.output:
            with args.output.open("x", encoding="utf-8") as out:
                for row in rows:
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
    except (ValueError, OSError) as error:
        print(f"校验失败，{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
