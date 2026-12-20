import json

from langgraph.graph import END, START, StateGraph

from agent import alerts, audit, rules, usage
from agent.nodes import citation_reviewer, compliance_reviewer, draft, guard, human_review, review_gate, triage
from agent.state import AgentState
from agent.tools import sql, vector


def budget_gate(state: AgentState) -> dict:
    total = usage.today_total()
    if rules.daily_budget_reached(total):
        alerts.send("daily_budget", f"daily token budget reached: {total} tokens; new runs are escalating")
        return {"decision": "escalate", "reason": f"daily token budget reached: {total} tokens"}
    return {}


def after_gate(state: AgentState) -> str:
    return "log" if state.get("decision") == "escalate" else "guard"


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
    if rules.redraft_blocker(state["failures"], state.get("tokens", 0)):
        return "log"
    return "draft"


def build(checkpointer=None, human_review_enabled=False):
    g = StateGraph(AgentState)
    for name, fn in [("guard", guard), ("triage", triage), ("retrieve", retrieve),
                     ("stats", stats), ("decide", decide), ("draft", draft),
                     ("compliance_reviewer", compliance_reviewer), ("citation_reviewer", citation_reviewer),
                     ("review_gate", review_gate), ("log", log), ("budget_gate", budget_gate)]:
        g.add_node(name, fn)   
    
    if human_review_enabled:
        g.add_node("human_review", human_review)
        g.add_edge("human_review", "log")
    
    g.add_edge(START, "budget_gate")
    g.add_conditional_edges("budget_gate", after_gate, ["guard", "log"])
    g.add_conditional_edges("guard", after_guard, ["triage", "log"])
    g.add_edge("triage", "retrieve")
    g.add_edge("triage", "stats")
    g.add_edge(["retrieve", "stats"], "decide")
    g.add_conditional_edges("decide", after_decide, ["draft", "log"])
    g.add_edge("draft", "compliance_reviewer")
    g.add_edge("draft", "citation_reviewer")
    g.add_edge(["compliance_reviewer", "citation_reviewer"], "review_gate")
    g.add_conditional_edges("review_gate", after_check,
                            {"draft": "draft", "log": "log",
                             "review": "human_review" if human_review_enabled else "log"})
    g.add_edge("log", END)
    return g.compile(checkpointer=checkpointer)