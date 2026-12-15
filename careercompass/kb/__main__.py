"""``python -m careercompass.kb validate`` -- validate YAML data and print coverage."""

from __future__ import annotations

import sys

from .loader import KnowledgeError, load_kb
from .validate import validate


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args[:1] != ["validate"]:
        print("usage: python -m careercompass.kb validate")
        return 2
    try:
        kb = load_kb()
    except KnowledgeError as e:
        print(f"[FAIL] {e}")
        return 1
    rep = validate(kb)
    for line in rep.info:
        print(line)
    for e in rep.errors:
        print(f"[ERROR] {e}")
    print("OK" if rep.ok else f"FAILED with {len(rep.errors)} error(s)")
    return 0 if rep.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
