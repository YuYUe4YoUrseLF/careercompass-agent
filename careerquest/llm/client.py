"""LLM access through any OpenAI-compatible endpoint, with structured output, retries and cost tracking.

``LLMClient`` is a small protocol so tests can inject :class:`careerquest.llm.fake.FakeLLM`.
When no API key is configured, :func:`client_from_env` returns ``None`` and the whole product
runs in offline mode.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from . import tracing
from .usage import Usage, cost_of

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


class LLMClient(Protocol):
    model: str

    def complete_json(
        self, task: str, system: str, user: str, schema: type[T], temperature: float, max_tokens: int
    ) -> tuple[T, Usage]: ...

    def stream_text(
        self, task: str, system: str, user: str, temperature: float, max_tokens: int
    ) -> Iterator[str | Usage]: ...


def _extract_json(text: str) -> object:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("\n") + 1 :] if "\n" in text else text
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in response")
    return json.loads(text[start : end + 1])


class OpenAICompatibleClient:
    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        price_in_per_m: float,
        price_out_per_m: float,
        timeout_s: float = 30,
        max_retries: int = 2,
    ) -> None:
        from openai import OpenAI  # imported lazily so offline use needs no network client

        self._client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout_s, max_retries=0)
        self.model = model
        self.price_in = price_in_per_m
        self.price_out = price_out_per_m
        self.max_retries = max_retries

    def _usage(self, resp_usage: object | None) -> Usage:
        pin = int(getattr(resp_usage, "prompt_tokens", 0) or 0)
        pout = int(getattr(resp_usage, "completion_tokens", 0) or 0)
        return Usage(
            calls=1,
            input_tokens=pin,
            output_tokens=pout,
            cost_usd=cost_of(pin, pout, self.price_in, self.price_out),
        )

    def complete_json(
        self, task: str, system: str, user: str, schema: type[T], temperature: float, max_tokens: int
    ) -> tuple[T, Usage]:
        total = Usage()
        last_err: Exception | None = None
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        for attempt in range(self.max_retries + 1):
            t0 = time.perf_counter()
            try:
                resp = self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format={"type": "json_object"},
                )
            except Exception as e:  # network / provider errors
                last_err = e
                tracing.record({"task": task, "attempt": attempt, "error": repr(e)})
                continue
            u = self._usage(resp.usage)
            total = total.add(u)
            text = resp.choices[0].message.content or ""
            tracing.record(
                {
                    "task": task,
                    "attempt": attempt,
                    "model": self.model,
                    "ms": round(1000 * (time.perf_counter() - t0)),
                    "input_tokens": u.input_tokens,
                    "output_tokens": u.output_tokens,
                    "cost_usd": u.cost_usd,
                }
            )
            try:
                return schema.model_validate(_extract_json(text)), total
            except (ValueError, ValidationError) as e:
                last_err = e
                messages = [
                    *messages,
                    {"role": "assistant", "content": text},
                    {
                        "role": "user",
                        "content": f"上一次输出不是合法 JSON 或不符合格式：{str(e)[:200]}。请只输出符合格式的 JSON。",
                    },
                ]
        raise LLMError(f"{task}: failed after {self.max_retries + 1} attempts: {last_err}") from last_err

    def stream_text(
        self, task: str, system: str, user: str, temperature: float, max_tokens: int
    ) -> Iterator[str | Usage]:
        t0 = time.perf_counter()
        try:
            stream = self._client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                stream_options={"include_usage": True},
            )
        except Exception as e:
            raise LLMError(f"{task}: {e}") from e
        usage = Usage(calls=1)
        out_chars = 0
        for chunk in stream:
            if getattr(chunk, "usage", None):
                usage = self._usage(chunk.usage)
            for ch in chunk.choices or []:
                piece = getattr(ch.delta, "content", None)
                if piece:
                    out_chars += len(piece)
                    yield piece
        if usage.input_tokens == 0 and usage.output_tokens == 0:
            # provider did not report usage: rough estimate so budgets still work
            est_in = (len(system) + len(user)) // 2
            est_out = out_chars // 2
            usage = Usage(
                calls=1,
                input_tokens=est_in,
                output_tokens=est_out,
                cost_usd=cost_of(est_in, est_out, self.price_in, self.price_out),
            )
        tracing.record(
            {
                "task": task,
                "model": self.model,
                "ms": round(1000 * (time.perf_counter() - t0)),
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "cost_usd": usage.cost_usd,
            }
        )
        yield usage


def client_from_env(timeout_s: float = 30, max_retries: int = 2) -> OpenAICompatibleClient | None:
    """Build a client from environment variables (.env is loaded by the entry points); None if no key."""
    key = os.getenv("LLM_API_KEY", "").strip()
    if not key:
        return None
    return OpenAICompatibleClient(
        api_key=key,
        base_url=os.getenv("LLM_BASE_URL", "https://api.deepseek.com"),
        model=os.getenv("LLM_MODEL", "deepseek-flash"),
        price_in_per_m=float(os.getenv("LLM_PRICE_INPUT_PER_M", "0.30")),
        price_out_per_m=float(os.getenv("LLM_PRICE_OUTPUT_PER_M", "1.20")),
        timeout_s=timeout_s,
        max_retries=max_retries,
    )
