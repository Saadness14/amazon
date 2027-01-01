#!/usr/bin/env python3
"""
Amazon FBA Calculator - Core Engine

Implements the Amazon US (amazon.com) FBA fulfillment fee model that took
effect 15 January 2026, including:
  - the 2026 size tiers (Small/Large Standard, Small/Large Bulky, Extra-Large)
  - shipping-path rule: unit weight only for Small Standard and XL 150+ lb,
    greater of unit weight and dimensional weight for every other tier
  - dimensional weight = L x W x H / 139, with a 2 in minimum width/height
    for Bulky and Extra-Large tiers
  - price bands (under $10 / $10-$50 / over $50)
  - the 3.5% fuel and logistics surcharge in force since 17 April 2026
  - holiday peak rates (15 Oct 2026 - 14 Jan 2027)
  - referral fees with per-category tiers and per-item minimums
  - monthly storage, plus the aged-inventory surcharge

Rate data provenance: RATE_CARDS below bundles the US non-apparel,
non-dangerous-goods cards. Amazon's Fee Preview report in Seller Central is
the authoritative source and can differ from any third-party copy. Every
report this script emits carries that caveat.

USAGE
    python3 calculator.py                       # demo product
    python3 calculator.py '{"weight": 1.2, ...}'
    python3 calculator.py --file product.json
    echo '{"weight": 1.2, ...}' | python3 calculator.py -
    python3 calculator.py '{"weight": 1.2}' --date 2026-11-20 --json

Exit codes
    0  calculated
    1  calculation produced warnings and --strict was passed
    2  invalid input (bad JSON, unknown field, out-of-range value)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple

# ============================================================
# Rate card metadata
# ============================================================

RATE_CARD_AS_OF = "2026-11-18"
SURCHARGE_START = date(2026, 4, 17)
FUEL_SURCHARGE_RATE = 0.035
DIM_DIVISOR = 139.0

PRICE_BAND_LOW = 0
PRICE_BAND_MID = 1
PRICE_BAND_HIGH = 2

OZ_PER_LB = 16.0


class SizeTier(Enum):
    """Amazon US product size tiers, effective 15 January 2026."""

    SMALL_STANDARD = "Small Standard"
    LARGE_STANDARD = "Large Standard"
    SMALL_BULKY = "Small Bulky"
    LARGE_BULKY = "Large Bulky"
    EXTRA_LARGE_0_50 = "Extra-Large 0-50 lb"
    EXTRA_LARGE_50_70 = "Extra-Large 50-70 lb"
    EXTRA_LARGE_70_150 = "Extra-Large 70-150 lb"
    EXTRA_LARGE_150_PLUS = "Extra-Large 150+ lb"


# Tier limits. Dimensions are (longest, median, shortest) in inches.
# `max_weight_lb` is on shipping weight except for small standard, which
# uses unit weight only.
TIER_LIMITS = {
    SizeTier.SMALL_STANDARD: {
        "max_weight_lb": 1.0,
        "max_sides": (15.0, 12.0, 0.75),
        "max_length_plus_girth": None,
        "uses_unit_weight_only": True,
        "dim_min_side": 0.0,
    },
    SizeTier.LARGE_STANDARD: {
        "max_weight_lb": 20.0,
        "max_sides": (18.0, 14.0, 8.0),
        "max_length_plus_girth": None,
        "uses_unit_weight_only": False,
        "dim_min_side": 0.0,
    },
    SizeTier.SMALL_BULKY: {
        "max_weight_lb": 50.0,
        "max_sides": (37.0, 28.0, 20.0),
        "max_length_plus_girth": 130.0,
        "uses_unit_weight_only": False,
        "dim_min_side": 2.0,
    },
    SizeTier.LARGE_BULKY: {
        "max_weight_lb": 50.0,
        "max_sides": (59.0, 33.0, 33.0),
        "max_length_plus_girth": 130.0,
        "uses_unit_weight_only": False,
        "dim_min_side": 2.0,
    },
}

# Extra-Large weight bands: (upper bound lb, tier)
EXTRA_LARGE_BANDS: Tuple[Tuple[float, SizeTier], ...] = (
    (50.0, SizeTier.EXTRA_LARGE_0_50),
    (70.0, SizeTier.EXTRA_LARGE_50_70),
    (150.0, SizeTier.EXTRA_LARGE_70_150),
    (math.inf, SizeTier.EXTRA_LARGE_150_PLUS),
)

# Overmax handling fee, XL items up to 150 lb only: (upper lb, fee)
OVERMAX_THRESHOLD_LONGEST = 96.0
OVERMAX_THRESHOLD_LPG = 130.0
OVERMAX_FEES: Tuple[Tuple[float, float], ...] = (
    (50.0, 17.0),
    (70.0, 21.0),
    (150.0, 25.0),
)

# ============================================================
# Fulfillment rate cards (US, non-apparel, non-dangerous goods)
# ============================================================
#
# Banded tiers are keyed by upper bound in OUNCES, valued by
# (under $10, $10-$50, over $50).
#
# Formula tiers carry a `base` triple, a per-unit increment and the weight
# above which the increment starts.

_CARD_2026_NONPEAK: Dict[str, Any] = {
    "label": "2026 non-peak (2026-01-15 to 2026-10-14)",
    "effective": (date(2026, 1, 15), date(2026, 10, 14)),
    "small_standard": [
        (2, (2.43, 3.32, 3.58)),
        (4, (2.49, 3.42, 3.68)),
        (6, (2.56, 3.45, 3.71)),
        (8, (2.66, 3.54, 3.80)),
        (10, (2.77, 3.68, 3.94)),
        (12, (2.82, 3.78, 4.04)),
        (14, (2.92, 3.91, 4.17)),
        (16, (2.95, 3.96, 4.22)),
    ],
    "large_standard": [
        (4, (2.91, 3.73, 3.99)),
        (8, (3.13, 3.95, 4.21)),
        (12, (3.38, 4.20, 4.46)),
        (16, (3.78, 4.60, 4.86)),
        (20, (4.22, 5.04, 5.30)),
        (24, (4.60, 5.42, 5.68)),
        (28, (4.75, 5.57, 5.83)),
        (32, (5.00, 5.82, 6.08)),
        (36, (5.10, 5.92, 6.18)),
        (40, (5.28, 6.10, 6.36)),
        (44, (5.44, 6.26, 6.52)),
        (48, (5.85, 6.67, 6.93)),
    ],
    # Above 48 oz (3 lb): base + $0.08 per 4 oz started.
    "large_standard_over": {"base": (6.15, 6.97, 7.23), "from_oz": 48, "per_4oz": 0.08},
    "small_bulky": {"base": (6.78, 7.55, 7.55), "per_lb_above": 1.0, "per_lb": 0.38},
    "large_bulky": {"base": (8.58, 9.35, 9.35), "per_lb_above": 1.0, "per_lb": 0.38},
    "xl_0_50": {"base": (25.56, 26.33, 26.33), "per_lb_above": 1.0, "per_lb": 0.38},
    "xl_50_70": {"base": (36.55, 37.32, 37.32), "per_lb_above": 51.0, "per_lb": 0.75},
    "xl_70_150": {"base": (50.55, 51.32, 51.32), "per_lb_above": 71.0, "per_lb": 0.75},
    "xl_150_plus": {"base": (194.18, 194.95, 194.95), "per_lb_above": 151.0, "per_lb": 0.19},
}

_CARD_2026_PEAK: Dict[str, Any] = {
    "label": "2026 holiday peak (2026-10-15 to 2027-01-14)",
    "effective": (date(2026, 10, 15), date(2027, 1, 14)),
    "small_standard": [
        (2, (2.62, 3.51, 3.77)),
        (4, (2.68, 3.61, 3.87)),
        (6, (2.76, 3.65, 3.91)),
        (8, (2.86, 3.74, 4.00)),
        (10, (2.98, 3.89, 4.15)),
        (12, (3.03, 3.99, 4.25)),
        (14, (3.14, 4.13, 4.39)),
        (16, (3.17, 4.18, 4.44)),
    ],
    "large_standard": [
        (4, (3.15, 3.97, 4.23)),
        (8, (3.39, 4.21, 4.47)),
        (12, (3.66, 4.48, 4.74)),
        (16, (4.07, 4.89, 5.15)),
        (20, (4.52, 5.34, 5.60)),
        (24, (4.91, 5.73, 5.99)),
        (28, (5.07, 5.89, 6.15)),
        (32, (5.33, 6.15, 6.41)),
        (36, (5.47, 6.29, 6.55)),
        (40, (5.67, 6.49, 6.75)),
        (44, (5.84, 6.66, 6.92)),
        (48, (6.26, 7.08, 7.34)),
    ],
    "large_standard_over": {"base": (6.69, 7.51, 7.77), "from_oz": 48, "per_4oz": 0.08},
    "small_bulky": {"base": (7.82, 8.59, 8.59), "per_lb_above": 1.0, "per_lb": 0.38},
    "large_bulky": {"base": (9.62, 10.39, 10.39), "per_lb_above": 1.0, "per_lb": 0.38},
    "xl_0_50": {"base": (28.29, 29.06, 29.06), "per_lb_above": 1.0, "per_lb": 0.38},
    "xl_50_70": {"base": (39.36, 40.13, 40.13), "per_lb_above": 51.0, "per_lb": 0.75},
    "xl_70_150": {"base": (54.97, 55.74, 55.74), "per_lb_above": 71.0, "per_lb": 0.75},
    "xl_150_plus": {"base": (202.69, 203.46, 203.46), "per_lb_above": 151.0, "per_lb": 0.19},
}

RATE_CARDS: Dict[str, Dict[str, Any]] = {
    "2026-nonpeak": _CARD_2026_NONPEAK,
    "2026-peak": _CARD_2026_PEAK,
}

# ============================================================
# Referral fees (US, 2026)
# ============================================================
#
# "flat"    : one rate on the whole total sales price
# "tiered"  : rate on the first `threshold`, second rate above it
# "banded"  : whole price takes one of several rates by band
# "threshold": like banded but expressed as <= threshold / above

REFERRAL_RULES: Dict[str, Dict[str, Any]] = {
    "default": {"type": "flat", "rate": 0.15, "min": 0.30},
    "consumer_electronics": {"type": "flat", "rate": 0.08, "min": 0.30},
    "computers": {"type": "flat", "rate": 0.08, "min": 0.30},
    "electronics_accessories": {"type": "tiered", "threshold": 100.0, "rate": 0.15, "rate_above": 0.08, "min": 0.30},
    "device_accessories": {"type": "flat", "rate": 0.45, "min": 0.30},
    "beauty": {"type": "threshold", "threshold": 10.0, "rate": 0.08, "rate_above": 0.15, "min": 0.30},
    "health": {"type": "threshold", "threshold": 10.0, "rate": 0.08, "rate_above": 0.15, "min": 0.30},
    "baby": {"type": "threshold", "threshold": 10.0, "rate": 0.08, "rate_above": 0.15, "min": 0.30},
    "grocery": {"type": "threshold", "threshold": 15.0, "rate": 0.08, "rate_above": 0.15, "min": 0.0},
    "clothing": {
        "type": "banded",
        "bands": [(15.0, 0.05), (20.0, 0.10), (math.inf, 0.17)],
        "min": 0.30,
    },
    "jewelry": {"type": "tiered", "threshold": 250.0, "rate": 0.20, "rate_above": 0.05, "min": 0.30},
    "watches": {"type": "tiered", "threshold": 1500.0, "rate": 0.16, "rate_above": 0.03, "min": 0.30},
    "furniture": {"type": "tiered", "threshold": 200.0, "rate": 0.15, "rate_above": 0.10, "min": 0.30},
    "appliances_compact": {"type": "tiered", "threshold": 300.0, "rate": 0.15, "rate_above": 0.08, "min": 0.30},
    "appliances_fullsize": {"type": "flat", "rate": 0.08, "min": 0.30},
    "automotive": {"type": "flat", "rate": 0.12, "min": 0.30},
    "tires": {"type": "flat", "rate": 0.10, "min": 0.30},
    "video_games": {"type": "flat", "rate": 0.15, "min": 0.0},
    "video_game_consoles": {"type": "flat", "rate": 0.08, "min": 0.0},
    "books": {"type": "flat", "rate": 0.15, "min": 0.0, "closing_fee": 1.80},
    "media": {"type": "flat", "rate": 0.15, "min": 0.0, "closing_fee": 1.80},
}

# Friendly aliases so older inputs keep working.
CATEGORY_ALIASES = {
    "electronics": "consumer_electronics",
    "camera": "consumer_electronics",
    "camera_and_photo": "consumer_electronics",
    "home": "default",
    "kitchen": "default",
    "home_and_kitchen": "default",
    "toys": "default",
    "toys_and_games": "default",
    "sports": "default",
    "sports_and_outdoors": "default",
    "pet": "default",
    "pet_supplies": "default",
    "office": "default",
    "shoes": "default",
    "footwear": "default",
    "tools": "default",
    "garden": "default",
    "arts": "default",
}

# ============================================================
# Storage
# ============================================================

# Per cubic foot per month.
STORAGE_RATES = {
    "standard": {"standard_season": 0.78, "peak_season": 2.40},
    "oversize": {"standard_season": 0.56, "peak_season": 1.40},
}

# Aged inventory surcharge. 181-365 days is a usage-based per-cubic-foot
# surcharge that ranges roughly $0.50-$5.90 and is not modelled exactly here;
# the calculator surfaces it as a warning instead of guessing.
AGED_INVENTORY_SURCHARGE = {
    "366_455": {"per_cubic_foot": 6.90, "min_per_unit": 0.30},
    "456_plus": {"per_cubic_foot": 7.90, "min_per_unit": 0.35},
}

# ============================================================
# Data structures
# ============================================================


class InputError(ValueError):
    """Raised when supplied product data cannot be used."""


@dataclass
class ProductDimensions:
    """Packaged unit dimensions, inches and pounds."""

    length: float
    width: float
    height: float
    weight: float  # unit (actual) weight, lb

    def _sides(self) -> Tuple[float, float, float]:
        """Return (longest, median, shortest) regardless of input order."""
        return tuple(sorted((self.length, self.width, self.height), reverse=True))  # type: ignore[return-value]

    @property
    def sides(self) -> Tuple[float, float, float]:
        return self._sides()

    @property
    def dimensional_weight(self) -> float:
        """Dimensional weight in lb (L x W x H / 139)."""
        return (self.length * self.width * self.height) / DIM_DIVISOR

    @property
    def dimensional_weight_min_side(self) -> float:
        """Dim weight with the 2 in minimum width/height used by Bulky/XL."""
        longest, median, shortest = self._sides()
        return (longest * max(median, 2.0) * max(shortest, 2.0)) / DIM_DIVISOR

    @property
    def shipping_weight(self) -> float:
        """Greater of unit and dimensional weight (standard tiers)."""
        return max(self.weight, self.dimensional_weight)

    @property
    def girth(self) -> float:
        """2 x (median side + shortest side)."""
        _, median, shortest = self._sides()
        return 2 * (median + shortest)

    @property
    def length_plus_girth(self) -> float:
        """Longest side + girth."""
        longest, _, _ = self._sides()
        return longest + self.girth

    @property
    def cubic_feet(self) -> float:
        return (self.length * self.width * self.height) / 1728.0


@dataclass
class ProductInput:
    """Inputs for one SKU."""

    sku: str = "SKU001"
    name: str = "Product"

    length: float = 0.0
    width: float = 0.0
    height: float = 0.0
    weight: float = 0.0

    selling_price: float = 0.0
    product_cost: float = 0.0

    inbound_shipping_cost: float = 0.0
    buyer_shipping_charged: float = 0.0

    category: str = "default"
    monthly_units_sold: int = 100
    inventory_days: int = 30
    inventory_age_days: int = 0

    ship_date: Optional[str] = None
    is_apparel: bool = False

    @property
    def dimensions(self) -> ProductDimensions:
        return ProductDimensions(
            length=self.length,
            width=self.width,
            height=self.height,
            weight=self.weight,
        )

    @property
    def referral_base_price(self) -> float:
        """Referral fee is charged on item price + buyer-paid shipping."""
        return self.selling_price + self.buyer_shipping_charged


# Fields accepted in JSON input. Anything else is rejected rather than
# silently ignored, so a typo cannot quietly fall back to defaults.
ALLOWED_FIELDS = frozenset(ProductInput.__dataclass_fields__.keys())


@dataclass
class FeeBreakdown:
    fba_fulfillment_fee: float = 0.0
    fuel_surcharge: float = 0.0
    overmax_fee: float = 0.0
    monthly_storage_fee: float = 0.0
    aged_inventory_surcharge: float = 0.0
    referral_fee: float = 0.0
    closing_fee: float = 0.0

    inbound_shipping: float = 0.0
    removal_fee: float = 0.0

    total_amazon_fees: float = 0.0
    total_all_fees: float = 0.0

    gross_profit: float = 0.0
    net_profit: float = 0.0
    gross_margin: float = 0.0
    net_margin: float = 0.0
    roi: float = 0.0
    breakeven_price: float = 0.0


@dataclass
class SizeTierInfo:
    tier: SizeTier
    reason: str
    shipping_weight: float
    dimensional_weight: float
    actual_weight: float
    price_band: int
    price_band_label: str


@dataclass
class OptimizationTip:
    category: str
    tip: str
    potential_savings: float = 0.0


@dataclass
class CalculationResult:
    product: ProductInput
    size_tier: SizeTierInfo
    fees: FeeBreakdown
    optimization_tips: List[OptimizationTip]
    warnings: List[str]
    rate_card: str
    summary: str
    surcharge_applied: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sku": self.product.sku,
            "name": self.product.name,
            "rate_card": self.rate_card,
            "rate_card_as_of": RATE_CARD_AS_OF,
            "fuel_surcharge_applied": self.surcharge_applied,
            "size_tier": {
                "tier": self.size_tier.tier.value,
                "reason": self.size_tier.reason,
                "shipping_weight_lb": round(self.size_tier.shipping_weight, 4),
                "dimensional_weight_lb": round(self.size_tier.dimensional_weight, 4),
                "actual_weight_lb": round(self.size_tier.actual_weight, 4),
                "price_band": self.size_tier.price_band_label,
            },
            "fees": {
                "fba_fulfillment_fee": round(self.fees.fba_fulfillment_fee, 2),
                "fuel_surcharge": round(self.fees.fuel_surcharge, 2),
                "overmax_fee": round(self.fees.overmax_fee, 2),
                "monthly_storage_fee": round(self.fees.monthly_storage_fee, 2),
                "aged_inventory_surcharge": round(self.fees.aged_inventory_surcharge, 2),
                "referral_fee": round(self.fees.referral_fee, 2),
                "closing_fee": round(self.fees.closing_fee, 2),
                "inbound_shipping": round(self.fees.inbound_shipping, 2),
                "total_amazon_fees": round(self.fees.total_amazon_fees, 2),
                "total_all_fees": round(self.fees.total_all_fees, 2),
            },
            "profit": {
                "gross_profit": round(self.fees.gross_profit, 2),
                "net_profit": round(self.fees.net_profit, 2),
                "gross_margin": round(self.fees.gross_margin, 4),
                "net_margin": round(self.fees.net_margin, 4),
                "roi": round(self.fees.roi, 4),
                "breakeven_price": round(self.fees.breakeven_price, 2),
            },
            "optimization_tips": [
                {
                    "category": t.category,
                    "tip": t.tip,
                    "potential_savings": round(t.potential_savings, 2),
                }
                for t in self.optimization_tips
            ],
            "warnings": self.warnings,
            "summary": self.summary,
        }


# ============================================================
# Validation
# ============================================================


def parse_product(data: Dict[str, Any]) -> ProductInput:
    """Build a ProductInput from a dict, rejecting anything unusable."""
    if not isinstance(data, dict):
        raise InputError("Input must be a JSON object.")

    unknown = sorted(set(data) - ALLOWED_FIELDS)
    if unknown:
        raise InputError(
            "Unknown field(s): %s. Accepted fields: %s"
            % (", ".join(unknown), ", ".join(sorted(ALLOWED_FIELDS)))
        )

    numeric = (
        "length",
        "width",
        "height",
        "weight",
        "selling_price",
        "product_cost",
        "inbound_shipping_cost",
        "buyer_shipping_charged",
    )
    for key in numeric:
        if key not in data:
            continue
        value = data[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InputError(f"'{key}' must be a number, got {type(value).__name__}.")
        if not math.isfinite(value):
            raise InputError(f"'{key}' must be a finite number.")
        if value < 0:
            raise InputError(f"'{key}' must not be negative (got {value}).")

    for key in ("monthly_units_sold", "inventory_days", "inventory_age_days"):
        if key in data:
            value = data[key]
            if isinstance(value, bool) or not isinstance(value, int):
                raise InputError(f"'{key}' must be an integer, got {type(value).__name__}.")
            if value < 0:
                raise InputError(f"'{key}' must not be negative (got {value}).")

    for key in ("sku", "name", "category"):
        if key in data and not isinstance(data[key], str):
            raise InputError(f"'{key}' must be a string.")

    if data.get("ship_date") is not None:
        if not isinstance(data["ship_date"], str):
            raise InputError("'ship_date' must be a string in YYYY-MM-DD form.")
        _parse_date(data["ship_date"])

    product = ProductInput(**data)

    # Reject physically meaningless products instead of pricing them.
    dims = (product.length, product.width, product.height)
    if all(d == 0 for d in dims):
        raise InputError(
            "All of length/width/height are zero. Supply the packaged unit "
            "dimensions in inches."
        )
    if product.weight <= 0:
        raise InputError("'weight' must be greater than 0 (packaged unit weight, lb).")
    if product.selling_price <= 0:
        raise InputError("'selling_price' must be greater than 0.")

    return product


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise InputError(
            f"'ship_date' must be YYYY-MM-DD (got {value!r}): {exc}"
        ) from exc


# ============================================================
# Core calculation
# ============================================================


def price_band(price: float) -> Tuple[int, str]:
    """Amazon's three 2026 price bands. Exactly $10/$50 pay the middle band."""
    if price < 10.0:
        return PRICE_BAND_LOW, "under $10"
    if price <= 50.0:
        return PRICE_BAND_MID, "$10-$50"
    return PRICE_BAND_HIGH, "over $50"


