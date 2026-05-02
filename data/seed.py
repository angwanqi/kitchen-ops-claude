"""Deterministic seed builder.

Run with --reset to drop and rebuild. Plants three demo moments:
  1. tomato_sauce ingredient is short for tomorrow's forecast (Scene 2 procurement fires)
  2. Two vendor prices recently jumped >10% (Scene 2 interrupt fires)
  3. Two menu items are clear "stars", two are clear "dogs" (Scene 3 menu engineer lands)
  4. 2-5pm is a slow window (Scene 3 promo agent finds it)
  5. One 1-star "cold fries" review + one 5-star "best tiramisu" review
"""
from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta

import numpy as np
from faker import Faker
from sqlmodel import select

from kitchen_ops import config, db
from kitchen_ops.schema import (
    InventoryItem,
    MenuItem,
    PurchaseOrder,
    RecipeIngredient,
    Review,
    Sale,
    Vendor,
    VendorPrice,
)

SEED = 42
fake = Faker()
Faker.seed(SEED)
random.seed(SEED)
rng = np.random.default_rng(SEED)


# -------- Menu --------

MENU = [
    # category, name, price, cost, target_popularity (0..1), tag
    ("appetizer", "Caesar Salad",        11.0, 3.20, 0.35, ""),
    ("appetizer", "House Salad",          9.0, 3.10, 0.05, "dog"),
    ("appetizer", "Bruschetta",          10.0, 2.40, 0.20, ""),
    ("appetizer", "Garlic Bread",         7.0, 1.20, 0.30, ""),
    ("appetizer", "Soup of the Day",      8.0, 1.80, 0.18, ""),
    ("appetizer", "Mozzarella Sticks",    9.0, 2.10, 0.22, ""),
    ("appetizer", "Calamari Fritti",     13.0, 4.80, 0.15, ""),
    ("appetizer", "Stuffed Mushrooms",   11.0, 3.40, 0.06, "dog"),
    ("appetizer", "Antipasto Plate",     16.0, 5.20, 0.12, ""),
    ("appetizer", "Crispy Fries",         6.0, 1.10, 0.45, ""),

    ("entree", "Margherita Pizza",       14.0, 3.40, 0.85, "star"),
    ("entree", "Pepperoni Pizza",        15.0, 3.90, 0.65, ""),
    ("entree", "Quattro Formaggi",       17.0, 4.80, 0.30, ""),
    ("entree", "Spaghetti Bolognese",    16.0, 4.20, 0.55, ""),
    ("entree", "Spaghetti Carbonara",    17.0, 4.50, 0.40, ""),
    ("entree", "Lasagna",                18.0, 5.10, 0.42, ""),
    ("entree", "Penne Arrabbiata",       15.0, 3.20, 0.25, ""),
    ("entree", "Chicken Parmesan",       19.0, 5.60, 0.50, ""),
    ("entree", "Veal Marsala",           24.0, 8.20, 0.10, ""),
    ("entree", "Eggplant Parmesan",      16.0, 3.80, 0.18, ""),
    ("entree", "Risotto Funghi",         18.0, 4.20, 0.22, ""),
    ("entree", "Seafood Linguine",       22.0, 7.80, 0.20, ""),
    ("entree", "Grilled Salmon",         23.0, 7.40, 0.30, ""),
    ("entree", "NY Strip Steak",         32.0, 12.0, 0.18, ""),

    ("dessert", "Tiramisu",              8.0,  1.40, 0.55, "star"),
    ("dessert", "Cannoli",               7.0,  1.10, 0.35, ""),
    ("dessert", "Panna Cotta",           7.0,  1.20, 0.18, ""),
    ("dessert", "Affogato",              6.0,  0.80, 0.22, ""),
    ("dessert", "Gelato (Scoop)",        5.0,  0.70, 0.40, ""),
    ("dessert", "Cheesecake",            8.0,  1.60, 0.28, ""),
    ("dessert", "Fruit Salad",           6.0,  1.40, 0.04, "dog"),
    ("dessert", "Chocolate Lava Cake",   9.0,  1.80, 0.32, ""),

    ("drink", "Espresso",                3.0,  0.30, 0.50, ""),
    ("drink", "Cappuccino",              4.5,  0.50, 0.55, ""),
    ("drink", "House Red (Glass)",       9.0,  2.20, 0.45, ""),
    ("drink", "House White (Glass)",     9.0,  2.20, 0.40, ""),
    ("drink", "Sparkling Water",         3.5,  0.40, 0.30, ""),
    ("drink", "San Pellegrino Aranciata", 4.5, 1.10, 0.20, ""),
    ("drink", "Beer (Bottle)",           6.0,  1.40, 0.35, ""),
    ("drink", "Negroni",                12.0,  3.20, 0.15, ""),
]


