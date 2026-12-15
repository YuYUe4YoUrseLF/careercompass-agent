"""Tag pool questions' `discriminates` from their actual B7.5 discriminative power.

Tags stay small and meaningful:
* for each required role pair, the (up to) 3 pool items that separate it best -- only items with
  power >= MIN_PAIR_POWER count;
* for each pool item, the single role pair (over all 231 pairs) it separates best.
Run after editing the question pool:  python scripts/datagen/tag_discriminates.py .
"""

import itertools
import sys
from pathlib import Path

import yaml

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
sys.path.insert(0, str(REPO))
from careercompass.kb.loader import load_kb  # noqa: E402
from careercompass.kb.validate import MIN_PAIR_POWER, REQUIRED_PAIRS  # noqa: E402
from careercompass.scoring.adaptive import _pair_power  # noqa: E402

TOP_PER_PAIR = 3
kb = load_kb()
pool_path = REPO / "data/questions/pool.yaml"
raw = yaml.safe_load(pool_path.read_text(encoding="utf-8"))
plain = {item["id"]: kb.questions[item["id"]].model_copy(update={"discriminates": []}) for item in raw}
tags: dict[str, list[str]] = {qid: [] for qid in plain}
for a, b in REQUIRED_PAIRS:
    ranked = sorted(plain.values(), key=lambda q: (-_pair_power(q, a, b, kb), q.id))
    for q in ranked[:TOP_PER_PAIR]:
        if _pair_power(q, a, b, kb) >= MIN_PAIR_POWER:
            tags[q.id] += [a, b]
all_pairs = list(itertools.combinations(kb.role_order, 2))
for qid, q in plain.items():
    best = max(all_pairs, key=lambda p: (_pair_power(q, p[0], p[1], kb), p))
    tags[qid] += list(best)
for item in raw:
    item["discriminates"] = list(dict.fromkeys(tags[item["id"]]))
pool_path.write_text(yaml.safe_dump(raw, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")
sizes = [len(item["discriminates"]) for item in raw]
print(
    f"tagged {len(raw)} items; tags per item min {min(sizes)} max {max(sizes)} mean {sum(sizes) / len(sizes):.1f}"
)
