import csv

import pytest

from scripts.score_cached_open_answers import fingerprint, load_d4_review, summarize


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


def write_review(path, rows):
    columns = ["id", "question_id", "text", "D4", "review_reason", "evidence_quote"]
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def test_d4_review_recomputes_precision_and_preserves_original_metric(tmp_path):
    a, b = sample("a", "排查内核调度问题"), sample("b", "坐在办公桌前")
    predictions = [predicted(a), predicted(b)]
    for prediction in predictions:
        prediction["dimensions"]["D4"] = -1
    review_path = tmp_path / "review.csv"
    write_review(
        review_path,
        [
            dict(id="a", question_id="o1", text=a["text"], D4="-1", evidence_quote="排查内核调度"),
            dict(id="b", question_id="o1", text=b["text"], review_reason="证据不足"),
        ],
    )
    review = load_d4_review(review_path, [a, b])
    result = summarize([a, b], predictions, review)
    assert result["agreement"] == 3 / 5
    assert result["d4_review"]["directional_precision"] == 0.5
    assert result["d4_review"]["directional_recall"] == 1
    assert result["d4_review"]["maximum_all_item_agreement_if_only_d4_changes"] == 3 / 5
    assert result["d4_review"]["blank_outcomes"]["direction_predicted"] == 1


def test_d4_review_requires_full_coverage_without_partial_changes(tmp_path):
    a, b = sample("a", "排查内核调度问题"), sample("b", "坐在办公桌前")
    review_path = tmp_path / "review.csv"
    write_review(
        review_path,
        [
            dict(id="a", question_id="o1", text=a["text"], D4="-1", evidence_quote="排查内核调度"),
        ],
    )
    with pytest.raises(ValueError, match="覆盖全部"):
        load_d4_review(review_path, [a, b])
    assert "D4" not in a["labels"]
