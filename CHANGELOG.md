# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Rate-data refreshes are always listed under **Changed**, with the effective date
of the card.

## [Unreleased]

## [2.0.0] - 2027-01-01

This release fixes a set of bugs that produced confidently-formatted, wrong
numbers with exit code 0. If you use the calculator skills, upgrade.

### Fixed — wrong results

- **`tariff-calculator-amazon`** — the JSON CLI documented in `SKILL.md` was
  never implemented. `main()` read only `--zh` and always printed a hardcoded
  $5,000 / 500-unit demo shipment, whatever the caller passed. A `fob_value` of
  1000 was reported as 5000, with exit code 0 and no indication anything was
  ignored. The payload is now parsed and validated, and `--file`, stdin (`-`),
  `--json` and `--strict` are supported.
- **`amazon-fba-calculator`** — a bare `except: pass` around payload parsing
  meant any invalid input silently produced a full report for the hardcoded
  `Kitchen Gadget (TEST001)` demo product. Bad JSON now exits `2` with a message
  naming the offending field.
- **`amazon-fba-calculator`** — Large Standard units of 3–20 lb were charged a
  flat fee. The `per_lb_above_3` branch was unreachable because the 320 oz band
  matched first, so a 19 lb unit was billed $6.10 instead of $12.35 — and then
  reported as "healthy" at 45.6% margin.
- **`amazon-fba-calculator`** — Small Standard was billed on dimensional weight.
  Amazon bills this tier on unit weight only; a 15×12×0.75 in unit at 0.25 lb was
  overcharged by 29% ($4.14 instead of $3.22).
- **`amazon-fba-calculator`** — girth was computed from the `width` and `height`
  fields without sorting, so the fee depended on the order dimensions were
  typed in. One physical box (50×20×5 in, 100 lb) was priced at $60.63 or
  $98.28 depending on entry order. Girth now uses longest/median/shortest sides
  and a property test asserts order-invariance.
- **`tariff-calculator-amazon`** — Section 301 rates were duplicated in
  `calculator.py` and `hs_lookup.py` and disagreed: `hs_lookup` reported 7.5% for
  headphones while the calculator applied 0%. Both now read
  `hs_lookup.get_section_301_rate()`.
- **`tariff-calculator-amazon`** — EU member states fell through to the 5%
  default duty row, because `DE`, `FR`, `IT` and friends were never mapped to the
  EU bucket. They are now resolved to the EU rate, freight and VAT tables, and
  the German 19% VAT rate is applied rather than the 20% blend.
- **`amazon-keyword-research`** — an apostrophe in the keyword raised a Python
  `SyntaxError` on every request. `women's yoga mat` returned nothing, silently.
- **`amazon-keyword-research`** — on total network failure the script printed
  empty sections, `=== Data collection complete ===`, and exited 0, which reads
  as "no demand". It now reports per-request statistics on stderr and exits `2`
  when every request failed.

### Changed — rate data

- **`amazon-fba-calculator`** rewritten against the US rate cards effective
  **15 January 2026**, replacing the 2024 card:
  - 2026 size tiers: Small Standard, Large Standard, Small Bulky, Large Bulky and
    four Extra-Large bands, replacing the 2024 six-tier model.
  - Price bands (under $10 / $10–$50 / over $50), where exactly $10.00 and
    $50.00 take the middle band.
  - The **3.5% fuel and logistics surcharge** in force from 17 April 2026.
  - The **holiday peak card** for 15 October 2026 – 14 January 2027, selected by
    ship date because Amazon bills when the unit leaves the fulfillment center.
  - Shipping-weight rule: unit weight only for Small Standard and XL 150+ lb,
    greater-of elsewhere, with the 2 in minimum width/height for Bulky and XL.
  - Weight rounding: up to the next even ounce for Small Standard, the next 4 oz
    for Large Standard, and the next whole pound for Bulky and XL.
  - Referral fees with per-category tiers and the $0.30 per-item minimum.
  - Overmax handling fees, and the aged-inventory surcharge at 366+ days.
- Storage rates are unchanged ($0.78/$2.40 per cubic foot for standard, and
  $0.56/$1.40 for oversize).
- Both calculators now print a dated disclaimer and a caveat list, and exit `1`
  under `--strict` when caveats are present.

### Added

- `tests/` — 285 tests covering fee bands, tier boundaries, price-band and
  surcharge edges, referral tiers, input validation, CLI exit codes, shell-script
  behaviour, skill frontmatter, `_meta.json` schema and README coverage.
- `.github/workflows/ci.yml` — Python matrix 3.10–3.13, `pyflakes`, `shellcheck`,
  `bash -n`, metadata validation, and a rate-card freshness warning.
- `pyproject.toml` with pytest and ruff configuration.
- `CONTRIBUTING.md`, `SECURITY.md`, this changelog, and a "Data currency and
  limitations" section in the README.
- `--json`, `--strict`, `--file`, `--date` and `--help` on both calculators.

### Fixed — tooling and documentation

- **All shell scripts** now use `set -uo pipefail`, check HTTP status codes,
  detect Amazon bot-check pages, retry with a delay, and send a User-Agent.
- **`fetch-listing.sh` / `fetch-competitor.sh`** no longer use `declare -A`,
  which fails on macOS's bundled bash 3.2. They also request the marketplace's
  own `Accept-Language` instead of `en-US` everywhere.
- **`hs_lookup.py`** — keyword matching was case-sensitive against a lowercased
  query, so capitalised mapping keys (`Computer`, `Furniture`, `Toy`) could never
  match. Keys are lowercase, duplicate keys are gone, and running with no
  argument prints usage (exit `2`) instead of searching for "earbuds".
- **`amazon-keyword-tracker`, `amazon-price-tracker`** — frontmatter used a
  nested `nexscope:` block with no top-level `name` or `description`, so loaders
  reading the documented schema skipped them. Converted to the shared schema.
- **`_meta.json`** — the two files used two different key sets. Both now use the
  same schema, with `name` matching the directory.
- **README** — claimed 53 skills for a repo with 52, listed 32 of them, and one
  section claimed 5 rows while listing 4. All 52 skills are now documented with
  accurate section counts, and the status key distinguishes full guides from
  starter guides.
- **`banner.png`** — reduced from 7.1 MB to 592 KB (12x), taking the repository
  from 7.5 MB to 1.5 MB.
- `.gitignore` now covers `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.venv/` and
  coverage output.
- Removed unused imports and an f-string without placeholders; `pyflakes` is
  clean.

### Notes on upgrading

The FBA calculator's CLI is mostly backwards compatible, but:

- Invalid or unknown input now **fails** instead of silently using a demo
  product. Scripts that relied on that fallback will need real input.
- `ProductInput` gained `ship_date`, `buyer_shipping_charged` and `is_apparel`;
  `OptimizationTip` dropped its `tip_zh` field and `CalculationResult` no longer
  carries `summary_zh`. The report language is selected with `--lang`.
- `calculate_all_fees()` now returns a `CalculationResult` rather than a
  `(fees, size_info)` tuple. `calculate()` still accepts a `ProductInput`.

## [1.0.0]

Initial public release: 52 Amazon seller skills as plain markdown, plus
calculators for FBA fees and landed cost.
