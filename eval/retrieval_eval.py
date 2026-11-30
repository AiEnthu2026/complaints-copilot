import csv
import json
import sys
from pathlib import Path

from agent.tools import vector
from agent.tools.sql import get_complaint


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "dev"
    with Path(f"eval/{name}_set.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    agree, hit = [], []
    for row in rows:
        cid = int(row["complaint_id"])
        c = get_complaint(cid)
        labels = [s["issue"] for s in vector.search(c["narrative"], k=5, exclude_id=cid)]
        agree.append(sum(label == row["true_issue"] for label in labels) / len(labels))
        hit.append(row["true_issue"] in labels)
    summary = {"cases": len(rows),
               "label_agreement_at_5": round(sum(agree) / len(agree), 3),
               "hit_at_5": round(sum(hit) / len(hit), 3)}
    Path(f"eval/retrieval_{name}.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()