"""Command line: ``careercompass play`` (interactive / auto / JSON-lines), ``classes`` and ``validate``."""

from __future__ import annotations

import json
import random
import sys
from typing import Annotated

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from careercompass.graph.session import (
    FINISHED,
    NOT_FINISHED,
    NOT_FOUND,
    AnswerError,
    Runtime,
    answer_error_message,
    event,
    go_back,
    new_session,
    submit,
)
from careercompass.kb.loader import default_kb
from careercompass.llm.client import client_for
from careercompass.scoring.simulate import random_policy

app = typer.Typer(add_completion=False, help="职向 CareerCompass —— 计算机专业职业方向测评与规划 Agent")
console = Console()


def _runtime(offline: bool) -> Runtime:
    load_dotenv()
    kb = default_kb()
    llm = None if offline else client_for(kb)
    return Runtime(kb=kb, llm=llm, compose_report=True)


def _ask(ev: dict) -> object:
    """Render one question and read a valid answer from the keyboard. Returns '__back__' to go back."""
    p = ev["payload"]["question"] if ev["type"] == "transition" else ev["payload"]
    if ev["type"] == "transition":
        console.print(
            Panel(
                ev["payload"]["text"], title=f"[bold]{ev['payload']['chapter_name']}", border_style="yellow"
            )
        )
    prog = ev["progress"]
    console.print(f"[dim]进度 {prog['answered']}/{prog['total_estimate']}  ·  输入 b 返回上一题[/dim]")
    if p.get("flavor"):
        console.print(f"[italic grey50]{p['flavor']}[/italic grey50]")
    console.print(f"[bold]{p['statement']}[/bold]")
    t = p["type"]
    while True:
        if t == "likert7":
            console.print(
                "  1 完全不像我  2 不像我  3 有点不像我  4 说不清  5 有点像我  6 像我  7 完全就是我"
            )
            raw = input("你的选择 (1-7)：").strip()
            if raw.lower() == "b":
                return "__back__"
            if raw.isdigit() and 1 <= int(raw) <= 7:
                return int(raw) - 4
        elif t == "rank":
            for i, o in enumerate(p["options"], 1):
                console.print(f"  {i}. {o['label']}")
            raw = input("按顺序输入三个编号，用空格分隔：").strip()
            if raw.lower() == "b":
                return "__back__"
            parts = raw.split()
            if (
                len(parts) == 3
                and all(x.isdigit() and 1 <= int(x) <= len(p["options"]) for x in parts)
                and len(set(parts)) == 3
            ):
                return [p["options"][int(x) - 1]["value"] for x in parts]
        elif t == "open":
            raw = input("请输入你的回答（直接回车跳过）：")
            if raw.strip().lower() == "b":
                return "__back__"
            return raw
        else:  # condition / scenario / clarify
            for i, o in enumerate(p["options"], 1):
                console.print(f"  {i}. {o['label']}")
            raw = input("你的选择：").strip()
            if raw.lower() == "b":
                return "__back__"
            if raw.isdigit() and 1 <= int(raw) <= len(p["options"]):
                return p["options"][int(raw) - 1]["value"]
        console.print("[red]输入无效，请重试。[/red]")


def _show_result(state, rt: Runtime) -> None:
    r = event(state, rt)["payload"]
    console.print(
        Panel.fit(
            f"[bold]{r['role']['name']}[/bold]  ·  {r['role']['track_name']}\n"
            f"{r['ip']['name']}：「{r['ip']['catchphrase']}」\n"
            f"风格代码 [bold]{r['gene_code']}[/bold]  ·  契合度 {r['fit_percent']}%  ·  置信度：{r['confidence']}",
            title="[bold]你的方向",
            border_style="green",
        )
    )
    tbl = Table(show_header=False, box=None)
    for d in r["dimensions"]:
        v = d["value"]
        bar = "█" * round(abs(v) * 10)
        tbl.add_row(
            d["name"],
            d["neg"],
            (bar if v < 0 else "").rjust(10),
            "|",
            (bar if v >= 0 else "").ljust(10),
            d["pos"],
        )
    console.print(tbl)
    for w in r["warnings"]:
        console.print(f"[yellow]{w}[/yellow]")
    if state.report_md:
        console.print(Markdown(state.report_md))
    u = r["usage"]
    if u["calls"]:
        console.print(
            f"[dim]本次 LLM 调用 {u['calls']} 次，输入 {u['input_tokens']} / 输出 {u['output_tokens']} tokens，"
            f"约 {u['cost_usd']:.4f} 美元[/dim]"
        )


@app.command()
def play(
    mode: Annotated[str, typer.Option(help="quick | standard | deep")] = "standard",
    offline: Annotated[bool, typer.Option(help="不调用大模型，仅用规则引擎与模板报告")] = False,
    auto_answer: Annotated[int | None, typer.Option(help="用该随机种子自动作答（演示与测试）")] = None,
    json_mode: Annotated[
        bool, typer.Option("--json", help="JSON Lines 协议：stdout 输出事件，stdin 读取答案")
    ] = False,
) -> None:
    """开始一次职业方向测评。"""
    if mode not in ("quick", "standard", "deep"):
        raise typer.BadParameter("mode must be quick, standard or deep")
    rt = _runtime(offline)
    if json_mode:
        _play_json(mode, rt)
        return
    state = new_session(mode, rt)  # type: ignore[arg-type]
    console.print(
        Panel(
            "回答下面的问题，职向会为你推荐一个最适合的职业方向，并给出规划建议。\n"
            "结果仅供参考，不构成职业建议。",
            title="[bold]职向 CareerCompass",
            border_style="orange3",
        )
    )
    for n in state.notices:
        console.print(f"[yellow]{n}[/yellow]")
    policy = random_policy(random.Random(auto_answer)) if auto_answer is not None else None
    while not state.done:
        ev = event(state, rt)
        if policy is not None:
            qid = state.pending.question_id
            val = policy(rt.kb.questions.get(qid), qid, state.answers)
        else:
            val = _ask(ev)
            if val == "__back__":
                state = go_back(state, rt)
                continue
        try:
            state = submit(state, state.pending.question_id, val, rt)
        except AnswerError as e:
            console.print(f"[red]{answer_error_message(e)}[/red]")
    _show_result(state, rt)


