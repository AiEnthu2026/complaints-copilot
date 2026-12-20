import httpx

from agent import alerts, usage


def test_claim_alert_once_per_day(tmp_path):
    db = tmp_path / "usage.db"
    assert usage.claim_alert("daily_budget", path=db) is True
    assert usage.claim_alert("daily_budget", path=db) is False
    assert usage.claim_alert("slo_breach", path=db) is True


def test_send_skips_when_already_sent_today(monkeypatch):
    monkeypatch.setattr(alerts.usage, "claim_alert", lambda kind: False)
    monkeypatch.setattr(alerts.httpx, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("posted")))
    assert alerts.send("daily_budget", "x") is False


def test_send_survives_webhook_failure(monkeypatch):
    monkeypatch.setattr(alerts.usage, "claim_alert", lambda kind: True)
    monkeypatch.setattr(alerts.config, "ALERT_WEBHOOK_URL", "https://example.invalid/hook")
    def fail(*a, **k):
        raise httpx.ConnectError("down")
    monkeypatch.setattr(alerts.httpx, "post", fail)
    assert alerts.send("daily_budget", "x") is False