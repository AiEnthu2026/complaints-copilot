import json
import time
from datetime import datetime, timezone
from pathlib import Path

from agent import config

LOG_PATH = Path("logs/runs.jsonl")
FIELDS = ("run_id", "complaint_id", "company", "issue", "fraud_suspected", "legal_claim",
          "confidence", "decision", "reason", "cited_ids", "check_passed", "check_notes",
          "failures", "tokens", "draft", "reviewer_note")


def record(state: dict) -> dict:
    rec = {k: state.get(k) for k in FIELDS}
    rec["similar_ids"] = [c["complaint_id"] for c in state.get("similar_cases", [])]
    rec["model"] = config.CHAT_DEPLOYMENT
    rec["embed_model"] = config.EMBED_DEPLOYMENT
    started = state.get("started_at")
    rec["latency_s"] = round(time.time() - started, 2) if started else None
    rec["logged_at"] = datetime.now(timezone.utc).isoformat()
    return rec


def write(rec: dict, path: Path = LOG_PATH) -> None:
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")