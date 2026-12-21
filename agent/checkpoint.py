from contextlib import contextmanager
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

from agent.config import DATABASE_URL

DB = Path("checkpoints/agent.db")


@contextmanager
def saver():
    if DATABASE_URL:
        from langgraph.checkpoint.postgres import PostgresSaver

        with PostgresSaver.from_conn_string(DATABASE_URL) as s:
            s.setup()
            yield s
        return
    DB.parent.mkdir(exist_ok=True)
    with SqliteSaver.from_conn_string(str(DB)) as s:
        yield s