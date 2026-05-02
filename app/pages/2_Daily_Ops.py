"""Scene 2 — Daily Ops with HITL approval gate."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import streamlit as st
from langgraph.types import Command

from kitchen_ops import config
from kitchen_ops.graphs.ops_graph import get_graph
from kitchen_ops.models import display_for
from components.agent_timeline import grid, render

st.set_page_config(page_title="Daily Ops", page_icon="📋", layout="wide")
st.title("📋 Scene 2 — Daily Ops")
st.caption("Pattern: sequential chain with **human-in-the-loop** approval gate")

AGENT_ROLES = [
    ("demand_forecaster",  "Demand Forecaster"),
    ("prep_planner",       "Prep Planner"),
    ("inventory_checker",  "Inventory Checker"),
    ("procurement_agent",  "Procurement Agent"),
]
NODE_TO_ROLE = {
    "forecast":         "demand_forecaster",
    "plan_prep":        "prep_planner",
    "check_inventory":  "inventory_checker",
    "draft_po":         "procurement_agent",
}


# -------- Session state --------

ss = st.session_state
ss.setdefault("ops_thread_id", None)
ss.setdefault("ops_phase", "idle")  # idle | running | awaiting_approval | done
ss.setdefault("ops_state", {})
ss.setdefault("ops_interrupt", None)


def _new_run() -> None:
    ss.ops_thread_id = uuid.uuid4().hex
    ss.ops_phase = "running"
    ss.ops_state = {}
    ss.ops_interrupt = None


def _config() -> dict:
    return {"configurable": {"thread_id": ss.ops_thread_id}}


# -------- UI --------

target = (date.today() + timedelta(days=1)).isoformat()
left, right = st.columns([1, 2])
with left:
    st.metric("Planning for", target)
    btn = st.button("▶ Plan tomorrow", type="primary", use_container_width=True, disabled=(ss.ops_phase == "running"))
with right:
    st.markdown(
        f"Approval gate fires if PO total > **${config.PO_APPROVAL_THRESHOLD_USD:,.0f}** "
        f"or any line has price drift > **{config.PRICE_DELTA_INTERRUPT_PCT:.0f}%** vs last week."
    )

st.divider()

st.subheader("Agents")
slots = grid(AGENT_ROLES)

st.divider()

# -------- Per-agent live output --------

st.subheader("Per-agent output")
st.caption("Each panel populates the moment its agent finishes — watch the chain progress step by step.")

st.markdown("##### 🔮 Demand Forecaster — predicted covers + per-item mix")
out_forecast = st.empty()
out_forecast.caption("_(waiting…)_")

st.markdown("##### 🍳 Prep Planner — tasks per kitchen station")
out_prep = st.empty()
out_prep.caption("_(waiting…)_")

st.markdown("##### 📦 Inventory Checker — shortages vs on-hand stock")
out_inventory = st.empty()
out_inventory.caption("_(waiting…)_")

st.markdown("##### 💳 Procurement Agent — drafted purchase order (Opus 4.7)")
out_procurement = st.empty()
out_procurement.caption("_(waiting…)_")

st.divider()


# -------- Renderers --------

def _render_forecast(slot, state: dict) -> None:
    fc = state.get("forecast")
    if not fc:
        return
    with slot.container():
        c1, c2 = st.columns([1, 3])
        c1.metric("Predicted covers", fc["predicted_covers"])
        c2.markdown(f"_{fc['rationale']}_")
        st.dataframe(fc["by_item"], use_container_width=True, hide_index=True, height=240)


def _render_prep(slot, state: dict) -> None:
    pp = state.get("prep_plan")
    if not pp:
        return
    with slot.container():
        st.caption(f"_{pp.get('summary','')}_")
        # Group by station for readability
        tasks = pp.get("tasks", [])
        st.dataframe(tasks, use_container_width=True, hide_index=True, height=240)


def _render_inventory(slot, state: dict) -> None:
    sh = state.get("shortages")
    if sh is None:
        return
    with slot.container():
        if sh:
            st.warning(f"{len(sh)} ingredient shortage(s) detected for tomorrow's prep.")
            st.dataframe(sh, use_container_width=True, hide_index=True)
        else:
            st.success("No shortages — on-hand inventory covers the prep plan. PO step will be skipped.")


def _render_procurement(slot, state: dict) -> None:
    po = state.get("draft_po")
    if not po:
        return
    with slot.container():
        c1, c2, c3 = st.columns(3)
        c1.metric("Vendor", po["vendor_name"])
        c2.metric("Total", f"${po['total']:.2f}")
        c3.metric("Max drift", f"{po['max_price_delta_pct']:.1f}%")
        st.caption(f"_Rationale: {po.get('rationale','')}_")
        st.dataframe(po["lines"], use_container_width=True, hide_index=True)


_RENDERERS = {
    "demand_forecaster": (_render_forecast,    out_forecast),
    "prep_planner":      (_render_prep,        out_prep),
    "inventory_checker": (_render_inventory,   out_inventory),
    "procurement_agent": (_render_procurement, out_procurement),
}


def _stream_until_pause(input_or_cmd) -> None:
    """Drive graph.stream synchronously, lighting up agent slots as nodes complete."""
    graph = get_graph()
    cfg = _config()
    for update in graph.stream(input_or_cmd, config=cfg, stream_mode="updates"):
        for node_name, payload in update.items():
            if node_name == "__interrupt__" or not isinstance(payload, dict):
                continue

            ss.ops_state.update(payload)
            role = NODE_TO_ROLE.get(node_name)

            if role:
                # Status badge
                detail = ""
                if node_name == "forecast" and "forecast" in payload:
                    detail = f"{payload['forecast']['predicted_covers']} covers predicted"
                elif node_name == "plan_prep" and "prep_plan" in payload:
                    detail = f"{len(payload['prep_plan']['tasks'])} prep tasks"
                elif node_name == "check_inventory":
                    n = len(payload.get("shortages") or [])
                    detail = f"{n} shortage(s)" if n else "no shortages"
                elif node_name == "draft_po" and "draft_po" in payload:
                    po = payload["draft_po"]
                    detail = f"${po['total']:.2f} · drift {po['max_price_delta_pct']:.1f}%"
                render(slots[role], role=role, label=dict(AGENT_ROLES)[role], state="done", detail=detail)

                # Per-agent output panel
                renderer, slot = _RENDERERS[role]
                renderer(slot, ss.ops_state)

    # After the stream ends, check whether we've paused at an interrupt
    state = graph.get_state(cfg)
    pending_interrupts = [i for t in state.tasks for i in (t.interrupts or [])]
    if pending_interrupts:
        ss.ops_interrupt = pending_interrupts[0].value
        ss.ops_phase = "awaiting_approval"
    else:
        ss.ops_phase = "done"


# -------- Action handlers --------

if btn:
    _new_run()
    render(slots["demand_forecaster"], role="demand_forecaster", label="Demand Forecaster", state="running")
    _stream_until_pause({"target_date": target})
    st.rerun()


# Re-render per-agent panels after a Streamlit rerun (so they survive)
if ss.ops_state:
    for role, (renderer, slot) in _RENDERERS.items():
        renderer(slot, ss.ops_state)


# -------- Approval modal --------

if ss.ops_phase == "awaiting_approval" and ss.ops_interrupt:
    intr = ss.ops_interrupt
    po = intr["po"]
    reason = intr["reason"]
    st.warning(
        f"⏸ **Approval required** — gate tripped on **{reason.replace('_', ' ')}**. "
        f"Threshold: ${intr['policy']['approval_threshold_usd']:.0f} or "
        f"{intr['policy']['price_delta_interrupt_pct']:.0f}% drift."
    )

    c1, c2 = st.columns([2, 1])
    with c1:
        st.markdown(f"### Draft PO — {po['vendor_name']}")
        st.markdown(f"**Total:** ${po['total']:.2f}  ·  **Max line drift:** {po['max_price_delta_pct']:.1f}%")
        st.dataframe(po["lines"], use_container_width=True, hide_index=True)
        st.caption(f"_Procurement rationale:_ {po.get('rationale', '')}")
    with c2:
        approver = st.text_input("Approver", value="Demo Manager")
        a, b = st.columns(2)
        if a.button("✅ Approve", type="primary", use_container_width=True):
            ss.ops_phase = "running"
            _stream_until_pause(Command(resume={"approved": True, "approver": approver}))
            st.rerun()
        if b.button("✖ Reject", use_container_width=True):
            ss.ops_phase = "running"
            _stream_until_pause(Command(resume={"approved": False, "approver": approver}))
            st.rerun()


# -------- Final summary --------

if ss.ops_phase == "done" and ss.ops_state:
    state = ss.ops_state
    decision = state.get("approval_decision") or {}
    if state.get("final_po_id"):
        approver = decision.get("approver", "auto")
        st.success(f"✅ Purchase order **#{state['final_po_id']}** committed (approved by **{approver}**).")
    elif decision.get("approved") is False:
        st.error(f"PO rejected by {decision.get('approver', 'manager')}. Chain ended without committing.")
    elif not state.get("shortages"):
        st.success("Run complete — no shortages, no PO needed.")
    else:
        st.info("Run complete.")
