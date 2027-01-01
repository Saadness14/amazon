#!/usr/bin/env python3
"""
Tariff Calculator - Core Engine

Computes landed cost for an international purchase: FOB -> CIF -> duties ->
VAT/GST -> landed cost per unit.

Section 301 additional duty is read from `hs_lookup.py`, which is the single
source of truth for those rates. Do not re-declare the table here.

RATE DATA IS ILLUSTRATIVE AND DOES NOT TRACK CUSTOMS NOTICES. Duty rates,
Section 301 exclusions and trade-agreement eligibility change frequently and
are product- and date-specific. Every report carries a warning telling the
reader to confirm with a licensed customs broker.

USAGE
    python3 calculator.py --demo
    python3 calculator.py '{"hs_code":"8518300000","origin_country":"CN",
                           "destination_country":"US","fob_value":1000,
                           "quantity":100,"freight_cost":200}'
    python3 calculator.py --file shipment.json --json

Exit codes
    0  calculated
    1  calculated but with warnings and --strict was passed
    2  invalid input
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence

try:  # same-directory import when run as `python3 scripts/calculator.py`
    from hs_lookup import get_section_301_rate
except ImportError:  # pragma: no cover - fallback for odd import orders
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from hs_lookup import get_section_301_rate  # type: ignore[no-redef]

RATES_AS_OF = "2026-01-01"


class Country(Enum):
    """Supported origin/destination buckets."""

    CN = "CN"
    US = "US"
    EU = "EU"
    UK = "UK"
    CA = "CA"
    AU = "AU"
    VN = "VN"
    MX = "MX"
    IN = "IN"
    JP = "JP"
    KR = "KR"


# ============================================================
# Rate data (illustrative)
# ============================================================

# MFN duty by 2-digit HS chapter. A missing chapter falls back to "default".
BASE_TARIFF_RATES: Dict[str, Dict[str, float]] = {
    "39": {"US": 0.065, "EU": 0.065, "UK": 0.065, "CA": 0.06, "AU": 0.05},
    "42": {"US": 0.08, "EU": 0.04, "UK": 0.04, "CA": 0.08, "AU": 0.05},
    "61": {"US": 0.12, "EU": 0.12, "UK": 0.12, "CA": 0.18, "AU": 0.10},
    "62": {"US": 0.12, "EU": 0.12, "UK": 0.12, "CA": 0.18, "AU": 0.10},
    "63": {"US": 0.08, "EU": 0.08, "UK": 0.08, "CA": 0.10, "AU": 0.05},
    "64": {"US": 0.10, "EU": 0.08, "UK": 0.08, "CA": 0.18, "AU": 0.05},
    "84": {"US": 0.0, "EU": 0.02, "UK": 0.02, "CA": 0.0, "AU": 0.0},
    "85": {"US": 0.0, "EU": 0.02, "UK": 0.02, "CA": 0.0, "AU": 0.0},
    "94": {"US": 0.0, "EU": 0.0, "UK": 0.0, "CA": 0.08, "AU": 0.05},
    "95": {"US": 0.0, "EU": 0.045, "UK": 0.045, "CA": 0.0, "AU": 0.05},
    "default": {"US": 0.05, "EU": 0.05, "UK": 0.05, "CA": 0.05, "AU": 0.05},
}

VAT_RATES: Dict[str, float] = {
    "US": 0.0,    # no federal VAT; state sales tax is handled separately
    "EU": 0.20,   # blended fallback; use destination_eu_country for accuracy
    "UK": 0.20,
    "CA": 0.05,   # GST only; PST varies by province
    "AU": 0.10,
    "JP": 0.10,
    "IN": 0.18,
}

EU_VAT_RATES: Dict[str, float] = {
    "DE": 0.19,
    "FR": 0.20,
    "IT": 0.22,
    "ES": 0.21,
    "NL": 0.21,
    "PL": 0.23,
    "BE": 0.21,
    "SE": 0.25,
    "IE": 0.23,
}

# EU member states, so that a shipment to "DE" uses the EU duty/VAT bucket
# instead of silently falling through to the 5% default row.
EU_MEMBERS = frozenset(EU_VAT_RATES) | {
    "AT", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "GR", "HU",
    "LV", "LT", "LU", "MT", "PT", "RO", "SK", "SI",
}

# Non-EU destinations that the rate tables have their own row for.
SOVEREIGN_BUCKETS = frozenset({"US", "UK", "CA", "AU", "JP", "IN"})


def region_of(country: str) -> str:
    """Map a country code to the bucket used by the duty/freight/VAT tables."""
    code = (country or "").strip().upper()
    if code in EU_MEMBERS:
        return "EU"
    if code in SOVEREIGN_BUCKETS:
        return code
    return code


TRADE_AGREEMENTS: Dict[tuple, Dict[str, Any]] = {
    ("MX", "US"): {"name": "USMCA", "reduction": 1.0},
    ("CA", "US"): {"name": "USMCA", "reduction": 1.0},
    ("VN", "EU"): {"name": "EVFTA", "reduction": 0.5},
    ("AU", "US"): {"name": "AUSFTA", "reduction": 1.0},
    ("KR", "US"): {"name": "KORUS", "reduction": 1.0},
}

EXCHANGE_RATES: Dict[str, float] = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.26,
    "CAD": 0.74,
    "AUD": 0.65,
    "CNY": 0.14,
    "JPY": 0.0067,
}

# Simplified landed-cost de minimis thresholds. These are policy-specific and
# can change; surfaced as warnings, not applied silently.
DE_MINIMIS = {
    "US": (800.0, "USD"),
    "EU": (150.0, "EUR"),
    "UK": (135.0, "GBP"),
    "AU": (1000.0, "AUD"),
    "CA": (150.0, "CAD"),
}

FREIGHT_RATES = {
    "sea": {"US": 0.8, "EU": 1.0, "UK": 1.1, "CA": 0.7, "AU": 1.2, "JP": 1.0},
    "air": {"US": 5.0, "EU": 5.5, "UK": 5.5, "CA": 4.5, "AU": 6.0, "JP": 5.2},
    "express": {"US": 8.0, "EU": 9.0, "UK": 9.0, "CA": 7.5, "AU": 10.0, "JP": 9.0},
}


class InputError(ValueError):
    """Raised for unusable input."""


# ============================================================
# Data structures
# ============================================================


@dataclass
class ProductInfo:
    description: str = ""
    hs_code: str = ""
    origin_country: str = "CN"
    fob_value: float = 0.0
    quantity: int = 1
    unit_weight_kg: float = 0.0
    currency: str = "USD"


@dataclass
class ShippingInfo:
    destination_country: str = "US"
    destination_eu_country: str = ""
    shipping_method: str = "sea"
    freight_cost: float = 0.0
    insurance_rate: float = 0.003


@dataclass
class CostBreakdown:
    fob_value: float = 0.0
    freight: float = 0.0
    insurance: float = 0.0
    cif_value: float = 0.0

    base_tariff_rate: float = 0.0
    base_tariff: float = 0.0
    section_301_rate: float = 0.0
    section_301_tariff: float = 0.0
    total_tariff_rate: float = 0.0
    total_tariff: float = 0.0
    vat_rate: float = 0.0
    vat: float = 0.0

    customs_clearance: float = 0.0
    port_fees: float = 0.0
    inland_freight: float = 0.0
    other_fees: float = 0.0

    total_taxes_fees: float = 0.0
    landed_cost: float = 0.0
    landed_cost_per_unit: float = 0.0

    trade_agreement: str = ""
    tariff_reduction: float = 0.0
    vat_recoverable: bool = False


@dataclass
class TariffResult:
    product: ProductInfo
    shipping: ShippingInfo
    breakdown: CostBreakdown
    hs_code_info: Dict[str, Any]
    warnings: List[str]
    summary: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "product": {
                "description": self.product.description,
                "hs_code": self.product.hs_code,
                "origin_country": self.product.origin_country,
                "destination_country": self.shipping.destination_country,
                "quantity": self.product.quantity,
            },
            "breakdown": {k: round(v, 4) if isinstance(v, float) else v
                          for k, v in self.breakdown.__dict__.items()},
            "warnings": self.warnings,
            "summary": self.summary,
            "rates_as_of": RATES_AS_OF,
        }


# ============================================================
# Helpers
# ============================================================


def get_hs_chapter(hs_code: str) -> str:
    cleaned = "".join(ch for ch in hs_code if ch.isdigit())
    return cleaned[:2] if len(cleaned) >= 2 else "00"


def get_hs_heading(hs_code: str) -> str:
    cleaned = "".join(ch for ch in hs_code if ch.isdigit())
    return cleaned[:4] if len(cleaned) >= 4 else cleaned.ljust(4, "0")


def get_base_tariff_rate(hs_code: str, destination: str) -> float:
    chapter = get_hs_chapter(hs_code)
    rates = BASE_TARIFF_RATES.get(chapter, BASE_TARIFF_RATES["default"])
    return rates.get(region_of(destination), BASE_TARIFF_RATES["default"].get(region_of(destination), 0.05))


def get_trade_agreement(origin: str, destination: str) -> Optional[Dict[str, Any]]:
    return TRADE_AGREEMENTS.get((origin.upper(), region_of(destination)))


def get_vat_rate(destination: str, eu_country: str = "") -> float:
    region = region_of(destination)
    if region == "EU":
        # Prefer the member state rate; fall back to the EU blend.
        if eu_country:
            return EU_VAT_RATES.get(eu_country.upper(), VAT_RATES["EU"])
        if destination.upper() in EU_VAT_RATES:
            return EU_VAT_RATES[destination.upper()]
        return VAT_RATES["EU"]
    return VAT_RATES.get(region, 0.0)


def estimate_freight(weight_kg: float, method: str, destination: str) -> float:
    table = FREIGHT_RATES.get(method, FREIGHT_RATES["sea"])
    rate = table.get(region_of(destination), 1.0)
    return weight_kg * rate


# ============================================================
# Calculation
# ============================================================


def calculate_landed_cost(
    product: ProductInfo,
    shipping: ShippingInfo,
    customs_clearance: float = 0.0,
    port_fees: float = 0.0,
    inland_freight: float = 0.0,
    other_fees: float = 0.0,
    custom_duty_rate: Optional[float] = None,
    custom_vat_rate: Optional[float] = None,
    vat_recoverable: bool = False,
) -> TariffResult:
    """Compute the landed cost for one shipment."""
    warnings: List[str] = []
    destination = shipping.destination_country.upper()
    region = region_of(destination)
    if region != destination:
        warnings.append(
            f"{destination} is treated as the {region} rate bucket for duty, "
            "VAT and freight."
        )

    origin = product.origin_country.upper()
    if origin not in EXCHANGE_RATES and origin not in {c.value for c in Country}:
        warnings.append(f"Unrecognised origin country {origin!r}; duty assumed MFN.")

    # 1. FOB, converted to USD when a currency is supplied.
    rate = EXCHANGE_RATES.get(product.currency.upper())
    if rate is None:
        warnings.append(
            f"Unknown currency {product.currency!r}; treating the FOB value as USD."
        )
        rate = 1.0
    fob = product.fob_value * rate

    # 2. Freight
    freight = shipping.freight_cost * rate
    if freight == 0 and product.unit_weight_kg > 0:
        total_weight = product.unit_weight_kg * product.quantity
        freight = estimate_freight(total_weight, shipping.shipping_method, destination)
        warnings.append(
            f"Freight was not supplied; estimated ${freight:.2f} for "
            f"{total_weight:.1f} kg by {shipping.shipping_method}."
        )

    # 3. Insurance and CIF
    insurance = fob * shipping.insurance_rate
    cif = fob + freight + insurance

    # 4. Duty rate
    base_rate = get_base_tariff_rate(product.hs_code, destination)
    if custom_duty_rate is not None:
        base_rate = custom_duty_rate
        warnings.append(f"Using supplied duty rate {custom_duty_rate * 100:.2f}% instead of the table.")
    elif get_hs_chapter(product.hs_code) not in BASE_TARIFF_RATES:
        warnings.append(
            f"No duty row for HS chapter {get_hs_chapter(product.hs_code)}; "
            "used the 5% default. Verify the classification."
        )

    # 5. Section 301 (single source of truth: hs_lookup)
    s301_rate = get_section_301_rate(product.hs_code, origin, destination)
    if s301_rate > 0:
        warnings.append(f"Section 301 additional duty applies: {s301_rate * 100:.1f}%.")

    # 6. Trade agreement
    agreement = get_trade_agreement(origin, destination)
    tariff_reduction = 0.0
    agreement_name = ""
    if agreement:
        agreement_name = agreement["name"]
        tariff_reduction = base_rate * agreement["reduction"]
        base_rate = base_rate * (1 - agreement["reduction"])
        warnings.append(
            f"Trade agreement {agreement_name} applied: "
            f"{agreement['reduction'] * 100:.0f}% duty reduction. Eligibility "
            "depends on rules of origin - confirm before relying on it."
        )

    # 7. Duty total. Ad valorem duty is normally assessed on CIF.
    total_tariff_rate = base_rate + s301_rate
    total_tariff = cif * total_tariff_rate

    # 8. VAT/GST, assessed on CIF + duty.
    vat_rate = (
        custom_vat_rate
        if custom_vat_rate is not None
        else get_vat_rate(destination, shipping.destination_eu_country)
    )
    if custom_vat_rate is not None:
        warnings.append(f"Using supplied VAT rate {custom_vat_rate * 100:.2f}%.")

    if region == "EU" and custom_vat_rate is None and not (
        shipping.destination_eu_country or destination in EU_VAT_RATES
    ):
        warnings.append(
            "Destination is EU but the member state is unknown; used the 20% "
            "blended rate. EU VAT ranges roughly 17-27% by member state."
        )
    if region == "US" and vat_rate > 0:
        warnings.append("US has no federal VAT; state sales tax is not modelled here.")

    vat_base = cif + total_tariff
    vat = vat_base * vat_rate

    if vat_recoverable:
        warnings.append(
            "VAT is excluded from landed cost because vat_recoverable=true. If you "
            "are not VAT-registered in the destination country, it is a real cost."
        )
    elif vat_rate > 0:
        warnings.append(
            "VAT is included in landed cost. VAT-registered sellers can usually "
            "reclaim it; pass vat_recoverable=true to exclude it."
        )

    # 9. Taxes and fees
    total_taxes = total_tariff + vat + customs_clearance + port_fees

    # 10. Landed cost
    billable_vat = 0.0 if vat_recoverable else vat
    landed_cost = cif + total_tariff + billable_vat + customs_clearance + port_fees + inland_freight + other_fees
    landed_cost_per_unit = (
        landed_cost / product.quantity if product.quantity > 0 else landed_cost
    )

    # De minimis is a warning, never a silent adjustment.
    threshold = DE_MINIMIS.get(region)
    if threshold is not None:
        limit, currency = threshold
        if cif <= limit:
            warnings.append(
                f"Shipment value is at or below the {region} de minimis "
                f"threshold ({limit:,.0f} {currency}). Duty/VAT may not apply - "
                "confirm the treatment for your shipment type."
            )

    breakdown = CostBreakdown(
        fob_value=round(fob, 2),
        freight=round(freight, 2),
        insurance=round(insurance, 2),
        cif_value=round(cif, 2),
        base_tariff_rate=round(base_rate, 4),
        base_tariff=round(cif * base_rate, 2),
        section_301_rate=round(s301_rate, 4),
        section_301_tariff=round(cif * s301_rate, 2),
        total_tariff_rate=round(total_tariff_rate, 4),
        total_tariff=round(total_tariff, 2),
        vat_rate=round(vat_rate, 4),
        vat=round(vat, 2),
        customs_clearance=round(customs_clearance, 2),
        port_fees=round(port_fees, 2),
        inland_freight=round(inland_freight, 2),
        other_fees=round(other_fees, 2),
        total_taxes_fees=round(total_taxes, 2),
        landed_cost=round(landed_cost, 2),
        landed_cost_per_unit=round(landed_cost_per_unit, 2),
        trade_agreement=agreement_name,
        tariff_reduction=round(tariff_reduction, 4),
        vat_recoverable=vat_recoverable,
    )

    summary = (
        f"Landed cost ${landed_cost:,.2f} (${landed_cost_per_unit:,.2f}/unit) | "
        f"Duty {total_tariff_rate * 100:.1f}% (${total_tariff:,.2f}) | "
        f"VAT {vat_rate * 100:.0f}% (${vat:,.2f}"
        + (", recoverable)" if vat_recoverable else ")")
    )

    return TariffResult(
        product=product,
        shipping=shipping,
        breakdown=breakdown,
        hs_code_info={
            "code": product.hs_code,
            "chapter": get_hs_chapter(product.hs_code),
            "heading": get_hs_heading(product.hs_code),
        },
        warnings=warnings,
        summary=summary,
    )


# ============================================================
# Input parsing
# ============================================================

FLAT_FIELDS = {
    "description",
    "hs_code",
    "origin_country",
    "fob_value",
    "quantity",
    "unit_weight_kg",
    "currency",
    "destination_country",
    "destination_eu_country",
    "shipping_method",
    "freight_cost",
    "insurance_rate",
    "customs_clearance",
    "port_fees",
    "inland_freight",
    "other_fees",
    "custom_duty_rate",
    "custom_vat_rate",
    "vat_recoverable",
}

NESTED_FIELDS = {"product", "shipping"}


def _require_number(data: Dict[str, Any], key: str, *, minimum: float = 0.0,
                    allow_none: bool = False) -> Optional[float]:
    if key not in data or data[key] is None:
        if allow_none:
            return None
        raise InputError(f"'{key}' is required.")
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InputError(f"'{key}' must be a number, got {type(value).__name__}.")
    if not math.isfinite(value):
        raise InputError(f"'{key}' must be finite.")
    if value < minimum:
        raise InputError(f"'{key}' must be >= {minimum} (got {value}).")
    return float(value)


def parse_payload(data: Dict[str, Any]) -> Dict[str, Any]:
    """Normalise flat or nested JSON into kwargs for calculate_landed_cost."""
    if not isinstance(data, dict):
        raise InputError("Input must be a JSON object.")

    unknown = sorted(set(data) - FLAT_FIELDS - NESTED_FIELDS)
    if unknown:
        raise InputError(
            "Unknown field(s): %s. Accepted: %s"
            % (", ".join(unknown), ", ".join(sorted(FLAT_FIELDS | NESTED_FIELDS)))
        )

    nested_product = data.get("product") or {}
    nested_shipping = data.get("shipping") or {}
    if not isinstance(nested_product, dict) or not isinstance(nested_shipping, dict):
        raise InputError("'product' and 'shipping' must be objects.")

    merged: Dict[str, Any] = {}
    merged.update(nested_product)
    merged.update(nested_shipping)
    merged.update({k: v for k, v in data.items() if k not in NESTED_FIELDS})

    hs_code = merged.get("hs_code", "")
    if not isinstance(hs_code, str):
        raise InputError("'hs_code' must be a string.")
    digits = "".join(ch for ch in hs_code if ch.isdigit())
    if len(digits) < 4:
        raise InputError(
            f"'hs_code' must contain at least 4 digits (got {hs_code!r})."
        )

    quantity = merged.get("quantity", 1)
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise InputError(f"'quantity' must be a positive integer (got {quantity!r}).")

    fob = _require_number(merged, "fob_value")
    assert fob is not None
    if fob <= 0:
        raise InputError("'fob_value' must be greater than 0.")

    product = ProductInfo(
        description=str(merged.get("description", "")),
        hs_code=digits,
        origin_country=str(merged.get("origin_country", "CN")).upper(),
        fob_value=fob,
        quantity=quantity,
        unit_weight_kg=_require_number(merged, "unit_weight_kg", allow_none=True) or 0.0,
        currency=str(merged.get("currency", "USD")).upper(),
    )

    shipping = ShippingInfo(
        destination_country=str(merged.get("destination_country", "US")).upper(),
        destination_eu_country=str(merged.get("destination_eu_country", "")).upper(),
        shipping_method=str(merged.get("shipping_method", "sea")).lower(),
        freight_cost=_require_number(merged, "freight_cost", allow_none=True) or 0.0,
        insurance_rate=_require_number(merged, "insurance_rate", allow_none=True) or 0.003,
    )

    if shipping.shipping_method not in FREIGHT_RATES:
        raise InputError(
            f"'shipping_method' must be one of {', '.join(sorted(FREIGHT_RATES))} "
            f"(got {shipping.shipping_method!r})."
        )

    custom_duty = _require_number(merged, "custom_duty_rate", allow_none=True)
    custom_vat = _require_number(merged, "custom_vat_rate", allow_none=True)
    for name, value in (("custom_duty_rate", custom_duty), ("custom_vat_rate", custom_vat)):
        if value is not None and value > 1:
            raise InputError(f"'{name}' must be a fraction (0.075), not a percent.")

    vat_recoverable = merged.get("vat_recoverable", False)
    if not isinstance(vat_recoverable, bool):
        raise InputError("'vat_recoverable' must be true or false.")

    return {
        "product": product,
        "shipping": shipping,
        "customs_clearance": _require_number(merged, "customs_clearance", allow_none=True) or 0.0,
        "port_fees": _require_number(merged, "port_fees", allow_none=True) or 0.0,
        "inland_freight": _require_number(merged, "inland_freight", allow_none=True) or 0.0,
        "other_fees": _require_number(merged, "other_fees", allow_none=True) or 0.0,
        "custom_duty_rate": custom_duty,
        "custom_vat_rate": custom_vat,
        "vat_recoverable": vat_recoverable,
    }


# ============================================================
# Output
# ============================================================


def format_report(result: TariffResult, lang: str = "en") -> str:
    """Render a landed-cost report."""
    b = result.breakdown
    p = result.product
    s = result.shipping

    if lang == "zh":
        heading = "到岸成本报告"
        route = f"{p.origin_country} -> {s.destination_country}"
        rows = [
            ("FOB 货值", b.fob_value),
            ("国际运费", b.freight),
            ("保险费", b.insurance),
            ("CIF 到岸价", b.cif_value),
            ("基础关税", b.base_tariff),
            ("301 附加关税", b.section_301_tariff),
            ("增值税/消费税", b.vat),
            ("清关费", b.customs_clearance),
            ("港口费", b.port_fees),
            ("内陆运输", b.inland_freight),
            ("其他费用", b.other_fees),
        ]
        total_label = "到岸成本"
        unit_label = "单价"
    else:
        heading = "Tariff & Landed Cost Report"
        route = f"{p.origin_country} -> {s.destination_country}"
        rows = [
            ("FOB value", b.fob_value),
            ("International freight", b.freight),
            ("Insurance", b.insurance),
            ("CIF value", b.cif_value),
            ("Base duty", b.base_tariff),
            ("Section 301 duty", b.section_301_tariff),
            ("VAT/GST", b.vat),
            ("Customs clearance", b.customs_clearance),
            ("Port fees", b.port_fees),
            ("Inland freight", b.inland_freight),
            ("Other fees", b.other_fees),
        ]
        total_label = "Landed cost"
        unit_label = "Per unit"

    lines = [
        f"**{heading}**",
        "",
        f"**Product**: {p.description or '(no description)'}",
        f"**HS code**: {p.hs_code}",
        f"**Route**: {route}",
        f"**Quantity**: {p.quantity} units",
        f"**Currency**: {p.currency}",
        "",
    ]

    width = max(len(label) for label, _ in rows)
    for label, amount in rows:
        if amount:
            lines.append(f"  {label:<{width}}  ${amount:>10,.2f}")
    lines.extend([
        f"  {'-' * (width + 14)}",
        f"  {total_label:<{width}}  ${b.landed_cost:>10,.2f}",
        f"  {unit_label:<{width}}  ${b.landed_cost_per_unit:>10,.2f}",
        "",
        f"  Total tariff rate : {b.total_tariff_rate * 100:.2f}%",
        f"  VAT rate          : {b.vat_rate * 100:.2f}%"
        + (" (recoverable, excluded)" if b.vat_recoverable else ""),
    ])

    if b.trade_agreement:
        lines.append(
            f"  Trade agreement   : {b.trade_agreement} "
            f"({b.tariff_reduction * 100:.1f}% duty reduction)"
        )

    lines.extend(["", result.summary])

    if result.warnings:
        lines.extend(["", "**Caveats**", ""])
        for warning in result.warnings:
            lines.append(f"  - {warning}")

    lines.extend([
        "",
        "---",
        f"Rates as of {RATES_AS_OF}. Illustrative data: confirm classification, "
        "duty rate and trade-agreement eligibility with a licensed customs "
        "broker before placing a purchase order.",
    ])
    return "\n".join(lines)


# ============================================================
# CLI
# ============================================================

DEMO_PAYLOAD: Dict[str, Any] = {
    "description": "Wireless Bluetooth Earbuds",
    "hs_code": "8518300000",
    "origin_country": "CN",
    "destination_country": "US",
    "fob_value": 5000.00,
    "quantity": 500,
    "unit_weight_kg": 0.1,
    "shipping_method": "sea",
    "freight_cost": 200.00,
    "insurance_rate": 0.003,
    "customs_clearance": 150.0,
    "port_fees": 50.0,
    "inland_freight": 100.0,
}


def _read_payload(source: str) -> Dict[str, Any]:
    if source == "-":
        raw = sys.stdin.read()
    elif source.lstrip().startswith("{"):
        raw = source
    else:
        try:
            with open(source, "r", encoding="utf-8") as handle:
                raw = handle.read()
        except OSError as exc:
            raise InputError(f"Cannot read {source!r}: {exc}") from exc

    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise InputError(
            f"Invalid JSON: {exc.msg} at line {exc.lineno} column {exc.colno}."
        ) from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="calculator.py",
        description="Landed-cost calculator: duty, Section 301, VAT/GST, fees.",
        epilog=(
            "Example: python3 calculator.py '{\"hs_code\":\"8518300000\","
            "\"origin_country\":\"CN\",\"destination_country\":\"US\","
            "\"fob_value\":1000,\"quantity\":100,\"freight_cost\":200}'"
        ),
    )
    parser.add_argument("payload", nargs="?", help="JSON object, file path, or '-' for stdin.")
    parser.add_argument("--file", help="Read the JSON payload from this file.")
    parser.add_argument("--demo", action="store_true", help="Run the built-in demo shipment.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if any caveats were produced.")
    parser.add_argument("--lang", choices=("en", "zh"), default="en")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.demo:
            data: Dict[str, Any] = dict(DEMO_PAYLOAD)
        elif args.file:
            data = _read_payload(args.file)
        elif args.payload:
            data = _read_payload(args.payload)
        else:
            parser.error("provide a JSON payload, --file, or --demo")
            return 2

        kwargs = parse_payload(data)
        result = calculate_landed_cost(**kwargs)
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
