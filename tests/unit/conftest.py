import pytest

from agent import config, usage


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DATABASE_URL", None)
    monkeypatch.setattr(config, "ALERT_WEBHOOK_URL", None)
    monkeypatch.setattr(usage, "DB", tmp_path / "usage.db")