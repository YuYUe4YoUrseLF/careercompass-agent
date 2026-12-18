from pathlib import Path

import pytest

from careercompass.evaluation.open_labels import read_labels, validate_rows
from careercompass.kb.loader import default_kb


def test_import_round_trip(tmp_path: Path):
    from scripts.open_labels import import_csv

    csv = tmp_path / "answers.csv"
    csv.write_text(
        'id,question_id,text,D1,D2,D3,D4,D5,D6,interests\nlab01,o1,"开发 API, 做产品",,1,,,,,"systems,ai"\n',
        encoding="utf-8-sig",
    )
    rows = import_csv(csv)
    validate_rows(rows, default_kb())
    assert rows[0]["labels"] == {"D2": 1}
    assert rows[0]["interests"] == ["systems", "ai"]


@pytest.mark.parametrize(
    "override", [{"labels": {"D9": 1}}, {"labels": {"D1": True}}, {"question_id": "p_d1_01"}]
)
def test_rejects_invalid_annotations(override):
    row = {"id": "x", "question_id": "o1", "text": "示例", "labels": {}, "interests": []} | override
    with pytest.raises(ValueError, match="记录 1"):
        validate_rows([row], default_kb())


def test_rejects_duplicate_answer_and_malformed_json(tmp_path: Path):
    row = {"id": "x", "question_id": "o1", "text": "示例", "labels": {}, "interests": []}
    with pytest.raises(ValueError, match="重复"):
        validate_rows([row, row | {"text": " 示例  ", "id": "y"}], default_kb())
    path = tmp_path / "labels.jsonl"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="第 1 行"):
        read_labels(path, default_kb())
