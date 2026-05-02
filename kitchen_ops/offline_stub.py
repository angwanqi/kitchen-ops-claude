"""Canned per-role outputs so the demo runs end-to-end without API keys.

Activated by KITCHEN_OPS_OFFLINE=1. Returns a LangChain-compatible AIMessage
with role-appropriate content so graphs still execute realistically.
"""
from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import AIMessage


def _coerce_for_schema(role: str, schema: Any, data: dict) -> dict:
    """Reshape canned data to match the agent's expected schema."""
    name = getattr(schema, "__name__", "")
    if name == "Forecast":
        return {
            "predicted_covers": int(data.get("predicted_covers", 240)),
            "by_item": [{"item": k, "predicted_qty": v} for k, v in data.get("by_item", {}).items()],
            "rationale": "Offline canned forecast (weekend lift + lunch/dinner peaks).",
        }
    if name == "PrepPlan":
        return {
            "tasks": [{"station": t["station"], "item": t["item"], "qty": t["qty"], "notes": ""} for t in data.get("tasks", [])],
            "summary": "Offline canned prep plan.",
        }
    if name == "POBuildResult":
        return {
            "vendor_id": int(data.get("vendor_id", 1)),
            "vendor_name": "Bella Italia Distributors",
            "lines": [
                {"sku": ln.get("sku", "tomato_sauce"), "name": "Tomato sauce (San Marzano)",
                 "unit": "kg", "qty": float(ln.get("qty", 20.0)), "unit_price": float(ln.get("unit_price", 4.20))}
                for ln in data.get("lines", [])
            ],
            "rationale": "Offline canned: chose vendor with broadest coverage despite price drift.",
        }
    if name == "ReviewBatch":
        return {"replies": [
            {"review_id": 1, "rating": 1, "draft": "We're so sorry your fries arrived cold. We'd love to make it right - please reach out to our manager.",
             "escalate": True, "classification": "negative"},
            {"review_id": 2, "rating": 5, "draft": "Thank you - so glad you loved the tiramisu! See you again soon.",
             "escalate": False, "classification": "positive"},
        ]}
    if name == "Promo":
        return {
            "slow_window": "Tue-Thu 2-5pm",
            "promo_name": "Afternoon Treat",
            "offer": "Any dessert + espresso for $9",
            "instagram_caption": "Beat the afternoon slump 🍰☕ Dessert + espresso for $9, Tue-Thu 2-5pm. #afternoontreat #italianeats",
            "rationale": "Afternoon (2-5pm) is the slowest daypart by 4x; pairing high-margin desserts with espresso lifts ticket size.",
        }
    if name == "RawMenuExtract":
        return {
            "items": [
                {"name": "Bruschetta",          "price": 10.0, "raw_text": "Bruschetta 10"},
                {"name": "Caesar Salad",        "price": 11.0, "raw_text": "Caesar Salad 11"},
                {"name": "Margherita Pizza",    "price": 14.0, "raw_text": "Margherita Pizza 14"},
                {"name": "Spaghetti Carbonara", "price": 17.0, "raw_text": "Spaghetti Carbonara 17"},
                {"name": "Tiramisu",            "price": 8.0,  "raw_text": "Tiramisu 8"},
                {"name": "Espresso",            "price": 3.0,  "raw_text": "Espresso 3"},
            ],
            "notes": "Offline canned extract.",
        }
    if name == "PriceBenchmark":
        return {"verdicts": [
            {"item": "Bruschetta",           "market_band": "on-market", "note": "typical for the section"},
            {"item": "Caesar Salad",         "market_band": "on-market", "note": "competitive"},
            {"item": "Margherita Pizza",     "market_band": "on-market", "note": "in line with neighbors"},
            {"item": "Spaghetti Carbonara",  "market_band": "above",     "note": "$2 above local median"},
            {"item": "Tiramisu",             "market_band": "below",     "note": "could lift to $9"},
            {"item": "Espresso",             "market_band": "on-market", "note": "standard"},
        ]}
    if name == "Descriptions":
        return {"items": [
            {"item": "Bruschetta",          "description": "Toasted country bread topped with diced tomato, garlic, and basil in olive oil."},
            {"item": "Caesar Salad",        "description": "Crisp romaine, anchovy-laced dressing, and parmesan crisp."},
            {"item": "Margherita Pizza",    "description": "Wood-fired with San Marzano tomato, fresh mozzarella, and basil."},
            {"item": "Spaghetti Carbonara", "description": "Egg-yolk silky sauce with crisp pancetta and aged pecorino."},
            {"item": "Tiramisu",            "description": "Espresso-soaked ladyfingers layered with mascarpone cream."},
            {"item": "Espresso",            "description": "Single shot, pulled fresh from house-roasted beans."},
        ]}
    if name == "Allergens":
        return {"items": [
            {"item": "Bruschetta",          "allergens": ["gluten"]},
            {"item": "Caesar Salad",        "allergens": ["dairy", "egg", "fish"]},
            {"item": "Margherita Pizza",    "allergens": ["gluten", "dairy"]},
            {"item": "Spaghetti Carbonara", "allergens": ["gluten", "egg", "dairy"]},
            {"item": "Tiramisu",            "allergens": ["dairy", "egg", "gluten"]},
            {"item": "Espresso",            "allergens": []},
        ]}
    if name == "Categories":
        return {"items": [
            {"item": "Bruschetta",          "category": "appetizer"},
            {"item": "Caesar Salad",        "category": "appetizer"},
            {"item": "Margherita Pizza",    "category": "entree"},
            {"item": "Spaghetti Carbonara", "category": "entree"},
            {"item": "Tiramisu",            "category": "dessert"},
            {"item": "Espresso",            "category": "drink"},
        ]}
    if name == "MenuClassifications":
        return {
            "items": [
                {"item": "Margherita Pizza", "classification": "star", "reason": "high sales, good margin", "suggestion": "Feature on landing card and Instagram"},
                {"item": "Tiramisu", "classification": "star", "reason": "high sales, very high margin", "suggestion": "Move higher on dessert menu"},
                {"item": "House Salad", "classification": "dog", "reason": "low sales, low margin", "suggestion": "Remove or replace with seasonal alternative"},
                {"item": "Stuffed Mushrooms", "classification": "dog", "reason": "low sales, low margin", "suggestion": "Drop from menu next print"},
                {"item": "Spaghetti Carbonara", "classification": "puzzle", "reason": "high margin but lower sales", "suggestion": "Train staff to upsell; better description"},
                {"item": "Crispy Fries", "classification": "plowhorse", "reason": "high sales, thin margin", "suggestion": "Small price increase ($1) or smaller portion"},
            ],
            "summary": "2 stars, 2 dogs, 1 puzzle, 1 plowhorse identified across the top 25 items.",
        }
    return data