def select_rate_card(ship_date: date) -> Tuple[str, List[str]]:
    """Pick the rate card in force on a ship date."""
    warnings: List[str] = []
    for name, card in RATE_CARDS.items():
        start, end = card["effective"]
        if start <= ship_date <= end:
            return name, warnings

    if ship_date < date(2026, 1, 15):
        warnings.append(
            "Ship date is before 2026-01-15; using the 2026 non-peak card. "
            "Earlier rates are not bundled."
        )
        return "2026-nonpeak", warnings

    warnings.append(
        f"No bundled rate card covers ship date {ship_date.isoformat()}. "
        "Using the 2026 non-peak card as an approximation - verify the 2027 "
        "card in Seller Central."
    )
    return "2026-nonpeak", warnings


def _fits_tier(tier: SizeTier, dims: ProductDimensions, weight_lb: float) -> bool:
    limits = TIER_LIMITS[tier]
    longest, median, shortest = dims.sides
    max_sides = limits["max_sides"]
    assert max_sides is not None
    if weight_lb > limits["max_weight_lb"]:
        return False
    if longest > max_sides[0] or median > max_sides[1] or shortest > max_sides[2]:
        return False
    lpg_limit = limits["max_length_plus_girth"]
    if lpg_limit is not None and dims.length_plus_girth > lpg_limit:
        return False
    return True


