---
name: tariff-calculator-amazon
version: 2.0.0
description: "Landed-cost calculator for Amazon importers. Computes FOB, freight, insurance, CIF, MFN duty, Section 301 additional duty, trade-agreement reductions, VAT/GST, clearance and port fees, and landed cost per unit for any origin and destination route."
author: Nexscope AI
metadata: {"nexscope":{"emoji":"💰","category":"ecommerce"}}
---

# Tariff Calculator — Amazon 💰

Landed-cost calculator for international Amazon sellers.

## Installation

```bash
npx skills add nexscope-ai/Amazon-Skills --skill tariff-calculator-amazon -g
```

## What it computes

- **CIF** — FOB + international freight + insurance.
- **MFN duty** — from a bundled duty table by HS chapter and destination, or
  from a rate you supply.
- **Section 301** — additional US duty on China-origin goods. Read from
  `scripts/hs_lookup.py`, which is the single source of truth, so the lookup
  tool and the calculator can never disagree.
- **Trade agreements** — USMCA, EVFTA, AUSFTA, KORUS reductions.
- **VAT/GST** — EU member-state rates, UK, CA GST, AU GST, JP, IN; or your own
  rate. Supports treating VAT as recoverable.
- **Landed cost and per-unit landed cost**, plus a de minimis check.

Always reports its caveats: unknown HS sections, blended VAT fallbacks, de
minimis thresholds, and trade-agreement eligibility all surface as warnings
rather than being silently absorbed.

## Input

Unknown fields are rejected so a typo cannot silently fall back to a default.

| Field | Type | Notes |
|-------|------|-------|
| `hs_code` | string | At least 4 digits. Required. |
| `origin_country` | string | ISO code, default `CN`. |
| `destination_country` | string | ISO code or `EU`. EU member states are mapped to the EU bucket automatically. |
| `destination_eu_country` | string | Optional; disambiguates the EU VAT rate. |
| `fob_value` | number | Required, > 0. |
| `quantity` | integer | Required, > 0. |
| `currency` | string | `USD` (default), `EUR`, `GBP`, `CAD`, `AUD`, `CNY`, `JPY`. |
| `unit_weight_kg` | number | Used to estimate freight when `freight_cost` is 0. |
| `shipping_method` | string | `sea` (default), `air`, `express`. |
| `freight_cost` | number | Total freight; 0 triggers an estimate plus a warning. |
| `insurance_rate` | number | Fraction, default `0.003`. |
| `customs_clearance`, `port_fees`, `inland_freight`, `other_fees` | number | Fixed costs, default 0. |
| `custom_duty_rate` | number | Fraction (e.g. `0.047`), overrides the duty table. |
| `custom_vat_rate` | number | Fraction (e.g. `0.19`), overrides the VAT table. |
| `vat_recoverable` | boolean | `true` excludes VAT from landed cost when you can reclaim it. |

A nested `{"product": {...}, "shipping": {...}}` form is also accepted.

## Usage

```bash
# Demo shipment
python3 scripts/calculator.py --demo

# Inline JSON
python3 scripts/calculator.py '{
  "hs_code": "8518300000",
  "origin_country": "CN",
  "destination_country": "US",
  "fob_value": 5000.00,
  "quantity": 500,
  "freight_cost": 200.00
}'

# Custom duty and VAT rates for a specific route
python3 scripts/calculator.py '{
  "hs_code": "9503009000",
  "origin_country": "VN",
  "destination_country": "DE",
  "fob_value": 10000.00,
  "quantity": 1000,
  "freight_cost": 500.00,
  "custom_duty_rate": 0.047,
  "custom_vat_rate": 0.19
}'

# From a file, or from stdin
python3 scripts/calculator.py --file shipment.json
cat shipment.json | python3 scripts/calculator.py -

# Machine-readable output; non-zero exit when caveats exist
python3 scripts/calculator.py '{"hs_code":"8518300000","fob_value":1000,"quantity":100}' --json --strict
```

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | Calculated. |
| `1` | Calculated with caveats and `--strict` was passed. |
| `2` | Invalid or missing input. |

## HS code lookup

```bash
python3 scripts/hs_lookup.py "wireless earbuds"
python3 scripts/hs_lookup.py 8518
python3 scripts/hs_lookup.py --json "bluetooth speaker"
```

Exit codes: `0` match found, `1` no match, `2` usage error. Run with no
argument and it prints usage rather than guessing a query.

## Output example

```
**Tariff & Landed Cost Report**

**Product**: Wireless Bluetooth Earbuds
**HS code**: 8518300000
**Route**: CN -> US
**Quantity**: 500 units
**Currency**: USD

  FOB value              $  5,000.00
  International freight  $    200.00
  Insurance              $     15.00
  CIF value              $  5,215.00
  Section 301 duty       $    391.13
  Customs clearance      $    150.00
  Port fees              $     50.00
  Inland freight         $    100.00
  -----------------------------------
  Landed cost            $  5,906.13
  Per unit               $     11.81

  Total tariff rate : 7.50%
  VAT rate          : 0.00%
```

## Trade agreement support

| Agreement | Route | Benefit |
|-----------|-------|---------|
| USMCA | MX/CA → US | Full duty elimination |
| EVFTA | VN → EU | 50% reduction |
| AUSFTA | AU → US | Full duty elimination |
| KORUS | KR → US | Full duty elimination |

Eligibility depends on rules of origin and supporting documentation. The report
warns whenever an agreement is applied.

## Limitations — read this before acting on the numbers

The bundled HS table and duty rates are an **illustrative subset**, not a
customs database. Rates are dated (`RATES_AS_OF` in `scripts/calculator.py`) and
Section 301 exclusions change frequently and are product-specific. Treat the
output as an estimate for planning and **confirm classification and duty with a
licensed customs broker before placing a purchase order**.

VAT is included in landed cost by default. VAT-registered sellers can usually
reclaim it — pass `"vat_recoverable": true` to exclude it and get the
cost-of-goods view.

---

**Part of [Nexscope AI](https://www.nexscope.ai/?co-from=skill) — AI tools for e-commerce sellers.**
