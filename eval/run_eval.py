import csv
import json
import sys
import time
import uuid
from collections import Counter
from pathlib import Path

from agent.graph import build
from agent.tools.sql import get_complaint


def main():
    tracing.enable("/Shared/complaints-copilot-eval")
    name = sys.argv[1] if len(sys.argv) > 1 else "test"
    set_path = Path(f"eval/{name}_set.csv")
    out_path = Path(f"eval/results_{name}.json")
    app = build()
    rows = list(csv.DictReader(set_path.open()))
    results = []
    for i, row in enumerate(rows, 1):
        c = get_complaint(int(row["complaint_id"]))
        c.pop("true_issue")
        state = app.invoke({**c, "run_id": str(uuid.uuid4()), "started_at": time.time()})
        results.append({"complaint_id": row["complaint_id"], "true_issue": row["true_issue"],
                        "pred_issue": state.get("issue"), "decision": state.get("decision"),
                        "reason": state.get("reason"), "check_passed": state.get("check_passed"),
                        "confidence": state.get("confidence"),
                        "tokens": state.get("tokens", 0),
                        "latency_s": round(time.time() - state["started_at"], 2)})
        print(f"{i}/{len(rows)}", row["complaint_id"], state.get("decision"))

    triaged = [r for r in results if r["pred_issue"]]
    if not triaged:
        sys.exit("No cases were triaged (all refused or empty set); check the guard.")
    correct = sum(r["pred_issue"] == r["true_issue"] for r in triaged)
    counts = Counter(r["true_issue"] for r in triaged)
    baseline = max(counts.values()) / len(triaged)
    per_class = [sum(r["pred_issue"] == i for r in triaged if r["true_issue"] == i) / n
                 for i, n in counts.items()]
    drafted = [r for r in results if r["decision"] == "draft"]
    per_issue = {}
    for issue in sorted({r["true_issue"] for r in triaged}):
        sub = [r for r in triaged if r["true_issue"] == issue]
        per_issue[issue] = f"{sum(r['pred_issue'] == issue for r in sub)}/{len(sub)}"
    summary = {
        "cases": len(results),
        "triage_accuracy": round(correct / len(triaged), 3) if triaged else None,
        "majority_baseline": round(baseline, 3),
        "decisions": dict(Counter(r["decision"] for r in results)),
        "avg_tokens": round(sum(r["tokens"] for r in results) / len(results)),
        "avg_latency_s": round(sum(r["latency_s"] for r in results) / len(results), 2),
        "per_issue": per_issue,
        "macro_accuracy": round(sum(per_class) / len(per_class), 3),
        "coverage": round(len(drafted) / len(results), 3),
        "draft_accuracy": round(sum(r["pred_issue"] == r["true_issue"] for r in drafted) / len(drafted), 3) if drafted else None,
        "triggers": dict(Counter(k for r in results for k in
                                 ("low confidence", "vulnerable", "high-risk", "fraud", "legal", "spike")
                                 if k in (r["reason"] or ""))),
    }
    out_path.write_text(json.dumps({"summary": summary, "results": results}, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()