def determine_size_tier(dims: ProductDimensions) -> SizeTierInfo:
    """Classify into the smallest 2026 tier the packaged unit fits."""
    band, band_label = price_band(0.0)  # placeholder, overwritten by caller

    unit_weight = dims.weight
    dim_std = dims.dimensional_weight
    dim_bulky = dims.dimensional_weight_min_side

    # Small standard is judged and billed on unit weight only.
    if _fits_tier(SizeTier.SMALL_STANDARD, dims, unit_weight):
        return SizeTierInfo(
            tier=SizeTier.SMALL_STANDARD,
            reason="Unit weight <= 16 oz and sides <= 15 x 12 x 0.75 in",
            shipping_weight=unit_weight,
            dimensional_weight=dim_std,
            actual_weight=unit_weight,
            price_band=band,
            price_band_label=band_label,
        )

    shipping = max(unit_weight, dim_std)
    if _fits_tier(SizeTier.LARGE_STANDARD, dims, shipping):
        return SizeTierInfo(
            tier=SizeTier.LARGE_STANDARD,
            reason="Shipping weight <= 20 lb and sides <= 18 x 14 x 8 in",
            shipping_weight=shipping,
            dimensional_weight=dim_std,
            actual_weight=unit_weight,
            price_band=band,
            price_band_label=band_label,
        )

    shipping = max(unit_weight, dim_bulky)
    if _fits_tier(SizeTier.SMALL_BULKY, dims, shipping):
        return SizeTierInfo(
            tier=SizeTier.SMALL_BULKY,
            reason="Shipping weight <= 50 lb, sides <= 37 x 28 x 20 in, L+girth <= 130 in",
            shipping_weight=shipping,
            dimensional_weight=dim_bulky,
            actual_weight=unit_weight,
            price_band=band,
            price_band_label=band_label,
        )

    if _fits_tier(SizeTier.LARGE_BULKY, dims, shipping):
        return SizeTierInfo(
            tier=SizeTier.LARGE_BULKY,
            reason="Shipping weight <= 50 lb, sides <= 59 x 33 x 33 in, L+girth <= 130 in",
            shipping_weight=shipping,
            dimensional_weight=dim_bulky,
            actual_weight=unit_weight,
            price_band=band,
            price_band_label=band_label,
        )

    for upper, tier in EXTRA_LARGE_BANDS:
        if shipping <= upper:
            return SizeTierInfo(
                tier=tier,
                reason=f"Exceeds Bulky limits; shipping weight <= {upper:g} lb",
                shipping_weight=shipping,
                dimensional_weight=dim_bulky,
                actual_weight=unit_weight,
                price_band=band,
                price_band_label=band_label,
            )

    # Should be unreachable: the last band is unbounded.
    raise AssertionError("Extra-Large band lookup failed")


