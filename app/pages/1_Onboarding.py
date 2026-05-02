"""Scene 1 — Onboarding with parallel fan-out."""
from __future__ import annotations

import uuid

import streamlit as st

from kitchen_ops import config
from kitchen_ops.graphs.onboarding_graph import get_graph
from kitchen_ops.models import display_for

st.set_page_config(page_title="Onboarding", page_icon="🍕", layout="wide")
st.title("🍕 Scene 1 — Onboarding")
st.caption("Pattern: **parallel fan-out** (LangGraph Send API) — 1 vision agent + 4 enrichers in parallel + merger.")

SAMPLE_IMAGE = config.SEED_DIR / "menu_photo.jpg"

VISION_ROLE = ("vision_extractor", "Vision Extractor")
ENRICHERS = [
    ("price_benchmarker",   "Price Benchmarker"),
    ("description_writer",  "Description Writer"),
    ("allergen_tagger",     "Allergen Tagger"),
    ("category_classifier", "Category Classifier"),
]
ALL_AGENT_ROLES = ["vision_extractor"] + [r for r, _ in ENRICHERS]

ss = st.session_state
ss.setdefault("ob_state", None)
ss.setdefault("ob_running", False)


def _idle(slot, role: str, label: str) -> None:
    slot.markdown(f"> **{label}** — idle  \n_{display_for(role)}_")


def _running(slot, role: str, label: str) -> None:
    slot.info(f"**{label}** — running…  \n_{display_for(role)}_")


def _done(slot, role: str, label: str, detail: str) -> None:
    slot.success(f"**{label} ✅** — {detail}  \n_{display_for(role)}_")


# -------- Layout: image + controls --------

img_col, ctrl_col = st.columns([1, 2])
with img_col:
    if SAMPLE_IMAGE.exists():
        st.image(str(SAMPLE_IMAGE), caption="Sample menu (data/seed/menu_photo.jpg)", use_container_width=True)
    else:
        st.warning("Sample menu image missing. Run `python -m data.seed --reset` to regenerate.")

with ctrl_col:
    st.markdown(
        "Click the button to onboard this menu. Five agents collaborate:  \n"
        "1. **Vision Extractor** reads items + prices from the photo  \n"
        "2-5. **Four enrichers** run in parallel (pricing, descriptions, allergens, categories)  \n"
        "6. A **merger** combines the parallel outputs by item name  \n"
        "7. A **persister** writes the new items to the menu DB"
    )
    btn = st.button("▶ Onboard sample menu", type="primary", disabled=ss.ob_running)

st.divider()

# -------- Agent timeline --------

st.subheader("1. Vision (single)")
vision_slot = st.empty()
_idle(vision_slot, *VISION_ROLE)

st.subheader("2. Enrichers (parallel)")
enr_cols = st.columns(4)
enr_slots = {}
for i, (role, label) in enumerate(ENRICHERS):
    with enr_cols[i]:
        slot = st.empty()
        enr_slots[role] = slot
        _idle(slot, role, label)

st.subheader("3. Merge + persist")
merge_slot = st.empty()
merge_slot.markdown("> **Merger / Persister** — idle  \n_pure Python (no LLM)_")

st.divider()

# -------- Per-agent live output --------

st.subheader("Per-agent output")
st.caption("Each panel populates the moment its agent finishes — watch the parallel enrichers fill in concurrently.")

# One placeholder per agent. Pre-render an empty 'waiting' state so the layout
# doesn't shift when results arrive.
out_slots: dict[str, "st.delta_generator.DeltaGenerator"] = {}

st.markdown("##### 🔍 Vision Extractor — raw items extracted from the photo")
out_slots["vision_extractor"] = st.empty()
out_slots["vision_extractor"].caption("_(waiting…)_")

c1, c2 = st.columns(2)
with c1:
    st.markdown("##### 💰 Price Benchmarker — verdicts vs market")
    out_slots["price_benchmarker"] = st.empty()
    out_slots["price_benchmarker"].caption("_(waiting…)_")

    st.markdown("##### 🧪 Allergen Tagger — likely allergens per item")
    out_slots["allergen_tagger"] = st.empty()
    out_slots["allergen_tagger"].caption("_(waiting…)_")

with c2:
    st.markdown("##### ✍️ Description Writer — generated menu copy")
    out_slots["description_writer"] = st.empty()
    out_slots["description_writer"].caption("_(waiting…)_")

    st.markdown("##### 🏷️ Category Classifier — appetizer / entree / dessert / drink")
    out_slots["category_classifier"] = st.empty()
    out_slots["category_classifier"].caption("_(waiting…)_")

st.divider()
result_area = st.container()


# -------- Renderers for each agent's output --------

def _render_vision(slot, payload: dict) -> None:
    items = payload.get("raw_items", [])
    with slot.container():
        if items:
            st.dataframe(items, use_container_width=True, hide_index=True)
        else:
            st.warning("No items extracted.")


