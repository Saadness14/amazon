"""Regression tests for the Amazon FBA calculator.

Each test that pins a fee value names the published Amazon US rate-card row it
came from, so a rate refresh has an obvious place to be updated.

Note on dimensions: several tests need a product whose *dimensional* weight is
smaller than its unit weight, otherwise the shipping weight (and therefore the
fee band) is driven by DIM weight rather than the weight under test. The
`LS_DIMS` box below (4 x 3 x 1 in) has a DIM weight of only 0.086 lb, and its
1 in shortest side keeps it out of Small Standard.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FBA_SCRIPT = REPO_ROOT / "amazon-fba-calculator" / "scripts" / "calculator.py"

NONPEAK = "2026-06-01"   # inside 2026-01-15 .. 2026-10-14
PEAK = "2026-11-20"      # inside 2026-10-15 .. 2027-01-14

# Large Standard box with negligible DIM weight.
LS_DIMS = {"length": 4.0, "width": 3.0, "height": 1.0}


def build(fba, **overrides):
    data = {
        "length": 10.0,
        "width": 6.0,
        "height": 3.0,
        "weight": 1.2,
        "selling_price": 29.99,
        "product_cost": 8.0,
        "ship_date": NONPEAK,
    }
    data.update(overrides)
    return fba.parse_product(data)


def build_ls(fba, **overrides):
    """A Large Standard product whose fee is driven by unit weight."""
    data = dict(LS_DIMS)
    data.update(overrides)
    return build(fba, **data)


# ----------------------------------------------------------------------
# Size tier classification
# ----------------------------------------------------------------------


def test_small_standard_boundary(fba):
    product = build(fba, length=15.0, width=12.0, height=0.75, weight=0.9)
    assert fba.calculate(product).size_tier.tier is fba.SizeTier.SMALL_STANDARD


def test_t_shirt_case_is_large_standard_not_small(fba):
    """Amazon's own example: a 1 in shortest side misses the 0.75 in cap."""
    product = build(fba, length=8.5, width=4.8, height=1.0, weight=6.08 / 16)
    assert fba.calculate(product).size_tier.tier is fba.SizeTier.LARGE_STANDARD


def test_dimension_order_does_not_change_tier_or_fee(fba):
    """Regression: girth used to depend on the order dimensions were typed in."""
    fees = set()
    tiers = set()
    for dims in [(50, 20, 5), (5, 20, 50), (20, 5, 50)]:
        product = build(
            fba,
            length=dims[0],
            width=dims[1],
            height=dims[2],
            weight=100.0,
            selling_price=400.0,
            product_cost=100.0,
        )
        result = fba.calculate(product)
        tiers.add(result.size_tier.tier)
        fees.add(result.fees.fba_fulfillment_fee)
    assert len(tiers) == 1, f"tier changed with dimension order: {tiers}"
    assert len(fees) == 1, f"fee changed with dimension order: {fees}"


def test_girth_uses_median_and_shortest_sides(fba):
    dims = fba.ProductDimensions(length=5, width=20, height=50, weight=10)
    # longest 50, median 20, shortest 5 -> 50 + 2 * (20 + 5)
    assert dims.length_plus_girth == pytest.approx(100.0)


def test_extra_large_band_assignment(fba):
    # 62 in longest side is beyond Large Bulky's 59 in; DIM weight stays low.
    product = build(fba, length=62.0, width=10.0, height=10.0, weight=55.0,
                    selling_price=500.0)
    assert fba.calculate(product).size_tier.tier is fba.SizeTier.EXTRA_LARGE_50_70


# ----------------------------------------------------------------------
# Shipping-weight rule
# ----------------------------------------------------------------------


def test_small_standard_uses_unit_weight_not_dimensional(fba):
    """Amazon bills Small Standard on unit weight only."""
    thin = build(fba, length=15.0, width=12.0, height=0.75, weight=0.25,
                 selling_price=20.0)
    result = fba.calculate(thin)
    assert result.size_tier.tier is fba.SizeTier.SMALL_STANDARD
    assert result.size_tier.shipping_weight == pytest.approx(0.25)
    # 4 oz row, $10-$50 column, 2026 non-peak = $3.42.
    assert result.fees.fba_fulfillment_fee == pytest.approx(3.42)


def test_large_standard_uses_greater_of_unit_and_dimensional(fba):
    product = build(fba, length=18.0, width=14.0, height=8.0, weight=1.0,
                    selling_price=20.0)
    result = fba.calculate(product)
    assert result.size_tier.dimensional_weight > result.size_tier.actual_weight
    assert result.size_tier.shipping_weight == pytest.approx(
        result.size_tier.dimensional_weight
    )