def _banded_fee(bands: Sequence[Tuple[float, Tuple[float, float, float]]],
                weight_oz: float, band: int) -> Optional[float]:
    for upper_oz, prices in bands:
        if weight_oz <= upper_oz:
            return prices[band]
    return None


def calculate_fulfillment_fee(
    tier: SizeTier,
    shipping_weight_lb: float,
    band: int,
    card: Dict[str, Any],
    unit_weight_lb: float,
) -> Tuple[float, List[str]]:
    """Return (fee, warnings) from the published rate card, before surcharge."""
    warnings: List[str] = []

    if tier is SizeTier.SMALL_STANDARD:
        # Charged on unit weight only, rounded up to the next even ounce.
        oz = math.ceil(unit_weight_lb * OZ_PER_LB / 2.0) * 2.0
        fee = _banded_fee(card["small_standard"], oz, band)
        if fee is None:
            raise InputError("Small Standard weight exceeds 16 oz; tier detection is inconsistent.")
        return fee, warnings

    if tier is SizeTier.LARGE_STANDARD:
        oz = math.ceil(shipping_weight_lb * OZ_PER_LB / 4.0) * 4.0
        fee = _banded_fee(card["large_standard"], oz, band)
        if fee is not None:
            return fee, warnings
        over = card["large_standard_over"]
        increments = math.ceil((oz - over["from_oz"]) / 4.0)
        return over["base"][band] + increments * over["per_4oz"], warnings

    key = {
        SizeTier.SMALL_BULKY: "small_bulky",
        SizeTier.LARGE_BULKY: "large_bulky",
        SizeTier.EXTRA_LARGE_0_50: "xl_0_50",
        SizeTier.EXTRA_LARGE_50_70: "xl_50_70",
        SizeTier.EXTRA_LARGE_70_150: "xl_70_150",
        SizeTier.EXTRA_LARGE_150_PLUS: "xl_150_plus",
    }[tier]
    spec = card[key]
    # Amazon rounds shipping weight up to the next whole pound above 1 lb.
    weight = math.ceil(shipping_weight_lb - 1e-9)
    extra = max(0.0, weight - spec["per_lb_above"])
    return spec["base"][band] + extra * spec["per_lb"], warnings


