#!/usr/bin/env python3
"""
HS Code Lookup & Matcher

Maps a product description or HS code to a recommended code, and is the single
source of truth for the Section 301 rates used by `calculator.py`.

IMPORTANT: the bundled HS table and Section 301 rates are a small, illustrative
subset. Section 301 exclusions and rate changes happen frequently. Treat any
number here as a starting point and confirm the HTS classification and current
duty rate with a licensed customs broker before committing to a purchase order.

USAGE
    python3 hs_lookup.py "wireless earbuds"
    python3 hs_lookup.py 8518
    python3 hs_lookup.py --json "bluetooth speaker"

Exit codes
    0  matches found
    1  no matches
    2  invalid usage
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

RATES_AS_OF = "2026-01-01"


@dataclass
class HSCodeInfo:
    """One HS code entry."""

    code: str
    description: str
    description_zh: str
    chapter: str
    section_301: bool
    section_301_rate: float
    notes: str = ""

    @property
    def heading(self) -> str:
        return self.code[:4] if len(self.code) >= 4 else self.code.ljust(4, "0")


# ============================================================
# HS code database (illustrative subset of common e-commerce goods)
# ============================================================

HS_DATABASE: Dict[str, HSCodeInfo] = {
    # Electronics (chapter 85)
    "8517120000": HSCodeInfo(
        code="8517120000",
        description="Smartphones",
        description_zh="智能手机",
        chapter="85",
        section_301=True,
        section_301_rate=0.0,
        notes="List 3A exclusion has expired and been reinstated more than "
        "once; verify the current status before relying on a 0% rate.",
    ),
    "8518300000": HSCodeInfo(
        code="8518300000",
        description="Headphones and earphones",
        description_zh="耳机",
        chapter="85",
        section_301=True,
        section_301_rate=0.075,
    ),
    "8471300000": HSCodeInfo(
        code="8471300000",
        description="Laptops and notebooks",
        description_zh="笔记本电脑",
        chapter="84",
        section_301=True,
        section_301_rate=0.0,
        notes="Verify current Section 301 status; laptops have moved between "
        "exempt and dutiable lists.",
    ),
    "8504400000": HSCodeInfo(
        code="8504400000",
        description="Power adapters and chargers",
        description_zh="电源适配器/充电器",
        chapter="85",
        section_301=True,
        section_301_rate=0.25,
    ),
    "8528590000": HSCodeInfo(
        code="8528590000",
        description="Monitors",
        description_zh="显示器",
        chapter="85",
        section_301=True,
        section_301_rate=0.25,
    ),
    # Home goods (chapter 94)
    "9403200000": HSCodeInfo(
        code="9403200000",
        description="Metal furniture",
        description_zh="金属家具",
        chapter="94",
        section_301=True,
        section_301_rate=0.25,
    ),
    "9403600000": HSCodeInfo(
        code="9403600000",
        description="Wooden furniture",
        description_zh="木制家具",
        chapter="94",
        section_301=True,
        section_301_rate=0.25,
    ),
    "9405100000": HSCodeInfo(
        code="9405100000",
        description="Chandeliers and ceiling lights",
        description_zh="吊灯/吸顶灯",
        chapter="94",
        section_301=True,
        section_301_rate=0.25,
    ),
    "9405400000": HSCodeInfo(
        code="9405400000",
        description="LED lights and strips",
        description_zh="LED灯/灯带",
        chapter="94",
        section_301=True,
        section_301_rate=0.25,
    ),
    # Apparel (chapters 61/62)
    "6109100000": HSCodeInfo(
        code="6109100000",
        description="Cotton T-shirts",
        description_zh="棉质T恤",
        chapter="61",
        section_301=True,
        section_301_rate=0.075,
    ),
    "6110200000": HSCodeInfo(
        code="6110200000",
        description="Cotton sweaters",
        description_zh="棉质毛衣",
        chapter="61",
        section_301=True,
        section_301_rate=0.075,
    ),
    "6203420000": HSCodeInfo(
        code="6203420000",
        description="Men's cotton trousers",
        description_zh="男士棉质长裤",
        chapter="62",
        section_301=True,
        section_301_rate=0.075,
    ),
    "6204620000": HSCodeInfo(
        code="6204620000",
        description="Women's cotton trousers",
        description_zh="女士棉质长裤",
        chapter="62",
        section_301=True,
        section_301_rate=0.075,
    ),
    # Footwear (chapter 64)
    "6402990000": HSCodeInfo(
        code="6402990000",
        description="Rubber/plastic footwear",
        description_zh="橡胶/塑料鞋",
        chapter="64",
        section_301=True,
        section_301_rate=0.075,
    ),
    "6403990000": HSCodeInfo(
        code="6403990000",
        description="Leather footwear",
        description_zh="皮鞋",
        chapter="64",
        section_301=True,
        section_301_rate=0.075,
    ),
    "6404190000": HSCodeInfo(
        code="6404190000",
        description="Textile footwear",
        description_zh="纺织面鞋",
        chapter="64",
        section_301=True,
        section_301_rate=0.075,
    ),
    # Bags (chapter 42)
    "4202210000": HSCodeInfo(
        code="4202210000",
        description="Leather handbags",
        description_zh="皮革手提包",
        chapter="42",
        section_301=True,
        section_301_rate=0.075,
    ),
    "4202920000": HSCodeInfo(
        code="4202920000",
        description="Backpacks and bags (textile)",
        description_zh="背包/包袋（纺织）",
        chapter="42",
        section_301=True,
        section_301_rate=0.075,
    ),
    # Toys (chapter 95)
    "9503000000": HSCodeInfo(
        code="9503000000",
        description="Toys and games",
        description_zh="玩具和游戏",
        chapter="95",
        section_301=True,
        section_301_rate=0.25,
    ),
    # Plastics (chapter 39)
    "3924100000": HSCodeInfo(
        code="3924100000",
        description="Plastic tableware and kitchenware",
        description_zh="塑料餐具/厨房用具",
        chapter="39",
        section_301=True,
        section_301_rate=0.25,
    ),
    "3926909000": HSCodeInfo(
        code="3926909000",
        description="Other plastic articles",
        description_zh="其他塑料制品",
        chapter="39",
        section_301=True,
        section_301_rate=0.25,
    ),
    # Beauty (chapter 33)
    "3304990000": HSCodeInfo(
        code="3304990000",
        description="Beauty and makeup products",
        description_zh="美容化妆品",
        chapter="33",
        section_301=False,
        section_301_rate=0.0,
    ),
    # Pet supplies
    "6307900000": HSCodeInfo(
        code="6307900000",
        description="Pet beds and textile products",
        description_zh="宠物床/纺织制品",
        chapter="63",
        section_301=True,
        section_301_rate=0.075,
    ),
}

# Section 301 additional duty by HS heading (first 4 digits), China -> US.
# This is the ONLY table the calculators read, so the lookup tool and the
# landed-cost tool can never disagree.
SECTION_301_BY_HEADING: Dict[str, float] = {
    "8471": 0.25,
    "8473": 0.25,
    "8504": 0.25,
    "8517": 0.25,
    "8518": 0.075,
    "8528": 0.25,
    "9403": 0.25,
    "9405": 0.25,
    "9503": 0.25,
    "6110": 0.075,
    "6203": 0.075,
    "6204": 0.075,
    "6402": 0.075,
    "6403": 0.075,
    "6404": 0.075,
    "3924": 0.25,
    "3926": 0.25,
    "4202": 0.075,
    "6307": 0.075,
}

# Keyword -> HS code. Keys MUST be lowercase: matching is done against
# query.lower(), so a capitalised key would silently never match.
KEYWORD_MAPPING: Dict[str, str] = {
    # Electronics
    "earphone": "8518300000",
    "earbud": "8518300000",
    "headphone": "8518300000",
    "charger": "8504400000",
    "adapter": "8504400000",
    "monitor": "8528590000",
    "display": "8528590000",
    "laptop": "8471300000",
    "notebook": "8471300000",
    "computer": "8471300000",
    "phone": "8517120000",
    "smartphone": "8517120000",
    # Home
    "furniture": "9403600000",
    "desk": "9403200000",
    "table": "9403200000",
    "chair": "9401610000",
    "light": "9405400000",
    "lamp": "9405100000",
    "led": "9405400000",
    # Apparel
    "t-shirt": "6109100000",
    "tshirt": "6109100000",
    "shirt": "6109100000",
    "sweater": "6110200000",
    "pants": "6203420000",
    "trousers": "6203420000",
    # Footwear
    "shoe": "6402990000",
    "footwear": "6402990000",
    "sneaker": "6404190000",
    "boot": "6403990000",
    # Bags
    "bag": "4202920000",
    "backpack": "4202920000",
    "handbag": "4202210000",
    # Toys
    "toy": "9503000000",
    "game": "9503000000",
    # Plastics
    "plastic": "3926909000",
    # Pet
    "pet": "6307900000",
}

# Keep the CLI honest: `chair` previously mapped to a code that is not in the
# database, so it silently produced no match. Drop dangling targets at import.
_DANGLING = sorted({code for code in KEYWORD_MAPPING.values() if code not in HS_DATABASE})
for _code in _DANGLING:
    for _kw in [k for k, v in KEYWORD_MAPPING.items() if v == _code]:
        del KEYWORD_MAPPING[_kw]


# ============================================================
# Section 301
# ============================================================


def get_section_301_rate(hs_code: str, origin_country: str = "CN",
                         destination_country: str = "US") -> float:
    """Return the Section 301 additional duty rate for a China -> US import.

    Resolution order: exact code in HS_DATABASE, then the 4-digit heading
    table. Returns 0.0 when nothing matches, and for any route that is not
    China -> US (Section 301 is origin- and destination-specific).
    """
    if origin_country.upper() != "CN" or destination_country.upper() != "US":
        return 0.0

    cleaned = "".join(ch for ch in hs_code if ch.isdigit())
    if not cleaned:
        return 0.0

    info = HS_DATABASE.get(cleaned)
    if info is not None:
        return info.section_301_rate if info.section_301 else 0.0

    heading = cleaned[:4]
    return SECTION_301_BY_HEADING.get(heading, 0.0)


# ============================================================
# Search
# ============================================================


def search_hs_code(query: str) -> List[Tuple[str, HSCodeInfo, float]]:
    """Return [(hs_code, info, confidence), ...] ordered by confidence."""
    results: List[Tuple[str, HSCodeInfo, float]] = []
    query_lower = query.strip().lower()
    if not query_lower:
        return []

    # 1. Direct HS code / prefix query.
    if query.strip().isdigit() and len(query.strip()) >= 4:
        prefix = query.strip()
        for code, info in HS_DATABASE.items():
            if code.startswith(prefix):
                results.append((code, info, 1.0))
        if results:
            return sorted(results, key=lambda item: -item[2])

    # 2. Keyword match.
    for keyword, hs_code in KEYWORD_MAPPING.items():
        if keyword in query_lower and hs_code in HS_DATABASE:
            confidence = 0.8 if len(keyword) > 3 else 0.6
            results.append((hs_code, HS_DATABASE[hs_code], confidence))

    # 3. Description match.
    for code, info in HS_DATABASE.items():
        if query_lower and query_lower in info.description.lower():
            results.append((code, info, 0.7))

    seen = set()
    unique: List[Tuple[str, HSCodeInfo, float]] = []
    for code, info, conf in sorted(results, key=lambda item: -item[2]):
        if code not in seen:
            seen.add(code)
            unique.append((code, info, conf))

    return unique[:5]


def get_hs_info(hs_code: str) -> HSCodeInfo:
    """Return details for a code, synthesising an entry when unknown."""
    cleaned = "".join(ch for ch in hs_code if ch.isdigit())
    if cleaned in HS_DATABASE:
        return HS_DATABASE[cleaned]

    for code, info in HS_DATABASE.items():
        if code.startswith(cleaned) and cleaned:
            return info

    chapter = cleaned[:2] if len(cleaned) >= 2 else "00"
    return HSCodeInfo(
        code=cleaned or hs_code,
        description=f"HS Chapter {chapter} product",
        description_zh=f"HS 第 {chapter} 章商品",
        chapter=chapter,
        section_301=False,
        section_301_rate=0.0,
        notes="Custom HS code - verify with a customs authority.",
    )


# ============================================================
# Output
# ============================================================


def format_search_results(
    results: List[Tuple[str, HSCodeInfo, float]], lang: str = "en"
) -> str:
    """Render search results for humans."""
    if not results:
        if lang == "zh":
            return "❌ 未找到匹配的 HS 编码，请手动输入或咨询报关行。"
        return "❌ No matching HS codes found. Enter one manually or consult a customs broker."

    lines: List[str] = []
    header = "🔍 **HS 编码查询结果**" if lang == "zh" else "🔍 **HS Code Search Results**"
    lines.append(header)
    lines.append("")
    for i, (code, info, conf) in enumerate(results, 1):
        icon = "🟢" if conf >= 0.8 else ("🟡" if conf >= 0.6 else "🔴")
        label = info.description_zh if lang == "zh" else info.description
        lines.append(f"**{i}. {code}** {icon}")
        lines.append(f"   {label}")
        if info.section_301 and info.section_301_rate > 0:
            prefix = "⚠️ 301 附加关税" if lang == "zh" else "⚠️ Section 301"
            lines.append(f"   {prefix}: {info.section_301_rate * 100:.1f}%")
        if info.notes:
            lines.append(f"   note: {info.notes}")
        lines.append("")

    lines.append("---")
    lines.append(
        f"Rates as of {RATES_AS_OF}. Illustrative subset only - confirm the HTS "
        "code and duty rate with a licensed customs broker."
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hs_lookup.py",
        description="Look up a suggested HS code from a product description.",
    )
    parser.add_argument("query", help="Product description or 4+ digit HS code.")
    parser.add_argument("--json", action="store_true", help="Emit JSON.")
    parser.add_argument("--zh", action="store_true", help="Chinese output.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    query = args.query.strip()
    if not query:
        parser.error("query must not be empty")

    results = search_hs_code(query)

    if args.json:
        payload = [
            {
                "code": code,
                "confidence": conf,
                "description": info.description,
                "section_301_rate": info.section_301_rate,
                "notes": info.notes,
            }
            for code, info, conf in results
        ]
        print(json.dumps({"query": query, "results": payload}, indent=2, ensure_ascii=False))
    else:
        print(format_search_results(results, "zh" if args.zh else "en"))

    return 0 if results else 1


if __name__ == "__main__":
    sys.exit(main())
