import pytest


@pytest.fixture(autouse=True)
def _isolate_runtime_files(tmp_path, monkeypatch):
    """Never write traces / budget ledgers / databases into the repo during tests."""
    monkeypatch.setenv("CAREERCOMPASS_TRACE", "0")
    monkeypatch.setenv("CAREERCOMPASS_BUDGET_FILE", str(tmp_path / "budget.json"))
    monkeypatch.setenv("CAREERCOMPASS_DB", str(tmp_path / "test.sqlite3"))
    monkeypatch.delenv("LLM_API_KEY", raising=False)