# ----------------------------------------------------------------------
# Published rate-card values
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "weight_lb,expected",
    [
        (0.05, 2.43),   # 2 oz or less
        (0.2, 2.49),    # 2+ to 4 oz
        (0.3, 2.56),    # 4+ to 6 oz
        (0.45, 2.66),   # 6+ to 8 oz
        (0.6, 2.77),    # 8+ to 10 oz
        (0.7, 2.82),    # 10+ to 12 oz
        (0.85, 2.92),   # 12+ to 14 oz
        (0.95, 2.95),   # 14+ to 16 oz
    ],
)
def test_small_standard_under_10_nonpeak(fba, weight_lb, expected):
    product = build(fba, length=10, width=8, height=0.5, weight=weight_lb,
                    selling_price=9.99)
    result = fba.calculate(product)
    assert result.size_tier.tier is fba.SizeTier.SMALL_STANDARD
    assert result.fees.fba_fulfillment_fee == pytest.approx(expected)


@pytest.mark.parametrize(
    "weight_lb,expected",
    [
        (0.2, 3.73),   # 4 oz or less
        (0.4, 3.95),   # 4+ to 8 oz
        (0.6, 4.20),   # 8+ to 12 oz
        (0.9, 4.60),   # 12+ to 16 oz
        (1.1, 5.04),   # 1+ to 1.25 lb
        (1.4, 5.42),   # 1.25+ to 1.5 lb
        (1.6, 5.57),   # 1.5+ to 1.75 lb
        (1.9, 5.82),   # 1.75+ to 2 lb
        (2.1, 5.92),   # 2+ to 2.25 lb
        (2.4, 6.10),   # 2.25+ to 2.5 lb
        (2.6, 6.26),   # 2.5+ to 2.75 lb
        (2.9, 6.67),   # 2.75+ to 3 lb
    ],
)
def test_large_standard_mid_band_nonpeak(fba, weight_lb, expected):
    """$10-$50 column, 2026 non-peak."""
    result = fba.calculate(build_ls(fba, weight=weight_lb, selling_price=20.0))
    assert result.fees.fba_fulfillment_fee == pytest.approx(expected)


def test_large_standard_above_three_pounds_adds_per_4oz(fba):
    """The 3+ to 20 lb row is a base fee plus $0.08 per 4 oz above 3 lb."""
    product = build(fba, length=16, width=10, height=6, weight=19.0,
                    selling_price=80.0, product_cost=25.0)
    result = fba.calculate(product)
    # over-$50 column: base 7.23 + ceil((304 - 48) / 4) * 0.08 = 7.23 + 5.12
    assert result.fees.fba_fulfillment_fee == pytest.approx(12.35)


def test_three_pounds_exact_uses_fixed_band(fba):
    result = fba.calculate(build_ls(fba, weight=3.0, selling_price=20.0))
    assert result.fees.fba_fulfillment_fee == pytest.approx(6.67)


def test_peak_card_selected_inside_window(fba):
    result = fba.calculate(build_ls(fba, weight=0.9, ship_date=PEAK))
    # 12+ to 16 oz, $10-$50, peak = 4.89
    assert result.fees.fba_fulfillment_fee == pytest.approx(4.89)
    assert "peak" in result.rate_card.lower()


def test_nonpeak_card_selected_outside_window(fba):
    result = fba.calculate(build_ls(fba, weight=0.9, ship_date=NONPEAK))
    assert result.fees.fba_fulfillment_fee == pytest.approx(4.60)
    assert result.rate_card.lower().startswith("2026 non-peak")


def test_unknown_future_date_warns_instead_of_guessing(fba):
    result = fba.calculate(build(fba, ship_date="2027-06-01"))
    assert any("approximation" in w or "2027" in w for w in result.warnings)


# ----------------------------------------------------------------------
# Price bands
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "price,expected_index",
    [(9.99, 0), (10.00, 1), (29.99, 1), (50.00, 1), (50.01, 2)],
)
def test_price_band_boundaries(fba, price, expected_index):
    assert fba.price_band(price)[0] == expected_index


def test_low_price_band_is_cheapest(fba):
    cheap = fba.calculate(build_ls(fba, weight=0.9, selling_price=9.99))
    regular = fba.calculate(build_ls(fba, weight=0.9, selling_price=10.00))
    assert cheap.fees.fba_fulfillment_fee < regular.fees.fba_fulfillment_fee


# ----------------------------------------------------------------------
# Fuel surcharge
# ----------------------------------------------------------------------


