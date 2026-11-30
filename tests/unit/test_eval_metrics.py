from eval.run_eval import flip_rate


def test_flip_rate():
    runs = [[{"complaint_id": "1", "pred_issue": "A"}, {"complaint_id": "2", "pred_issue": "B"}],
            [{"complaint_id": "1", "pred_issue": "A"}, {"complaint_id": "2", "pred_issue": "C"}]]
    assert flip_rate(runs) == (0.5, ["2"])