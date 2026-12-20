import csv
import json
from random import Random

import pytest

from careercompass.graph.session import Runtime, new_session, submit
from careercompass.kb.loader import default_kb
from careercompass.scoring.simulate import random_policy
from scripts.score_human_sessions import load_records, score_records


def test_human_receipt_rejects_mocks(tmp_path):
    path = tmp_path / "sessions.jsonl"
    path.write_text(json.dumps({"is_mock": True}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="1/1 条模拟"):
        load_records(path)


def test_human_receipt_replays_and_verifies_ranking(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREERCOMPASS_TRACE", "0")
    runtime = Runtime(kb=default_kb())
    state = new_session("standard", runtime)
    policy = random_policy(Random(9891))
    while not state.done:
        qid = state.pending.question_id
        state = submit(state, qid, policy(runtime.kb.questions.get(qid), qid, state.answers), runtime)
    winner = state.result_role
    top3 = [winner, *(role for role, _ in state.ranking if role != winner)][:3]
    source = tmp_path / "feedback.csv"
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["participant_id", "round", "consent", "expected_role"])
        writer.writerow(["anon", 1, "是", winner])
    record = {
        "participant_id": "anon",
        "round": 1,
        "expected_role": winner,
        "answers": [answer.model_dump(mode="json") for answer in state.answers],
        "top3": top3,
    }
    assert score_records([record], source)["first_round_known_target"]["top1"] == 1
    with pytest.raises(ValueError, match="原始排名和重放不符"):
        score_records([{**record, "top3": top3[::-1]}], source)