def test_fuel_surcharge_not_applied_before_april_17_2026(fba):
    result = fba.calculate(build_ls(fba, weight=0.9, ship_date="2026-03-01"))
    assert result.fees.fuel_surcharge == 0.0
    assert result.surcharge_applied is False


def test_fuel_surcharge_applied_from_april_17_2026(fba):
    result = fba.calculate(build_ls(fba, weight=0.9, ship_date="2026-04-17"))
    assert result.fees.fuel_surcharge == pytest.approx(4.60 * 0.035, abs=0.01)


def test_fuel_surcharge_applies_to_peak_rates_too(fba):
    result = fba.calculate(build_ls(fba, weight=0.9, ship_date=PEAK))
    assert result.fees.fuel_surcharge == pytest.approx(4.89 * 0.035, abs=0.01)


# ----------------------------------------------------------------------
# Referral fees
# ----------------------------------------------------------------------


def test_referral_minimum_applies_to_cheap_items(fba):
    fee, _, _ = fba.compute_referral_fee(1.00, "default")
    assert fee == pytest.approx(0.30)


def test_referral_flat_rate(fba):
    fee, _, _ = fba.compute_referral_fee(30.0, "default")
    assert fee == pytest.approx(4.50)


def test_referral_furniture_is_tiered(fba):
    # 15% on the first $200 plus 10% above it
    fee, _, _ = fba.compute_referral_fee(400.0, "furniture")
    assert fee == pytest.approx(50.0)


def test_referral_electronics_is_eight_percent(fba):
    fee, _, _ = fba.compute_referral_fee(300.0, "electronics")
    assert fee == pytest.approx(24.0)


def test_referral_beauty_threshold(fba):
    low, _, _ = fba.compute_referral_fee(10.0, "beauty")
    high, _, _ = fba.compute_referral_fee(20.0, "beauty")
    assert low == pytest.approx(0.80)
    assert high == pytest.approx(3.00)


def test_unknown_category_warns(fba):
    _, _, warnings = fba.compute_referral_fee(30.0, "not_a_category")
    assert any("Unknown referral category" in w for w in warnings)


# ----------------------------------------------------------------------
# Validation
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        {"weight": "oops"},
        {"bogus": 1},
        {"selling_price": 0},
        {"weight": 0},
        {"length": 0, "width": 0, "height": 0},
        {"weight": -1},
        {"monthly_units_sold": 1.5},
        {"ship_date": "not-a-date"},
    ],
)
def test_invalid_input_raises(fba, payload):
    base = {"length": 10, "width": 6, "height": 3, "weight": 1.2,
            "selling_price": 20.0, "product_cost": 5.0}
    base.update(payload)
    with pytest.raises(fba.InputError):
        fba.parse_product(base)


def test_unknown_field_error_lists_accepted_fields(fba):
    with pytest.raises(fba.InputError) as excinfo:
        fba.parse_product({
            "length": 10, "width": 6, "height": 3, "weight": 1.2,
            "selling_price": 20.0, "typo_field": 1,
        })
    assert "typo_field" in str(excinfo.value)
    assert "selling_price" in str(excinfo.value)


# ----------------------------------------------------------------------
# CLI contract
# ----------------------------------------------------------------------


def run_cli(*args, stdin=None):
    return subprocess.run(
        [sys.executable, str(FBA_SCRIPT), *args],
        capture_output=True,
        text=True,
        input=stdin,
    )


def test_cli_reports_bad_json_with_exit_2_not_a_demo_report():
    """Regression: a bad payload used to print a report for a different product."""
    result = run_cli('{"weight": "oops"}')
    assert result.returncode == 2
    assert "error:" in result.stderr
    assert "Fee Calculation Report" not in result.stdout
    assert "DEMO001" not in result.stdout


def test_cli_json_output_is_parseable():
    result = run_cli(
        '{"length":10,"width":6,"height":3,"weight":1.2,'
        '"selling_price":29.99,"product_cost":8}',
        "--json",
    )
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["fees"]["fba_fulfillment_fee"] > 0
    assert "warnings" in payload


def test_cli_reads_stdin():
    result = run_cli(
        "-", "--json",
        stdin='{"length":10,"width":6,"height":3,"weight":1.2,'
              '"selling_price":29.99,"product_cost":8}',
    )
    assert result.returncode == 0
    assert json.loads(result.stdout)["profit"]["net_profit"] > 0


def test_cli_strict_exits_nonzero_on_warnings():
    result = run_cli(
        '{"length":10,"width":6,"height":3,"weight":1.2,'
        '"selling_price":29.99,"product_cost":8}',
        "--strict",
    )
    assert result.returncode == 1
