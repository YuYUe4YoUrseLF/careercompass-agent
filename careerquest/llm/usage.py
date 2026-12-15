"""Token and cost accounting."""

from __future__ import annotations

from pydantic import BaseModel


class Usage(BaseModel):
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0

    def add(self, other: Usage) -> Usage:
        return Usage(
            calls=self.calls + other.calls,
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cost_usd=self.cost_usd + other.cost_usd,
        )


def cost_of(input_tokens: int, output_tokens: int, price_in_per_m: float, price_out_per_m: float) -> float:
    return input_tokens * price_in_per_m / 1e6 + output_tokens * price_out_per_m / 1e6
