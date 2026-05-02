"""Kitchen Ops demo — entry page.

Run with: streamlit run app/streamlit_app.py
"""
from __future__ import annotations

from collections import defaultdict

import streamlit as st

from kitchen_ops import config
from kitchen_ops.models import MODEL_DISPLAY, MODEL_TIER, ROLE_TO_MODEL

st.set_page_config(page_title="Kitchen Ops Multi-Agent Demo", layout="wide", page_icon="🍳")

st.title("Kitchen Ops — Multi-Agent Demo")
st.caption("LangGraph orchestration · Claude Opus 4.7 + Opus 4.6 + Sonnet 4.6 + Gemini 2.5 Flash, all via Vertex AI · right model for each task")

if config.OFFLINE:
    st.warning("OFFLINE mode is on — agents return canned outputs. Unset KITCHEN_OPS_OFFLINE in .env to use live models.")

st.markdown(
    """
    Three scenes, three multi-agent patterns. Use the sidebar to navigate.

    - **Onboarding** — drag a menu photo, watch 5 agents enrich it in parallel (fan-out)
    - **Daily Ops** — forecast → prep → inventory → PO with a manager-approval gate (HITL)
    - **Sales Ops** — review responder + slow-daypart promo + menu engineer running live (parallel monitors)
    """
)

st.divider()

# ============================================================================
# Architecture
# ============================================================================

st.subheader("Architecture")
st.caption(
    "Each scene is a separate LangGraph **StateGraph**. Nodes are color-coded by which model "
    "they call: three Claude tiers + Gemini Flash + pure-Python helpers + a human-in-the-loop "
    "gate. Dashed edges denote parallel fan-out."
)

# Color palette — one per model tier so the diagram tells the multi-model story.
OPUS47_FILL = "#60a5fa"   # darkest blue — Opus 4.7 (highest stakes)
OPUS46_FILL = "#93c5fd"   # medium blue   — Opus 4.6 (deep reasoning)
SONNET_FILL = "#dbeafe"   # light blue    — Sonnet 4.6 (general agents)
GEMINI_FILL = "#fed7aa"   # orange         — Gemini 2.5 Flash
PURE_FILL   = "#e5e7eb"   # gray           — pure Python (no LLM)
HITL_FILL   = "#fef3c7"   # amber          — human-in-the-loop gate
TERM_FILL   = "#f3f4f6"   # very light gray (start/end)

_PREAMBLE = (
    'rankdir=LR; bgcolor="transparent"; '
    'node [style="filled,rounded", shape=box, fontname="Helvetica", fontsize=11, color="#9ca3af"]; '
    'edge [color="#6b7280", fontname="Helvetica", fontsize=9];'
)


def _scene1_graph() -> str:
    return f"""digraph onboarding {{
  {_PREAMBLE}
  start  [label="START", shape=circle, width=0.4, fillcolor="{TERM_FILL}"];
  vision [label="Vision Extractor\\nGemini 2.5 Flash", fillcolor="{GEMINI_FILL}"];
  price  [label="Price Benchmarker\\nSonnet 4.6",  fillcolor="{SONNET_FILL}"];
  desc   [label="Description Writer\\nSonnet 4.6", fillcolor="{SONNET_FILL}"];
  alle   [label="Allergen Tagger\\nGemini 2.5 Flash",     fillcolor="{GEMINI_FILL}"];
  cat    [label="Category Classifier\\nGemini 2.5 Flash", fillcolor="{GEMINI_FILL}"];
  merge  [label="Merger",    fillcolor="{PURE_FILL}"];
  persist[label="Persister", fillcolor="{PURE_FILL}"];
  endn   [label="END", shape=circle, width=0.4, fillcolor="{TERM_FILL}"];

  start -> vision;
  vision -> price [style=dashed, label="Send"];
  vision -> desc  [style=dashed];
  vision -> alle  [style=dashed];
  vision -> cat   [style=dashed];
  price -> merge;
  desc  -> merge;
  alle  -> merge;
  cat   -> merge;
  merge -> persist -> endn;
}}"""


def _scene2_graph() -> str:
    return f"""digraph daily_ops {{
  {_PREAMBLE}
  start [label="START", shape=circle, width=0.4, fillcolor="{TERM_FILL}"];
  fc    [label="Demand Forecaster\\nSonnet 4.6", fillcolor="{SONNET_FILL}"];
  prep  [label="Prep Planner\\nSonnet 4.6",      fillcolor="{SONNET_FILL}"];
  agg   [label="Aggregate Needs",   fillcolor="{PURE_FILL}"];
  chk   [label="Inventory Checker", fillcolor="{PURE_FILL}"];
  qts   [label="Get Quotes",        fillcolor="{PURE_FILL}"];
  po    [label="Procurement Agent\\nOpus 4.7", fillcolor="{OPUS47_FILL}"];
  gate  [label="⏸ Approval Gate", shape=diamond, fillcolor="{HITL_FILL}"];
  commit[label="Commit PO",         fillcolor="{PURE_FILL}"];
  endn  [label="END", shape=circle, width=0.4, fillcolor="{TERM_FILL}"];

  start -> fc -> prep -> agg -> chk;
  chk -> endn  [label="no shortage", style=dotted];
  chk -> qts   [label="shortage"];
  qts -> po -> gate;
  gate -> commit [label="approved"];
  gate -> endn   [label="rejected", style=dotted];
  commit -> endn;
}}"""


