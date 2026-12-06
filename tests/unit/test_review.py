from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from agent.nodes import human_review
from agent.state import AgentState


def _app():
    g = StateGraph(AgentState)
    g.add_node("human_review", human_review)
    g.add_edge(START, "human_review")
    g.add_edge("human_review", END)
    return g.compile(checkpointer=InMemorySaver())


def _start(app, cfg):
    return app.invoke({"complaint_id": "1", "narrative": "n", "company": "c", "issue": "Fees or interest",
                       "draft": "old", "reviewer_note": "note"}, cfg)


def test_review_pauses_then_applies_edit():
    app, cfg = _app(), {"configurable": {"thread_id": "t1"}}
    out = _start(app, cfg)
    assert out["__interrupt__"][0].value["draft"] == "old"
    out = app.invoke(Command(resume={"action": "edit", "draft": "new"}), cfg)
    assert out["draft"] == "new" and out["review"] == "edited"


def test_reject_escalates():
    app, cfg = _app(), {"configurable": {"thread_id": "t2"}}
    _start(app, cfg)
    out = app.invoke(Command(resume={"action": "reject", "comment": "wrong tone"}), cfg)
    assert out["decision"] == "escalate" and "wrong tone" in out["reason"]