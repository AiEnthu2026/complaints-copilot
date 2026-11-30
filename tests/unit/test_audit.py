import json

from agent import audit


def test_record_keeps_ids_not_text():
    state = {"run_id": "r1", "complaint_id": "1", "narrative": "secret text",
             "similar_cases": [{"complaint_id": "9", "snippet": "other text"}],
             "decision": "draft", "tokens": 100}
    rec = audit.record(state)
    assert rec["similar_ids"] == ["9"]
    assert "narrative" not in rec and "secret text" not in json.dumps(rec)


def test_write_appends_one_line_per_run(tmp_path):
    path = tmp_path / "runs.jsonl"
    audit.write({"run_id": "a"}, path)
    audit.write({"run_id": "b"}, path)
    lines = path.read_text().splitlines()
    assert [json.loads(line)["run_id"] for line in lines] == ["a", "b"]


def test_record_hashes_draft_and_splits_review_wait():
    state = {"run_id": "r1", "complaint_id": "1", "draft": "final reply", "review": "edited",
             "started_at": 100.0, "checked_at": 105.0}
    rec = audit.record(state)
    assert "draft" not in rec and "final reply" not in json.dumps(rec)
    assert len(rec["draft_sha256"]) == 64
    assert rec["latency_s"] == 5.0 and rec["review_wait_s"] > 0