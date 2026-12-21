import sys
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from agent.checkpoint import saver


class S(TypedDict):
    steps: list[str]


def a(state: S) -> dict:
    return {"steps": state["steps"] + ["a"]}


def b(state: S) -> dict:
    return {"steps": state["steps"] + ["b"]}


def build(cp):
    g = StateGraph(S)
    g.add_node("a", a)
    g.add_node("b", b)
    g.add_edge(START, "a")
    g.add_edge("a", "b")
    g.add_edge("b", END)
    return g.compile(checkpointer=cp, interrupt_before=["b"])


if __name__ == "__main__":
    mode, thread = sys.argv[1], sys.argv[2]
    cfg = {"configurable": {"thread_id": thread}}
    with saver() as cp:
        app = build(cp)
        if mode == "start":
            print(app.invoke({"steps": []}, cfg))
        else:
            print(app.invoke(None, cfg))
        print("next:", app.get_state(cfg).next)