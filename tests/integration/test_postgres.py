import uuid

import psycopg
import pytest

from agent import config, usage
from agent.checkpoint import saver
from eval.pg_smoke import build

pytestmark = pytest.mark.skipif(not config.DATABASE_URL, reason="DATABASE_URL not set")

TZ = "Pacific/Kiritimati"


@pytest.fixture
def clean_usage():
    yield
    with psycopg.connect(config.DATABASE_URL) as conn:
        conn.execute("DELETE FROM daily_usage WHERE tz = %s", (TZ,))
        conn.execute("DELETE FROM alerts_sent WHERE tz = %s", (TZ,))


def test_usage_accumulates(clean_usage):
    before = usage.today_total(TZ)
    usage.record(5, TZ)
    usage.record(7, TZ)
    assert usage.today_total(TZ) == before + 12


def test_alert_claimed_once(clean_usage):
    kind = uuid.uuid4().hex
    assert usage.claim_alert(kind, TZ)
    assert not usage.claim_alert(kind, TZ)


def test_resume_on_new_connection():
    thread = uuid.uuid4().hex
    cfg = {"configurable": {"thread_id": thread}}
    with saver() as cp:
        build(cp).invoke({"steps": []}, cfg)
    with saver() as cp:
        assert build(cp).invoke(None, cfg)["steps"] == ["a", "b"]
        cp.delete_thread(thread)