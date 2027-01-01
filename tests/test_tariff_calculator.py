"""Regression tests for the tariff / landed-cost calculator and HS lookup."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TARIFF_SCRIPT = REPO_ROOT / "tariff-calculator-amazon" / "scripts" / "calculator.py"
HS_SCRIPT = REPO_ROOT / "tariff-calculator-amazon" / "scripts" / "hs_lookup.py"


def base_payload(**overrides):
    payload = {
        "hs_code": "8518300000",
        "origin_country": "CN",
        "destination_country": "US",
        "fob_value": 1000.0,
        "quantity": 100,
        "freight_cost": 200.0,
    }
    payload.update(overrides)
    return payload


def compute(tariff, **overrides):
    kwargs = tariff.parse_payload(base_payload(**overrides))
    return tariff.calculate_landed_cost(**kwargs)


def run_cli(script, *args, stdin=None):
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        input=stdin,
    )


# ----------------------------------------------------------------------
# The documented CLI contract
# ----------------------------------------------------------------------


def test_documented_json_invocation_is_honoured():
    """Regression: SKILL.md documents a JSON payload that main() used to discard.

    Before the fix this printed the hardcoded $5,000 / 500-unit demo shipment
    no matter what was passed in.
    """
    result = run_cli(TARIFF_SCRIPT, json.dumps(base_payload()))
    assert result.returncode == 0
    assert "$  1,000.00" in result.stdout        # FOB we asked for
    assert "$  5,000.00" not in result.stdout    # old demo value
    assert "100 units" in result.stdout


def test_cli_without_payload_is_a_usage_error():
    result = run_cli(TARIFF_SCRIPT)
    assert result.returncode == 2
    assert "provide a JSON payload" in result.stderr


def test_cli_rejects_bad_json_with_exit_2():
    result = run_cli(TARIFF_SCRIPT, "{not json}")
    assert result.returncode == 2
    assert "Invalid JSON" in result.stderr


def test_cli_accepts_nested_product_and_shipping_blocks():
    payload = {
        "product": {"hs_code": "8518300000", "origin_country": "CN", "fob_value": 500.0},
        "shipping": {"destination_country": "US", "freight_cost": 50.0},
        "quantity": 10,
    }
    result = run_cli(TARIFF_SCRIPT, json.dumps(payload), "--json")
    assert result.returncode == 0
    parsed = json.loads(result.stdout)
    assert parsed["breakdown"]["fob_value"] == pytest.approx(500.0)


def test_cli_demo_flag_still_works():
    result = run_cli(TARIFF_SCRIPT, "--demo")
    assert result.returncode == 0
    assert "Landed cost" in result.stdout


def test_cli_reads_stdin():
    result = run_cli(TARIFF_SCRIPT, "-", "--json", stdin=json.dumps(base_payload()))
    assert result.returncode == 0
    assert json.loads(result.stdout)["breakdown"]["cif_value"] > 0


# ----------------------------------------------------------------------
# Duty calculation
# ----------------------------------------------------------------------


def test_section_301_matches_hs_lookup(tariff, hs):
    """Regression: the two files used to disagree for the same HS code."""
    rate = hs.get_section_301_rate("8518300000", "CN", "US")
    result = compute(tariff)
    assert result.breakdown.section_301_rate == pytest.approx(rate)
    assert rate == pytest.approx(0.075)


def test_section_301_not_applied_outside_china_to_us(tariff):
    result = compute(tariff, origin_country="VN")
    assert result.breakdown.section_301_rate == 0.0


def test_section_301_heading_fallback(hs):
    # 8504 chargers are in the DB; an unknown 10-digit code in the same
    # heading should still pick up the heading rate.
    assert hs.get_section_301_rate("8504409999", "CN", "US") == pytest.approx(0.25)


def test_eu_member_state_uses_eu_duty_bucket(tariff):
    """Regression: DE used to fall through to the 5% default duty row."""
    result = compute(tariff, destination_country="DE")
    de_duty = result.breakdown.base_tariff_rate
    us_duty = compute(tariff, destination_country="US").breakdown.base_tariff_rate
    assert de_duty != us_duty
    assert de_duty == pytest.approx(0.02)  # chapter 85, EU


def test_eu_member_state_uses_its_own_vat_rate(tariff):
    germany = compute(tariff, destination_country="DE")
    assert germany.breakdown.vat_rate == pytest.approx(0.19)


def test_custom_duty_and_vat_rates_are_accepted(tariff):
    """SKILL.md documented these parameters; they must actually work."""
    result = compute(
        tariff,
        hs_code="9503009000",
        destination_country="DE",
        custom_duty_rate=0.047,
        custom_vat_rate=0.19,
    )
    assert result.breakdown.base_tariff_rate == pytest.approx(0.047)
    assert result.breakdown.vat_rate == pytest.approx(0.19)


def test_vat_recoverable_excludes_vat_from_landed_cost(tariff):
    with_vat = compute(tariff, destination_country="DE", vat_recoverable=False)
    without_vat = compute(tariff, destination_country="DE", vat_recoverable=True)
    assert without_vat.breakdown.landed_cost < with_vat.breakdown.landed_cost
    assert without_vat.breakdown.landed_cost == pytest.approx(
        with_vat.breakdown.landed_cost - with_vat.breakdown.vat, abs=0.02
    )


def test_missing_freight_is_estimated_and_warned(tariff):
    result = compute(tariff, freight_cost=0, unit_weight_kg=0.1)
    assert result.breakdown.freight > 0
    assert any("estimated" in w.lower() for w in result.warnings)


def test_de_minimis_warning(tariff):
    result = compute(tariff, fob_value=500.0)
    assert any("de minimis" in w for w in result.warnings)


def test_landed_cost_per_unit_divides_by_quantity(tariff):
    result = compute(tariff, quantity=100)
    assert result.breakdown.landed_cost_per_unit == pytest.approx(
        result.breakdown.landed_cost / 100, abs=0.01
    )


# ----------------------------------------------------------------------
# Validation
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "overrides",
    [
        {"hs_code": ""},
        {"hs_code": "85"},
        {"quantity": 0},
        {"quantity": 1.5},
        {"fob_value": 0},
        {"fob_value": -5},
        {"custom_duty_rate": 7.5},
        {"shipping_method": "teleport"},
        {"vat_recoverable": "yes"},
        {"bogus_field": 1},
    ],
)
def test_invalid_payloads_are_rejected(tariff, overrides):
    with pytest.raises(tariff.InputError):
        tariff.parse_payload(base_payload(**overrides))


def test_unknown_field_message_is_actionable(tariff):
    with pytest.raises(tariff.InputError) as excinfo:
        tariff.parse_payload(base_payload(typo="x"))
    assert "typo" in str(excinfo.value)
    assert "hs_code" in str(excinfo.value)


# ----------------------------------------------------------------------
# HS lookup CLI
# ----------------------------------------------------------------------


def test_hs_lookup_requires_an_argument():
    """Regression: with no argument it used to silently search for 'earbuds'."""
    result = run_cli(HS_SCRIPT)
    assert result.returncode == 2


def test_hs_lookup_finds_earbuds():
    result = run_cli(HS_SCRIPT, "wireless earbuds")
    assert result.returncode == 0
    assert "8518300000" in result.stdout


def test_hs_lookup_returns_exit_1_when_nothing_matches():
    result = run_cli(HS_SCRIPT, "zzzz nonsense qqqq")
    assert result.returncode == 1


def test_hs_lookup_keyword_matching_is_case_insensitive(hs):
    """Regression: capitalised mapping keys could never match a lowercased query."""
    upper = [code for code, _, _ in hs.search_hs_code("Furniture")]
    lower = [code for code, _, _ in hs.search_hs_code("furniture")]
    assert upper == lower
    assert upper, "furniture should match at least one code"


def test_hs_lookup_json_output():
    result = run_cli(HS_SCRIPT, "--json", "headphones")
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["results"][0]["code"].startswith("8518")


def test_hs_lookup_has_no_dangling_keyword_targets(hs):
    assert all(code in hs.HS_DATABASE for code in hs.KEYWORD_MAPPING.values())
