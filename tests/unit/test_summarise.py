from eval.run_eval import summarise


def test_summarise():
    results = [
        {"complaint_id": "1", "true_issue": "A", "pred_issue": "A", "decision": "draft",
         "reason": "confidence 0.8", "tokens": 10, "latency_s": 1.0},
        {"complaint_id": "2", "true_issue": "B", "pred_issue": "A", "decision": "escalate",
         "reason": "low confidence 0.4", "tokens": 10, "latency_s": 1.0},
    ]
    s = summarise(results)
    assert s["triage_accuracy"] == 0.5
    assert s["macro_accuracy"] == 0.5
    assert s["coverage"] == 0.5
    assert s["draft_accuracy"] == 1.0
    assert s["triggers"] == {"low confidence": 1}