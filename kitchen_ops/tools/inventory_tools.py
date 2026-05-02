"""Inventory + recipe accessors."""
from __future__ import annotations

from collections import defaultdict

from sqlmodel import select

from kitchen_ops import db
from kitchen_ops.schema import InventoryItem, MenuItem, RecipeIngredient


def current_stock() -> dict[str, dict]:
    """All inventory items keyed by SKU."""
    with db.session() as s:
        rows = s.exec(select(InventoryItem)).all()
    return {
        r.sku: {
            "id": r.id, "sku": r.sku, "name": r.name, "unit": r.unit,
            "on_hand": r.on_hand, "par_level": r.par_level, "reorder_point": r.reorder_point,
        }
        for r in rows
    }


def aggregate_needs(forecast_by_item: dict[str, int]) -> dict[str, dict]:
    """Multiply forecast qty by recipes to get per-SKU needs.

    Returns: {sku: {needed: float, unit: str, name: str}}
    """
    with db.session() as s:
        menu_rows = s.exec(select(MenuItem)).all()
        name_to_id = {m.name: m.id for m in menu_rows}
        recipes = s.exec(
            select(RecipeIngredient, InventoryItem)
            .where(RecipeIngredient.inventory_item_id == InventoryItem.id)
        ).all()

    by_menu_id: dict[int, list[tuple]] = defaultdict(list)
    for ri, inv in recipes:
        by_menu_id[ri.menu_item_id].append((inv.sku, ri.qty, ri.unit, inv.name))

    needs: dict[str, dict] = {}
    for item_name, qty in forecast_by_item.items():
        mid = name_to_id.get(item_name)
        if mid is None:
            continue
        for sku, per, unit, sku_name in by_menu_id.get(mid, []):
            n = needs.setdefault(sku, {"needed": 0.0, "unit": unit, "name": sku_name})
            n["needed"] += per * qty
    return needs


def shortages_for(needs: dict[str, dict]) -> list[dict]:
    """Compare needs to current on-hand, return rows where on_hand < needed."""
    stock = current_stock()
    out = []
    for sku, info in needs.items():
        s = stock.get(sku)
        if not s:
            continue
        if s["on_hand"] < info["needed"]:
            out.append({
                "sku": sku,
                "name": info["name"],
                "unit": info["unit"],
                "needed": round(info["needed"], 2),
                "on_hand": s["on_hand"],
                "shortfall": round(info["needed"] - s["on_hand"], 2),
                "par_level": s["par_level"],
            })
    return sorted(out, key=lambda r: -r["shortfall"])
