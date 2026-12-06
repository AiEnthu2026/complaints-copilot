import json
from pathlib import Path

import pandas as pd

LOG_PATH = Path("logs/runs.jsonl")
TRIGGERS = ("low confidence", "vulnerable", "high-risk", "fraud", "legal", "spike",
            "self-check", "rejected")
SLOS = {"latency_p95_s": 15.0, "escalation_rate_max": 0.75,
        "refusal_rate_max": 0.05, "reject_rate_max": 0.30}


def load_runs(path: Path = LOG_PATH) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    df = pd.DataFrame(rows)
    for col in ("source", "review", "review_wait_s"):
        if col not in df:
            df[col] = None
    df["source"] = df["source"].fillna("unknown")
    df["day"] = pd.to_datetime(df["logged_at"]).dt.date
    return df


def _rate(s: pd.Series, value: str) -> float | None:
    return round(float((s == value).mean()), 3) if len(s) else None


def summarise(df: pd.DataFrame, price_per_1k_tokens: float | None = None) -> dict:
    if df.empty:
        return {"runs": 0}
    reviewed = df[df["review"].notna()]
    out = {
        "runs": len(df),
        "draft_rate": _rate(df["decision"], "draft"),
        "escalation_rate": _rate(df["decision"], "escalate"),
        "refusal_rate": _rate(df["decision"], "refuse"),
        "latency_p50_s": round(float(df["latency_s"].quantile(0.5)), 2),
        "latency_p95_s": round(float(df["latency_s"].quantile(0.95)), 2),
        "tokens_p50": int(df["tokens"].median()),
        "tokens_p95": int(df["tokens"].quantile(0.95)),
        "reviewed": len(reviewed),
        "approve_rate": _rate(reviewed["review"], "approved"),
        "edit_rate": _rate(reviewed["review"], "edited"),
        "reject_rate": _rate(reviewed["review"], "rejected"),
        "review_wait_p50_s": float(reviewed["review_wait_s"].median()) if len(reviewed) else None,
        "triggers": {t: int(df["reason"].fillna("").str.contains(t).sum()) for t in TRIGGERS},
    }
    if price_per_1k_tokens:
        out["est_cost_per_run"] = round(out["tokens_p50"] / 1000 * price_per_1k_tokens, 4)
    return out


def breaches(summary: dict, slos: dict = SLOS) -> list[str]:
    if not summary.get("runs"):
        return []
    found = []
    if summary["latency_p95_s"] > slos["latency_p95_s"]:
        found.append(f"p95 latency {summary['latency_p95_s']}s exceeds {slos['latency_p95_s']}s")
    if summary["escalation_rate"] > slos["escalation_rate_max"]:
        found.append(f"escalation rate {summary['escalation_rate']:.0%} exceeds {slos['escalation_rate_max']:.0%}")
    if summary["refusal_rate"] > slos["refusal_rate_max"]:
        found.append(f"refusal rate {summary['refusal_rate']:.0%} exceeds {slos['refusal_rate_max']:.0%}")
    if summary["reject_rate"] is not None and summary["reject_rate"] > slos["reject_rate_max"]:
        found.append(f"reviewer reject rate {summary['reject_rate']:.0%} exceeds {slos['reject_rate_max']:.0%}")
    return found