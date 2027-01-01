![Amazon Skills Banner](./banner.png)

<div align="center">

# Amazon Skills by Nexscope

**52 free AI agent skills built for Amazon sellers — keyword research, listing optimization, FBA calculations, PPC campaigns & more.**

[![Awesome](https://awesome.re/badge.svg)](https://awesome.re)
[![GitHub stars](https://img.shields.io/github/stars/nexscope-ai/Amazon-Skills?style=social)](https://github.com/nexscope-ai/Amazon-Skills)
![Skill Count](https://img.shields.io/badge/skills-52-10b981?style=flat)
![Downloads](https://img.shields.io/badge/downloads-12K+-orange?style=flat)
[![Discord](https://img.shields.io/badge/Discord-Join%20us-5865F2?logo=discord&logoColor=white)](https://discord.com/invite/t7dfcMTmkH)

Works with **OpenClaw** · **Claude Code** · **Cursor** · **Windsurf** · **Codex** · any [Skills](https://www.nexscope.ai/skillhub?co-from=github)-compatible agent

</div>

---

## Quick Start

Install all 52 skills at once:

```bash
npx skills add nexscope-ai/Amazon-Skills -g
```

Or install a specific skill:

```bash
npx skills add nexscope-ai/Amazon-Skills --skill <skill-name> -g
```

Example — install the keyword research skill:

```bash
npx skills add nexscope-ai/Amazon-Skills --skill amazon-keyword-research -g
```

Then just ask your AI assistant naturally:

> *"Research the keyword 'portable blender' on Amazon US — show me search volume, competition, and opportunity score."*

---

## What Are Amazon Skills?

Amazon skills are plain-text instruction files that give AI agents specialized expertise in selling on Amazon. No binaries, no API keys, no setup friction — just markdown that any LLM can read.

Install a skill, ask your AI assistant a question about your Amazon business, and get expert-level analysis — keyword research, listing audits, FBA fee calculations, PPC strategy — powered by proven Amazon selling frameworks.

---

## ⭐ Most Popular

🔍 **[Amazon Keyword Research](https://www.nexscope.ai/skillhub/skill/amazon-keyword-research?co-from=github)**
Long-tail keyword mining from Amazon autocomplete — competition analysis, seasonality trends, opportunity scoring across 12 marketplaces.

📝 **[Listing Optimization](https://www.nexscope.ai/skillhub/skill/amazon-listing-optimization?co-from=github)**
Create keyword-optimized listings from scratch or audit existing ones with competitor ASIN analysis and 8-dimension scoring.

💰 **[FBA Calculator](https://www.nexscope.ai/skillhub/skill/amazon-fba-calculator?co-from=github)**
Complete FBA fee breakdown — referral fees, fulfillment fees, storage costs, net margin analysis.

📢 **[PPC Campaign Builder](https://www.nexscope.ai/skillhub/skill/amazon-ppc-campaign?co-from=github)**
Build PPC campaign structures, calculate ACoS targets, group keywords, and set bid strategies.

📊 **[Sales Estimator](https://www.nexscope.ai/skillhub/skill/amazon-sales-estimator?co-from=github)**
Estimate monthly sales from BSR, ASIN, or keyword — works across any Amazon category.

🌍 **[Tariff Calculator](https://www.nexscope.ai/skillhub/skill/tariff-calculator-amazon?co-from=github)**
Import duties, landed costs, VAT/GST calculation for any international trade route.

> **🛒 Need multi-platform tools?** See [eCommerce Skills](https://github.com/nexscope-ai/eCommerce-Skills) — 142 skills for Amazon, Shopify, eBay, Etsy, TikTok Shop & Walmart.

---

## Supported Marketplaces

🇺🇸 US · 🇬🇧 UK · 🇩🇪 DE · 🇫🇷 FR · 🇮🇹 IT · 🇪🇸 ES · 🇯🇵 JP · 🇨🇦 CA · 🇦🇺 AU · 🇮🇳 IN · 🇲🇽 MX · 🇧🇷 BR

---

## Collection

**Depth key:** ✅ Full guide (200+ lines, worked examples, decision rules) · 🔶 Starter guide (one page of frameworks to build on)

Both are useful; the marker tells you what to expect before you install.

### 🔍 Product Research & Keywords (10 skills)

| Skill | Description | Status |
|-------|-------------|--------|
| [amazon-keyword-research](./amazon-keyword-research) | Long-tail keyword mining from Amazon autocomplete, competition analysis, seasonality trends, and market opportunity scoring. 12 marketplaces. | ✅ Full |
| [amazon-trending-products](./amazon-trending-products) | Trending products and rising categories — BSR patterns, seasonal trends, emerging niches. | ✅ Full |
| [amazon-product-research](./amazon-product-research) | Product research and opportunity analysis — demand, competition, profit potential, entry barriers. | ✅ Full |
| [amazon-niche-finder](./amazon-niche-finder) | Profitable niche discovery — demand, competition, margins, growth potential scoring. | ✅ Full |
| [amazon-seller-analytics](./amazon-seller-analytics) | Seller storefront analysis — revenue estimation, product portfolio, growth trajectory. | ✅ Full |
| [amazon-wholesale-sourcing](./amazon-wholesale-sourcing) | Wholesale sourcing — distributor vetting, margin math, exclusivity terms, retail-arbitrage checks. | 🔶 Starter |
| [amazon-private-label](./amazon-private-label) | Private label launch playbook — product selection, branding, supplier management, differentiation. | 🔶 Starter |
| [amazon-product-bundling](./amazon-product-bundling) | Bundle strategy — pairing logic, margin stacking, cannibalisation risk, listing rules. | 🔶 Starter |
| [amazon-product-compliance](./amazon-product-compliance) | Compliance and certifications — required documents by category, restricted products, labelling. | 🔶 Starter |
| [amazon-variation-strategy](./amazon-variation-strategy) | Variation families — parent/child structure, review pooling, size and colour strategy. | 🔶 Starter |

---

### 🕵️ Competitor Analysis (5 skills)

| Skill | Description | Status |
|-------|-------------|--------|
| [amazon-competitor-monitoring](./amazon-competitor-monitoring) | Real-time competitor tracking — pricing changes, inventory alerts, new launches, review velocity, ad patterns. | ✅ Full |
| [amazon-brand-analytics](./amazon-brand-analytics) | Brand Analytics interpretation — SFR analysis, Market Basket insights, Item Comparison positioning strategies. | ✅ Full |
| [amazon-competitor-analysis](./amazon-competitor-analysis) | Full-spectrum competitor analysis — listings, pricing, reviews, ads, positioning. | ✅ Full |
| [amazon-review-analyzer](./amazon-review-analyzer) | Deep review analysis — sentiment, complaints, feature requests, competitive insights. | ✅ Full |
| [amazon-brand-registry](./amazon-brand-registry) | Brand Registry enrolment — trademark readiness, brand protection, Transparency, Report a Violation. | 🔶 Starter |

---

### 💰 Pricing & Profitability (10 skills)

| Skill | Description | Status |
|-------|-------------|--------|
| [amazon-fba-calculator](./amazon-fba-calculator) | FBA fee and profit calculator with the current US rate card: 2026 size tiers, price bands, fuel surcharge, peak rates, referral tiers. | ✅ Full |
| [tariff-calculator-amazon](./tariff-calculator-amazon) | Landed-cost calculator — import duty, Section 301, VAT/GST, freight and fees for any trade route. | ✅ Full |
| [amazon-profit-analyzer](./amazon-profit-analyzer) | Comprehensive profit analysis — revenue waterfall, hidden fees, ACoS impact, return costs, optimization. | 🔶 Starter |
| [amazon-repricing-strategy](./amazon-repricing-strategy) | Repricing strategy — Buy Box optimization, pricing rules, margin protection, tool selection. | 🔶 Starter |
| [amazon-buy-box](./amazon-buy-box) | Buy Box strategy — eligibility factors, competitive pricing, FBA vs FBM impact. | 🔶 Starter |
| [amazon-deal-finder](./amazon-deal-finder) | Deal planning — Lightning Deals, Best Deals, Coupons, Prime Exclusive, ROI calculator. | 🔶 Starter |
| [amazon-shipping-calculator](./amazon-shipping-calculator) | FBA/FBM shipping and fulfillment cost calculation — dimensional weight, storage, removal. | 🔶 Starter |
| [amazon-coupon-strategy](./amazon-coupon-strategy) | Coupon and promotion economics — clipping costs, redemption rates, margin impact. | 🔶 Starter |
| [amazon-subscribe-save](./amazon-subscribe-save) | Subscribe & Save — discount stacking, churn, cash-flow effects. | 🔶 Starter |
| [amazon-return-reduction](./amazon-return-reduction) | Return reduction — root-cause analysis, sizing and content fixes, return-cost modelling. | 🔶 Starter |

---

### 📢 Advertising (6 skills)

| Skill | Description | Status |
|-------|-------------|--------|
| [amazon-ppc-campaign](./amazon-ppc-campaign) | Build PPC campaign structures or optimize existing campaigns. Calculates ACoS targets, groups keywords, sets bid strategies. | ✅ Full |
| [amazon-advertising-strategy](./amazon-advertising-strategy) | Comprehensive ad strategy — SP + SB + SD, budget allocation, ACoS optimization. | 🔶 Starter |
| [amazon-negative-keywords](./amazon-negative-keywords) | Negative keyword management — search term analysis, waste reduction, savings estimation. | 🔶 Starter |
| [amazon-display-ads](./amazon-display-ads) | Sponsored Display campaigns — audience targeting, retargeting, creative optimization. | 🔶 Starter |
| [amazon-dayparting-strategy](./amazon-dayparting-strategy) | Dayparting — hour-of-day bid modifiers, budget pacing, when rules beat manual management. | 🔶 Starter |
| [amazon-brand-tailored-promotions](./amazon-brand-tailored-promotions) | Brand Tailored Promotions — audience segments, discount structure, eligibility rules. | 🔶 Starter |

---

### 📝 Listing Optimization (8 skills)

| Skill | Description | Status |
|-------|-------------|--------|
| [amazon-listing-optimization](./amazon-listing-optimization) | Create keyword-optimized listings from scratch or audit existing ones. Supports competitor ASIN analysis and 8-dimension scoring. | ✅ Full |
| [amazon-a-plus-content](./amazon-a-plus-content) | A+ Content planning — module layouts, persuasive copy, comparison charts, image briefs. | 🔶 Starter |
| [amazon-backend-keywords](./amazon-backend-keywords) | Backend search term optimization — 250-byte limit, deduplication, prioritization. | 🔶 Starter |
| [amazon-search-optimization](./amazon-search-optimization) | Amazon search ranking optimization — A9 algorithm factors, indexing, rank improvement. | 🔶 Starter |
| [amazon-listing-images](./amazon-listing-images) | Product listing image planning — shot lists, infographics, lifestyle scenes, mobile optimization. | 🔶 Starter |
| [amazon-enhanced-brand-content](./amazon-enhanced-brand-content) | Enhanced Brand Content — module selection, comparison tables, mobile layout constraints. | 🔶 Starter |
| [amazon-storefront-design](./amazon-storefront-design) | Storefront structure — page hierarchy, navigation, Shoppable Images, traffic routing. | 🔶 Starter |
| [amazon-international-listings](./amazon-international-listings) | Cross-marketplace listing localisation — translation, units, compliance per locale. | 🔶 Starter |

---

### 📊 Analytics & Monitoring (5 skills)

| Skill | Description | Status |
|-------|-------------|--------|
| [amazon-sales-estimator](./amazon-sales-estimator) | Estimate monthly sales from BSR, ASIN, or keyword. Three modes: BSR Calculator, ASIN Lookup, Keyword Market Analysis. | ✅ Full |
| [amazon-rank-tracker](./amazon-rank-tracker) | Keyword rank tracking — ranking factors, change diagnosis, improvement strategy. | 🔶 Starter |
| [amazon-keyword-tracker](./amazon-keyword-tracker) | Keyword rank monitoring — position tracking, SERP changes, competitor movement alerts. | 🔶 Starter |
| [amazon-price-tracker](./amazon-price-tracker) | Price monitoring — competitor pricing changes, Buy Box history, promotion detection. | 🔶 Starter |
| [amazon-product-photography](./amazon-product-photography) | Product photography planning — shot lists, infographics, lifestyle scenes, image optimization. | 🔶 Starter |

---

### 🚀 Growth & Expansion (8 skills)

| Skill | Description | Status |
|-------|-------------|--------|
| [amazon-global-selling](./amazon-global-selling) | International marketplace expansion — EU, UK, Japan, regulatory, logistics, localization. | 🔶 Starter |
| [amazon-fba-prep](./amazon-fba-prep) | FBA prep guide — labeling, packaging, shipment planning, rejection prevention. | 🔶 Starter |
| [amazon-category-ungating](./amazon-category-ungating) | Category ungating — requirements, invoices, approval steps per gated category. | 🔶 Starter |
| [amazon-inventory-management](./amazon-inventory-management) | Inventory planning — reorder points, IPI, restock limits, aged-inventory avoidance. | 🔶 Starter |
| [amazon-seasonal-planning](./amazon-seasonal-planning) | Seasonal planning — Q4 calendars, peak fees and storage, pre-season inventory timing. | 🔶 Starter |
| [amazon-suspension-appeal](./amazon-suspension-appeal) | Account suspension appeals — plan-of-action structure, root-cause writing, evidence packs. | 🔶 Starter |
| [amazon-review-strategy](./amazon-review-strategy) | Review acquisition — compliant request flows, Vine, and what actually breaches policy. | 🔶 Starter |
| [amazon-vine-program](./amazon-vine-program) | Amazon Vine — enrolment, unit planning, review timelines, cost trade-offs. | 🔶 Starter |

---

## Data currency and limitations

The rate data in the calculator skills is a **snapshot, not a live feed**:

- `amazon-fba-calculator` bundles the US rate cards effective **15 January 2026** (non-peak and the 15 Oct 2026 – 14 Jan 2027 holiday peak card). It applies price bands, the 3.5% fuel and logistics surcharge (from 17 April 2026), dimensional-weight rules, weight rounding, referral tiers and per-item minimums. Amazon changes fees roughly every January, and again around mid-April and mid-October — re-verify against Seller Central's Fee Preview before pricing a product.
- `tariff-calculator-amazon` bundles an **illustrative** HS and duty subset. Section 301 exclusions and rates move often and are product-specific. Confirm classification and duty with a licensed customs broker before placing a purchase order.
- Both calculators print these caveats in every report, and exit non-zero under `--strict` when caveats are present.

## Development

The skills are plain markdown, but the bundled scripts are tested and linted in CI.

```bash
pip install pytest pyflakes
python -m pytest tests/ -q

# optional
shellcheck --severity=warning */scripts/*.sh
```

What CI enforces:

- **Fee and duty logic** — 285 tests pin every published rate-card row, tier
  boundary, price-band edge, surcharge start date and referral tier, plus the
  regression cases below.
- **CLI contracts** — exit codes (`0` clean, `1` caveated under `--strict`,
  `2` invalid input) and JSON output for both calculators.
- **Shell scripts** — `shellcheck`, `bash -n`, bash 3.2 compatibility (no
  associative arrays), and a guard against interpolating user input into a
  Python source string.
- **Metadata** — frontmatter parses, `name` matches the directory, `_meta.json`
  schema is consistent, and every skill is linked from this README with a
  section count that matches its table.
- **Rate-card freshness** — a CI warning once the bundled FBA card is more than
  400 days old.

See [CONTRIBUTING.md](./CONTRIBUTING.md) for the skill template, script
conventions, and the rate-refresh checklist. Change history is in
[CHANGELOG.md](./CHANGELOG.md).

### Bugs this suite was written to prevent

Each of these used to return a well-formatted, plausible report with exit code 0:

- a tariff payload silently ignored in favour of a hardcoded demo shipment;
- a bad FBA payload silently returning a report for a different product;
- a 19 lb unit undercharged by half and labelled "healthy";
- Small Standard billed on dimensional weight instead of unit weight;
- an identical box priced differently depending on the order its dimensions were
  typed in;
- Section 301 duty reported by one tool and dropped by the other;
- a keyword with an apostrophe in it returning nothing, silently;
- a total network failure reported as "no demand".

---

## Why Free?

These skills use publicly available data and proven Amazon selling frameworks — no API key, no paid subscription, no setup friction. Install and go.

These skills give your AI agent Amazon expertise — but skills alone can't access live marketplace data.

**[Nexscope](https://www.nexscope.ai/?co-from=github)** is an AI-powered e-commerce agent that connects to real-time data sources like Jungle Scout, Google Trends, and marketplace APIs. Just describe what you need in natural language — product research, competitor tracking, keyword analysis — and Nexscope pulls live data, runs the analysis, and gives you actionable results. No dashboards to learn, no reports to build.

---

## Related

- **[eCommerce Skills](https://github.com/nexscope-ai/eCommerce-Skills)** — 142 multi-platform skills for Amazon, Shopify, eBay, Etsy, TikTok Shop & Walmart
- **[Nexscope](https://www.nexscope.ai/?co-from=github)** — AI-powered e-commerce agent for Amazon, Shopify, TikTok Shop sellers

---

## License

MIT

---

<div align="center">

Built by **[Nexscope](https://www.nexscope.ai/?co-from=github)** — AI-powered e-commerce tools for sellers worldwide.

⭐ Star this repo to help other sellers discover these tools.

</div>
