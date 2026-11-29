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