def compute_referral_fee(total_price: float, category: str) -> Tuple[float, float, List[str]]:
    """Return (referral_fee, closing_fee, warnings)."""
    warnings: List[str] = []
    key = (category or "default").strip().lower().replace(" ", "_").replace("&", "and")
    key = CATEGORY_ALIASES.get(key, key)

    rule = REFERRAL_RULES.get(key)
    if rule is None:
        warnings.append(
            f"Unknown referral category {category!r}; applied the 15% default. "
            f"Known categories: {', '.join(sorted(REFERRAL_RULES))}"
        )
        rule = REFERRAL_RULES["default"]

    kind = rule["type"]
    if kind == "flat":
        fee = total_price * rule["rate"]
    elif kind == "tiered":
        threshold = rule["threshold"]
        fee = min(total_price, threshold) * rule["rate"]
        if total_price > threshold:
            fee += (total_price - threshold) * rule["rate_above"]
    elif kind == "threshold":
        rate = rule["rate"] if total_price <= rule["threshold"] else rule["rate_above"]
        fee = total_price * rate
    elif kind == "banded":
        rate = rule["bands"][-1][1]
        for upper, candidate in rule["bands"]:
            if total_price <= upper:
                rate = candidate
                break
        fee = total_price * rate
    else:  # pragma: no cover - guards against bad data edits
        raise AssertionError(f"Unknown referral rule type {kind!r}")

    fee = max(fee, rule.get("min", 0.0))
    return fee, rule.get("closing_fee", 0.0), warnings


