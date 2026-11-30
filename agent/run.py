import sys
import time
import uuid

from agent import tracing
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


if __name__ == "__main__":
    main()