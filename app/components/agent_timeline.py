"""Reusable per-agent status card with a model badge.

Agents go through three visible states: idle → running → done. The model badge
is the multi-model pitch in visual form ("look, this agent is on Gemini, this
one is on Claude").
"""
from __future__ import annotations

from typing import Literal

import streamlit as st

from kitchen_ops.models import display_for

State = Literal["idle", "running", "done", "error"]

_STATE_ICON = {"idle": "⏳", "running": "🔵", "done": "✅", "error": "⚠️"}


def render(slot, *, role: str, label: str, state: State, detail: str = "") -> None:
    """Render a single agent card into a Streamlit slot (typically `st.empty()`)."""
    icon = _STATE_ICON[state]
    badge = display_for(role)
    body = f"**{icon} {label}**  \n_{badge}_"
    if detail:
        body += f"  \n{detail}"
    if state == "running":
        slot.info(body)
    elif state == "done":
        slot.success(body)
    elif state == "error":
        slot.error(body)
    else:
        slot.markdown(f"> {body}")


def grid(roles: list[tuple[str, str]]) -> dict[str, "st.delta_generator.DeltaGenerator"]:
    """Render an idle grid of agent cards. Returns slot per role for later updates.

    `roles` is a list of (role, label) tuples.
    """
    slots: dict[str, "st.delta_generator.DeltaGenerator"] = {}
    cols = st.columns(min(len(roles), 5))
    for i, (role, label) in enumerate(roles):
        with cols[i % len(cols)]:
            slot = st.empty()
            slots[role] = slot
            render(slot, role=role, label=label, state="idle")
    return slots