def calculate_storage_fee(
    tier: SizeTier, cubic_feet: float, inventory_days: int, ship_date: date
) -> float:
    """Monthly storage, pro-rated over the days the unit sits in the FC."""
    oversize = tier not in (SizeTier.SMALL_STANDARD, SizeTier.LARGE_STANDARD)
    bucket = "oversize" if oversize else "standard"
    seasonal = "peak_season" if ship_date.month in (10, 11, 12) else "standard_season"
    monthly = cubic_feet * STORAGE_RATES[bucket][seasonal]
    return monthly * (inventory_days / 30.0)


def calculate_aged_inventory_surcharge(
    cubic_feet: float, age_days: int
) -> Tuple[float, List[str]]:
    warnings: List[str] = []
    if age_days >= 456:
        spec = AGED_INVENTORY_SURCHARGE["456_plus"]
        return max(cubic_feet * spec["per_cubic_foot"], spec["min_per_unit"]), warnings
    if age_days >= 366:
        spec = AGED_INVENTORY_SURCHARGE["366_455"]
        return max(cubic_feet * spec["per_cubic_foot"], spec["min_per_unit"]), warnings
    if age_days > 180:
        warnings.append(
            "Inventory age is 181-365 days: a usage-based aged inventory "
            "surcharge (roughly $0.50-$5.90 per cubic foot) applies and is not "
            "included in this total."
        )
    return 0.0, warnings


def calculate_all_fees(
    product: ProductInput, ship_date: Optional[date] = None
) -> CalculationResult:
    """Compute every fee, profit metric and warning for one product."""
    warnings: List[str] = []
    card_name, card_warnings = select_rate_card(ship_date or date.today())
    warnings.extend(card_warnings)
    card = RATE_CARDS[card_name]

    if product.is_apparel:
        warnings.append(
            "Apparel has a separate fulfillment rate card; the non-apparel card "
            "is being used and the real fee will be higher."
        )

    dims = product.dimensions
    info = determine_size_tier(dims)
    band, band_label = price_band(product.selling_price)
    info.price_band = band
    info.price_band_label = band_label

    fulfillment, fee_warnings = calculate_fulfillment_fee(
        info.tier, info.shipping_weight, band, card, dims.weight
    )
    warnings.extend(fee_warnings)

    effective_date = ship_date or date.today()
    surcharge = fulfillment * FUEL_SURCHARGE_RATE if effective_date >= SURCHARGE_START else 0.0

    overmax = 0.0
    longest, _, _ = dims.sides
    if info.tier in (
        SizeTier.EXTRA_LARGE_0_50,
        SizeTier.EXTRA_LARGE_50_70,
        SizeTier.EXTRA_LARGE_70_150,
    ) and (longest > OVERMAX_THRESHOLD_LONGEST or dims.length_plus_girth > OVERMAX_THRESHOLD_LPG):
        for upper, amount in OVERMAX_FEES:
            if info.shipping_weight <= upper:
                overmax = amount
                warnings.append(
                    f"Overmax handling fee of ${amount:.2f} applied: longest side "
                    f"{longest:.1f} in or L+girth {dims.length_plus_girth:.1f} in "
                    "exceeds the Overmax threshold."
                )
                break

    storage = calculate_storage_fee(info.tier, dims.cubic_feet, product.inventory_days, effective_date)
    aged, aged_warnings = calculate_aged_inventory_surcharge(dims.cubic_feet, product.inventory_age_days)
    warnings.extend(aged_warnings)

    referral, closing, referral_warnings = compute_referral_fee(
        product.referral_base_price, product.category
    )
    warnings.extend(referral_warnings)

    warnings.append(
        "Inbound placement and low-inventory-level fees are usage-based and "
        "not included. Account for them separately when pricing."
    )

    total_amazon = fulfillment + surcharge + overmax + storage + aged + referral + closing
    total_all = total_amazon + product.inbound_shipping_cost

    # Gross profit: before FBA fulfillment and storage, after referral fees.
    gross_profit = product.selling_price - product.product_cost - referral - closing
    net_profit = product.selling_price - product.product_cost - total_all

    gross_margin = gross_profit / product.selling_price if product.selling_price else 0.0
    net_margin = net_profit / product.selling_price if product.selling_price else 0.0

    investment = product.product_cost + product.inbound_shipping_cost
    roi = net_profit / investment if investment > 0 else 0.0

    # Price at which net profit is zero, holding fees that scale with price
    # (referral) proportional to price.
    fixed_cost = (
        product.product_cost
        + product.inbound_shipping_cost
        - referral
        + fulfillment
        + surcharge
        + overmax
        + storage
        + aged
        + closing
    )
    referral_rate = (referral / product.referral_base_price) if product.referral_base_price else 0.0
    breakeven = fixed_cost / (1 - referral_rate) if referral_rate < 1 else 0.0

    fees = FeeBreakdown(
        fba_fulfillment_fee=round(fulfillment, 2),
        fuel_surcharge=round(surcharge, 2),
        overmax_fee=round(overmax, 2),
        monthly_storage_fee=round(storage, 2),
        aged_inventory_surcharge=round(aged, 2),
        referral_fee=round(referral, 2),
        closing_fee=round(closing, 2),
        inbound_shipping=round(product.inbound_shipping_cost, 2),
        total_amazon_fees=round(total_amazon, 2),
        total_all_fees=round(total_all, 2),
        gross_profit=round(gross_profit, 2),
        net_profit=round(net_profit, 2),
        gross_margin=round(gross_margin, 4),
        net_margin=round(net_margin, 4),
        roi=round(roi, 4),
        breakeven_price=round(breakeven, 2),
    )

    if net_margin >= 0.20:
        status = "HEALTHY"
    elif net_margin >= 0.10:
        status = "MARGINAL"
    elif net_margin >= 0:
        status = "LOW"
    else:
        status = "LOSS"

    summary = (
        f"{status} | Net margin {net_margin * 100:.1f}% | "
        f"FBA ${fulfillment:.2f} + ${surcharge:.2f} fuel | "
        f"referral ${referral:.2f} | net ${net_profit:.2f}/unit"
    )

    tips = generate_optimization_tips(product, fees, info, dims, card, card_name)

    return CalculationResult(
        product=product,
        size_tier=info,
        fees=fees,
        optimization_tips=tips,
        warnings=warnings,
        rate_card=card["label"],
        summary=summary,
        surcharge_applied=surcharge > 0,
    )


