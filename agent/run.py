import sys
import time
import uuid

from agent import checkpoint, tracing
from agent.graph import build
from agent.tools.sql import get_complaint


def main():
    tracing.enable()
    cid = int(sys.argv[1])
    complaint = get_complaint(cid)
    if complaint is None:
        raise SystemExit(f"complaint {cid} not found in Gold")
    true_issue = complaint.pop("true_issue")
    build().invoke({**complaint, "run_id": str(uuid.uuid4()), "started_at": time.time()})
    print("CFPB label:", true_issue)
    
    run_id = str(uuid.uuid4())
    cfg = {"configurable": {"thread_id": run_id}}
    with checkpoint.saver() as s:
        app = build(checkpointer=s, human_review_enabled=True)
        state = app.invoke({**complaint, "run_id": run_id, "started_at": time.time()}, cfg)
    if "__interrupt__" in state:
        print(f"Draft awaiting review. Resume with: python -m agent.review_cli {run_id}")


if __name__ == "__main__":
    main()