"""Complete one assessment through a real MCP stdio client (AGENTS.md Phase 4 acceptance).

python scripts/mcp_smoke.py [--mode quick|standard] [--seed 0]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from careercompass.kb.loader import default_kb  # noqa: E402
from careercompass.scoring.simulate import random_policy  # noqa: E402
from careercompass.scoring.types import Answer  # noqa: E402


def _is_error(result) -> bool:
    return bool(getattr(result, "is_error", None) or getattr(result, "isError", None))


def _payload(result) -> dict:
    sc = getattr(result, "structured_content", None) or getattr(result, "structuredContent", None)
    if sc:
        return sc.get("result", sc) if isinstance(sc, dict) else sc
    for c in result.content:
        if getattr(c, "type", "") == "text":
            return json.loads(c.text)
    raise RuntimeError(f"unexpected tool result: {result}")


async def run(mode: str, seed: int) -> dict:
    kb = default_kb()
    policy = random_policy(random.Random(seed))
    env = {**os.environ, "LLM_API_KEY": "", "CAREERCOMPASS_TRACE": "0"}
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "careercompass.mcp_server"], cwd=str(ROOT), env=env
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = {t.name for t in (await session.list_tools()).tools}
        assert {"start_quest", "answer", "get_result", "list_classes"} <= tools, tools
        classes = _payload(await session.call_tool("list_classes", {}))
        assert len(classes["classes"]) == 22
        ev = _payload(await session.call_tool("start_quest", {"mode": mode}))
        sid = ev["session_id"]
        bad = await session.call_tool("answer", {"session_id": sid, "question_id": "nope", "value": 1})
        assert _is_error(bad), "invalid answers must come back as MCP tool errors"
        early = await session.call_tool("get_result", {"session_id": sid})
        assert _is_error(early), "get_result before finishing must be a tool error"
        answers: list[Answer] = []
        steps = 0
        while ev["type"] != "result":
            q = ev["payload"]["question"] if ev["type"] == "transition" else ev["payload"]
            qid = q["id"]
            val = policy(kb.questions.get(qid), qid, answers)
            answers.append(Answer(question_id=qid, value=val))
            ev = _payload(
                await session.call_tool("answer", {"session_id": sid, "question_id": qid, "value": val})
            )
            assert "error" not in ev, ev
            steps += 1
        res = _payload(await session.call_tool("get_result", {"session_id": sid}))
        return {
            "steps": steps,
            "role": res["payload"]["role"]["name"],
            "gene_code": res["payload"]["gene_code"],
            "report_chars": len(res["payload"]["report_md"] or ""),
        }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="standard")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    out = asyncio.run(run(a.mode, a.seed))
    print(json.dumps(out, ensure_ascii=False))
    print("MCP SMOKE OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
