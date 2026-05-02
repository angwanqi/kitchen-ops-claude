"""Scene 2 — Daily Ops StateGraph.

Pattern: sequential chain with a human-in-the-loop interrupt at the approval gate.

  forecast → plan_prep → aggregate_needs → check_inventory
                                                    │
                                          (no shortage) → END
                                          (shortage) → get_quotes → draft_po → approval_gate
                                                                                     │
                                                                          (auto OK) → commit_po → END
                                                                          (interrupt) → wait → resume → commit/END

The interrupt fires when total > $500 OR max_price_delta_pct > 10. In the seeded
data, two vendor prices recently jumped ~13%, so the gate trips for tomato_sauce
or mozzarella shortages — making the demo deterministic.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Optional, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from sqlmodel import select

from kitchen_ops import config, db
from kitchen_ops.agents.ops import draft_purchase_order, forecast_demand, plan_prep
from kitchen_ops.graphs.common import get_checkpointer
from kitchen_ops.schema import PurchaseOrder
from kitchen_ops.tools import inventory_tools, pos_tools, vendor_tools


class OpsState(TypedDict, total=False):
    target_date: str
    sales_summary: dict
    forecast: dict
    prep_plan: dict
    needs: dict
    shortages: list
    quotes: list
    draft_po: Optional[dict]
    approval_decision: Optional[dict]
    final_po_id: Optional[int]


# ---------- Nodes ----------

def n_forecast(state: OpsState) -> dict:
    target = state.get("target_date") or (date.today() + timedelta(days=1)).isoformat()
    summary = pos_tools.sales_summary_last_n_days(14)
    fc = forecast_demand(target, summary)
    return {
        "target_date": target,
        "sales_summary": summary,
        "forecast": fc.model_dump(),
    }


def n_plan_prep(state: OpsState) -> dict:
    from kitchen_ops.agents.ops import Forecast
    fc = Forecast.model_validate(state["forecast"])
    pp = plan_prep(fc)
    return {"prep_plan": pp.model_dump()}


def n_aggregate_needs(state: OpsState) -> dict:
    fc = state["forecast"]
    by_item = {b["item"]: b["predicted_qty"] for b in fc["by_item"]}
    needs = inventory_tools.aggregate_needs(by_item)
    return {"needs": needs}


def n_check_inventory(state: OpsState) -> dict:
    shortages = inventory_tools.shortages_for(state["needs"])
    return {"shortages": shortages}


def n_get_quotes(state: OpsState) -> dict:
    quotes = vendor_tools.quotes_for_shortages(state["shortages"])
    return {"quotes": quotes}


def n_draft_po(state: OpsState) -> dict:
    result = draft_purchase_order(state["quotes"])
    # Recompute total deterministically from agent-chosen lines + look up delta_pct from quotes
    sku_to_max_delta = {}
    for q in state["quotes"]:
        for vq in q["quotes"]:
            if vq["vendor_id"] == result.vendor_id:
                sku_to_max_delta[q["sku"]] = abs(vq["delta_pct"])
                break

    total = round(sum(line.qty * line.unit_price for line in result.lines), 2)
    max_delta = max((sku_to_max_delta.get(line.sku, 0.0) for line in result.lines), default=0.0)

    po = result.model_dump()
    po["total"] = total
    po["max_price_delta_pct"] = max_delta
    return {"draft_po": po}


def n_approval_gate(state: OpsState) -> dict:
    po = state.get("draft_po") or {}
    total = po.get("total", 0.0)
    max_delta = po.get("max_price_delta_pct", 0.0)

    if total > config.PO_APPROVAL_THRESHOLD_USD or max_delta > config.PRICE_DELTA_INTERRUPT_PCT:
        # Pause and wait for a manager to approve via the Streamlit UI.
        decision = interrupt({
            "po": po,
            "reason": ("price_drift" if max_delta > config.PRICE_DELTA_INTERRUPT_PCT else "amount"),
            "policy": {
                "approval_threshold_usd": config.PO_APPROVAL_THRESHOLD_USD,
                "price_delta_interrupt_pct": config.PRICE_DELTA_INTERRUPT_PCT,
            },
        })
        return {"approval_decision": decision}

    return {"approval_decision": {"approved": True, "approver": "auto", "note": "below thresholds"}}


def n_commit_po(state: OpsState) -> dict:
    po = state["draft_po"]
    decision = state.get("approval_decision") or {}
    with db.session() as s:
        row = PurchaseOrder(
            vendor_id=po["vendor_id"],
            total=po["total"],
            max_price_delta_pct=po["max_price_delta_pct"],
            status="approved" if decision.get("approved") else "rejected",
            approved_by=decision.get("approver", ""),
            lines_json=json.dumps(po["lines"]),
        )
        s.add(row)
        s.commit()
        s.refresh(row)
        return {"final_po_id": row.id}


# ---------- Routing ----------

def _has_shortage(state: OpsState) -> str:
    return "shortage" if state.get("shortages") else "no_shortage"


def _approved(state: OpsState) -> str:
    return "approved" if (state.get("approval_decision") or {}).get("approved") else "rejected"


# ---------- Build ----------

_compiled = None


def get_graph():
    global _compiled
    if _compiled is None:
        g = StateGraph(OpsState)
        g.add_node("forecast", n_forecast)
        g.add_node("plan_prep", n_plan_prep)
        g.add_node("aggregate_needs", n_aggregate_needs)
        g.add_node("check_inventory", n_check_inventory)
        g.add_node("get_quotes", n_get_quotes)
        g.add_node("draft_po", n_draft_po)
        g.add_node("approval_gate", n_approval_gate)
        g.add_node("commit_po", n_commit_po)

        g.add_edge(START, "forecast")
        g.add_edge("forecast", "plan_prep")
        g.add_edge("plan_prep", "aggregate_needs")
        g.add_edge("aggregate_needs", "check_inventory")
        g.add_conditional_edges("check_inventory", _has_shortage, {
            "no_shortage": END,
            "shortage": "get_quotes",
        })
        g.add_edge("get_quotes", "draft_po")
        g.add_edge("draft_po", "approval_gate")
        g.add_conditional_edges("approval_gate", _approved, {
            "approved": "commit_po",
            "rejected": END,
        })
        g.add_edge("commit_po", END)

        _compiled = g.compile(checkpointer=get_checkpointer())
    return _compiled
