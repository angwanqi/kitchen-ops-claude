"""Scene 3 — Sales Ops with 3 parallel monitors."""
from __future__ import annotations

import uuid

import streamlit as st

from kitchen_ops.graphs.sales_graph import get_graph
from kitchen_ops.models import display_for

st.set_page_config(page_title="Sales Ops", page_icon="📈", layout="wide")
st.title("📈 Scene 3 — Sales Ops")
st.caption("Pattern: **parallel monitors** — three agents fanned out from START, joined at the summarize node.")

ROLES = [
    ("review_responder", "Review Responder", "📨"),
    ("promo_agent",      "Promo Agent",      "🎯"),
    ("menu_engineer",    "Menu Engineer",    "📊"),
]
NODE_TO_ROLE = {r[0]: r[0] for r in ROLES}
LABELS = {r[0]: r[1] for r in ROLES}
ICONS  = {r[0]: r[2] for r in ROLES}

ss = st.session_state
ss.setdefault("sales_state", None)
ss.setdefault("sales_running", False)


# Slot dict is set later; helpers reference st.session_state for live updates.
def _light(role: str, state: str, payload: dict) -> None:
    slot = ss.get(f"slot_{role}")
    if not slot:
        return
    badge = display_for(role)
    if state == "running":
        slot.info(f"**{ICONS[role]} {LABELS[role]}** — running…  \n_{badge}_")
    elif state == "done":
        detail = ""
        if role == "review_responder":
            n = len(payload.get("review_drafts", []))
            esc = sum(1 for r in payload.get("review_drafts", []) if r.get("escalate"))
            detail = f"{n} replies drafted · {esc} escalated"
        elif role == "promo_agent":
            promo = payload.get("promo", {})
            detail = f"slow window: {promo.get('slow_window', '?')}"
        elif role == "menu_engineer":
            n = len(payload.get("menu_classifications", []))
            detail = f"{n} items classified"
        slot.success(f"**{ICONS[role]} {LABELS[role]} ✅** — {detail}  \n_{badge}_")


# -------- Top: agent status cards --------

c1, c2, c3 = st.columns(3)
ss.slot_review_responder = c1.empty()
ss.slot_promo_agent      = c2.empty()
ss.slot_menu_engineer    = c3.empty()

for role in NODE_TO_ROLE:
    ss[f"slot_{role}"].markdown(f"> **{ICONS[role]} {LABELS[role]}** — idle  \n_{display_for(role)}_")

st.divider()

if st.button("▶ Run analysis", type="primary", disabled=ss.sales_running):
    ss.sales_running = True
    for role in NODE_TO_ROLE:
        _light(role, "running", {})
    # Triggered below in _run() — define renderers + slots first
    ss._do_run = True
else:
    ss._do_run = False


# -------- Per-agent live output --------

st.subheader("Per-agent output")
st.caption("Each panel populates the moment its agent finishes — three monitors run concurrently, so the order is whatever each returns first.")

# Three columns, one per agent — each column gets its own placeholder.
col_rev, col_promo, col_menu = st.columns(3)

with col_rev:
    st.markdown("##### 📨 Review Responder — drafted replies (Sonnet 4.6)")
    out_reviews = st.empty()
    out_reviews.caption("_(waiting…)_")

with col_promo:
    st.markdown("##### 🎯 Promo Agent — slow-daypart promotion (Sonnet 4.6)")
    out_promo = st.empty()
    out_promo.caption("_(waiting…)_")

with col_menu:
    st.markdown("##### 📊 Menu Engineer — star / dog / puzzle / plowhorse (Opus 4.6)")
    out_menu = st.empty()
    out_menu.caption("_(waiting…)_")

st.divider()
summary_slot = st.empty()


# -------- Renderers --------

def _render_reviews(slot, state: dict) -> None:
    replies = state.get("review_drafts")
    if replies is None:
        return
    with slot.container():
        if not replies:
            st.caption("No reviews in window.")
            return
        n_esc = sum(1 for r in replies if r.get("escalate"))
        st.caption(f"{len(replies)} replies · {n_esc} escalated to manager")
        # Sort: escalations first, then by rating ascending
        sorted_replies = sorted(replies, key=lambda r: (not r.get("escalate"), r.get("rating", 5)))
        for r in sorted_replies:
            stars = "⭐" * int(r.get("rating", 0))
            badge = "🚨 ESCALATED" if r.get("escalate") else "✓ Auto-send"
            with st.expander(f"{stars}  ·  {badge}", expanded=bool(r.get("escalate"))):
                st.write(r.get("draft", ""))
                st.caption(f"_classification: {r.get('classification','')}_")


def _render_promo(slot, state: dict) -> None:
    promo = state.get("promo")
    if not promo:
        return
    with slot.container():
        st.markdown(f"**{promo.get('promo_name', '')}**")
        st.markdown(f"⏰ {promo.get('slow_window', '')}")
        st.markdown(f"_{promo.get('offer', '')}_")
        st.markdown("**Instagram caption:**")
        st.code(promo.get("instagram_caption", ""), language=None)
        st.caption(f"_Rationale: {promo.get('rationale', '')}_")


def _render_menu(slot, state: dict) -> None:
    cls = state.get("menu_classifications")
    if cls is None:
        return
    with slot.container():
        if not cls:
            st.caption("No classifications produced.")
            return
        order = ["star", "puzzle", "plowhorse", "dog"]
        emoji = {"star": "🌟", "puzzle": "❓", "plowhorse": "🐴", "dog": "🐶"}
        for k in order:
            items = [c for c in cls if c.get("classification") == k]
            if not items:
                continue
            st.markdown(f"**{emoji[k]} {k.title()} ({len(items)})**")
            for it in items:
                st.markdown(f"- **{it['item']}** — {it.get('reason','')}")
                st.caption(f"  &nbsp; _suggestion:_ {it.get('suggestion','')}")
        if state.get("menu_summary"):
            st.caption(f"_{state['menu_summary']}_")


_RENDERERS = {
    "review_responder": (_render_reviews,  out_reviews),
    "promo_agent":      (_render_promo,    out_promo),
    "menu_engineer":    (_render_menu,     out_menu),
}


# -------- Run --------

def _run() -> dict:
    graph = get_graph()
    cfg = {"configurable": {"thread_id": uuid.uuid4().hex}}
    last: dict = {}
    for update in graph.stream({}, config=cfg, stream_mode="updates"):
        for node, payload in update.items():
            if node == "__interrupt__" or not isinstance(payload, dict):
                continue
            last.update(payload)

            if node in NODE_TO_ROLE:
                _light(node, "done", payload)
                renderer, slot = _RENDERERS[node]
                renderer(slot, last)

            if node == "summarize":
                summary_slot.success(last.get("summary", "Done."))

    ss.sales_state = last
    return last


if ss.get("_do_run"):
    _run()
    ss.sales_running = False
    ss._do_run = False
    st.rerun()


# -------- Re-render after rerun (so panels survive) --------

state = ss.sales_state
if state:
    for role, (renderer, slot) in _RENDERERS.items():
        renderer(slot, state)
        # Re-light the agent card too
        _light(role, "done", state)
    if state.get("summary"):
        summary_slot.success(state["summary"])
