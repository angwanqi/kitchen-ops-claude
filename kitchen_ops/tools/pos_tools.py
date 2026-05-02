"""POS data accessors. Used by demand-forecaster and sales-ops agents."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from sqlmodel import select

from kitchen_ops import db
from kitchen_ops.schema import MenuItem, Sale


def sales_summary_last_n_days(n: int = 14) -> dict:
    """Return per-item sold-quantity totals for the last n days, plus daypart split."""
    end = datetime.utcnow()
    start = end - timedelta(days=n)
    with db.session() as s:
        rows = s.exec(
            select(Sale, MenuItem)
            .where(Sale.menu_item_id == MenuItem.id)
            .where(Sale.ts >= start)
        ).all()

    by_item: dict[str, int] = defaultdict(int)
    by_dow: dict[int, int] = defaultdict(int)
    by_daypart: dict[str, int] = defaultdict(int)
    for sale, mi in rows:
        by_item[mi.name] += sale.qty
        by_dow[sale.ts.weekday()] += sale.qty
        by_daypart[sale.daypart] += sale.qty

    return {
        "window_days": n,
        "total_covers": sum(by_item.values()),
        "by_item": dict(sorted(by_item.items(), key=lambda kv: -kv[1])),
        "by_day_of_week": dict(by_dow),
        "by_daypart": dict(by_daypart),
    }


def daypart_breakdown(n: int = 30) -> dict[str, int]:
    """Total qty per daypart over the last n days. Used by promo agent."""
    end = datetime.utcnow()
    start = end - timedelta(days=n)
    with db.session() as s:
        rows = s.exec(select(Sale).where(Sale.ts >= start)).all()
    out: dict[str, int] = defaultdict(int)
    for r in rows:
        out[r.daypart] += r.qty
    return dict(out)


def item_margin_table(n: int = 30) -> list[dict]:
    """For menu engineering: per-item qty sold + revenue + gross margin."""
    end = datetime.utcnow()
    start = end - timedelta(days=n)
    with db.session() as s:
        rows = s.exec(
            select(Sale, MenuItem)
            .where(Sale.menu_item_id == MenuItem.id)
            .where(Sale.ts >= start)
        ).all()

    agg: dict[int, dict] = {}
    for sale, mi in rows:
        a = agg.setdefault(mi.id, {
            "name": mi.name, "category": mi.category,
            "price": mi.price, "cost": mi.cost,
            "qty": 0, "revenue": 0.0,
        })
        a["qty"] += sale.qty
        a["revenue"] += sale.qty * sale.price

    out = []
    for a in agg.values():
        gross = (a["price"] - a["cost"]) * a["qty"]
        margin_pct = (a["price"] - a["cost"]) / a["price"] * 100 if a["price"] else 0
        out.append({**a, "gross_margin": round(gross, 2), "margin_pct": round(margin_pct, 1)})
    return sorted(out, key=lambda r: -r["qty"])
