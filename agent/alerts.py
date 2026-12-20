import sys

import httpx

from agent import config, usage


def send(kind: str, message: str) -> bool:
    if not usage.claim_alert(kind):
        return False
    if not config.ALERT_WEBHOOK_URL:
        print(f"[alert:{kind}] {message} (no webhook configured)", file=sys.stderr)
        return False
    text = f"[complaints-copilot] {message}"
    try:
        httpx.post(config.ALERT_WEBHOOK_URL, json={"text": text, "content": text}, timeout=5).raise_for_status()
        return True
    except httpx.HTTPError as e:
        print(f"[alert:{kind}] send failed: {e}", file=sys.stderr)
        return False