def generate_optimization_tips(
    product: ProductInput,
    fees: FeeBreakdown,
    info: SizeTierInfo,
    dims: ProductDimensions,
    card: Dict[str, Any],
    card_name: str,
) -> List[OptimizationTip]:
    """Actionable, quantified tips grounded in the computed numbers."""
    tips: List[OptimizationTip] = []
    longest, median, shortest = dims.sides

    if info.tier is SizeTier.LARGE_STANDARD:
        # What would Small Standard cost at this band, on unit weight?
        if dims.weight <= 1.0:
            small = _banded_fee(
                card["small_standard"],
                math.ceil(dims.weight * OZ_PER_LB / 2.0) * 2.0,
                info.price_band,
            )
            if small is not None:
                if shortest > 0.75:
                    tips.append(OptimizationTip(
                        "Size",
                        f"Shortest side is {shortest:.2f} in; at 0.75 in or less "
                        "this unit would be Small Standard.",
                        fees.fba_fulfillment_fee - small,
                    ))
                elif longest > 15 or median > 12:
                    tips.append(OptimizationTip(
                        "Size",
                        f"Sides {longest:.1f} x {median:.1f} in exceed the Small "
                        "Standard 15 x 12 in envelope.",
                        fees.fba_fulfillment_fee - small,
                    ))

        if info.shipping_weight > dims.weight * 1.05:
            tips.append(OptimizationTip(
                "Dimensional weight",
                f"Billed at {info.shipping_weight:.2f} lb vs {dims.weight:.2f} lb "
                "actual because of dimensional weight. Shrinking the carton is "
                "the lever here.",
                0.0,
            ))

    if info.tier in (SizeTier.SMALL_BULKY, SizeTier.LARGE_BULKY):
        tips.append(OptimizationTip(
            "Size",
            "Bulky tiers above 1 lb add $0.38 per lb. Cutting weight also cuts "
            "the per-pound component.",
            0.38,
        ))

    if product.selling_price < 10.0:
        tips.append(OptimizationTip(
            "Price band",
            f"At ${product.selling_price:.2f} this is in the Low-Price FBA band. "
            "Moving to $10.00+ raises fulfillment fees, so check the net effect "
            "before repricing.",
            0.0,
        ))

    if product.inventory_days > 45:
        tips.append(OptimizationTip(
            "Inventory",
            f"Inventory days ({product.inventory_days}) exceed 45; faster "
            "turnover reduces the applicable storage charge.",
            fees.monthly_storage_fee * 0.3,
        ))

    if product.inventory_age_days > 180:
        tips.append(OptimizationTip(
            "Aged inventory",
            "Inventory older than 180 days attracts an aged inventory "
            "surcharge; 366+ days is 20x the normal cubic-foot rate.",
            0.0,
        ))

    if fees.net_margin < 0.15:
        tips.append(OptimizationTip(
            "Pricing",
            f"Net margin {fees.net_margin * 100:.1f}% is below 15%. Breakeven is "
            f"${fees.breakeven_price:.2f} at current costs.",
            0.0,
        ))

    if fees.referral_fee > 0 and product.selling_price > 0:
        rate = fees.referral_fee / product.referral_base_price if product.referral_base_price else 0
        if rate >= 0.1499:
            tips.append(OptimizationTip(
                "Referral",
                "Referral fee is at the 15% default. Confirm the product sits in "
                "the cheapest correct category before optimising anything else.",
                0.0,
            ))

    return tips


# Backwards-compatible alias.
def calculate(product: ProductInput) -> CalculationResult:
    ship = _parse_date(product.ship_date) if product.ship_date else None
    return calculate_all_fees(product, ship)


# ============================================================
# Output
# ============================================================

_DISCLAIMER = (
    "Estimates from Amazon's published US rate card (%s). Fees change; "
    "verify the unit in Seller Central Fee Preview before committing to a "
    "purchase order." % RATE_CARD_AS_OF
)


