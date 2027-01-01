---
name: amazon-fba-calculator
version: 2.0.0
description: "Amazon FBA fee and profit calculator for the US marketplace. Applies the 2026 size tiers, price bands (under $10 / $10-$50 / over $50), dimensional weight, the 3.5% fuel and logistics surcharge, holiday peak rates, referral fee tiers and per-item minimums, then reports net margin, ROI and breakeven price."
platform: amazon
lang: en
---

# Amazon FBA Calculator

Compute Amazon's FBA fees and the resulting profit for a single SKU, then read
the caveats alongside the numbers.

## What it models

- **2026 size tiers** — Small Standard, Large Standard, Small Bulky, Large Bulky
  and four Extra-Large weight bands (these replaced the old
  Small/Medium/Large/Special Oversize tiers on 15 January 2026).
- **Shipping weight** — unit weight only for Small Standard and Extra-Large
  150+ lb; the greater of unit and dimensional weight everywhere else.
- **Dimensional weight** — L × W × H ÷ 139, with a 2 in minimum width and
  height for Bulky and Extra-Large tiers.
- **Price bands** — under $10, $10–$50, over $50. Exactly $10.00 and $50.00 take
  the $10–$50 band.
- **Fuel and logistics surcharge** — 3.5% of the fulfillment fee, from
  17 April 2026.
- **Holiday peak rates** — 15 October 2026 to 14 January 2027. The rate card is
  chosen by **ship date**, because Amazon charges the fee when the unit leaves
  the fulfillment center.
- **Referral fees** — per-category rates including tiered categories
  (Furniture, Electronics Accessories, Jewelry, Watches, Compact Appliances)
  and the $0.30 per-item minimum.
- **Storage** — monthly storage pro-rated over inventory days, plus the aged
  inventory surcharge at 366+ days.

Not modelled (reported as caveats): inbound placement fees, the low-inventory-
level fee, apparel and dangerous-goods rate cards, and the 181–365 day
aged-inventory surcharge. MCF, Buy with Prime and non-US marketplaces have
their own cards.

## Input

Every field is optional except the physical ones. Unknown fields are rejected,
so a typo cannot silently fall back to a default.

| Field | Type | Notes |
|-------|------|-------|
| `length`, `width`, `height` | number | Packaged unit dimensions in inches. Order does not matter. |
| `weight` | number | Packaged unit weight in lb. Required, must be > 0. |
| `selling_price` | number | Required, must be > 0. Also selects the price band. |
| `product_cost` | number | Your landed unit cost. |
| `inbound_shipping_cost` | number | Freight to the fulfillment center, per unit. |
| `buyer_shipping_charged` | number | Buyer-paid shipping; included in the referral fee base. |
| `category` | string | Referral category. See `REFERRAL_RULES` for the full list. |
| `inventory_days` | integer | Days of inventory held; pro-rates storage. |
| `inventory_age_days` | integer | Inventory age; drives the aged inventory surcharge. |
| `ship_date` | string | `YYYY-MM-DD`. Selects the rate card. Defaults to today. |
| `is_apparel` | boolean | Adds a caveat (apparel pays a higher card). |
| `sku`, `name` | string | Labels for the report. |

```json
{
  "length": 10.0,
  "width": 6.0,
  "height": 3.0,
  "weight": 1.2,
  "selling_price": 29.99,
  "product_cost": 8.00,
  "inbound_shipping_cost": 1.50,
  "category": "kitchen"
}
```

## Usage

```bash
# Demo product
python3 scripts/calculator.py --demo

# Inline JSON
python3 scripts/calculator.py '{"length":10,"width":6,"height":3,"weight":1.2,"selling_price":29.99,"product_cost":8}'

# From a file, or from stdin
python3 scripts/calculator.py --file product.json
echo '{"length":10,"width":6,"height":3,"weight":1.2,"selling_price":29.99,"product_cost":8}' \
  | python3 scripts/calculator.py -

# Pin the ship date (selects the rate card) and emit machine-readable JSON
python3 scripts/calculator.py '{"length":10,"width":6,"height":3,"weight":1.2,"selling_price":29.99,"product_cost":8}' \
  --date 2026-11-20 --json
```

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | Calculated. |
| `1` | Calculated, but caveats were produced and `--strict` was passed. |
| `2` | Invalid input: bad JSON, unknown field, or an out-of-range value. |

`--strict` is the right flag for automated use: it turns "I guessed about
something" into a non-zero exit instead of a silently confident report.

## Output

A fee breakdown, size tier with the reason it was chosen, net margin, ROI,
breakeven price, quantified optimization tips, and an explicit caveat list.

```
**FBA Fee Calculation Report**

**Product**: Kitchen Gadget (DEMO001)
**Dimensions**: 10.0" x 6.0" x 3.0"
**Unit weight**: 1.20 lb
**Selling price**: $29.99
**Rate card**: 2026 holiday peak (2026-10-15 to 2027-01-14)

**Size tier**: Large Standard  [$10-$50]
  Shipping weight <= 20 lb and sides <= 18 x 14 x 8 in
  Shipping weight: 1.29 lb (dim 1.29 lb, actual 1.20 lb)

  FBA fulfillment fee    -$    5.73
  Fuel & logistics 3.5%  -$    0.20
  ...
```

## Relationship to Seller Central

The bundled rate card is a dated snapshot (`RATE_CARD_AS_OF` in
`scripts/calculator.py`), not a live feed. Amazon revises US fulfillment fees
each January and again around mid-April and mid-October. The report says so in
its footer, and CI warns when the snapshot is more than 400 days old.

Amazon's own **Fee Preview** report in Seller Central is authoritative for your
specific SKU, and Amazon may re-measure a unit in the fulfillment center and
bill a different tier than the dimensions you supply.

---

**Part of [Nexscope AI](https://www.nexscope.ai/?co-from=skill) — AI tools for e-commerce sellers.**