# -------- Inventory --------

INVENTORY = [
    # sku, name, unit, on_hand, par, reorder_point
    ("tomato_sauce",    "Tomato sauce (San Marzano)", "kg", 5.0,   30.0, 12.0),  # planted shortage
    ("mozzarella",      "Fresh mozzarella",          "kg",  18.0,  25.0, 10.0),
    ("flour_00",        "Tipo 00 flour",             "kg",  40.0,  50.0, 20.0),
    ("olive_oil",       "Extra virgin olive oil",    "L",   12.0,  20.0, 8.0),
    ("basil",           "Fresh basil",               "bunch", 14, 20, 8),
    ("garlic",          "Garlic",                    "kg",  4.0,   8.0, 3.0),
    ("parmesan",        "Parmesan reggiano",         "kg",  6.0,   10.0, 4.0),
    ("eggs",            "Eggs",                      "doz",  18, 24, 10),
    ("flour_ap",        "All-purpose flour",         "kg",  22.0,  30.0, 12.0),
    ("sugar",           "Sugar",                     "kg",  18.0,  20.0, 8.0),
    ("butter",          "Butter",                    "kg",  9.0,   12.0, 5.0),
    ("ricotta",         "Ricotta",                   "kg",  4.0,   8.0, 3.0),
    ("ground_beef",     "Ground beef",               "kg",  10.0,  15.0, 6.0),
    ("pancetta",        "Pancetta",                  "kg",  3.0,   5.0, 2.0),
    ("chicken_breast",  "Chicken breast",            "kg",  9.0,   12.0, 5.0),
    ("veal_cutlet",     "Veal cutlet",               "kg",  3.0,   5.0, 2.0),
    ("eggplant",        "Eggplant",                  "kg",  5.0,   8.0, 3.0),
    ("mushroom",        "Cremini mushrooms",         "kg",  4.0,   7.0, 3.0),
    ("salmon",          "Atlantic salmon",           "kg",  6.0,   10.0, 4.0),
    ("strip_steak",     "NY strip",                  "kg",  4.0,   6.0, 2.0),
    ("calamari",        "Calamari",                  "kg",  3.0,   5.0, 2.0),
    ("shrimp",          "Shrimp",                    "kg",  4.0,   6.0, 2.0),
    ("clams",           "Clams",                     "kg",  2.0,   4.0, 1.5),
    ("romaine",         "Romaine lettuce",           "head", 12, 20, 8),
    ("mixed_greens",    "Mixed greens",              "kg",  3.0,   5.0, 2.0),
    ("tomato",          "Tomatoes",                  "kg",  10.0,  15.0, 6.0),
    ("potato",          "Potatoes",                  "kg",  20.0,  30.0, 12.0),
    ("onion",           "Onions",                    "kg",  12.0,  20.0, 8.0),
    ("anchovy",         "Anchovies",                 "tin",  8, 12, 4),
    ("mascarpone",      "Mascarpone",                "kg",  3.0,   6.0, 2.0),
    ("cocoa",           "Cocoa powder",              "kg",  1.5,   3.0, 1.0),
    ("ladyfingers",     "Ladyfingers",               "pack", 6, 10, 3),
    ("cream",           "Heavy cream",               "L",   5.0,   8.0, 3.0),
    ("chocolate",       "Chocolate (70%)",           "kg",  2.0,   4.0, 1.5),
    ("coffee_beans",    "Espresso beans",            "kg",  4.0,   8.0, 3.0),
    ("red_wine",        "House red (bottle)",        "btl", 18, 24, 10),
    ("white_wine",      "House white (bottle)",      "btl", 14, 20, 8),
    ("sparkling_water", "Sparkling water (bottle)",  "btl", 36, 48, 20),
    ("aranciata",       "Aranciata (bottle)",        "btl", 18, 24, 10),
    ("beer",            "Beer (bottle)",             "btl", 30, 40, 15),
]


# -------- Recipes (sparse; just enough to make procurement realistic) --------

