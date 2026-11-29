from langgraph.graph import END, START, StateGraph

from agent import rules
from agent.state import AgentState
from agent.tools import sql, vector

MAX_FAILURES = 2


def guard(state: AgentState) -> dict:
    return {}


def triage(state: AgentState) -> dict:
    return {"product": "Credit card", "issue": "Fees or interest"}


def retrieve(state: AgentState) -> dict:
    cid = state["complaint_id"]
    exclude = int(cid) if cid.isdigit() else None
    cases = vector.search(state["narrative"], k=5, exclude_id=exclude)
    return {"similar_cases": cases, "confidence": rules.confidence(cases, state["issue"])}


def stats(state: AgentState) -> dict:
    return {"stats": sql.get_stats(state["issue"], state["company"])}


def decide(state: AgentState) -> dict:
    return rules.decide(state)


def draft(state: AgentState) -> dict:
    return {"draft": "stub draft"}


def out_of_attempts(failures: int) -> bool:
    return failures >= MAX_FAILURES


def self_check(state: AgentState) -> dict:
    passed = True
    failures = state.get("failures", 0) + (0 if passed else 1)
    update = {"check_passed": passed, "check_notes": "stub", "failures": failures}
    if not passed and out_of_attempts(failures):
        update["decision"] = "escalate"
        update["reason"] = "self-check failed after retry"
    return update


def log(state: AgentState) -> dict:
    print(state)
    return {}


def after_guard(state: AgentState) -> str:
    return "log" if state.get("decision") == "refuse" else "triage"


def after_decide(state: AgentState) -> str:
    return "draft" if state["decision"] == "draft" else "log"


def after_check(state: AgentState) -> str:
    if not state["check_passed"] and not out_of_attempts(state["failures"]):
        return "draft"
    return "log"


def build():
    g = StateGraph(AgentState)
    for name, fn in [("guard", guard), ("triage", triage), ("retrieve", retrieve),
                     ("stats", stats), ("decide", decide), ("draft", draft),
                     ("self_check", self_check), ("log", log)]:
        g.add_node(name, fn)

    g.add_edge(START, "guard")
    g.add_conditional_edges("guard", after_guard, ["triage", "log"])
    g.add_edge("triage", "retrieve")
    g.add_edge("retrieve", "stats")
    g.add_edge("stats", "decide")
    g.add_conditional_edges("decide", after_decide, ["draft", "log"])
    g.add_edge("draft", "self_check")
    g.add_conditional_edges("self_check", after_check, ["draft", "log"])
    g.add_edge("log", END)
    return g.compile()