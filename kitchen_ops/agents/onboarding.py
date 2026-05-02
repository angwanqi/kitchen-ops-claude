"""Agents for Scene 1 (Onboarding): vision extract + 4 parallel enrichers + merger."""
from __future__ import annotations

import base64
import json
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from kitchen_ops.models import get_model


# ---------- Schemas ----------

class RawMenuItem(BaseModel):
    name: str
    price: float | None = None
    raw_text: str = Field(default="", description="Original line as it appeared on the menu")


class RawMenuExtract(BaseModel):
    items: list[RawMenuItem]
    notes: str = Field(default="", description="Anything noteworthy (illegible items, sections, etc.)")


class PriceVerdict(BaseModel):
    item: str = Field(description="EXACT item name as provided in the input (no price, no qualifiers)")
    market_band: str = Field(description="below | on-market | above")
    note: str = Field(default="", description="One-line rationale")


class PriceBenchmark(BaseModel):
    verdicts: list[PriceVerdict]


# NOTE: structured output schemas use list-of-objects rather than dict[K, V].
# Gemini's structured-output (function calling) silently drops the
# `additionalProperties` JSON-schema keyword, leaving open-ended dicts impossible
# to fill — Gemini returns {}. Closed-shape lists work for both Claude and Gemini.
# Graph nodes convert the lists back to dicts for downstream merge.

class ItemDescription(BaseModel):
    item: str
    description: str


class Descriptions(BaseModel):
    items: list[ItemDescription]


class ItemAllergens(BaseModel):
    item: str
    allergens: list[str] = Field(
        description="Allergens drawn from {dairy, gluten, egg, nuts, soy, fish, shellfish, sesame}"
    )


class Allergens(BaseModel):
    items: list[ItemAllergens]


class ItemCategory(BaseModel):
    item: str
    category: str = Field(description="One of: appetizer | entree | dessert | drink")


class Categories(BaseModel):
    items: list[ItemCategory]


# ---------- Vision extractor (Gemini) ----------

def _image_data_url(path: str | Path) -> str:
    p = Path(path)
    raw = p.read_bytes()
    b64 = base64.b64encode(raw).decode()
    suffix = p.suffix.lstrip(".").lower() or "jpeg"
    if suffix == "jpg":
        suffix = "jpeg"
    return f"data:image/{suffix};base64,{b64}"


def extract_menu_from_image(image_path: str) -> RawMenuExtract:
    """Read items + prices from a menu photo. Uses Gemini for fast/cheap vision."""
    model = get_model("vision_extractor", temperature=0.0).with_structured_output(RawMenuExtract)
    sys = SystemMessage(content=(
        "You are a menu-OCR agent. Given a photo of a restaurant menu, extract every "
        "discrete menu item with its name and price. Skip section headers and decorative "
        "text. If a price is illegible, set it to null. Preserve the original phrasing in raw_text."
    ))
    # ChatVertexAI's multimodal format expects image_url as a dict with a url key
    # (different from the OpenAI/Anthropic convention of passing it as a bare string).
    usr = HumanMessage(content=[
        {"type": "text", "text": "Extract menu items from this image."},
        {"type": "image_url", "image_url": {"url": _image_data_url(image_path)}},
    ])
    return model.invoke([sys, usr])


# ---------- Enrichers (run in parallel via Send) ----------

def benchmark_prices(items: list[dict]) -> PriceBenchmark:
    """Compare each price to market norms for an Italian restaurant in a US metro."""
    model = get_model("price_benchmarker", temperature=0.2).with_structured_output(PriceBenchmark)
    sys = SystemMessage(content=(
        "You are a pricing-analyst agent. For each menu item with a price, judge whether "
        "the price is below | on-market | above versus typical US-metro Italian "
        "restaurant prices in 2026. Be brief in the note (one line). "
        "CRITICAL: the `item` field must be the EXACT name as provided in the input — "
        "do not append price, currency, or any qualifiers."
    ))
    usr = HumanMessage(content=f"Items:\n{json.dumps(items, indent=2)}")
    return model.invoke([sys, usr])


def write_descriptions(items: list[dict]) -> Descriptions:
    """Generate appetizing 1-2 sentence menu descriptions."""
    model = get_model("description_writer", temperature=0.6).with_structured_output(Descriptions)
    sys = SystemMessage(content=(
        "You are a menu copywriter. Write a 1-2 sentence appetizing description for each "
        "item. Mention key ingredients, preparation method, and texture/flavor cues. "
        "Avoid clichés like 'mouth-watering'. Keep each description under 25 words."
    ))
    usr = HumanMessage(content=f"Items:\n{json.dumps(items, indent=2)}")
    return model.invoke([sys, usr])


def tag_allergens(items: list[dict]) -> Allergens:
    """Best-guess allergen tagging from item names."""
    model = get_model("allergen_tagger", temperature=0.0).with_structured_output(Allergens)
    sys = SystemMessage(content=(
        "You are an allergen-tagging agent. For each menu item, list LIKELY allergens "
        "based on the typical recipe. Use only this set: dairy, gluten, egg, nuts, soy, "
        "fish, shellfish, sesame. Be conservative (when in doubt, include the allergen)."
    ))
    usr = HumanMessage(content=f"Items:\n{json.dumps(items, indent=2)}")
    return model.invoke([sys, usr])


def classify_categories(items: list[dict]) -> Categories:
    """Bucket each item into appetizer | entree | dessert | drink."""
    model = get_model("category_classifier", temperature=0.0).with_structured_output(Categories)
    sys = SystemMessage(content=(
        "You are a menu-categorization agent. Bucket each item into exactly ONE of: "
        "appetizer, entree, dessert, drink. Pasta and pizza are entrees. Coffee is a drink."
    ))
    usr = HumanMessage(content=f"Items:\n{json.dumps(items, indent=2)}")
    return model.invoke([sys, usr])
