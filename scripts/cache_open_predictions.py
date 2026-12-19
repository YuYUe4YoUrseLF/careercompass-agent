"""Cache open-answer predictions locally without reading human labels."""

import argparse
import json
import math
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from careercompass.evaluation.open_labels import validate_rows  # noqa: E402
from careercompass.graph.nodes.llm_tasks import parse_open_answer  # noqa: E402
from careercompass.graph.state import SessionState  # noqa: E402
from careercompass.kb.loader import default_kb  # noqa: E402
from careercompass.llm.client import client_for  # noqa: E402
from careercompass.llm.prompts import configured_prompt  # noqa: E402
from careercompass.llm.usage import cost_of  # noqa: E402
from scripts.open_labels import import_csv  # noqa: E402
from scripts.score_cached_open_answers import fingerprint  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("responses", type=Path)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--variant", choices=["v1", "v3", "d4", "d35"], required=True)
    parser.add_argument("--max-usd", type=float, required=True)
    parser.add_argument("--deepseek-no-thinking", action="store_true")
    args = parser.parse_args()
    if not math.isfinite(args.max_usd) or args.max_usd <= 0:
        parser.error("费用上限须为有限正数")
    load_dotenv(ROOT / ".env")
    kb = default_kb()
    rows = import_csv(args.responses)
    validate_rows(rows, kb)
    if not rows or any(row["labels"] or row["interests"] for row in rows):
        parser.error("请提供有回答且标注列留空的原文 CSV")
    llm = client_for(kb)
    if llm is None:
        parser.error("缺少模型设置")
    if args.deepseek_no_thinking and not llm.model.startswith("deepseek-"):
        parser.error("非思考选项仅适用于 DeepSeek 模型")
    llm.max_retries = 0
    os.environ["CAREERCOMPASS_TRACE"] = "0"
    os.environ["CAREERCOMPASS_OPEN_PARSER_VERSION"] = "v1" if args.variant in ("d4", "d35") else args.variant
    os.environ["CAREERCOMPASS_D4_SUPPLEMENT"] = "1" if args.variant == "d4" else "0"
    os.environ["CAREERCOMPASS_D35_REVIEW"] = "1" if args.variant == "d35" else "0"
    prompt_names = {"d4": "open_d4", "d35": "open_d35"}
    supplement_version = (
        configured_prompt(prompt_names[args.variant]).version if args.variant in prompt_names else None
    )
    os.environ["CAREERCOMPASS_BUDGET_FILE"] = str(
        Path(tempfile.mkdtemp(prefix="cc-open-cache-")) / "budget.json"
    )

    def cache_key(row: dict) -> str:
        return fingerprint(row["question_id"], row["text"])

    expected = {row["id"]: cache_key(row) for row in rows}
    existing = (
        [json.loads(line) for line in args.cache.read_text(encoding="utf-8").splitlines() if line.strip()]
        if args.cache.is_file()
        else []
    )
    seen = {item["id"] for item in existing}
    if len(seen) != len(existing) or any(
        expected.get(item["id"]) != item["fingerprint"]
        or item.get("variant") != args.variant
        or item.get("supplement_version") != supplement_version
        or item.get("model") != llm.model
        or item.get("deepseek_no_thinking") != args.deepseek_no_thinking
        for item in existing
    ):
        parser.error("缓存与本次原文、模型或候选版本不对应，请使用新文件")
    if any(item.get("budget_interrupted") for item in existing):
        parser.error("该缓存曾在样本内耗尽预算，请将该行保留作失败记录并使用新缓存重跑")
    spent = sum(item["cost_usd_estimate"] for item in existing)
    calls = 0
    failures = sum(item["failed"] for item in existing)
    guarded_out = False
    transport = llm._client.chat.completions
    create = transport.create

    def guarded_create(**kwargs):
        # A UTF-8 byte count plus message overhead conservatively bounds input for this provider.
        nonlocal guarded_out, calls, spent
        max_output = kwargs["max_tokens"]
        input_bytes = 256 + sum(len(m["content"].encode("utf-8")) for m in kwargs["messages"])
        ceiling = cost_of(input_bytes, max_output, llm.price_in, llm.price_out)
        if spent + ceiling > args.max_usd:
            guarded_out = True
            raise RuntimeError("evaluation budget exhausted before request")
        calls += 1
        if args.deepseek_no_thinking:
            kwargs["extra_body"] = {"thinking": {"type": "disabled"}}
        try:
            response = create(**kwargs)
        except Exception:
            spent += ceiling
            raise
        usage = getattr(response, "usage", None)
        charged = (
            cost_of(
                getattr(usage, "prompt_tokens", 0) or 0,
                getattr(usage, "completion_tokens", 0) or 0,
                llm.price_in,
                llm.price_out,
            )
            if getattr(usage, "prompt_tokens", 0) or getattr(usage, "completion_tokens", 0)
            else ceiling
        )
        spent += charged
        return response

    transport.create = guarded_create
    args.cache.parent.mkdir(parents=True, exist_ok=True)
    with args.cache.open("a", encoding="utf-8") as out:
        for row in rows:
            if row["id"] in seen:
                continue
            before = spent
            state = SessionState(session_id="eval", mode="deep", requested_mode="deep", llm_enabled=True)
            parse_open_answer(state, kb, llm, kb.questions[row["question_id"]], row["text"])
            dimensions = Counter()
            interests = set()
            for evidence in state.evidence:
                if evidence.kind == "dimension":
                    dimensions[evidence.target] += evidence.direction * evidence.strength
                else:
                    interests.add(evidence.target)
            failed = any(t.startswith("parser: failed") for t in state.trace)
            failures += failed
            item = dict(
                id=row["id"],
                fingerprint=expected[row["id"]],
                model=llm.model,
                variant=args.variant,
                supplement_version=supplement_version,
                deepseek_no_thinking=args.deepseek_no_thinking,
                failed=failed,
                interests=sorted(interests),
                dimensions={k: 1 if v > 0 else -1 for k, v in dimensions.items() if v},
                budget_interrupted=guarded_out,
                supplement_failed=any(
                    t.endswith(("D4 supplement failed", "D3/D5 review failed")) for t in state.trace
                ),
                cost_usd_estimate=spent - before,
            )
            out.write(json.dumps(item, ensure_ascii=False) + "\n")
            out.flush()
            seen.add(row["id"])
            if guarded_out:
                break
    print(
        json.dumps(
            dict(
                responses=len(rows),
                cached=len(seen),
                new_calls=calls,
                failures=failures,
                cost_usd_estimate=spent,
                budget_exhausted=guarded_out,
            ),
            ensure_ascii=False,
        )
    )
    return int(guarded_out or len(seen) != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
