"""Tests for CiteGuard Apify Actor."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from citeguard_apify.core import run_verification, run_verification_with_errors, validate_public_url


def _fake_verify(ident: str, **_kwargs):
    if "fake" in ident:
        return {
            "verified": False,
            "verdict": "FABRICATED_OR_UNRESOLVED",
            "query": ident,
            "issues": ["DOI not found (404)."],
        }
    return {
        "verified": True,
        "verdict": "VERIFIED",
        "registry": "Crossref",
        "query": ident,
        "record": {
            "title": "AlphaFold",
            "authors": ["Jumper, J."],
            "year": 2021,
            "doi": ident,
            "url": f"https://doi.org/{ident}",
        },
        "issues": [],
        "bibtex": "@article{jumper2021, title={AlphaFold}}",
        "ris": "TY  - JOUR\nTI  - AlphaFold\nER  - ",
    }


def test_run_verification_identifiers_and_max_cap() -> None:
    with patch("citeguard_apify.core.verify_citation", side_effect=_fake_verify):
        rows = run_verification(
            {
                "identifiers": [
                    "10.1038/s41586-021-03819-2",
                    "10.9999/fake.doi",
                    "10.1038/third",
                ],
                "maxCitations": 2,
            }
        )
    assert len(rows) == 2
    assert rows[0]["verdict"] == "VERIFIED"
    assert rows[0]["query"] == "10.1038/s41586-021-03819-2"
    assert rows[0]["title"] == "AlphaFold"
    assert rows[0]["bibtex"]
    assert rows[1]["verdict"] == "FABRICATED_OR_UNRESOLVED"


def test_ssrf_blocks_private_urls() -> None:
    for bad in ("http://localhost:8000", "http://127.0.0.1/a.pdf", "http://0.0.0.0/x.pdf", "http://169.254.169.254/meta"):
        with pytest.raises(ValueError):
            validate_public_url(bad)


def test_failed_url_recorded_in_errors_not_billable_rows() -> None:
    rows, errors = run_verification_with_errors({"urls": ["http://127.0.0.1/private.pdf"]})
    assert rows == []
    assert len(errors) == 1
    assert "127.0.0.1" in errors[0]["url"]


def test_run_verification_text() -> None:
    fake_audit = {
        "results": [
            {
                "verified": True,
                "verdict": "VERIFIED",
                "registry": "PubMed",
                "query": "PMID:34265844",
                "record": {"title": "AlphaFold Paper", "authors": ["Jumper"], "year": 2021, "pmid": "34265844"},
                "issues": [],
            }
        ]
    }
    with patch("citeguard_apify.core.audit_text", return_value=fake_audit):
        rows = run_verification({"text": "PMID:34265844"})
    assert len(rows) == 1
    assert rows[0]["source"] == "text"
    assert rows[0]["registry"] == "PubMed"
