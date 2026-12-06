import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from agent import config

LOG_PATH = Path("logs/runs.jsonl")
FIELDS = ("run_id", "complaint_id", "company", "issue", "fraud_suspected", "legal_claim",
          "confidence", "decision", "reason", "cited_ids", "check_passed", "check_notes",
          "failures", "tokens", "review", "source")


def record(state: dict) -> dict:
    rec = {k: state.get(k) for k in FIELDS}
    rec["similar_ids"] = [c["complaint_id"] for c in state.get("similar_cases", [])]
    rec["model"] = config.CHAT_DEPLOYMENT
    rec["embed_model"] = config.EMBED_DEPLOYMENT
    draft = state.get("draft")
    rec["draft_sha256"] = hashlib.sha256(draft.encode()).hexdigest() if draft else None
    now = time.time()
    started, checked = state.get("started_at"), state.get("checked_at")
    rec["latency_s"] = round((checked or now) - started, 2) if started else None
    rec["review_wait_s"] = round(now - checked, 2) if checked and state.get("review") else None
    rec["logged_at"] = datetime.now(UTC).isoformat()
    return rec


def write(rec: dict, path: Path = LOG_PATH) -> None:
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")