import operator
from typing import get_type_hints

from agent import graph, rules
from agent.graph import build
from agent.state import AgentState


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


def test_tokens_are_summed_by_reducer():
    hint = get_type_hints(AgentState, include_extras=True)["tokens"]
    assert hint.__metadata__[0] is operator.add


def test_over_budget_stops_redraft():
    state = {"check_passed": False, "failures": 1, "tokens": 12_000}
    assert graph.after_check(state) == "log"


def test_gate_blocks_when_daily_budget_reached(monkeypatch):
    monkeypatch.setattr(graph.usage, "today_total", lambda: rules.DAILY_TOKEN_BUDGET)
    out = graph.budget_gate({})
    assert out["decision"] == "escalate"
    assert graph.after_gate(out) == "log"


def test_gate_passes_under_budget(monkeypatch):
    monkeypatch.setattr(graph.usage, "today_total", lambda: 0)
    assert graph.budget_gate({}) == {}
    assert graph.after_gate({}) == "guard"


def test_draft_fans_out_to_both_reviewers():
    edges = {(e.source, e.target) for e in build().get_graph().edges}
    assert {("draft", "compliance_reviewer"), ("draft", "citation_reviewer")} <= edges