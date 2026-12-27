"""Experimental follow-up selection by mutual information about nearby roles."""

from math import erf, exp, log, sqrt

from careercompass.kb.loader import KnowledgeBase
from careercompass.kb.schema import Question, Role
from careercompass.scoring.types import ScoreResult


def _response_likelihood(question: Question, role: Role) -> list[float]:
    def utility(traits: dict[str, float], interests: dict[str, float], scale: float) -> float:
        return scale * sum(weight * role.trait_target[key] for key, weight in traits.items()) + sum(
            weight * role.interest_weight.get(key, 0.0) for key, weight in interests.items()
        )

    if question.type == "scenario":
        weights = [exp(utility(o.loadings, o.interest_loadings, 1) / 0.35) for o in question.options]
        return [weight / sum(weights) for weight in weights]

    mean = utility(
        question.loadings,
        {key: 6 * weight for key, weight in question.interest_loadings.items()},
        -3 if question.reverse else 3,
    ) - 3 * sum(question.interest_loadings.values())
    cuts = [0.0, *(0.5 * (1 + erf((v + 0.5 - mean) / sqrt(2))) for v in range(-3, 3)), 1.0]
    return [upper - lower for lower, upper in zip(cuts[:-1], cuts[1:], strict=True)]


def information_gain(result: ScoreResult, kb: KnowledgeBase, asked: set[str], mode: str) -> str | None:
    contenders = result.ranking[:5]
    if len(contenders) < 2:
        return None
    temperature = max(kb.config.scoring.epsilon, 0.01)
    weights = [exp((entry.total - contenders[0].total) / temperature) for entry in contenders]
    prior = [weight / sum(weights) for weight in weights]
    candidates = {}
    for question in kb.questions.values():
        if question.core or question.id in asked or mode not in question.modes:
            continue
        if question.type not in {"scenario", "likert7"}:
            continue
        likelihood = [_response_likelihood(question, kb.roles[entry.role]) for entry in contenders]
        gain = 0.0
        for column in zip(*likelihood, strict=True):
            marginal = sum(p * x for p, x in zip(prior, column, strict=True))
            if marginal:
                gain += sum(p * x * log(x / marginal) for p, x in zip(prior, column, strict=True) if x > 0)
        candidates[question.id] = gain
    if candidates:
        best = min(candidates, key=lambda key: (-candidates[key], key))
        return best if candidates[best] > 1e-12 else None
    return None


def decision_selector(kb: KnowledgeBase):
    """Cache response probabilities per experiment. Maximize expected Top-1 posterior."""
    pool = {
        q.id: {role.id: _response_likelihood(q, role) for role in kb.role_list()}
        for q in kb.questions.values()
        if not q.core and q.type in {"scenario", "likert7"}
    }

    def choose(result: ScoreResult, kb: KnowledgeBase, asked: set[str], mode: str) -> str | None:
        if len(result.ranking) < 2:
            return None
        temp = max(kb.config.scoring.epsilon, 0.01)
        # Common normalizing factor cancels across questions.
        prior = [(r.role, exp((r.total - result.top.total) / temp)) for r in result.ranking]
        gains = {}
        for qid, table in pool.items():
            if qid in asked or mode not in kb.questions[qid].modes:
                continue
            columns = zip(*(table[role] for role, _ in prior), strict=True)
            gains[qid] = sum(max(p * x for (_, p), x in zip(prior, col, strict=True)) for col in columns) - 1
        return min(gains, key=lambda key: (-gains[key], key), default=None)

    return choose
