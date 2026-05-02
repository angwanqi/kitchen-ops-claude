"""Agents for Scene 2 (Daily Ops): forecast → prep → procurement.

Each agent uses with_structured_output(schema) so node outputs are clean Pydantic
objects instead of free-form text. Agents take their input as a plain dict and
return a Pydantic model instance.
"""
from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from kitchen_ops.models import get_model


# ---------- Schemas ----------

class ItemForecast(BaseModel):
    item: str
    predicted_qty: int = Field(description="Predicted units sold tomorrow")


class Forecast(BaseModel):
    predicted_covers: int = Field(description="Total expected covers tomorrow")
    by_item: list[ItemForecast]
    rationale: str = Field(description="One-sentence reasoning for the forecast")


class PrepTask(BaseModel):
    station: str = Field(description="Station: pizza | pasta | grill | cold | pastry | bar")
    item: str
    qty: int
    notes: str = ""


class PrepPlan(BaseModel):
    tasks: list[PrepTask]
    summary: str


class POLine(BaseModel):
    sku: str
    name: str
    unit: str
    qty: float
    unit_price: float


class POBuildResult(BaseModel):
    vendor_id: int
    vendor_name: str
    lines: list[POLine]
    rationale: str = Field(description="Why this vendor was chosen")


# ---------- Agent functions ----------

def forecast_demand(target_date: str, sales_summary: dict) -> Forecast:
    """Predict tomorrow's covers + per-item mix given recent sales history."""
    model = get_model("demand_forecaster", temperature=0.2).with_structured_output(Forecast)
    sys = SystemMessage(content=(
        "You are a demand-forecasting agent for a busy Italian restaurant. "
        "Given recent sales history, predict tomorrow's expected covers and the "
        "per-menu-item quantity mix. Account for day-of-week seasonality "
        "(weekends ~+40%) and daypart patterns. Be specific and use whole integers."
    ))
    usr = HumanMessage(content=(
        f"Target date: {target_date}\n"
        f"Sales summary (last {sales_summary['window_days']} days):\n"
        f"{json.dumps(sales_summary, indent=2)}\n\n"
        "Forecast tomorrow's covers and the top ~15 items by predicted qty. "
        "Include items unlikely to sell only if they appear consistently in history."
    ))
    return model.invoke([sys, usr])


def plan_prep(forecast: Forecast) -> PrepPlan:
    """Convert a forecast into prep tasks per station."""
    model = get_model("prep_planner", temperature=0.2).with_structured_output(PrepPlan)
    sys = SystemMessage(content=(
        "You are a prep-planning agent for an Italian restaurant kitchen. "
        "Convert the forecast into actionable prep tasks per station. "
        "Stations: pizza, pasta, grill, cold (salads/apps), pastry, bar. "
        "Group items by their primary station. Quantities should match the forecast."
    ))
    usr = HumanMessage(content=(
        f"Forecast:\n{forecast.model_dump_json(indent=2)}\n\n"
        "Output a prep task per item, with the right station and quantity."
    ))
    return model.invoke([sys, usr])


def draft_purchase_order(quotes: list[dict]) -> POBuildResult:
    """Draft a PO from per-shortage vendor quotes. The agent picks ONE vendor."""
    model = get_model("procurement_agent", temperature=0.2).with_structured_output(POBuildResult)
    sys = SystemMessage(content=(
        "You are a procurement agent. Given vendor quotes for ingredient shortages, "
        "select a SINGLE vendor that maximizes coverage at lowest total cost. "
        "Prefer vendors carrying more line items even at slightly higher prices "
        "(consolidating saves delivery costs). Use ONLY the vendor IDs and prices "
        "shown in the quotes. Round qty to 2 decimal places."
    ))
    usr = HumanMessage(content=(
        f"Vendor quotes for each shortage:\n{json.dumps(quotes, indent=2)}\n\n"
        "Pick one vendor. Build the PO lines using their prices. "
        "Include a one-sentence rationale for the choice."
    ))
    return model.invoke([sys, usr])