def _render_pricing(slot, payload: dict) -> None:
    rows = payload.get("pricing", [])
    band_emoji = {"below": "⬇️", "on-market": "⚖️", "above": "⬆️"}
    decorated = [
        {"item": r["item"], "verdict": f"{band_emoji.get(r.get('market_band',''), '·')} {r.get('market_band','')}",
         "note": r.get("note", "")}
        for r in rows
    ]
    with slot.container():
        if decorated:
            st.dataframe(decorated, use_container_width=True, hide_index=True)
        else:
            st.warning("No verdicts.")


def _render_descriptions(slot, payload: dict) -> None:
    descs = payload.get("descriptions", {})
    with slot.container():
        if descs:
            for name, text in descs.items():
                st.markdown(f"**{name}** — {text}")
        else:
            st.warning("No descriptions.")


def _render_allergens(slot, payload: dict) -> None:
    allergens = payload.get("allergens", {})
    with slot.container():
        if allergens:
            for name, tags in allergens.items():
                pills = " ".join(f"`{a}`" for a in (tags or [])) or "_no common allergens_"
                st.markdown(f"**{name}** &nbsp; {pills}")
        else:
            st.warning("No allergen data.")


def _render_categories(slot, payload: dict) -> None:
    cats = payload.get("categories", {})
    with slot.container():
        if cats:
            cat_emoji = {"appetizer": "🥗", "entree": "🍝", "dessert": "🍰", "drink": "🥂"}
            rows = [{"item": k, "category": f"{cat_emoji.get(v, '·')} {v}"} for k, v in cats.items()]
            st.dataframe(rows, use_container_width=True, hide_index=True)
        else:
            st.warning("No categories.")


_RENDERERS = {
    "vision_extractor":    _render_vision,
    "price_benchmarker":   _render_pricing,
    "description_writer":  _render_descriptions,
    "allergen_tagger":     _render_allergens,
    "category_classifier": _render_categories,
}


# -------- Run --------

def _stream() -> dict:
    graph = get_graph()
    cfg = {"configurable": {"thread_id": uuid.uuid4().hex}}
    last: dict = {}
    for update in graph.stream({"image_path": str(SAMPLE_IMAGE)}, config=cfg, stream_mode="updates"):
        for node, payload in update.items():
            if node == "__interrupt__" or not isinstance(payload, dict):
                continue
            last.update(payload)

            if node == "vision_extract":
                n = len(payload.get("raw_items", []))
                _done(vision_slot, *VISION_ROLE, detail=f"{n} items extracted")
                _RENDERERS["vision_extractor"](out_slots["vision_extractor"], payload)
                # Light all enrichers as 'running' so the parallel fan-out is visible
                for role, label in ENRICHERS:
                    _running(enr_slots[role], role, label)

            elif node in {"price_benchmarker", "description_writer", "allergen_tagger", "category_classifier"}:
                role = node
                label = dict(ENRICHERS)[role]
                if role == "price_benchmarker":
                    detail = f"{len(payload.get('pricing', []))} verdicts"
                elif role == "description_writer":
                    detail = f"{len(payload.get('descriptions', {}))} descriptions"
                elif role == "allergen_tagger":
                    detail = f"{len(payload.get('allergens', {}))} tagged"
                else:
                    detail = f"{len(payload.get('categories', {}))} classified"
                _done(enr_slots[role], role, label, detail=detail)
                _RENDERERS[role](out_slots[role], payload)

            elif node == "merge":
                merge_slot.info("**Merger** — combining outputs by item name…")

            elif node == "persist":
                n = payload.get("persisted_count", 0)
                merge_slot.success(f"**Persister ✅** — {n} new menu items added (idempotent skip on duplicates)")

    return last


if btn:
    ss.ob_running = True
    _running(vision_slot, *VISION_ROLE)
    ss.ob_state = _stream()
    ss.ob_running = False
    st.rerun()


# -------- After-the-fact rendering (re-display per-agent panels on rerun) --------

state = ss.ob_state
if state:
    # Re-populate per-agent panels so they survive a Streamlit rerun
    if state.get("raw_items") is not None:
        _RENDERERS["vision_extractor"](out_slots["vision_extractor"], state)
    if state.get("pricing") is not None:
        _RENDERERS["price_benchmarker"](out_slots["price_benchmarker"], state)
    if state.get("descriptions") is not None:
        _RENDERERS["description_writer"](out_slots["description_writer"], state)
    if state.get("allergens") is not None:
        _RENDERERS["allergen_tagger"](out_slots["allergen_tagger"], state)
    if state.get("categories") is not None:
        _RENDERERS["category_classifier"](out_slots["category_classifier"], state)

    with result_area:
        st.subheader("Final structured menu")
        st.caption("This is what the merger produced from the 5 parallel outputs above.")
        rows = []
        for r in (state.get("final_menu") or []):
            row = dict(r)
            row["allergens"] = ", ".join(row.get("allergens") or [])
            rows.append(row)
        st.dataframe(rows, use_container_width=True, hide_index=True)