# menu_name -> list of (sku, qty, unit)
RECIPES: dict[str, list[tuple[str, float, str]]] = {
    "Margherita Pizza":     [("flour_00", 0.25, "kg"), ("tomato_sauce", 0.15, "kg"), ("mozzarella", 0.12, "kg"), ("basil", 0.1, "bunch")],
    "Pepperoni Pizza":      [("flour_00", 0.25, "kg"), ("tomato_sauce", 0.15, "kg"), ("mozzarella", 0.12, "kg")],
    "Quattro Formaggi":     [("flour_00", 0.25, "kg"), ("mozzarella", 0.20, "kg"), ("parmesan", 0.05, "kg")],
    "Spaghetti Bolognese":  [("flour_ap", 0.12, "kg"), ("tomato_sauce", 0.20, "kg"), ("ground_beef", 0.15, "kg")],
    "Spaghetti Carbonara":  [("flour_ap", 0.12, "kg"), ("eggs", 0.17, "doz"), ("pancetta", 0.08, "kg"), ("parmesan", 0.03, "kg")],
    "Lasagna":              [("flour_ap", 0.10, "kg"), ("tomato_sauce", 0.25, "kg"), ("ground_beef", 0.12, "kg"), ("ricotta", 0.10, "kg")],
    "Penne Arrabbiata":     [("flour_ap", 0.12, "kg"), ("tomato_sauce", 0.18, "kg"), ("garlic", 0.02, "kg")],
    "Chicken Parmesan":     [("chicken_breast", 0.22, "kg"), ("tomato_sauce", 0.12, "kg"), ("mozzarella", 0.08, "kg")],
    "Veal Marsala":         [("veal_cutlet", 0.20, "kg"), ("mushroom", 0.05, "kg"), ("butter", 0.03, "kg")],
    "Eggplant Parmesan":    [("eggplant", 0.30, "kg"), ("tomato_sauce", 0.15, "kg"), ("mozzarella", 0.08, "kg")],
    "Risotto Funghi":       [("mushroom", 0.10, "kg"), ("butter", 0.02, "kg"), ("parmesan", 0.03, "kg")],
    "Seafood Linguine":     [("flour_ap", 0.12, "kg"), ("shrimp", 0.10, "kg"), ("clams", 0.10, "kg"), ("tomato_sauce", 0.10, "kg")],
    "Grilled Salmon":       [("salmon", 0.22, "kg"), ("olive_oil", 0.02, "L")],
    "NY Strip Steak":       [("strip_steak", 0.30, "kg"), ("butter", 0.02, "kg")],
    "Caesar Salad":         [("romaine", 0.5, "head"), ("parmesan", 0.02, "kg"), ("anchovy", 0.2, "tin")],
    "House Salad":          [("mixed_greens", 0.10, "kg"), ("tomato", 0.05, "kg")],
    "Bruschetta":           [("flour_00", 0.10, "kg"), ("tomato", 0.10, "kg"), ("garlic", 0.01, "kg")],
    "Garlic Bread":         [("flour_00", 0.15, "kg"), ("garlic", 0.02, "kg"), ("butter", 0.02, "kg")],
    "Soup of the Day":      [("onion", 0.10, "kg"), ("tomato", 0.10, "kg")],
    "Mozzarella Sticks":    [("mozzarella", 0.10, "kg"), ("flour_ap", 0.05, "kg")],
    "Calamari Fritti":      [("calamari", 0.18, "kg"), ("flour_ap", 0.05, "kg")],
    "Stuffed Mushrooms":    [("mushroom", 0.20, "kg"), ("parmesan", 0.02, "kg")],
    "Antipasto Plate":      [("parmesan", 0.05, "kg"), ("pancetta", 0.05, "kg")],
    "Crispy Fries":         [("potato", 0.30, "kg")],
    "Tiramisu":             [("mascarpone", 0.08, "kg"), ("ladyfingers", 0.2, "pack"), ("cocoa", 0.005, "kg"), ("eggs", 0.08, "doz")],
    "Cannoli":              [("ricotta", 0.06, "kg"), ("flour_ap", 0.05, "kg"), ("sugar", 0.03, "kg")],
    "Panna Cotta":          [("cream", 0.15, "L"), ("sugar", 0.02, "kg")],
    "Affogato":             [("coffee_beans", 0.02, "kg"), ("cream", 0.05, "L")],
    "Gelato (Scoop)":       [("cream", 0.05, "L"), ("sugar", 0.02, "kg")],
    "Cheesecake":           [("cream", 0.10, "L"), ("sugar", 0.04, "kg"), ("eggs", 0.08, "doz")],
    "Fruit Salad":          [("tomato", 0.05, "kg")],  # placeholder ingredient
    "Chocolate Lava Cake":  [("chocolate", 0.06, "kg"), ("butter", 0.03, "kg"), ("eggs", 0.17, "doz")],
    "Espresso":             [("coffee_beans", 0.018, "kg")],
    "Cappuccino":           [("coffee_beans", 0.018, "kg"), ("cream", 0.05, "L")],
    "House Red (Glass)":    [("red_wine", 0.2, "btl")],
    "House White (Glass)":  [("white_wine", 0.2, "btl")],
    "Sparkling Water":      [("sparkling_water", 1.0, "btl")],
    "San Pellegrino Aranciata": [("aranciata", 1.0, "btl")],
    "Beer (Bottle)":        [("beer", 1.0, "btl")],
    "Negroni":              [("red_wine", 0.05, "btl")],
}


