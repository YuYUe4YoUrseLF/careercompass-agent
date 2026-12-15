"""A deterministic fake LLM for tests and demos (no network)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import TypeVar

from pydantic import BaseModel

from .client import LLMError
from .usage import Usage

T = TypeVar("T", bound=BaseModel)
Responder = Callable[[str, str, str], object]


class FakeLLM:
    """``responders`` maps a task name to ``(task, system, user) -> dict | str | Exception``.

    For ``stream_text`` a responder may also return a list of str/Exception items to simulate a
    stream that breaks half-way.
    """

    model = "fake"

    def __init__(self, responders: dict[str, Responder] | None = None, cost_per_call: float = 0.001) -> None:
        self.responders = responders or {}
        self.cost_per_call = cost_per_call
        self.calls: list[tuple[str, str, str]] = []
        self.metas: list[dict] = []

    def _respond(self, task: str, system: str, user: str, meta: dict | None) -> object:
        self.calls.append((task, system, user))
        self.metas.append(meta or {})
        fn = self.responders.get(task)
        if fn is None:
            raise RuntimeError(f"FakeLLM has no responder for task {task!r}")
        return fn(task, system, user)

    def _usage(self) -> Usage:
        return Usage(calls=1, input_tokens=1000, output_tokens=200, cost_usd=self.cost_per_call)

    def complete_json(
        self,
        task: str,
        system: str,
        user: str,
        schema: type[T],
        temperature: float,
        max_tokens: int,
        meta: dict | None = None,
    ) -> tuple[T, Usage]:
        out = self._respond(task, system, user, meta)
        if isinstance(out, Exception):
            raise LLMError(str(out), usage=self._usage())
        return schema.model_validate(out), self._usage()

    def stream_text(
        self,
        task: str,
        system: str,
        user: str,
        temperature: float,
        max_tokens: int,
        meta: dict | None = None,
    ) -> Iterator[str | Usage]:
        out = self._respond(task, system, user, meta)
        if isinstance(out, Exception):
            raise LLMError(str(out), usage=self._usage())
        items = out if isinstance(out, list) else [str(out)[i : i + 40] for i in range(0, len(str(out)), 40)]
        for it in items:
            if isinstance(it, Exception):
                raise LLMError(str(it), usage=self._usage())
            yield it
        yield self._usage()