def format_report(result: CalculationResult, lang: str = "en") -> str:
    """Render a human-readable report."""
    p = result.product
    f = result.fees
    s = result.size_tier

    if lang == "zh":
        title = "FBA 费用测算报告"
        lines = [
            f"**{title}**",
            "",
            f"**产品**: {p.name} ({p.sku})",
            f"**尺寸**: {p.length}\" x {p.width}\" x {p.height}\"",
            f"**实际重量**: {p.weight:.2f} lb",
            f"**售价**: ${p.selling_price:.2f}",
            f"**费率卡**: {result.rate_card}",
            "",
            f"**尺寸分段**: {s.tier.value} ({s.price_band_label})",
            f"  {s.reason}",
            f"  计费重量: {s.shipping_weight:.2f} lb",
        ]
        fee_rows = [
            ("FBA 配送费", f.fba_fulfillment_fee),
            ("燃油附加费 3.5%", f.fuel_surcharge),
            ("旺季附加费", f.overmax_fee),
            ("月度仓储费", f.monthly_storage_fee),
            ("长期仓储费", f.aged_inventory_surcharge),
            ("平台佣金", f.referral_fee),
            ("媒体附加费", f.closing_fee),
            ("头程运费", f.inbound_shipping),
        ]
        profit_label, margin_label, roi_label = "净利润", "净利率", "投资回报率"
    else:
        lines = [
            "**FBA Fee Calculation Report**",
            "",
            f"**Product**: {p.name} ({p.sku})",
            f"**Dimensions**: {p.length}\" x {p.width}\" x {p.height}\"",
            f"**Unit weight**: {p.weight:.2f} lb",
            f"**Selling price**: ${p.selling_price:.2f}",
            f"**Rate card**: {result.rate_card}",
            "",
            f"**Size tier**: {s.tier.value}  [{s.price_band_label}]",
            f"  {s.reason}",
            f"  Shipping weight: {s.shipping_weight:.2f} lb "
            f"(dim {s.dimensional_weight:.2f} lb, actual {s.actual_weight:.2f} lb)",
        ]
        fee_rows = [
            ("FBA fulfillment fee", f.fba_fulfillment_fee),
            ("Fuel & logistics 3.5%", f.fuel_surcharge),
            ("Overmax handling", f.overmax_fee),
            ("Monthly storage", f.monthly_storage_fee),
            ("Aged inventory", f.aged_inventory_surcharge),
            ("Referral fee", f.referral_fee),
            ("Closing fee", f.closing_fee),
            ("Inbound shipping", f.inbound_shipping),
        ]
        profit_label, margin_label, roi_label = "Net profit", "Net margin", "ROI"

    lines.append("")
    rows = [(label, amount) for label, amount in fee_rows if amount > 0]
    if rows:
        width = max(len(label) for label, _ in rows)
        for label, amount in rows:
            lines.append(f"  {label:<{width}}  -${amount:>8.2f}")
        lines.append(f"  {'-' * (width + 11)}")
        lines.append(f"  {'Total Amazon fees':<{width}}  ${f.total_amazon_fees:>8.2f}")
        lines.append(f"  {'Total all fees':<{width}}  ${f.total_all_fees:>8.2f}")

    lines.extend([
        "",
        f"  {profit_label:<14} ${f.net_profit:>8.2f}",
        f"  {margin_label:<14} {f.net_margin * 100:>8.1f}%",
        f"  {roi_label:<14} {f.roi * 100:>8.1f}%",
        f"  Breakeven      ${f.breakeven_price:>8.2f}",
        "",
        result.summary,
    ])

    if result.optimization_tips:
        lines.extend(["", "**Optimization tips**", ""])
        for i, tip in enumerate(result.optimization_tips, 1):
            suffix = f" (up to ${tip.potential_savings:.2f}/unit)" if tip.potential_savings > 0 else ""
            lines.append(f"  {i}. [{tip.category}] {tip.tip}{suffix}")

    if result.warnings:
        lines.extend(["", "**Caveats**", ""])
        for warning in result.warnings:
            lines.append(f"  - {warning}")

    lines.extend(["", "---", _DISCLAIMER])
    return "\n".join(lines)


# ============================================================
# CLI
# ============================================================

DEMO_PRODUCT = {
    "sku": "DEMO001",
    "name": "Kitchen Gadget",
    "length": 10.0,
    "width": 6.0,
    "height": 3.0,
    "weight": 1.2,
    "selling_price": 29.99,
    "product_cost": 8.00,
    "inbound_shipping_cost": 1.50,
    "category": "kitchen",
    "monthly_units_sold": 100,
    "inventory_days": 45,
    "inventory_age_days": 60,
}


def _read_payload(source: str) -> Dict[str, Any]:
    """Load JSON from a literal string, a file path, or stdin via '-'."""
    if source == "-":
        raw = sys.stdin.read()
    elif source.startswith("{"):
        raw = source
    else:
        try:
            with open(source, "r", encoding="utf-8") as handle:
                raw = handle.read()
        except OSError as exc:
            raise InputError(f"Cannot read input file {source!r}: {exc}") from exc

    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise InputError(
            f"Invalid JSON input: {exc.msg} at line {exc.lineno} column {exc.colno}."
        ) from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="calculator.py",
        description="Amazon US FBA fee and profit calculator (2026 rate card).",
        epilog=(
            "Example: python3 calculator.py "
            "'{\"length\":10,\"width\":6,\"height\":3,\"weight\":1.2,"
            "\"selling_price\":29.99,\"product_cost\":8}'"
        ),
    )
    parser.add_argument(
        "payload",
        nargs="?",
        help="JSON object, path to a JSON file, or '-' to read stdin.",
    )
    parser.add_argument("--file", help="Read the JSON payload from this file.")
    parser.add_argument(
        "--date",
        help="Ship date (YYYY-MM-DD) used to pick the rate card. Defaults to today.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero when the calculation produced any caveats.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run the built-in demo product instead of reading input.",
    )
    parser.add_argument(
        "--lang", choices=("en", "zh"), default="en", help="Report language (default: en)."
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.demo:
            data: Dict[str, Any] = dict(DEMO_PRODUCT)
        elif args.file:
            data = _read_payload(args.file)
        elif args.payload:
            data = _read_payload(args.payload)
        else:
            data = dict(DEMO_PRODUCT)

        if args.date:
            data.setdefault("ship_date", args.date)
        elif data.get("ship_date") is None:
            data["ship_date"] = date.today().isoformat()

        product = parse_product(data)
        result = calculate(product)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(format_report(result, args.lang))

    if args.strict and result.warnings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
