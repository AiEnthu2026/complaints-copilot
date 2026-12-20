MIN_CONFIDENCE = 0.6
VULNERABLE_TAGS = ("Older American", "Servicemember")
HIGH_RISK_ISSUES = {
    "Struggling to pay your bill",                              # financial hardship
    "Problem with fraud alerts or security freezes",            # fraud
    "Credit monitoring or identity theft protection services",  # identity theft
    "Improper use of your report",                              # privacy / misuse of data
}
SPIKE_MIN_RECENT = 20
SPIKE_RATIO = 1.5
MAX_FAILURES = 2
REQUEST_TOKEN_BUDGET = 12_000
DAILY_TOKEN_BUDGET = 500_000
MAX_TOOL_CALLS = 3


def over_budget(tokens: int) -> bool:
    return tokens >= REQUEST_TOKEN_BUDGET


def daily_budget_reached(total: int) -> bool:
    return total >= DAILY_TOKEN_BUDGET


def out_of_attempts(failures: int) -> bool:
    return failures >= MAX_FAILURES


def redraft_blocker(failures: int, tokens: int) -> str | None:
    if over_budget(tokens):
        return f"token budget exceeded before redraft: {tokens} tokens"
    if out_of_attempts(failures):
        return "self-check failed after retry"
    return None


def confidence(similar_cases: list[dict], issue: str) -> float:
    if not similar_cases:
        return 0.0
    agree = sum(c["issue"] == issue for c in similar_cases) / len(similar_cases)
    top = max(c["score"] for c in similar_cases)
    return round(0.5 * agree + 0.5 * top, 3)


def escalation_reasons(state: dict) -> list[str]:
    reasons = []
    conf = state.get("confidence", 0.0)
    if conf < MIN_CONFIDENCE:
        reasons.append(f"low confidence {conf}")
    tags = state.get("tags") or []
    hits = [t for t in VULNERABLE_TAGS if t in tags]
    if hits:
        reasons.append("vulnerable customer: " + ", ".join(hits))
    if state.get("issue") in HIGH_RISK_ISSUES:
        reasons.append(f"high-risk issue: {state['issue']}")
    if state.get("fraud_suspected"):
        reasons.append("suspected fraud or unauthorised use")
    if state.get("legal_claim"):
        reasons.append("legal or regulatory claim")
    if over_budget(state.get("tokens", 0)):
        reasons.append(f"token budget exceeded: {state.get('tokens', 0)} tokens")
    stats = state.get("stats") or {}
    recent, prior = stats.get("recent_3m", 0), stats.get("prior_3m", 0)
    if recent >= SPIKE_MIN_RECENT and recent >= SPIKE_RATIO * max(prior, 1):
        reasons.append(f"systemic spike: {int(recent)} vs {int(prior)} complaints")
    return reasons


def decide(state: dict) -> dict:
    reasons = escalation_reasons(state)
    if reasons:
        return {"decision": "escalate", "reason": "; ".join(reasons)}
    return {"decision": "draft", "reason": f"confidence {state.get('confidence')}, no escalation trigger"}