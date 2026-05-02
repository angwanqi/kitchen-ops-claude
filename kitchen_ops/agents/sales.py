"""Agents for Scene 3 (Sales Ops): review responder, promo, menu engineer."""
from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from kitchen_ops.models import get_model


# ---------- Schemas ----------

class ReviewReply(BaseModel):
    review_id: int
    rating: int
    draft: str = Field(description="Drafted public reply (2-4 sentences)")
    escalate: bool = Field(description="True if 1-2 star and warrants manager attention")
    classification: str = Field(description="positive | mixed | negative")


class ReviewBatch(BaseModel):
    replies: list[ReviewReply]


class Promo(BaseModel):
    slow_window: str = Field(description="Plain-English window e.g. 'Tue-Thu 2-5pm'")
    promo_name: str
    offer: str = Field(description="The actual offer (e.g. 'dessert + coffee for $9')")
    instagram_caption: str = Field(description="Short caption with hashtags, < 200 chars")
    rationale: str


class MenuItemClass(BaseModel):
    item: str
    classification: str = Field(description="star | dog | puzzle | plowhorse")
    reason: str
    suggestion: str = Field(description="Concrete suggested action")


class MenuClassifications(BaseModel):
    items: list[MenuItemClass]
    summary: str


# ---------- Agents ----------

def respond_to_reviews(reviews: list[dict]) -> ReviewBatch:
    model = get_model("review_responder", temperature=0.4).with_structured_output(ReviewBatch)
    sys = SystemMessage(content=(
        "You are a hospitality-team agent drafting public replies to restaurant reviews. "
        "Reply in the restaurant's voice: warm, specific to what the guest mentioned, "
        "concise (2-4 sentences). For 1-2 star reviews mark escalate=True and acknowledge "
        "the issue without admitting legal liability. For 5-star reviews say thank you and "
        "name something they mentioned. Classify each as positive | mixed | negative."
    ))
    usr = HumanMessage(content=(
        f"Recent reviews to draft replies for:\n{json.dumps(reviews, indent=2)}\n\n"
        "Return one reply per review, preserving review_id and rating."
    ))
    return model.invoke([sys, usr])


def find_promo(daypart: dict[str, int], menu_table: list[dict]) -> Promo:
    model = get_model("promo_agent", temperature=0.6).with_structured_output(Promo)
    sys = SystemMessage(content=(
        "You are a marketing agent for an Italian restaurant. Given daypart sales totals "
        "and a per-item margin table, identify the slowest sales window and propose a "
        "concrete promotion to drive traffic in that window. The promo should feature a "
        "high-margin item that the kitchen can prep easily. Produce a short Instagram "
        "caption (<200 chars) with relevant hashtags."
    ))
    # Trim the menu table to the top items by qty + a few high-margin standouts
    top = menu_table[:15]
    high_margin = sorted(menu_table, key=lambda r: -r["margin_pct"])[:5]
    usr = HumanMessage(content=(
        f"Daypart sales totals (last 30 days): {json.dumps(daypart)}\n\n"
        f"Top-selling items: {json.dumps(top, indent=2)}\n\n"
        f"Highest-margin items: {json.dumps(high_margin, indent=2)}"
    ))
    return model.invoke([sys, usr])


def classify_menu(menu_table: list[dict]) -> MenuClassifications:
    # max_tokens bumped: Opus models consume tokens reasoning before they call
    # the structured-output tool. If max_tokens is too low, the tool call comes
    # back as {} (empty args), failing Pydantic validation.
    model = get_model("menu_engineer", temperature=0.2, max_tokens=8000).with_structured_output(MenuClassifications)
    sys = SystemMessage(content=(
        "You are a menu engineering agent. Classify each item using the BCG-inspired matrix:\n"
        "  - STAR: high sales AND high margin (keep, feature)\n"
        "  - PUZZLE: high margin BUT low sales (re-feature, re-describe, train staff)\n"
        "  - PLOWHORSE: high sales BUT thin margin (small price up, reduce portion cost)\n"
        "  - DOG: low sales AND low margin (consider removing)\n"
        "Use the median qty and median margin_pct in the data as the splitting thresholds. "
        "\n\n"
        "OUTPUT REQUIREMENT: respond ONLY by calling the provided tool with the structured "
        "classifications. Do NOT write any analysis as text. The tool call must include one "
        "entry per input item plus a one-sentence summary."
    ))
    usr = HumanMessage(content=(
        f"Menu performance (last 30 days):\n{json.dumps(menu_table, indent=2)}\n\n"
        "Call the tool with one classification per item."
    ))
    return model.invoke([sys, usr])