_CANNED: dict[str, str] = {
    "vision_extractor": json.dumps({
        "items": [
            {"name": "Margherita Pizza", "price": 14.0, "raw_text": "Margherita 14"},
            {"name": "Caesar Salad", "price": 11.0, "raw_text": "Caesar 11"},
            {"name": "Tiramisu", "price": 8.0, "raw_text": "Tiramisu 8"},
        ]
    }),
    "price_benchmarker": json.dumps({"verdict": "on-market", "notes": "Prices within 5% of local median."}),
    "description_writer": json.dumps({"descriptions": {
        "Margherita Pizza": "Wood-fired classic with San Marzano tomatoes, fresh mozzarella, and basil.",
        "Caesar Salad": "Crisp romaine, house-made dressing, parmesan crisp, anchovy on request.",
        "Tiramisu": "Espresso-soaked ladyfingers layered with mascarpone cream and cocoa.",
    }}),
    "allergen_tagger": json.dumps({"allergens": {
        "Margherita Pizza": ["dairy", "gluten"],
        "Caesar Salad": ["dairy", "egg", "fish"],
        "Tiramisu": ["dairy", "egg", "gluten"],
    }}),
    "category_classifier": json.dumps({"categories": {
        "Margherita Pizza": "entree",
        "Caesar Salad": "appetizer",
        "Tiramisu": "dessert",
    }}),
    "demand_forecaster": json.dumps({
        "predicted_covers": 240,
        "by_item": {"Margherita Pizza": 38, "Caesar Salad": 22, "Tiramisu": 18},
    }),
    "prep_planner": json.dumps({"tasks": [
        {"station": "pizza", "item": "Margherita Pizza", "qty": 38},
        {"station": "cold", "item": "Caesar Salad", "qty": 22},
        {"station": "pastry", "item": "Tiramisu", "qty": 18},
    ]}),
    "procurement_agent": json.dumps({
        "vendor_id": 1,
        "lines": [{"sku": "tomato_sauce", "qty": 20, "unit_price": 4.20}],
        "total": 84.0,
        "max_price_delta_pct": 12.5,
    }),
    "review_responder": json.dumps({"replies": [
        {"review_id": 1, "rating": 5, "draft": "Thank you so much! We're thrilled you enjoyed the tiramisu.", "escalate": False},
        {"review_id": 2, "rating": 1, "draft": "We're so sorry your fries were cold. We'd like to make it right - please reach out.", "escalate": True},
    ]}),
    "promo_agent": json.dumps({
        "slow_window": "Tue-Thu 2-5pm",
        "promo": "Afternoon Tea Special: any dessert + coffee for $9",
        "instagram": "Beat the afternoon slump - dessert + coffee for $9, Tue-Thu 2-5pm. #afternoontreat",
    }),
    "menu_engineer": json.dumps({"classifications": [
        {"item": "Margherita Pizza", "class": "star", "reason": "high sales, high margin"},
        {"item": "House Salad", "class": "dog", "reason": "low sales, low margin - consider removing"},
        {"item": "Tiramisu", "class": "puzzle", "reason": "high margin but low awareness - feature on menu"},
        {"item": "Spaghetti", "class": "plowhorse", "reason": "high sales but thin margin - small price increase"},
    ]}),
    "inventory_checker": json.dumps({"shortages": [
        {"sku": "tomato_sauce", "needed": 22, "on_hand": 5, "shortfall": 17},
    ]}),
    "sentiment_classifier": "negative",
    "allergen_tagger_default": "[]",
}


