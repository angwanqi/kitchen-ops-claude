"""Scene 1 — Onboarding StateGraph.

Pattern: parallel fan-out via Send API.

  vision_extract ──fan_out──► price_benchmark ─┐
                          ──► write_descriptions┼──► merge ──► persist ──► END
                          ──► tag_allergens    ─┤
                          ──► classify_categories┘

Each enricher writes to a DIFFERENT state key, so no reducer is needed (disjoint
merge). The merge node combines them by item name.

Send picklability: payloads must be JSON-serializable when SqliteSaver checkpoints
state. We pass dict-shaped data (no Pydantic model instances), and the image as
a *path* (not bytes).
"""
from __future__ import annotations

from typing import Optional, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from sqlmodel import select

from kitchen_ops import db
from kitchen_ops.agents.onboarding import (
    benchmark_prices, classify_categories, extract_menu_from_image,
    tag_allergens, write_descriptions,
)
from kitchen_ops.graphs.common import get_checkpointer
from kitchen_ops.schema import MenuItem


class OnboardingState(TypedDict, total=False):
    image_path: str
    raw_items: list[dict]            # [{name, price, raw_text}]
    pricing: list[dict]              # [{item, market_band, note}]
    descriptions: dict[str, str]
    allergens: dict[str, list[str]]
    categories: dict[str, str]
    final_menu: list[dict]
    persisted_count: int


# ---------- Nodes ----------

def n_vision_extract(state: OnboardingState) -> dict:
    extract = extract_menu_from_image(state["image_path"])
    return {"raw_items": [it.model_dump() for it in extract.items]}


def fan_out(state: OnboardingState) -> list[Send]:
    items = state["raw_items"]
    payload = {"items": items}
    return [
        Send("price_benchmarker",    payload),
        Send("description_writer",   payload),
        Send("allergen_tagger",      payload),
        Send("category_classifier",  payload),
    ]


def n_price_benchmarker(payload: dict) -> dict:
    res = benchmark_prices(payload["items"])
    return {"pricing": [v.model_dump() for v in res.verdicts]}


def n_description_writer(payload: dict) -> dict:
    res = write_descriptions(payload["items"])
    return {"descriptions": {d.item: d.description for d in res.items}}


def n_allergen_tagger(payload: dict) -> dict:
    res = tag_allergens(payload["items"])
    return {"allergens": {a.item: a.allergens for a in res.items}}


def n_category_classifier(payload: dict) -> dict:
    res = classify_categories(payload["items"])
    return {"categories": {c.item: c.category for c in res.items}}


def _normalize(name: str) -> str:
    """Loose key for lookups when an agent decorated the item name (e.g. appended price)."""
    import re
    n = name.lower().strip()
    n = re.sub(r"\$\s*\d+(\.\d+)?", "", n)  # strip "$10" or "$4.5"
    n = re.sub(r"\s+", " ", n).strip(" -—·")
    return n


def _lookup(table: dict, name: str, key: str = "") -> dict | str | list:
    """Lookup with normalized fallback. Returns table[name][key] or sane default."""
    val = table.get(name)
    if val is None:
        norm_table = {_normalize(k): v for k, v in table.items()}
        val = norm_table.get(_normalize(name))
    if val is None:
        return [] if key == "" else ("" if isinstance(table.get(next(iter(table), ""), {}), dict) else "")
    if key:
        return val.get(key, "") if isinstance(val, dict) else val
    return val


def n_merge(state: OnboardingState) -> dict:
    raw = state.get("raw_items") or []
    pricing = {p["item"]: p for p in (state.get("pricing") or [])}
    descs = state.get("descriptions") or {}
    allergens = state.get("allergens") or {}
    cats = state.get("categories") or {}

    # Pre-normalize keys to tolerate agents that decorate names (e.g. "Bruschetta $10").
    pricing_norm = {_normalize(k): v for k, v in pricing.items()}
    descs_norm = {_normalize(k): v for k, v in descs.items()}
    allergens_norm = {_normalize(k): v for k, v in allergens.items()}
    cats_norm = {_normalize(k): v for k, v in cats.items()}

    merged = []
    for item in raw:
        name = item["name"]
        nk = _normalize(name)
        verdict = pricing.get(name) or pricing_norm.get(nk) or {}
        merged.append({
            "name": name,
            "price": item.get("price"),
            "category": cats.get(name) or cats_norm.get(nk) or "entree",
            "description": descs.get(name) or descs_norm.get(nk) or "",
            "allergens": allergens.get(name) or allergens_norm.get(nk) or [],
            "pricing_note": verdict.get("market_band", ""),
            "pricing_rationale": verdict.get("note", ""),
        })
    return {"final_menu": merged}


def n_persist(state: OnboardingState) -> dict:
    """Idempotent: skip items whose name already exists in the menu."""
    items = state.get("final_menu") or []
    n_new = 0
    with db.session() as s:
        existing = {m.name for m in s.exec(select(MenuItem)).all()}
        for item in items:
            if item["name"] in existing:
                continue
            s.add(MenuItem(
                name=item["name"],
                description=item.get("description", ""),
                price=float(item.get("price") or 0.0),
                cost=float(item.get("price") or 0.0) * 0.30,  # demo placeholder
                category=item.get("category", "entree"),
                allergens=",".join(item.get("allergens") or []),
            ))
            existing.add(item["name"])
            n_new += 1
        s.commit()
    return {"persisted_count": n_new}


# ---------- Build ----------

_compiled = None


def get_graph():
    global _compiled
    if _compiled is None:
        g = StateGraph(OnboardingState)
        g.add_node("vision_extract", n_vision_extract)
        g.add_node("price_benchmarker", n_price_benchmarker)
        g.add_node("description_writer", n_description_writer)
        g.add_node("allergen_tagger", n_allergen_tagger)
        g.add_node("category_classifier", n_category_classifier)
        g.add_node("merge", n_merge)
        g.add_node("persist", n_persist)

        g.add_edge(START, "vision_extract")
        # Send-based fan-out spawns 4 parallel branches
        g.add_conditional_edges(
            "vision_extract", fan_out,
            ["price_benchmarker", "description_writer", "allergen_tagger", "category_classifier"],
        )
        # All four flow into merge (LangGraph waits for all upstream)
        g.add_edge("price_benchmarker", "merge")
        g.add_edge("description_writer", "merge")
        g.add_edge("allergen_tagger", "merge")
        g.add_edge("category_classifier", "merge")
        g.add_edge("merge", "persist")
        g.add_edge("persist", END)

        _compiled = g.compile(checkpointer=get_checkpointer())
    return _compiled
