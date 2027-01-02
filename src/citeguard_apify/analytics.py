"""Batch Citation Integrity Analytics, Risk Classification & Identifier Normalization for CiteGuard Apify."""

from __future__ import annotations

import re
from typing import Any


_DOI_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)
_PMID_PREFIX_RE = re.compile(r"^pmid:\s*", re.IGNORECASE)


def normalize_and_deduplicate_identifiers(identifiers: list[str]) -> list[str]:
    """Canonicalize DOI/PMID/arXiv identifiers and preserve order while removing duplicates."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in identifiers:
        cleaned = str(raw or "").strip().rstrip(".,;")
        if not cleaned:
            continue
        norm = _DOI_PREFIX_RE.sub("", cleaned)
        if _PMID_PREFIX_RE.match(norm):
            norm = "PMID:" + _PMID_PREFIX_RE.sub("", norm).strip()
        key = norm.lower()
        if key not in seen:
            seen.add(key)
            out.append(norm)
    return out


def summarize_batch_integrity(
    rows: list[dict[str, Any]],
    fetch_errors: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Compute manuscript-level forensic integrity score, verdict histogram & risk tier."""
    total = len(rows)
    counts = {
        "VERIFIED": 0,
        "RETRACTED": 0,
        "CHIMERA_MISMATCH": 0,
        "FABRICATED_OR_UNRESOLVED": 0,
        "OTHER": 0,
    }
    corrections = 0
    for r in rows:
        v = str(r.get("verdict") or "FABRICATED_OR_UNRESOLVED").upper()
        if v in counts:
            counts[v] += 1
        elif r.get("verified"):
            counts["VERIFIED"] += 1
        else:
            counts["OTHER"] += 1
        if r.get("has_correction"):
            corrections += 1

    # Weighted forensic penalty: retractions & fabrications weigh heaviest
    if total == 0:
        integrity_score = 100.0
    else:
        penalty = (
            1.00 * counts["RETRACTED"]
            + 0.90 * counts["FABRICATED_OR_UNRESOLVED"]
            + 0.75 * counts["CHIMERA_MISMATCH"]
            + 0.15 * corrections
        )
        integrity_score = round(max(0.0, 100.0 * (1.0 - penalty / float(total))), 2)

    if counts["RETRACTED"] > 0 or counts["FABRICATED_OR_UNRESOLVED"] > 0 or integrity_score < 70.0:
        risk_level = "CRITICAL"
    elif counts["CHIMERA_MISMATCH"] > 0 or corrections > 0 or integrity_score < 95.0:
        risk_level = "WARNING"
    else:
        risk_level = "CLEAN"

    return {
        "total_citations": total,
        "verdict_counts": counts,
        "correction_notices_flagged": corrections,
        "integrity_score": integrity_score,
        "risk_level": risk_level,
        "url_fetch_errors": len(fetch_errors or []),
    }