def _play_json(mode: str, rt: Runtime) -> None:
    """Line protocol for agents: each output line is an event; each input line is
    {"question_id": ..., "value": ...} or {"action": "back"}."""
    state = new_session(mode, rt)  # type: ignore[arg-type]
    out = sys.stdout
    while True:
        ev = event(state, rt)
        if state.done:
            ev["payload"]["report_md"] = state.report_md
        out.write(json.dumps(ev, ensure_ascii=False) + "\n")
        out.flush()
        if state.done:
            return
        line = sys.stdin.readline()
        if not line:
            return
        try:
            msg = json.loads(line)
            if not isinstance(msg, dict):
                raise ValueError("each input line must be a JSON object")
            if msg.get("action") == "back":
                state = go_back(state, rt)
            elif "question_id" in msg and "value" in msg:
                state = submit(state, msg["question_id"], msg["value"], rt)
            else:
                raise ValueError('expected {"question_id": ..., "value": ...} or {"action": "back"}')
        except (ValueError, AnswerError) as e:
            out.write(
                json.dumps({"type": "error", "message": answer_error_message(e)}, ensure_ascii=False) + "\n"
            )
            out.flush()


# ----------------------------------------------------------------------------- stateless step commands
def _emit(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")


def _step_event(state, rt: Runtime) -> dict:
    ev = event(state, rt)
    if state.done:
        ev["payload"]["report_md"] = state.report_md
    return {"session_id": state.session_id, **ev}


@app.command()
def start(
    mode: Annotated[str, typer.Option(help="quick | standard | deep")] = "standard",
    offline: Annotated[bool, typer.Option(help="不调用大模型")] = False,
) -> None:
    """（供 Agent 调用）开始一次测评，输出第一个事件的 JSON。会话保存在本地 SQLite。"""
    from careercompass import store

    if mode not in ("quick", "standard", "deep"):
        _emit({"type": "error", "message": "测评模式只能是 quick、standard 或 deep。"})
        raise typer.Exit(2)
    rt = _runtime(offline)
    s = new_session(mode, rt)  # type: ignore[arg-type]
    store.save(s)
    _emit(_step_event(s, rt))


@app.command()
def answer(
    session_id: str,
    question_id: str,
    value: Annotated[str, typer.Argument(help="JSON 值：整数、字符串（加引号）或字符串列表")],
    offline: Annotated[bool, typer.Option(help="不调用大模型")] = False,
) -> None:
    """（供 Agent 调用）提交一个答案，输出下一个事件的 JSON。

    值为负数时用 ``--`` 分隔：``careercompass answer SID g1 -- -2``。
    """
    from careercompass import store

    rt = _runtime(offline)
    with store.session_lock(session_id):
        s = store.load(session_id)
        if s is None:
            _emit({"type": "error", "message": NOT_FOUND})
            raise typer.Exit(1)
        try:
            parsed = json.loads(value)
        except ValueError:
            parsed = value  # allow bare option values such as master
        try:
            s = submit(s, question_id, parsed, rt)
        except AnswerError as e:
            _emit({"type": "error", "message": answer_error_message(e), "current": _step_event(s, rt)})
            raise typer.Exit(1) from e
        store.update_existing(s)
    _emit(_step_event(s, rt))


@app.command("back")
def back_cmd(session_id: str, offline: Annotated[bool, typer.Option()] = False) -> None:
    """（供 Agent 调用）返回上一题。"""
    from careercompass import store

    rt = _runtime(offline)
    with store.session_lock(session_id):
        s = store.load(session_id)
        if s is None or s.done:
            _emit({"type": "error", "message": NOT_FOUND if s is None else FINISHED})
            raise typer.Exit(1)
        s = go_back(s, rt)
        store.update_existing(s)
    _emit(_step_event(s, rt))


@app.command()
def result(session_id: str, offline: Annotated[bool, typer.Option()] = False) -> None:
    """（供 Agent 调用）输出已完成测评的结果与报告。"""
    from careercompass import store

    rt = _runtime(offline)
    s = store.load(session_id)
    if s is None or not s.done:
        _emit({"type": "error", "message": NOT_FOUND if s is None else NOT_FINISHED})
        raise typer.Exit(1)
    _emit(_step_event(s, rt))


@app.command()
def classes() -> None:
    """列出 22 个职业与对应 IP。"""
    kb = default_kb()
    tbl = Table("赛道", "职业", "IP", "细分方向")
    for r in kb.role_list():
        tbl.add_row(r.track_name, r.name, kb.ips[r.ip].name, r.subfields)
    console.print(tbl)


@app.command()
def validate() -> None:
    """校验 data/ 下的 YAML 与覆盖要求。"""
    from careercompass.kb.__main__ import main

    raise typer.Exit(main(["validate"]))


if __name__ == "__main__":
    app()
