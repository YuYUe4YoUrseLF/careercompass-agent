import pytest

from scripts.score_cached_open_answers import fingerprint, summarize


def sample(identifier, text):
    return {"id": identifier, "question_id": "o1", "text": text, "labels": {"D2": 1}, "interests": ["ai"]}


def predicted(row, *, failed=False):
    return {
        "id": row["id"],
        "fingerprint": fingerprint(row["question_id"], row["text"]),
        "dimensions": {"D2": 1, "D3": -1},
        "interests": [],
        "failed": failed,
    }


def test_reports_component_matches_and_failed_items():
    rows = [sample("a", "甲"), sample("b", "乙")]
    result = summarize(rows, [predicted(rows[0]), predicted(rows[1], failed=True)])
    assert result["agreement"] == 0.5
    assert result["dimensions"] == {"matched": 1, "total": 1}
    assert result["interests"] == {"matched": 0, "total": 1}
    assert result["failed_items"] == 2


def test_a_successful_retry_replaces_a_failed_attempt():
    row = sample("a", "甲")
    result = summarize([row], [predicted(row, failed=True), predicted(row)])
    assert result["failed_responses"] == 0


def test_prediction_cannot_be_reused_after_text_changes():
    row = sample("a", "甲")
    with pytest.raises(ValueError, match="缺少与当前题号和原文匹配"):
        summarize([sample("a", "乙")], [predicted(row)])
