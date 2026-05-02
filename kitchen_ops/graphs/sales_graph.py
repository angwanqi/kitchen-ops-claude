"""Scene 3 — Sales Ops StateGraph.

Pattern: three parallel monitors → summarize.

         ┌──> review_responder ──┐
START ───┼──> promo_agent ───────┼──> summarize ──> END
         └──> menu_engineer ─────┘

Each branch writes to its own state key — no reducer needed because the keys
are disjoint. The Streamlit page renders 3 columns and lights them up live as
each monitor finishes.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlmodel import select

from kitchen_ops import db
from kitchen_ops.agents.sales import classify_menu, find_promo, respond_to_reviews
from kitchen_ops.graphs.common import get_checkpointer
from kitchen_ops.schema import Review
from kitchen_ops.tools import pos_tools


class SalesState(TypedDict, total=False):
    review_drafts: list
    promo: dict
    menu_classifications: list
    menu_summary: str
    summary: str


# ---------- Nodes ----------

def n_review_responder(state: SalesState) -> dict:
    end = datetime.utcnow()
    start = end - timedelta(days=7)
    with db.session() as s:
        rows = s.exec(
            select(Review).where(Review.created_at >= start).order_by(Review.created_at.desc())
        ).all()
    # Cap to a manageable batch for the demo
    payload = [
        {"review_id": r.id, "source": r.source, "rating": r.rating, "text": r.text}
        for r in rows[:10]
    ]
    if not payload:
        return {"review_drafts": []}
    result = respond_to_reviews(payload)
    return {"review_drafts": [r.model_dump() for r in result.replies]}


def n_promo_agent(state: SalesState) -> dict:
    daypart = pos_tools.daypart_breakdown(30)
    margin = pos_tools.item_margin_table(30)
    promo = find_promo(daypart, margin)
    return {"promo": promo.model_dump()}


def n_menu_engineer(state: SalesState) -> dict:
    margin = pos_tools.item_margin_table(30)
    cls = classify_menu(margin[:25])  # top-25 keeps the prompt tight
    return {
        "menu_classifications": [c.model_dump() for c in cls.items],
        "menu_summary": cls.summary,
    }


def n_summarize(state: SalesState) -> dict:
    n_rev = len(state.get("review_drafts") or [])
    n_esc = sum(1 for r in (state.get("review_drafts") or []) if r.get("escalate"))
    promo = state.get("promo", {})
    cls_counts: dict[str, int] = {}
    for c in state.get("menu_classifications") or []:
        cls_counts[c["classification"]] = cls_counts.get(c["classification"], 0) + 1
    summary = (
        f"Drafted {n_rev} review replies ({n_esc} escalated). "
        f"Promo proposed for {promo.get('slow_window', 'slow window')}: {promo.get('promo_name', '')}. "
        f"Menu classifications: " + ", ".join(f"{k}={v}" for k, v in cls_counts.items()) + "."
    )
    return {"summary": summary}


# ---------- Build ----------

_compiled = None


def get_graph():
    global _compiled
    if _compiled is None:
        g = StateGraph(SalesState)
        g.add_node("review_responder", n_review_responder)
        g.add_node("promo_agent", n_promo_agent)
        g.add_node("menu_engineer", n_menu_engineer)
        g.add_node("summarize", n_summarize)

        # Three parallel edges from START
        g.add_edge(START, "review_responder")
        g.add_edge(START, "promo_agent")
        g.add_edge(START, "menu_engineer")

        # All three feed summarize (LangGraph waits for all upstream nodes)
        g.add_edge("review_responder", "summarize")
        g.add_edge("promo_agent", "summarize")
        g.add_edge("menu_engineer", "summarize")
        g.add_edge("summarize", END)

        _compiled = g.compile(checkpointer=get_checkpointer())
    return _compiled
