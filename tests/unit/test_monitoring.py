import pandas as pd

from agent import monitoring


def _df():
    return pd.DataFrame([
        {"decision": "draft", "reason": "confidence 0.8", "latency_s": 5.0, "tokens": 4000,
         "review": "approved", "review_wait_s": 60.0, "source": "cli"},
        {"decision": "escalate", "reason": "low confidence 0.4", "latency_s": 4.0, "tokens": 1200,
         "review": None, "review_wait_s": None, "source": "eval"},
        {"decision": "draft", "reason": "confidence 0.9", "latency_s": 30.0, "tokens": 5000,
         "review": "rejected", "review_wait_s": 120.0, "source": "cli"},
    ])


def test_summarise_rates_and_review_outcomes():
    s = monitoring.summarise(_df(), price_per_1k_tokens=0.002)
    assert s["runs"] == 3 and s["escalation_rate"] == round(1 / 3, 3)
    assert s["reviewed"] == 2 and s["approve_rate"] == 0.5 and s["reject_rate"] == 0.5
    assert s["triggers"]["low confidence"] == 1
    assert s["est_cost_per_run"] == round(4000 / 1000 * 0.002, 4)


def test_breaches_flag_latency_and_reject_rate():
    found = monitoring.breaches(monitoring.summarise(_df()))
    assert any("p95 latency" in f for f in found)
    assert any("reject rate" in f for f in found)


def test_empty_log_is_safe():
    assert monitoring.summarise(pd.DataFrame()) == {"runs": 0}
    assert monitoring.breaches({"runs": 0}) == []