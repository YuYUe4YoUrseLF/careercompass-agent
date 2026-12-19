"""Load versioned prompt files from prompts/ and render them with Jinja2.

A prompt file has two sections, ``## system`` and ``## user``. Variables use ``{{ name }}``.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, StrictUndefined

PROMPTS = Path(__file__).resolve().parents[2] / "prompts"
_ENV = Environment(undefined=StrictUndefined, autoescape=False, keep_trailing_newline=False)


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    system: str
    user: str

    def render(self, **kw: object) -> tuple[str, str]:
        return _ENV.from_string(self.system).render(**kw).strip(), _ENV.from_string(self.user).render(
            **kw
        ).strip()


# current version of each prompt; older files stay in prompts/ for comparison
CURRENT = {"narrator": "v2", "report": "v2", "report_judge": "v2", "open_d4": "v2"}


def configured_prompt(name: str) -> Prompt:
    """Allow explicit candidate selection without changing production defaults."""
    return load_prompt(name, os.getenv(f"CAREERCOMPASS_{name.upper()}_VERSION") or None)


@lru_cache(maxsize=32)
def load_prompt(name: str, version: str | None = None) -> Prompt:
    version = version or CURRENT.get(name, "v1")
    path = PROMPTS / f"{name}.{version}.md"
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^## system\s*$(.*?)^## user\s*$(.*)", text, flags=re.S | re.M)
    if not m:
        raise ValueError(f"{path}: needs '## system' and '## user' sections")
    return Prompt(name, version, m.group(1).strip(), m.group(2).strip())
