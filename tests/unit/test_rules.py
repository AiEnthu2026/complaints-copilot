import pytest

from agent import rules


def case(issue, score):
    return {"complaint_id": "x", "product": "Credit card", "issue": issue, "score": score}


def test_confidence_full_agreement():
    cases = [case("Fees or interest", 0.9)] * 5
    assert rules.confidence(cases, "Fees or interest") == 0.95


def test_confidence_no_cases():
    assert rules.confidence([], "Fees or interest") == 0.0


def base(**overrides):
    state = {"confidence": 0.9, "tags": [], "issue": "Fees or interest",
             "stats": {"recent_3m": 10, "prior_3m": 10}}
    state.update(overrides)
    return state


def test_clean_case_drafts():
    assert rules.decide(base())["decision"] == "draft"


@pytest.mark.parametrize("overrides, expected", [
    ({"confidence": 0.4}, "low confidence"),
    ({"tags": ["Older American"]}, "vulnerable customer"),
    ({"stats": {"recent_3m": 60, "prior_3m": 20}}, "systemic spike"),
])
def test_escalation_triggers(overrides, expected):
    out = rules.decide(base(**overrides))
    assert out["decision"] == "escalate"
    assert expected in out["reason"]


def test_small_counts_are_not_a_spike():
    out = rules.decide(base(stats={"recent_3m": 6, "prior_3m": 1}))
    assert out["decision"] == "draft"


def test_multiple_reasons_are_all_reported():
    out = rules.decide(base(confidence=0.3, tags=["Servicemember"]))
    assert "low confidence" in out["reason"] and "vulnerable customer" in out["reason"]


def test_high_risk_issue_escalates():
    out = rules.decide(base(issue="Struggling to pay your bill"))
    assert out["decision"] == "escalate" and "high-risk issue" in out["reason"]


def test_suspected_fraud_escalates():
    out = rules.decide(base(fraud_suspected=True))
    assert out["decision"] == "escalate" and "fraud" in out["reason"]


def test_legal_claim_escalates():
    out = rules.decide(base(legal_claim=True))
    assert out["decision"] == "escalate" and "legal" in out["reason"]


def test_over_budget_at_limit():
    assert not rules.over_budget(rules.REQUEST_TOKEN_BUDGET - 1)
    assert rules.over_budget(rules.REQUEST_TOKEN_BUDGET)


def test_decide_escalates_when_over_budget():
    state = {"confidence": 0.9, "issue": "Other", "tokens": rules.REQUEST_TOKEN_BUDGET}
    out = rules.decide(state)
    assert out["decision"] == "escalate" and "token budget" in out["reason"]


def test_redraft_blocker_reasons():
    assert rules.redraft_blocker(1, 100) is None
    assert "budget" in rules.redraft_blocker(1, rules.REQUEST_TOKEN_BUDGET)
    assert "retry" in rules.redraft_blocker(rules.MAX_FAILURES, 100)