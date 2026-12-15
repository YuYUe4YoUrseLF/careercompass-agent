"""A deterministic fake LLM for tests and demos (no network)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import TypeVar

from pydantic import BaseModel

from .usage import Usage

T = TypeVar("T", bound=BaseModel)
Responder = Callable[[str, str, str], object]


class FakeLLM:
    """``responders`` maps a task name to a function ``(task, system, user) -> dict | str | Exception``."""

    model = "fake"

    def __init__(self, responders: dict[str, Responder] | None = None, cost_per_call: float = 0.001) -> None:
        self.responders = responders or {}
        self.cost_per_call = cost_per_call
        self.calls: list[tuple[str, str, str]] = []

    def _respond(self, task: str, system: str, user: str) -> object:
        self.calls.append((task, system, user))
        fn = self.responders.get(task)
        if fn is None:
            raise RuntimeError(f"FakeLLM has no responder for task {task!r}")
        out = fn(task, system, user)
        if isinstance(out, Exception):
            raise out
        return out

    def _usage(self) -> Usage:
        return Usage(calls=1, input_tokens=1000, output_tokens=200, cost_usd=self.cost_per_call)

    def complete_json(
        self, task: str, system: str, user: str, schema: type[T], temperature: float, max_tokens: int
    ) -> tuple[T, Usage]:
        return schema.model_validate(self._respond(task, system, user)), self._usage()

    def stream_text(
        self, task: str, system: str, user: str, temperature: float, max_tokens: int
    ) -> Iterator[str | Usage]:
        text = str(self._respond(task, system, user))
        for i in range(0, len(text), 40):
            yield text[i : i + 40]
        yield self._usage()
