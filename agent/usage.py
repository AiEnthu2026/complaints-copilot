import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from agent import config

DB = Path("checkpoints/usage.db")

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS daily_usage "
    "(tz TEXT, day TEXT, tokens INTEGER, PRIMARY KEY (tz, day))",
    "CREATE TABLE IF NOT EXISTS alerts_sent "
    "(kind TEXT, tz TEXT, day TEXT, PRIMARY KEY (kind, tz, day))",
)
UPSERT = ("INSERT INTO daily_usage (tz, day, tokens) VALUES (?, ?, ?) "
          "ON CONFLICT (tz, day) DO UPDATE SET tokens = daily_usage.tokens + excluded.tokens")
TOTAL = "SELECT tokens FROM daily_usage WHERE tz = ? AND day = ?"
CLAIM = ("INSERT INTO alerts_sent (kind, tz, day) VALUES (?, ?, ?) "
         "ON CONFLICT (kind, tz, day) DO NOTHING")

_pg_ready = False


def today(tz: str = config.BUDGET_TZ) -> str:
    return datetime.now(ZoneInfo(tz)).date().isoformat()


@contextmanager
def _conn(path: Path | None):
    global _pg_ready
    if path is None and config.DATABASE_URL:
        import psycopg

        with psycopg.connect(config.DATABASE_URL, options="-c lock_timeout=2s") as conn:
            if not _pg_ready:
                for stmt in SCHEMA:
                    conn.execute(stmt)
                _pg_ready = True
            yield conn, "%s"
        return
    p = path or DB
    p.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(p)) as conn, conn:
        for stmt in SCHEMA:
            conn.execute(stmt)
        yield conn, "?"


def record(tokens: int, tz: str = config.BUDGET_TZ, path: Path | None = None) -> None:
    with _conn(path) as (conn, ph):
        conn.execute(UPSERT.replace("?", ph), (tz, today(tz), tokens))


def today_total(tz: str = config.BUDGET_TZ, path: Path | None = None) -> int:
    with _conn(path) as (conn, ph):
        row = conn.execute(TOTAL.replace("?", ph), (tz, today(tz))).fetchone()
    return row[0] if row else 0


def claim_alert(kind: str, tz: str = config.BUDGET_TZ, path: Path | None = None) -> bool:
    with _conn(path) as (conn, ph):
        cur = conn.execute(CLAIM.replace("?", ph), (kind, tz, today(tz)))
        return cur.rowcount == 1