# -------- Vendors --------

VENDORS = [
    ("Bella Italia Distributors", 2),
    ("Mediterraneo Foods",        3),
    ("FreshCity Wholesale",       1),
    ("Atlantic Seafood Co",       2),
]


def _build(session, sku_to_id: dict[str, int]) -> None:
    # Vendors
    vendors: list[Vendor] = []
    for name, lt in VENDORS:
        v = Vendor(name=name, lead_time_days=lt)
        session.add(v)
        vendors.append(v)
    session.flush()

    # Vendor prices: every inventory item carried by 2-3 vendors with jitter.
    # PLANTED: tomato_sauce + mozzarella jumped >10% at vendor 0 in last week (triggers Scene 2 interrupt).
    drift_skus = {"tomato_sauce", "mozzarella"}
    base_price = {sku: max(0.5, rng.uniform(2.0, 12.0)) for sku in sku_to_id}
    # Special baseline for spotlight ingredients
    base_price["tomato_sauce"] = 4.20
    base_price["mozzarella"]   = 9.50

    for sku, inv_id in sku_to_id.items():
        carriers = rng.choice(len(vendors), size=rng.integers(2, 4), replace=False)
        for vi in carriers:
            jitter = float(rng.uniform(0.92, 1.10))
            price = round(base_price[sku] * jitter, 2)
            prev = price
            if sku in drift_skus and vi == 0:
                prev = round(price / 1.13, 2)  # ~13% jump from prev
            session.add(VendorPrice(
                vendor_id=vendors[vi].id,
                inventory_item_id=inv_id,
                price=price,
                prev_price=prev,
            ))


def _build_sales(session, menu_rows: list[MenuItem]) -> None:
    # 30 days of sales. Weekly seasonality (weekend +40%), daypart curves, 2-5pm slow window.
    # Total ~6000 covers across the period.
    end = datetime.utcnow().replace(hour=22, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=30)

    # Per-item base popularity (target_popularity from MENU)
    pops = {row.name: next(p for cat, n, *_, p, _t in MENU if n == row.name) for row in menu_rows}
    # Scaled to give each item a per-day base count
    base_per_day = {name: max(0.5, p * 18.0) for name, p in pops.items()}

    daypart_weights = {
        "breakfast": 0.05,  # 7-10
        "lunch":     0.30,  # 11-14
        "afternoon": 0.07,  # 14-17  <- planted slow window for promo agent
        "dinner":    0.50,  # 17-21
        "late":      0.08,  # 21-23
    }

    name_to_id = {r.name: r.id for r in menu_rows}
    name_to_price = {r.name: r.price for r in menu_rows}

    for d in range(31):
        day = start + timedelta(days=d)
        weekend_mult = 1.4 if day.weekday() >= 5 else 1.0
        for name, base in base_per_day.items():
            day_count = max(0, int(rng.poisson(base * weekend_mult)))
            for _ in range(day_count):
                # Pick a daypart by weight
                dp = rng.choice(list(daypart_weights.keys()), p=list(daypart_weights.values()))
                hour_range = {
                    "breakfast": (7, 10), "lunch": (11, 14),
                    "afternoon": (14, 17), "dinner": (17, 21), "late": (21, 23),
                }[dp]
                hour = int(rng.integers(hour_range[0], hour_range[1] + 1))
                minute = int(rng.integers(0, 60))
                ts = day.replace(hour=hour, minute=minute, second=0)
                session.add(Sale(
                    ts=ts,
                    menu_item_id=name_to_id[name],
                    qty=1,
                    price=name_to_price[name],
                    daypart=dp,
                ))


