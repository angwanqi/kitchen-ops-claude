"""Smoke test: each graph compiles and runs end-to-end in OFFLINE mode."""
from __future__ import annotations

import os
import uuid

import pytest

os.environ["KITCHEN_OPS_OFFLINE"] = "1"


@pytest.fixture(scope="module", autouse=True)
def _ensure_seed():
    """Make sure the DB exists; rebuild if missing."""
    from kitchen_ops import config
    from data import seed
    if not config.DB_PATH.exists():
        seed.build()
    yield


def _cfg() -> dict:
    return {"configurable": {"thread_id": uuid.uuid4().hex}}


def test_models_route_to_expected_provider():
    from kitchen_ops.models import provider_for
    assert provider_for("orchestrator") == "claude"
    assert provider_for("vision_extractor") == "gemini"
    assert provider_for("review_responder") == "claude"
    assert provider_for("sentiment_classifier") == "gemini"


def test_scene_2_daily_ops_runs_end_to_end_with_interrupt():
    from langgraph.types import Command

    from kitchen_ops.graphs.ops_graph import get_graph

    graph = get_graph()
    cfg = _cfg()
    state = graph.invoke({"target_date": "2026-05-03"}, config=cfg)

    # Forecast + plan + check happen on the first invoke
    assert state.get("forecast"), "forecast should be populated"
    assert state.get("prep_plan"), "prep_plan should be populated"
    assert state.get("shortages"), "seeded data should produce at least one shortage"
    assert state.get("draft_po"), "draft_po should be drafted"

    # The price drift on tomato_sauce / mozzarella forces an interrupt
    pending = graph.get_state(cfg).tasks
    assert any(t.interrupts for t in pending), "approval gate should trip on seeded price drift"

    # Resume with approval -> commit
    final = graph.invoke(Command(resume={"approved": True, "approver": "test"}), config=cfg)
    assert final.get("final_po_id"), "PO should commit after approval"


def test_scene_3_sales_ops_runs_in_parallel():
    from kitchen_ops.graphs.sales_graph import get_graph
    graph = get_graph()
    state = graph.invoke({}, config=_cfg())
    assert state.get("review_drafts") is not None
    assert state.get("promo")
    assert state.get("menu_classifications")
    assert state.get("summary")


def test_scene_1_onboarding_fan_out():
    from kitchen_ops import config
    from kitchen_ops.graphs.onboarding_graph import get_graph
    graph = get_graph()
    state = graph.invoke({"image_path": str(config.SEED_DIR / "menu_photo.jpg")}, config=_cfg())
    assert state.get("raw_items"), "vision should extract some items"
    assert state.get("pricing"), "price benchmarker should run"
    assert state.get("descriptions"), "description writer should run"
    assert state.get("allergens"), "allergen tagger should run"
    assert state.get("categories"), "category classifier should run"
    assert state.get("final_menu"), "merger should produce final menu"
    assert state.get("persisted_count") is not None
