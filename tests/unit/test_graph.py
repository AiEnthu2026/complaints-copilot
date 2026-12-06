from agent import graph
from agent.graph import build


def test_guard_refusal_skips_to_log():
    assert graph.after_guard({"decision": "refuse"}) == "log"


def test_guard_pass_goes_to_triage():
    assert graph.after_guard({}) == "triage"


def test_escalate_skips_draft():
    assert graph.after_decide({"decision": "escalate"}) == "log"


def test_failed_check_redrafts_once():
    assert graph.after_check({"check_passed": False, "failures": 1}) == "draft"
    assert graph.after_check({"check_passed": False, "failures": 2}) == "log"
    assert graph.after_check({"check_passed": True}) == "review"


def test_retrieve_and_stats_fan_out():
    edges = {(e.source, e.target) for e in build().get_graph().edges}
    assert {("triage", "retrieve"), ("triage", "stats")} <= edges
    assert ("retrieve", "stats") not in edges