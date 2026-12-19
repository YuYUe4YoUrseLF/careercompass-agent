"""Score the same proxy answer sheets with alternative feature weights."""

import argparse
import json
import random
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from careercompass.evaluation.offline import make_respondent, proxy_policy  # noqa: E402
from careercompass.kb.loader import default_kb  # noqa: E402
from careercompass.scoring.engine import score  # noqa: E402
from careercompass.scoring.simulate import run_session  # noqa: E402
from careercompass.scoring.tiebreak import resolve  # noqa: E402
from careercompass.scoring.types import parse_clarify_id  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-role", type=int, default=30)
    args = parser.parse_args()
    if args.per_role < 1:
        parser.error("--per-role must be positive")
    kb = default_kb()
    rng = random.Random(args.seed)
    variants = {"original": kb, "without_followups": kb}
    for name, alpha in (("traits_only", 1.0), ("interests_only", 0.0)):
        config = kb.config.model_copy(
            update={"scoring": kb.config.scoring.model_copy(update={"alpha": alpha})}
        )
        variants[name] = replace(kb, config=config)
    counts = {name: Counter() for name in variants}
    confusion = {name: Counter() for name in variants}
    winners = {name: Counter() for name in variants}
    for role in kb.role_list():
        for _ in range(args.per_role):
            respondent = make_respondent(role, random.Random(rng.random()))
            run = run_session(kb, "standard", proxy_policy(respondent, kb))
            for name, variant in variants.items():
                answers = run.answers
                if name == "without_followups":
                    answers = [
                        a
                        for a in answers
                        if parse_clarify_id(a.question_id) or kb.questions[a.question_id].core
                    ]
                result = score(answers, variant)
                winner = resolve(result, variant).role
                top3 = [winner, *(r.role for r in result.ranking if r.role != winner)][:3]
                counts[name].update(
                    {
                        "top1": winner == role.id,
                        "top3": role.id in top3,
                        "same_track": role.track == kb.roles[winner].track,
                        "target_gated": role.id in result.gated,
                    }
                )
                winners[name][winner] += 1
                if winner != role.id:
                    confusion[name][f"{role.id} -> {winner}"] += 1
    print(
        json.dumps(
            {
                "seed": args.seed,
                "sessions": len(kb.roles) * args.per_role,
                "dataset": "prototype-noise proxy, standard mode without LLM open-answer evidence",
                "variants": {
                    name: {**counts[name], "winner_counts": winners[name], "confusion": confusion[name]}
                    for name in variants
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
