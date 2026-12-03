from eval.gate import check

BASE = {"triage_accuracy": 0.43, "draft_accuracy": 0.82, "coverage": 0.33, "escalation_rate": 0.68}


def test_drop_within_noise_passes():
    challenger = {**BASE, "triage_accuracy": 0.40}
    assert check(challenger, BASE) == []


def test_drop_beyond_noise_fails():
    challenger = {**BASE, "draft_accuracy": 0.76}
    assert any("draft_accuracy" in f for f in check(challenger, BASE))


def test_hard_cap_and_guard_fail_without_champion():
    challenger = {**BASE, "escalation_rate": 0.80}
    failures = check(challenger, None, guard_ok=False)
    assert len(failures) == 2