def _build_reviews(session) -> None:
    sources = ["google", "yelp", "tripadvisor"]
    # Distribution: 60/20/10/10 for 5/4/3/(1-2)
    distribution = [(5, 0.60), (4, 0.20), (3, 0.10), (2, 0.05), (1, 0.05)]
    n = 80
    end = datetime.utcnow()
    start = end - timedelta(days=30)

    five_star_lines = [
        "Best meal in months. The pasta was perfect.",
        "Loved the vibe and the staff was super attentive.",
        "Pizza here is incredible - wood-fired and crispy.",
        "Came for date night - everything was amazing.",
    ]
    four_star_lines = [
        "Great food but the wait was a bit long.",
        "Solid choice. Would come back.",
        "Pasta was lovely, dessert was just okay.",
    ]
    three_star_lines = [
        "Decent but nothing special.",
        "Service was slow but food was fine.",
        "Mid-range Italian, met expectations.",
    ]
    two_star_lines = [
        "Felt overpriced for what we got.",
        "Pasta was overcooked.",
    ]
    one_star_lines = [
        "Server forgot our order. Won't be back.",
        "Food was cold by the time it arrived.",
    ]
    text_pool = {5: five_star_lines, 4: four_star_lines, 3: three_star_lines, 2: two_star_lines, 1: one_star_lines}

    # Plant two specific reviews
    session.add(Review(
        source="yelp",
        rating=1,
        text="Came for lunch with friends and the fries were COLD. Sent them back, came out lukewarm again. Disappointing.",
        created_at=end - timedelta(days=2, hours=4),
    ))
    session.add(Review(
        source="google",
        rating=5,
        text="The tiramisu here is the best in town. We came back twice this week just for it.",
        created_at=end - timedelta(days=1, hours=8),
    ))

    remaining = n - 2
    ratings = []
    for r, share in distribution:
        ratings += [r] * int(round(share * remaining))
    while len(ratings) < remaining:
        ratings.append(5)
    rng.shuffle(ratings)

    for i, r in enumerate(ratings):
        ts = start + timedelta(seconds=int(rng.integers(0, 30 * 86400)))
        session.add(Review(
            source=str(rng.choice(sources)),
            rating=int(r),
            text=str(rng.choice(text_pool[r])),
            created_at=ts,
        ))


def reset() -> None:
    if config.DB_PATH.exists():
        config.DB_PATH.unlink()


def build() -> None:
    db.create_all()
    with db.session() as s:
        # Menu
        menu_rows: list[MenuItem] = []
        for cat, name, price, cost, _pop, _tag in MENU:
            mi = MenuItem(name=name, category=cat, price=price, cost=cost)
            s.add(mi)
            menu_rows.append(mi)
        s.flush()

        # Inventory
        inv_rows: list[InventoryItem] = []
        for sku, name, unit, on_hand, par, rop in INVENTORY:
            inv = InventoryItem(sku=sku, name=name, unit=unit, on_hand=on_hand, par_level=par, reorder_point=rop)
            s.add(inv)
            inv_rows.append(inv)
        s.flush()
        sku_to_id = {r.sku: r.id for r in inv_rows}

        # Recipes
        for menu_item in menu_rows:
            for sku, qty, unit in RECIPES.get(menu_item.name, []):
                if sku not in sku_to_id:
                    continue
                s.add(RecipeIngredient(
                    menu_item_id=menu_item.id,
                    inventory_item_id=sku_to_id[sku],
                    qty=qty,
                    unit=unit,
                ))

        _build(s, sku_to_id)
        _build_sales(s, menu_rows)
        _build_reviews(s)

        s.commit()


def summarize() -> None:
    with db.session() as s:
        for cls in (MenuItem, InventoryItem, Vendor, VendorPrice, RecipeIngredient, Sale, Review, PurchaseOrder):
            n = len(s.exec(select(cls)).all())
            print(f"  {cls.__name__:20s} {n:>6}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="Drop and rebuild")
    args = ap.parse_args()

    if args.reset:
        reset()
    print(f"Building {config.DB_PATH} ...")
    build()
    print("Done. Row counts:")
    summarize()


if __name__ == "__main__":
    main()
