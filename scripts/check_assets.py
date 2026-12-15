"""Check IP art (AGENTS.md Phase 6): sizes, transparency, file size; list characters still on placeholders.

Exit code 0 when every produced asset is valid (characters without art are reported, not failed);
``--strict`` additionally fails when any character is still on a placeholder.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from careerquest.kb.loader import default_kb  # noqa: E402

IP_DIR = ROOT / "assets" / "ip"
SPEC = {"full": 1024, "avatar": 256}
MAX_BYTES = 400 * 1024


def check(ip_dir: Path = IP_DIR) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    placeholders: list[str] = []
    for ip in default_kb().ips.values():
        has_full = (ip_dir / "full" / f"{ip.id}.png").exists()
        if not has_full:
            placeholders.append(ip.id)
            if not (ip_dir / "placeholder" / f"{ip.id}.svg").exists():
                errors.append(f"{ip.id}: neither art nor placeholder (run scripts/process_assets.py process)")
            continue
        for kind, size in SPEC.items():
            p = ip_dir / kind / f"{ip.id}.png"
            if not p.exists():
                errors.append(f"{ip.id}: missing {kind}/{ip.id}.png")
                continue
            im = Image.open(p)
            if im.size != (size, size):
                errors.append(f"{ip.id}: {kind} is {im.size}, expected {size}x{size}")
            if "A" not in im.getbands() and not (im.mode == "P" and "transparency" in im.info):
                errors.append(f"{ip.id}: {kind} has no transparency")
            elif im.convert("RGBA").getpixel((0, 0))[3] != 0:
                errors.append(f"{ip.id}: {kind} corner is not transparent (background not removed?)")
            if p.stat().st_size > MAX_BYTES:
                errors.append(f"{ip.id}: {kind} is {p.stat().st_size // 1024} KB (> 400 KB)")
    return errors, placeholders


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    errors, placeholders = check()
    for e in errors:
        print(f"[ERROR] {e}")
    print(f"characters on placeholders: {len(placeholders)} {placeholders}")
    ok = not errors and not (a.strict and placeholders)
    print("OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
