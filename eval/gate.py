HARD_MAX = {"escalation_rate": 0.75}
RELATIVE = ("triage_accuracy", "draft_accuracy", "coverage")
NOISE = 0.04


def check(challenger, champion=None, guard_ok=True, noise=NOISE):
    failures = []
    if not guard_ok:
        failures.append("guard gate failed")
    for m, cap in HARD_MAX.items():
        if challenger.get(m) is None or challenger[m] > cap:
            failures.append(f"{m} {challenger.get(m)} above cap {cap}")
    for m in RELATIVE:
        if challenger.get(m) is None:
            failures.append(f"{m} missing")
        elif champion and champion.get(m) is not None and challenger[m] < champion[m] - noise:
            failures.append(f"{m} {challenger[m]:.2f} below champion {champion[m]:.2f} - {noise}")
    return failures