def _scene3_graph() -> str:
    return f"""digraph sales_ops {{
  {_PREAMBLE}
  start [label="START", shape=circle, width=0.4, fillcolor="{TERM_FILL}"];
  rev   [label="Review Responder\\nSonnet 4.6", fillcolor="{SONNET_FILL}"];
  promo [label="Promo Agent\\nSonnet 4.6",      fillcolor="{SONNET_FILL}"];
  menu  [label="Menu Engineer\\nOpus 4.6",      fillcolor="{OPUS46_FILL}"];
  sumn  [label="Summarize",        fillcolor="{PURE_FILL}"];
  endn  [label="END", shape=circle, width=0.4, fillcolor="{TERM_FILL}"];

  start -> rev   [style=dashed];
  start -> promo [style=dashed];
  start -> menu  [style=dashed];
  rev   -> sumn;
  promo -> sumn;
  menu  -> sumn;
  sumn  -> endn;
}}"""


tab1, tab2, tab3 = st.tabs([
    "🍕  Scene 1 — Onboarding (parallel fan-out)",
    "📋  Scene 2 — Daily Ops (sequential + HITL)",
    "📈  Scene 3 — Sales Ops (parallel monitors)",
])

with tab1:
    st.graphviz_chart(_scene1_graph(), use_container_width=True)
    st.caption(
        "**Pattern:** LangGraph `Send` API spawns 4 enrichers in parallel after vision extraction. "
        "Each enricher writes to a different state key — no reducer needed (disjoint merge)."
    )

with tab2:
    st.graphviz_chart(_scene2_graph(), use_container_width=True)
    st.caption(
        f"**Pattern:** sequential chain with `interrupt()` at the approval gate. Trips when "
        f"PO total > **${config.PO_APPROVAL_THRESHOLD_USD:,.0f}** OR any line drift "
        f"> **{config.PRICE_DELTA_INTERRUPT_PCT:.0f}%** vs last week. "
        f"Procurement runs on **Opus 4.7** (highest-stakes Claude tier) since it picks the "
        f"vendor and drafts the dollar amounts that gate the human approval."
    )

with tab3:
    st.graphviz_chart(_scene3_graph(), use_container_width=True)
    st.caption(
        "**Pattern:** three monitors fanned out from `START`, joined at `summarize`. "
        "Menu Engineer runs on **Opus 4.6** for the multi-dimensional star/dog/puzzle/plowhorse "
        "analysis; the others use Sonnet 4.6."
    )

# Compact 6-tile legend
lc = st.columns(6)
for col, fill, label in [
    (lc[0], OPUS47_FILL, "Claude Opus 4.7"),
    (lc[1], OPUS46_FILL, "Claude Opus 4.6"),
    (lc[2], SONNET_FILL, "Claude Sonnet 4.6"),
    (lc[3], GEMINI_FILL, "Gemini 2.5 Flash"),
    (lc[4], PURE_FILL,   "Pure Python"),
    (lc[5], HITL_FILL,   "HITL gate"),
]:
    col.markdown(
        f"<div style='background:{fill};padding:4px 8px;border-radius:4px;text-align:center;font-size:13px'>{label}</div>",
        unsafe_allow_html=True,
    )

st.divider()

# ============================================================================
# Agent → model assignment
# ============================================================================

st.subheader("Agent → model assignment")
st.caption(
    "Single source of truth in `kitchen_ops/models.py` (`ROLE_TO_MODEL` dict). "
    "Right model for each task — across both providers AND across Claude tiers. "
    "Swap any role to a different model with a one-line edit."
)

# Group roles by model_id
by_model: dict[str, list[str]] = defaultdict(list)
for role, (_, mid) in ROLE_TO_MODEL.items():
    by_model[mid].append(role)

ORDER = ["claude-opus-4-7", "claude-opus-4-6", "claude-sonnet-4-6", "gemini-2.5-flash"]
TIER_DESC = {
    "claude-opus-4-7":   "Highest-stakes financial / orchestration decisions",
    "claude-opus-4-6":   "Deep multi-dimensional reasoning",
    "claude-sonnet-4-6": "General reasoning + long-form generation",
    "gemini-2.5-flash":  "Vision · classification · sentiment (fast + cheap)",
}

cols = st.columns(4)
for i, mid in enumerate(ORDER):
    with cols[i]:
        st.markdown(f"**{MODEL_DISPLAY[mid]}**")
        st.caption(TIER_DESC[mid])
        for r in by_model.get(mid, []):
            st.markdown(f"- `{r}`")
