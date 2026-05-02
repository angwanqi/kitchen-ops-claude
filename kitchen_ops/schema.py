"""SQLModel tables for the demo. Kept minimal; FKs left informal for clarity."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class MenuItem(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    description: str = ""
    price: float
    cost: float
    category: str  # appetizer | entree | dessert | drink
    allergens: str = ""  # comma-separated
    is_active: bool = True


class RecipeIngredient(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    menu_item_id: int = Field(foreign_key="menuitem.id")
    inventory_item_id: int = Field(foreign_key="inventoryitem.id")
    qty: float
    unit: str


class InventoryItem(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    sku: str = Field(unique=True)
    name: str
    on_hand: float
    unit: str
    par_level: float
    reorder_point: float


class Vendor(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    lead_time_days: int = 2


class VendorPrice(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    vendor_id: int = Field(foreign_key="vendor.id")
    inventory_item_id: int = Field(foreign_key="inventoryitem.id")
    price: float
    prev_price: float  # used to compute delta % for HITL trigger
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class Sale(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    ts: datetime
    menu_item_id: int = Field(foreign_key="menuitem.id")
    qty: int
    price: float
    daypart: str  # breakfast | lunch | afternoon | dinner | late


class Review(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    source: str  # google | yelp | tripadvisor
    rating: int  # 1-5
    text: str
    created_at: datetime
    response: str = ""
    status: str = "open"  # open | drafted | escalated | sent


class PurchaseOrder(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    vendor_id: int = Field(foreign_key="vendor.id")
    total: float
    max_price_delta_pct: float = 0.0
    status: str = "draft"  # draft | pending_approval | approved | rejected | sent
    approved_by: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    lines_json: str = "[]"  # JSON-serialized list of {sku, qty, unit_price}
