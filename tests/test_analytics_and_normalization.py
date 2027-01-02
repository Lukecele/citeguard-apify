"""Tests for batch citation integrity analytics, risk tiering & identifier normalization."""

from __future__ import annotations

from citeguard_apify.analytics import (
    normalize_and_deduplicate_identifiers,
    summarize_batch_integrity,
)


def test_normalize_and_deduplicate_identifiers() -> None:
    raw = [
        "https://doi.org/10.1038/s41586-021-03819-2.",
        "doi:10.1038/s41586-021-03819-2",
        "DOI: 10.1038/S41586-021-03819-2",
        "pmid: 34265844",
        "PMID:34265844",
        "  ",
    ]
    out = normalize_and_deduplicate_identifiers(raw)
    assert out == ["10.1038/s41586-021-03819-2", "PMID:34265844"]


def test_batch_integrity_risk_levels_and_penalties() -> None:
    clean = summarize_batch_integrity([{"verdict": "VERIFIED", "verified": True}])
    assert clean["risk_level"] == "CLEAN"
    assert clean["integrity_score"] == 100.0

    warn = summarize_batch_integrity(
        [
            {"verdict": "VERIFIED", "verified": True},
            {"verdict": "VERIFIED", "verified": True, "has_correction": True},
        ]
    )
    assert warn["risk_level"] == "WARNING"
    assert warn["correction_notices_flagged"] == 1
    assert warn["integrity_score"] < 100.0

    crit = summarize_batch_integrity(
        [
            {"verdict": "VERIFIED", "verified": True},
            {"verdict": "RETRACTED", "verified": False},
            {"verdict": "FABRICATED_OR_UNRESOLVED", "verified": False},
        ],
        fetch_errors=[{"url": "https://example.invalid/x.pdf", "error": "DNS"}],
    )
    assert crit["risk_level"] == "CRITICAL"
    assert crit["integrity_score"] < 50.0
    assert crit["url_fetch_errors"] == 1
