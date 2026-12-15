"""MCP server (AGENTS.md B12.5): take the CareerQuest assessment inside any MCP-capable agent.

stdio:            ``python -m careerquest.mcp_server``
streamable HTTP:  ``python -m careerquest.mcp_server --http --port 8765``
"""

from __future__ import annotations

import argparse

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

from careerquest import store
from careerquest.graph.session import AnswerError, Runtime, event, new_session, submit
from careerquest.kb.loader import default_kb
from careerquest.kb.schema import TRACKS
from careerquest.llm.client import client_from_env

load_dotenv()
KB = default_kb()
RT = Runtime(
    kb=KB, llm=client_from_env(KB.config.llm.timeout_s, KB.config.llm.max_retries), compose_report=True
)

INSTRUCTIONS = (
    "码途转职所 CareerQuest：计算机专业求职方向测评。调用 start_quest 开始，然后把每道题的 flavor、statement 和"
    "选项原样展示给用户，等用户自己选择后再调用 answer。不得替用户作答、不得改写题目或暗示选项。"
    "likert7 题的 value 为 -3 到 3 的整数；condition/scenario/clarify 题的 value 为选项的 value；rank 题为 3 个选项"
    " value 组成的有序列表；open 题为用户原话。结果仅供参考，不构成职业建议。"
)
server = MCPServer(name="careerquest", title="码途转职所 CareerQuest", instructions=INSTRUCTIONS)


def _event(state) -> dict:
    ev = event(state, RT)
    if state.done:
        ev["payload"]["report_md"] = state.report_md
    return {"session_id": state.session_id, **ev}


@server.tool(
    description="开始一次转职试炼。mode 可选 quick（约 3 分钟）/ standard（约 8 分钟，默认）/ deep（需服务端配置大模型）。"
    "返回 session_id 与第一个事件。宿主 Agent 必须把题目与选项原样展示给用户，由用户自己作答。"
)
def start_quest(mode: str = "standard") -> dict:
    if mode not in ("quick", "standard", "deep"):
        return {"error": "mode must be quick, standard or deep"}
    s = new_session(mode, RT)  # type: ignore[arg-type]
    store.save(s)
    return _event(s)


@server.tool(
    description="提交用户对当前题目的回答，返回下一个事件（question / transition / clarify / result）。"
    "不得替用户作答。"
)
def answer(session_id: str, question_id: str, value: int | str | list[str]) -> dict:
    s = store.load(session_id)
    if s is None:
        return {"error": "session not found"}
    try:
        s = submit(s, question_id, value, RT)
    except AnswerError as e:
        return {"error": str(e), **_event(s)}
    store.save(s)
    return _event(s)


@server.tool(description="获取已完成测评的结果：职业、IP、基因码、契合度与转职报告（Markdown）。")
def get_result(session_id: str) -> dict:
    s = store.load(session_id)
    if s is None:
        return {"error": "session not found"}
    if not s.done:
        return {"error": "session not finished", **_event(s)}
    return _event(s)


@server.tool(description="列出 22 个职业方向（6 个赛道）及对应 IP 角色简介。")
def list_classes() -> dict:
    return {
        "classes": [
            {
                "id": r.id,
                "name": r.name,
                "track": TRACKS[r.track]["name"],
                "subfields": r.subfields,
                "ip": KB.ips[r.ip].name,
                "summary": r.knowledge.summary,
            }
            for r in KB.role_list()
        ]
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--http", action="store_true", help="serve streamable HTTP instead of stdio")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    if a.http:
        server.run("streamable-http", port=a.port)
    else:
        server.run("stdio")


if __name__ == "__main__":
    main()
