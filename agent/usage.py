import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from agent import config

DB = Path("checkpoints/usage.db")


def today(tz: str = config.BUDGET_TZ) -> str:
    return datetime.now(ZoneInfo(tz)).date().isoformat()


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS daily_usage "
                 "(tz TEXT, day TEXT, tokens INTEGER, PRIMARY KEY (tz, day))")
    conn.execute("CREATE TABLE IF NOT EXISTS alerts_sent "
                 "(kind TEXT, tz TEXT, day TEXT, PRIMARY KEY (kind, tz, day))")
    return conn


def record(tokens: int, tz: str = config.BUDGET_TZ, path: Path = DB) -> None:
    with closing(_connect(path)) as conn, conn:
        conn.execute("INSERT INTO daily_usage (tz, day, tokens) VALUES (?, ?, ?) "
                     "ON CONFLICT (tz, day) DO UPDATE SET tokens = tokens + excluded.tokens",
                     (tz, today(tz), tokens))


def today_total(tz: str = config.BUDGET_TZ, path: Path = DB) -> int:
    with closing(_connect(path)) as conn:
        row = conn.execute("SELECT tokens FROM daily_usage WHERE tz = ? AND day = ?",
                           (tz, today(tz))).fetchone()
    return row[0] if row else 0


def claim_alert(kind: str, tz: str = config.BUDGET_TZ, path: Path = DB) -> bool:
    with closing(_connect(path)) as conn, conn:
        cur = conn.execute("INSERT OR IGNORE INTO alerts_sent (kind, tz, day) VALUES (?, ?, ?)",
                           (kind, tz, today(tz)))
        return cur.rowcount == 1