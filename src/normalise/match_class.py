"""Classify how closely a candidate product matches a stored reference record.

The old flow reported only a name+brand similarity score. A score alone is never proof that two listings
are the exact same SKU (reports/BUG_AND_ERROR_REGISTER.md, BUG-29), so this adds an explicit class.

Classes, strongest to weakest:

* ``exact``            same product and pack. Only a matching barcode (GTIN) proves this.
* ``probable``         very likely the same product, needs confirmation: strong brand and name agreement
                       and, where both declare it, an equal pack size, but no barcode to settle it.
* ``different_variant`` same brand and product, but a different pack size or variant.
* ``alternative``      a different product in the same category: a comparison candidate, not the same item.
* ``unresolved``       not enough agreement, or not the same category.

Pack size and variant are compared only when both sides declare them; a missing value never counts as a
match or a mismatch. Determinism only: no network, no model.
"""
from __future__ import annotations

import re
from typing import NamedTuple, Optional

from rapidfuzz import fuzz

BRAND_MATCH = 90      # token-set similarity for "same brand"
NAME_MATCH = 88       # token-set similarity for "same product name"
ALTERNATIVE_MIN = 60  # below this, within a category, two products are too unlike to suggest as alternatives
PACK_TOLERANCE = 0.02  # pack sizes within 2 % count as equal (rounding on labels)

CLASSES = ("exact", "probable", "different_variant", "alternative", "unresolved")


class MatchParty(NamedTuple):
    """One side of a comparison. Any field may be None (unknown)."""
    name: Optional[str] = None
    brand: Optional[str] = None
    variant: Optional[str] = None
    category: Optional[str] = None
    barcode: Optional[str] = None
    pack_size: Optional[float] = None
    pack_unit: Optional[str] = None


class MatchResult(NamedTuple):
    classification: str
    confidence: str            # "certain" | "high" | "medium" | "low"
    name_similarity: float     # 0–100
    brand_similarity: Optional[float]
    barcode_match: Optional[bool]
    pack_match: Optional[bool]
    reason: str

    def as_dict(self) -> dict:
        return self._asdict()


def _norm(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    t = re.sub(r"[®™©]", "", str(text).lower())
    t = re.sub(r"[^a-z0-9%&+ ]", " ", t)
    return re.sub(r"\s+", " ", t).strip() or None


def _norm_barcode(code: Optional[str]) -> Optional[str]:
    if code is None:
        return None
    digits = re.sub(r"\D", "", str(code))
    return digits.lstrip("0") or "0" if digits else None   # compare without leading zeros


def _pack_equal(a: MatchParty, b: MatchParty) -> Optional[bool]:
    if a.pack_size is None or b.pack_size is None or not a.pack_unit or not b.pack_unit:
        return None
    if a.pack_unit != b.pack_unit:
        return False
    hi = max(abs(a.pack_size), abs(b.pack_size)) or 1.0
    return abs(a.pack_size - b.pack_size) <= PACK_TOLERANCE * hi


def _variant_differs(a: MatchParty, b: MatchParty) -> Optional[bool]:
    av, bv = _norm(a.variant), _norm(b.variant)
    if not av or not bv:
        return None
    return fuzz.token_set_ratio(av, bv) < 80


def classify_match(candidate: MatchParty, stored: MatchParty) -> MatchResult:
    """Classify ``stored`` as a match for ``candidate``. Symmetric in practice; order is for readability."""
    cn, sn = _norm(candidate.name), _norm(stored.name)
    cb, sb = _norm(candidate.brand), _norm(stored.brand)
    name_sim = fuzz.token_set_ratio(f"{cb or ''} {cn or ''}".strip(), f"{sb or ''} {sn or ''}".strip()) if (cn and sn) else 0.0
    brand_sim = fuzz.token_set_ratio(cb, sb) if (cb and sb) else None
    code_c, code_s = _norm_barcode(candidate.barcode), _norm_barcode(stored.barcode)
    barcode_match = (code_c == code_s) if (code_c and code_s) else None
    pack_match = _pack_equal(candidate, stored)
    same_category = bool(candidate.category and stored.category and candidate.category == stored.category)

    def result(cls, conf, reason):
        return MatchResult(cls, conf, round(name_sim, 1), brand_sim, barcode_match, pack_match, reason)

    # 1. Barcodes settle identity outright.
    if barcode_match is True:
        return result("exact", "certain", "Same barcode (GTIN): the same product and pack.")
    if barcode_match is False:
        if same_category:
            return result("alternative", "high", "Different barcode, same category: a different product.")
        return result("unresolved", "low", "Different barcode and category: not the same product.")

    # 2. No barcode to settle it. Judge on brand + name, then pack and variant.
    strong_name = name_sim >= NAME_MATCH
    strong_brand = (brand_sim is not None and brand_sim >= BRAND_MATCH) or (brand_sim is None and name_sim >= 95)
    if strong_name and strong_brand:
        if pack_match is False or _variant_differs(candidate, stored) is True:
            return result("different_variant", "medium",
                          "Same brand and product, but a different pack size or variant.")
        if pack_match is True:
            return result("probable", "high",
                          "Strong brand and name match and an equal pack size, but no barcode to confirm the exact SKU.")
        return result("probable", "medium",
                      "Strong brand and name match; pack size unconfirmed, so the exact SKU is not proven.")

    # 3. Not the same product. A same-category item that is still somewhat alike is an alternative.
    if same_category and name_sim >= ALTERNATIVE_MIN:
        return result("alternative", "medium", "A different product in the same category: a comparison candidate.")
    if same_category:
        return result("alternative", "low", "Same category only; a loosely related alternative.")
    return result("unresolved", "low", "Too little agreement to classify the match.")
