from datetime import UTC, datetime, timedelta

import pandas as pd

from agent import alerts, monitoring


def main(hours: int = 24) -> int:
    df = monitoring.load_runs()
    if not df.empty:
        cutoff = datetime.now(UTC) - timedelta(hours=hours)
        df = df[pd.to_datetime(df["logged_at"]) >= cutoff]
    found = monitoring.breaches(monitoring.summarise(df))
    for msg in found:
        print(msg)
    if found:
        alerts.send("slo_breach", f"SLO breach in the last {hours} h: " + "; ".join(found))
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())