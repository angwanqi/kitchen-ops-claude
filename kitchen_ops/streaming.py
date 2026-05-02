"""Async-iterator → Streamlit-safe bridge.

Streamlit reruns its script top-to-bottom on every interaction and runs in a
sync context. We use astream_events(version="v2") to get node-level start/end
events tagged with the agent name (drives the "agents lighting up" UI).

Gotchas:
  - never asyncio.run(...) inside Streamlit (some deploys already have a loop)
  - create st.empty() placeholders before iteration begins to avoid flicker
"""
from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator, Iterator


def iter_events(coro_or_agen) -> Iterator[Any]:
    """Drive an async-generator from a sync caller using a fresh event loop."""
    loop = asyncio.new_event_loop()
    try:
        agen: AsyncIterator[Any] = coro_or_agen.__aiter__()
        while True:
            try:
                yield loop.run_until_complete(agen.__anext__())
            except StopAsyncIteration:
                return
    finally:
        loop.close()


def is_node_start(ev: dict, name: str) -> bool:
    return ev.get("event") == "on_chain_start" and ev.get("name") == name


def is_node_end(ev: dict, name: str) -> bool:
    return ev.get("event") == "on_chain_end" and ev.get("name") == name
