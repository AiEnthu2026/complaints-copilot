import json

from langgraph.graph import END, START, StateGraph

from agent import audit, rules
from agent.nodes import draft, guard, human_review, self_check, triage
from agent.state import AgentState
from agent.tools import sql, vector


def retrieve(state: AgentState) -> dict:
    cid = state["complaint_id"]
    exclude = int(cid) if cid.isdigit() else None
    cases = vector.search(state["narrative"], k=5, exclude_id=exclude)
    return {"similar_cases": cases, "confidence": rules.confidence(cases, state["issue"])}


def stats(state: AgentState) -> dict:
    return {"stats": sql.get_stats(state["issue"], state["company"])}


def decide(state: AgentState) -> dict:
    return rules.decide(state)


def log(state: AgentState) -> dict:
    rec = audit.record(state)
    audit.write(rec)
    print(json.dumps({k: rec[k] for k in ("complaint_id", "issue", "decision", "reason",
                                          "tokens", "latency_s")}, indent=2))
    return {}


def after_guard(state: AgentState) -> str:
    return "log" if state.get("decision") == "refuse" else "triage"


def after_decide(state: AgentState) -> str:
    return "draft" if state["decision"] == "draft" else "log"


def after_check(state: AgentState) -> str:
    if state["check_passed"]:
        return "review"
    return "log" if rules.out_of_attempts(state["failures"]) else "draft"


def build(checkpointer=None, human_review_enabled=False):
    g = StateGraph(AgentState)
    for name, fn in [("guard", guard), ("triage", triage), ("retrieve", retrieve),
                     ("stats", stats), ("decide", decide), ("draft", draft),
                     ("self_check", self_check), ("log", log)]:
        g.add_node(name, fn)   
    
    if human_review_enabled:
        g.add_node("human_review", human_review)
        g.add_edge("human_review", "log")
    
    g.add_edge(START, "guard")
    g.add_conditional_edges("guard", after_guard, ["triage", "log"])
    g.add_edge("triage", "retrieve")
    g.add_edge("triage", "stats")
    g.add_edge(["retrieve", "stats"], "decide")
    g.add_conditional_edges("decide", after_decide, ["draft", "log"])
    g.add_edge("draft", "self_check")
    g.add_conditional_edges("self_check", after_check,
                            {"draft": "draft", "log": "log",
                             "review": "human_review" if human_review_enabled else "log"})
    g.add_edge("log", END)
    return g.compile(checkpointer=checkpointer)