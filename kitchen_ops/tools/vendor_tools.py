"""Vendor quote helpers."""
from __future__ import annotations

from sqlmodel import select

from kitchen_ops import db
from kitchen_ops.schema import InventoryItem, Vendor, VendorPrice


def quotes_for_shortages(shortages: list[dict]) -> list[dict]:
    """For each shortage, return vendor quotes (price, prev_price, delta%) sorted cheapest first.

    Output: [{sku, name, unit, needed, shortfall, quotes: [{vendor_id, vendor_name, price, prev_price, delta_pct}, ...]}]
    """
    if not shortages:
        return []
    skus = [s["sku"] for s in shortages]
    with db.session() as s:
        rows = s.exec(
            select(VendorPrice, Vendor, InventoryItem)
            .where(VendorPrice.vendor_id == Vendor.id)
            .where(VendorPrice.inventory_item_id == InventoryItem.id)
            .where(InventoryItem.sku.in_(skus))
        ).all()

    by_sku: dict[str, list[dict]] = {sku: [] for sku in skus}
    for vp, v, inv in rows:
        delta = ((vp.price - vp.prev_price) / vp.prev_price * 100) if vp.prev_price else 0.0
        by_sku[inv.sku].append({
            "vendor_id": v.id,
            "vendor_name": v.name,
            "price": vp.price,
            "prev_price": vp.prev_price,
            "delta_pct": round(delta, 1),
        })

    out = []
    for sh in shortages:
        sh = dict(sh)
        sh["quotes"] = sorted(by_sku.get(sh["sku"], []), key=lambda q: q["price"])
        out.append(sh)
    return out


def best_single_vendor(quotes: list[dict]) -> dict:
    """Pick the vendor that can fulfill the most line items at the lowest total cost.

    Returns {vendor_id, vendor_name, lines: [{sku, name, unit, qty, unit_price, prev_price, delta_pct}], total, max_delta_pct, missing_skus}
    """
    if not quotes:
        return {"vendor_id": None, "vendor_name": None, "lines": [], "total": 0.0, "max_delta_pct": 0.0, "missing_skus": []}

    # Map vendor_id -> coverage and cost
    candidates: dict[int, dict] = {}
    for q in quotes:
        for quote in q["quotes"]:
            vid = quote["vendor_id"]
            entry = candidates.setdefault(vid, {
                "vendor_id": vid, "vendor_name": quote["vendor_name"],
                "lines": [], "total": 0.0, "max_delta_pct": 0.0, "covered_skus": set(),
            })
            qty = max(q["shortfall"], 0)
            line = {
                "sku": q["sku"], "name": q["name"], "unit": q["unit"], "qty": round(qty, 2),
                "unit_price": quote["price"], "prev_price": quote["prev_price"], "delta_pct": quote["delta_pct"],
            }
            entry["lines"].append(line)
            entry["total"] += qty * quote["price"]
            entry["max_delta_pct"] = max(entry["max_delta_pct"], abs(quote["delta_pct"]))
            entry["covered_skus"].add(q["sku"])

    needed_skus = {q["sku"] for q in quotes}

    # Pick the vendor that covers the most skus; tiebreak on total cost.
    best = max(candidates.values(), key=lambda c: (len(c["covered_skus"]), -c["total"]))
    best["missing_skus"] = sorted(needed_skus - best["covered_skus"])
    best["covered_skus"] = sorted(best["covered_skus"])
    best["total"] = round(best["total"], 2)
    return best
