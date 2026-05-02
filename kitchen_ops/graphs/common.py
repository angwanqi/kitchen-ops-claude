"""Shared graph helpers: checkpointer factory and reducers."""
from __future__ import annotations

import operator
from typing import Annotated

from langgraph.checkpoint.sqlite import SqliteSaver

from kitchen_ops import config

# Single SqliteSaver instance shared across graphs. Using SQLite (not Memory)
# is essential under Streamlit because the script reruns on every interaction
# and an in-flight HITL graph needs durable state to resume.
_checkpointer = None


def get_checkpointer() -> SqliteSaver:
    global _checkpointer
    if _checkpointer is None:
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        # SqliteSaver expects an open connection. check_same_thread=False because
        # Streamlit/asyncio may invoke from different threads than the one that opened it.
        import sqlite3
        conn = sqlite3.connect(str(config.DB_PATH), check_same_thread=False)
        _checkpointer = SqliteSaver(conn)
    return _checkpointer


# Common reducer: list concat for parallel-write fields.
ListConcat = Annotated[list, operator.add]
