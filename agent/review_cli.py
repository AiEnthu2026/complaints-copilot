import sys

from langgraph.types import Command

from agent import checkpoint, tracing
from agent.graph import build

ACTIONS = ("approve", "edit", "reject")


def ask(payload: dict) -> dict:
    print(f"\nIssue: {payload['issue']}\n\nDraft:\n{payload['draft']}\n\nReviewer note:\n{payload['reviewer_note']}\n")
    action = ""
    while action not in ACTIONS:
        action = input("approve / edit / reject: ").strip().lower()
    decision = {"action": action}
    if action == "edit":
        decision["draft"] = input("New draft: ")
    if action != "approve":
        decision["comment"] = input("Comment: ")
    return decision


def main():
    tracing.enable()
    cfg = {"configurable": {"thread_id": sys.argv[1]}}
    with checkpoint.saver() as s:
        app = build(checkpointer=s, human_review_enabled=True)
        pending = [i for t in app.get_state(cfg).tasks for i in t.interrupts]
        if not pending:
            sys.exit("Nothing awaiting review for this run.")
        app.invoke(Command(resume=ask(pending[0].value)), cfg)


if __name__ == "__main__":
    main()