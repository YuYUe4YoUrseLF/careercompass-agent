"""MCP server (AGENTS.md B12.5): take the CareerCompass assessment inside any MCP-capable agent.

stdio:            ``python -m careercompass.mcp_server``
streamable HTTP:  ``python -m careercompass.mcp_server --http [--host 127.0.0.1] [--port 8765]``
"""

from __future__ import annotations

import argparse
from typing import Literal

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from careercompass import store
from careercompass.graph.session import (
    NOT_FOUND,
    AnswerError,
    Runtime,
    answer_error_message,
    event,
    new_session,
    submit,
)
from careercompass.kb.loader import default_kb
from careercompass.kb.schema import TRACKS
from careercompass.llm.client import client_for

load_dotenv()
KB = default_kb()
RT = Runtime(kb=KB, llm=client_for(KB), compose_report=True)

DISPLAY_RULE = "宿主 Agent 应逐题原样展示题目（flavor、statement）与全部选项，由用户自己作答，不得替用户作答、改写题目或暗示选项。"
VALUE_FORMATS = (
    "value 的格式：likert7 题为 -3 到 3 的整数（-3 完全不像我，0 说不清，3 完全就是我）；"
    "condition、scenario、clarify 题为所选选项的 value 字符串；rank 题为按顺序排列的 3 个选项 value 组成的列表；"
    "open 题为用户的原话。"
)
INSTRUCTIONS = (
    "职向 CareerCompass：计算机专业职业方向测评与规划（本科、硕士、博士均适用）。调用 start_quest 开始，"
    "每次把返回事件中的题目展示给用户，等用户回答后调用 answer。"
    + DISPLAY_RULE
    + VALUE_FORMATS
    + "结果仅供参考，不构成职业建议。"
)
server = MCPServer(name="careercompass", title="职向 CareerCompass", instructions=INSTRUCTIONS)


def _event(state) -> dict:
    ev = event(state, RT)
    if state.done:
        ev["payload"]["report_md"] = state.report_md
    return {"session_id": state.session_id, **ev}


@server.tool(
    description="开始一次职业方向测评，返回 session_id 与第一个事件（transition / question / clarify）。"
    "mode：quick 约 3 分钟；standard 约 8 分钟（默认）；deep 需服务端配置大模型，否则自动降为 standard。"
    + DISPLAY_RULE
)
def start_quest(mode: Literal["quick", "standard", "deep"] = "standard") -> dict:
    s = new_session(mode, RT)
    store.save(s)
    return _event(s)


@server.tool(
    description="提交用户对当前题目的回答，返回下一个事件（question / transition / clarify / result）。"
    + DISPLAY_RULE
    + VALUE_FORMATS
)
def answer(session_id: str, question_id: str, value: int | str | list[str]) -> dict:
    with store.session_lock(session_id):
        s = store.load(session_id)
        if s is None:
            raise ToolError(NOT_FOUND)
        try:
            s = submit(s, question_id, value, RT)
        except AnswerError as e:
            raise ToolError(f"{answer_error_message(e)}（请原样展示当前题目并让用户重新作答）") from e
        store.update_existing(s)
    return _event(s)


@server.tool(
    description="获取已完成测评的结果：职业、IP 角色、风格代码、契合度与方向报告（Markdown）。" + DISPLAY_RULE
)
def get_result(session_id: str) -> dict:
    s = store.load(session_id)
    if s is None:
        raise ToolError(NOT_FOUND)
    if not s.done:
        raise ToolError("测评尚未完成，请先继续作答。当前题目：" + str(_event(s)["payload"])[:300])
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
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    if a.http:
        server.run("streamable-http", host=a.host, port=a.port)
    else:
        server.run("stdio")


if __name__ == "__main__":
    main()