class OfflineModel:
    """Minimal LangChain-shaped chat model returning canned content for `role`."""

    def __init__(self, role: str):
        self.role = role

    def _content(self) -> str:
        return _CANNED.get(self.role, json.dumps({"role": self.role, "note": "offline stub"}))

    def invoke(self, *args: Any, **kwargs: Any) -> AIMessage:
        return AIMessage(content=self._content())

    async def ainvoke(self, *args: Any, **kwargs: Any) -> AIMessage:
        return self.invoke(*args, **kwargs)

    def with_structured_output(self, schema: Any, **_: Any):
        canned = self._content()
        try:
            data = json.loads(canned)
        except json.JSONDecodeError:
            data = {"raw": canned}

        # Schema-shaped canned data for OFFLINE mode. We map a few well-known
        # schemas onto our canned outputs so structured-output-using agents work.
        role = self.role
        if hasattr(schema, "model_validate"):
            data = _coerce_for_schema(role, schema, data)

        class _Bound:
            def invoke(_self, *a: Any, **kw: Any):
                return schema.model_validate(data) if hasattr(schema, "model_validate") else data
            async def ainvoke(_self, *a: Any, **kw: Any):
                return schema.model_validate(data) if hasattr(schema, "model_validate") else data

        return _Bound()

    def bind_tools(self, tools: Any, **_: Any):
        return self
