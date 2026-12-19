from langchain_core.messages import AIMessage

from agent import nodes, rules
from agent.tools import draft_tools


def case(cid, company="ACME BANK"):
    return {"complaint_id": cid, "product": "Credit card", "issue": "Fees or interest",
            "score": 0.7, "company": company, "snippet": f"text {cid}"}


def test_citations_all_known_pass():
    state = {"similar_cases": [case("1"), case("2")], "cited_ids": ["1"], "draft": "We will review."}
    assert nodes.citation_issues(state) == []


def test_unknown_citation_flagged():
    state = {"similar_cases": [case("1")], "cited_ids": ["99"], "draft": ""}
    assert nodes.citation_issues(state) == ["cited unknown case 99"]


def test_case_id_in_customer_reply_flagged():
    state = {"similar_cases": [case("123")], "cited_ids": [], "draft": "Like case 123, we..."}
    assert nodes.citation_issues(state) == ["customer reply mentions case 123"]


def test_context_includes_ids_companies_and_stats():
    state = {"similar_cases": [case("1", "BANK A")],
             "stats": {"similar_6m": 40.0, "monetary_relief_pct": 0.25}}
    text = nodes._context(state)
    assert "[1]" in text and "BANK A" in text
    assert "40 similar complaints" in text and "25%" in text


def test_self_check_returns_its_update(monkeypatch):
    monkeypatch.setattr(nodes.llm, "structured",
                        lambda schema, messages: (nodes.CheckResult(issues=[], passed=True), 50))
    state = {"narrative": "late fee", "draft": "We are looking into it.",
             "reviewer_note": "Similar cases noted.", "similar_cases": [], "cited_ids": []}
    out = nodes.self_check(state)
    assert out["check_passed"] is True and out["tokens"] == 50


CASE = {"complaint_id": "9", "product": "Credit card", "issue": "Fees or interest",
        "score": 0.9, "company": "X", "snippet": "late fee"}


def test_merge_dedupes_by_id():
    assert nodes._merge([CASE], [CASE, {**CASE, "complaint_id": "10"}]) == [CASE, {**CASE, "complaint_id": "10"}]


def test_run_tool_rejects_unknown_tool_and_bad_args():
    by_name = {t.name: t for t in draft_tools.make_tools("1", "X")}
    assert "error" in nodes._run_tool({"name": "delete_db", "args": {}, "id": "1"}, by_name)
    assert "error" in nodes._run_tool({"name": "get_stats", "args": {"issue": "Pizza"}, "id": "1"}, by_name)


def test_research_stops_when_model_is_done(monkeypatch):
    monkeypatch.setattr(nodes.llm, "call_with_tools", lambda m, t: (AIMessage(content="done"), 10))
    found, stats, tokens = nodes._research({"complaint_id": "1", "company": "X"}, "text")
    assert found == [] and stats == {} and tokens == 10


def test_research_caps_tool_rounds(monkeypatch):
    ask = AIMessage(content="", tool_calls=[{"name": "search_cases", "args": {"query": "fee"}, "id": "1"}])
    calls = []
    monkeypatch.setattr(nodes.llm, "call_with_tools", lambda m, t: (calls.append(1), (ask, 10))[1])
    monkeypatch.setattr(draft_tools.vector, "search", lambda q, k, exclude_id: [CASE])
    found, _, tokens = nodes._research({"complaint_id": "1", "company": "X"}, "text")
    assert len(calls) == rules.MAX_TOOL_CALLS and tokens == 30 and found[0] == CASE