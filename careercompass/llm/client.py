"""LLM access through any OpenAI-compatible endpoint, with structured output, retries and cost tracking.

``LLMClient`` is a small protocol so tests can inject :class:`careercompass.llm.fake.FakeLLM`.
When no API key is configured, :func:`client_from_env` returns ``None`` and the whole product
runs in offline mode.

Every failure surfaces as :class:`LLMError`, which carries the usage (and cost) already incurred,
so callers can always account for spending and fall back to offline behaviour.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from . import budget, tracing
from .usage import Usage, cost_of

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    def __init__(self, message: str, usage: Usage | None = None) -> None:
        super().__init__(message)
        self.usage = usage or Usage()


class LLMClient(Protocol):
    model: str

    def complete_json(
        self,
        task: str,
        system: str,
        user: str,
        schema: type[T],
        temperature: float,
        max_tokens: int,
        meta: dict | None = None,
    ) -> tuple[T, Usage]: ...

    def stream_text(
        self,
        task: str,
        system: str,
        user: str,
        temperature: float,
        max_tokens: int,
        meta: dict | None = None,
    ) -> Iterator[str | Usage]: ...


def _extract_json(text: str) -> object:
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("\n") + 1 :] if "\n" in text else text
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in response")
    return json.loads(text[start : end + 1])


def _estimate_tokens(chars: int) -> int:
    # rough: ~2 characters per token for mixed Chinese / English text
    return max(1, chars // 2)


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
        backoff_s: float = 0.8,
    ) -> None:
        from openai import OpenAI  # imported lazily so offline use needs no network client

        self._client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout_s, max_retries=0)
        self.model = model
        self.price_in = price_in_per_m
        self.price_out = price_out_per_m
        self.max_retries = max_retries
        self.backoff_s = backoff_s
        self.json_mode = True  # switched off if the provider rejects response_format (AGENTS.md A6)

    def _provider_options(self) -> dict:
        # Match the evaluated DeepSeek configuration within the parser's output cap.
        if os.getenv("CAREERCOMPASS_DEMO") == "1" and self.model.startswith("deepseek-"):
            return {"extra_body": {"thinking": {"type": "disabled"}}}
        return {}

    def _reserve(self, task: str, meta: dict | None) -> None:
        if os.getenv("CAREERCOMPASS_DEMO") == "1":
            sid = (meta or {}).get("session_id")
            if not sid or not budget.demo_quota(sid, task):
                raise LLMError("演示版调用额度已用完")

    def _usage(self, resp_usage: object | None, est_in_chars: int = 0, est_out_chars: int = 0) -> Usage:
        pin = int(getattr(resp_usage, "prompt_tokens", 0) or 0)
        pout = int(getattr(resp_usage, "completion_tokens", 0) or 0)
        if pin == 0 and pout == 0 and (est_in_chars or est_out_chars):
            pin, pout = _estimate_tokens(est_in_chars), _estimate_tokens(est_out_chars)
        return Usage(
            calls=1,
            input_tokens=pin,
            output_tokens=pout,
            cost_usd=cost_of(pin, pout, self.price_in, self.price_out),
        )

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
        total = Usage()
        last_err: Exception | None = None
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        for attempt in range(self.max_retries + 1):
            if attempt:
                time.sleep(self.backoff_s * attempt)
            t0 = time.perf_counter()
            kwargs = {"response_format": {"type": "json_object"}} if self.json_mode else {}
            self._reserve(task, meta)
            try:
                resp = self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **self._provider_options(),
                    **kwargs,
                )
                text = resp.choices[0].message.content or ""
            except Exception as e:  # network, provider, or malformed response (e.g. empty choices)
                last_err = e
                if self.json_mode and "response_format" in str(e):
                    self.json_mode = False  # retry with plain prompting + parsing
                tracing.record({"task": task, **(meta or {}), "attempt": attempt, "error": repr(e)[:300]})
                continue
            in_chars = sum(len(m["content"]) for m in messages)
            u = self._usage(getattr(resp, "usage", None), in_chars, len(text))
            total = total.add(u)
            tracing.record(
                {
                    "task": task,
                    **(meta or {}),
                    "attempt": attempt,
                    "model": self.model,
                    "ms": round(1000 * (time.perf_counter() - t0)),
                    "input_tokens": u.input_tokens,
                    "output_tokens": u.output_tokens,
                    "cost_usd": round(u.cost_usd, 6),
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
        raise LLMError(f"{task}: failed after {self.max_retries + 1} attempts: {last_err}", usage=total)

    def stream_text(
        self,
        task: str,
        system: str,
        user: str,
        temperature: float,
        max_tokens: int,
        meta: dict | None = None,
    ) -> Iterator[str | Usage]:
        t0 = time.perf_counter()
        out_chars = 0
        self._reserve(task, meta)
        reported: Usage | None = None
        try:
            stream = self._client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                stream_options={"include_usage": True},
                **self._provider_options(),
            )
            for chunk in stream:
                if getattr(chunk, "usage", None):
                    reported = self._usage(chunk.usage)
                for ch in getattr(chunk, "choices", None) or []:
                    piece = getattr(getattr(ch, "delta", None), "content", None)
                    if piece:
                        out_chars += len(piece)
                        yield piece
        except Exception as e:  # includes a stream that breaks half-way
            est = self._usage(None, len(system) + len(user), out_chars)
            tracing.record(
                {"task": task, **(meta or {}), "error": repr(e)[:300], "cost_usd": round(est.cost_usd, 6)}
            )
            raise LLMError(f"{task}: {e}", usage=est) from e
        usage = (
            reported
            if reported and (reported.input_tokens or reported.output_tokens)
            else self._usage(None, len(system) + len(user), out_chars)
        )
        tracing.record(
            {
                "task": task,
                **(meta or {}),
                "model": self.model,
                "ms": round(1000 * (time.perf_counter() - t0)),
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "cost_usd": round(usage.cost_usd, 6),
            }
        )
        yield usage


def client_from_env(
    timeout_s: float = 30, max_retries: int = 2, enabled: bool = True
) -> OpenAICompatibleClient | None:
    """Build a client from environment variables (.env is loaded by the entry points); None if no key or disabled."""
    key = os.getenv("LLM_API_KEY", "").strip()
    if not key or not enabled:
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


def client_for(kb) -> OpenAICompatibleClient | None:  # noqa: ANN001 - KnowledgeBase; avoids an import cycle
    c = kb.config.llm
    retries = 0 if os.getenv("CAREERCOMPASS_DEMO") == "1" else c.max_retries
    return client_from_env(c.timeout_s, retries, enabled=c.enabled_if_key)
