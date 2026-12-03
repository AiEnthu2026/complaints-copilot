import argparse
import csv
import json
import time
import uuid
from collections import Counter, defaultdict
from pathlib import Path

from agent import tracing
from agent.graph import build
from agent.tools.sql import get_complaint

METRICS = ("triage_accuracy", "macro_accuracy", "coverage", "draft_accuracy")


def run_once(app, rows):
    results = []
    for i, row in enumerate(rows, 1):
        c = get_complaint(int(row["complaint_id"]))
        c.pop("true_issue")
        state = app.invoke({**c, "run_id": str(uuid.uuid4()), "started_at": time.time(), "source": "eval"})
        results.append({"complaint_id": row["complaint_id"], "true_issue": row["true_issue"],
                        "pred_issue": state.get("issue"), "decision": state.get("decision"),
                        "reason": state.get("reason"), "check_passed": state.get("check_passed"),
                        "confidence": state.get("confidence"),
                        "tokens": state.get("tokens", 0),
                        "latency_s": round(time.time() - state["started_at"], 2)})
        print(f"{i}/{len(rows)}", row["complaint_id"], state.get("decision"))
    return results


def summarise(results):
    triaged = [r for r in results if r["pred_issue"]]
    if not triaged:
        raise ValueError("no cases triaged; check the guard")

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
        "triage_accuracy": round(correct / len(triaged), 3),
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
    return summary


def flip_rate(runs):
    preds = defaultdict(set)
    for results in runs:
        for r in results:
            preds[r["complaint_id"]].add(r["pred_issue"])
    flipped = sorted(cid for cid, p in preds.items() if len(p) > 1)
    return round(len(flipped) / len(preds), 3), flipped


def aggregate(summaries):
    out = {}
    for k in METRICS:
        vals = [s[k] for s in summaries if s[k] is not None]
        out[k] = ({"mean": round(sum(vals) / len(vals), 3), "min": min(vals), "max": max(vals)}
                  if vals else None)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("name", choices=["dev", "test"])
    p.add_argument("--runs", type=int, default=1)
    p.add_argument("--tag", default="")
    args = p.parse_args()

    tracing.enable("/Shared/complaints-copilot-eval")
    suffix = f"_{args.tag}" if args.tag else ""
    out_path = Path(f"eval/results_{args.name}{suffix}.json")
    app = build()
    with Path(f"eval/{args.name}_set.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))

    runs = [run_once(app, rows) for _ in range(args.runs)]
    summaries = [summarise(r) for r in runs]
    report = {"runs": args.runs, "per_run": summaries}
    if args.runs > 1:
        rate, flipped = flip_rate(runs)
        report |= {"aggregate": aggregate(summaries), "flip_rate": rate, "flipped_ids": flipped}
    report["results"] = runs
    out_path.write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    main()