"""Tag pool questions' `discriminates` from their actual B7.5 discriminative power.

For each pool question: add both roles of every required pair the question separates with
power >= MIN, plus the single pair (over all 231 role pairs) it separates best.
"""

import itertools
import sys
from pathlib import Path

import yaml

REPO = Path(sys.argv[1])
sys.path.insert(0, str(REPO))
from careerquest.kb.loader import load_kb  # noqa: E402
from careerquest.kb.validate import MIN_PAIR_POWER, REQUIRED_PAIRS  # noqa: E402
from careerquest.scoring.adaptive import _pair_power  # noqa: E402

kb = load_kb()
pool_path = REPO / "data/questions/pool.yaml"
raw = yaml.safe_load(pool_path.read_text(encoding="utf-8"))
all_pairs = list(itertools.combinations(kb.role_order, 2))
for item in raw:
    q = kb.questions[item["id"]].model_copy(update={"discriminates": []})
    tags: list[str] = []
    for a, b in REQUIRED_PAIRS:
        if _pair_power(q, a, b, kb) >= MIN_PAIR_POWER:
            tags += [a, b]
    best = max(all_pairs, key=lambda p: (_pair_power(q, p[0], p[1], kb), p))
    tags += list(best)
    item["discriminates"] = list(dict.fromkeys(tags))
pool_path.write_text(yaml.safe_dump(raw, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")
kb = load_kb()
for a, b in REQUIRED_PAIRS:
    eff = [
        q.id for q in kb.questions.values() if not q.core and a in q.discriminates and b in q.discriminates
    ]
    print(f"{a}/{b}: {len(eff)} {eff[:6]}")
