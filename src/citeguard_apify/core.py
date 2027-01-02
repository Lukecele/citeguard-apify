"""Core verification pipeline for the CiteGuard Apify Actor."""

from __future__ import annotations

import ipaddress
import re
import socket
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
import pymupdf
from citeguard_mcp.verifier import audit_text, verify_citation

from .analytics import normalize_and_deduplicate_identifiers, summarize_batch_integrity

MAX_DOC_BYTES = 20 * 1024 * 1024  # 20 MB


def validate_public_url(url: str) -> str:
    """Validate URL scheme and block SSRF targets (localhost, private, link-local, reserved IPs)."""
    clean = (url or "").strip()
    if not clean:
        raise ValueError("URL is required.")
    if not re.match(r"^https?://", clean, re.IGNORECASE):
        clean = f"https://{clean}"
    parsed = urlparse(clean)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only valid http:// and https:// URLs are supported.")
    host = parsed.hostname.lower().strip("[]")
    if host in {"localhost", "0.0.0.0"} or host.endswith(".local"):
        raise ValueError("Private or localhost URLs cannot be fetched.")
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve hostname '{host}'.") from exc
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            continue
        if (
            not ip.is_global
            or ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise ValueError(f"Refusing to fetch non-public IP address for '{host}'.")
    return clean


def fetch_document_text(url: str, *, timeout: float = 15.0) -> str:
    """Safely download a public PDF or text-based manuscript/bibliography URL (SSRF-protected per hop, bounded streaming)."""
    current = validate_public_url(url)
    with httpx.Client(
        timeout=timeout,
        follow_redirects=False,
        headers={"User-Agent": "CiteGuardApify/0.1 (+https://lucacelebrano.me/citeguard/)"},
    ) as client:
        for _ in range(6):
            with client.stream("GET", current) as resp:
                if resp.status_code in {301, 302, 303, 307, 308}:
                    loc = resp.headers.get("location")
                    if not loc:
                        resp.raise_for_status()
                    current = validate_public_url(urljoin(str(resp.url), loc))
                    continue
                resp.raise_for_status()
                cl_hdr = resp.headers.get("content-length")
                if cl_hdr and cl_hdr.isdigit() and int(cl_hdr) > MAX_DOC_BYTES:
                    raise ValueError("Remote document exceeds 20 MB limit.")
                chunks: list[bytes] = []
                total = 0
                for chunk in resp.iter_bytes():
                    total += len(chunk)
                    if total > MAX_DOC_BYTES:
                        raise ValueError("Remote document exceeds 20 MB limit.")
                    chunks.append(chunk)
                raw_bytes = b"".join(chunks)
                final_url = str(resp.url)
                ctype = (resp.headers.get("content-type") or "").lower()
                is_pdf = ("application/pdf" in ctype) or urlparse(final_url).path.lower().endswith(".pdf")
                if is_pdf:
                    doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
                    try:
                        parts: list[str] = []
                        for page in doc:
                            parts.append(page.get_text("text") or "")
                            for lnk in page.get_links() or []:
                                uri = lnk.get("uri")
                                if uri:
                                    parts.append(str(uri))
                        return "\n".join(parts)
                    finally:
                        doc.close()
                return raw_bytes.decode("utf-8", errors="replace")
        raise ValueError("Too many redirects (>6) while fetching document URL.")


def _flatten_result(raw: dict[str, Any], *, source: str, fallback_query: str = "") -> dict[str, Any]:
    rec = raw.get("record") or {}
    return {
        "source": source,
        "query": raw.get("query") or raw.get("source_label") or fallback_query or rec.get("doi") or rec.get("pmid") or rec.get("arxiv_id") or "",
        "verified": bool(raw.get("verified")),
        "verdict": raw.get("verdict") or "FABRICATED_OR_UNRESOLVED",
        "registry": raw.get("registry"),
        "title": rec.get("title"),
        "authors": rec.get("authors") or [],
        "year": rec.get("year"),
        "journal": rec.get("journal"),
        "doi": rec.get("doi"),
        "pmid": rec.get("pmid"),
        "arxiv_id": rec.get("arxiv_id"),
        "url": rec.get("url"),
        "issues": raw.get("issues") or [],
        "warnings": raw.get("warnings") or [],
        "has_correction": bool(raw.get("has_correction") or rec.get("has_correction")),
        "correction_notices": raw.get("correction_notices") or rec.get("correction_notices") or [],
        "checks": raw.get("checks") or {},
        "bibtex": raw.get("bibtex"),
        "ris": raw.get("ris"),
    }


def run_verification_with_errors(actor_input: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Run CiteGuard checks across identifiers (concurrently), pasted text, and public document URLs.

    Returns ``(rows, fetch_errors)`` so unreachable URLs are reported without being charged as dataset items.
    """
    max_citations = max(1, min(int(actor_input.get("maxCitations") or 100), 500))
    identifiers: list[str] = normalize_and_deduplicate_identifiers(
        [str(x) for x in (actor_input.get("identifiers") or [])]
    )
    text: str = str(actor_input.get("text") or "").strip()
    urls: list[str] = [str(u).strip() for u in (actor_input.get("urls") or []) if str(u).strip()][:10]

    rows: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    if identifiers:
        batch = identifiers[:max_citations]
        workers = min(6, len(batch))
        if workers <= 1:
            results = [verify_citation(ident) for ident in batch]
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(verify_citation, batch))
        for ident, res in zip(batch, results):
            rows.append(_flatten_result(res, source="identifiers", fallback_query=ident))

    if text and len(rows) < max_citations:
        audit = audit_text(text)
        for item in audit.get("results") or []:
            if len(rows) >= max_citations:
                break
            rows.append(_flatten_result(item, source="text"))

    for doc_url in urls:
        if len(rows) >= max_citations:
            break
        try:
            doc_text = fetch_document_text(doc_url)
            audit = audit_text(doc_text)
            for item in audit.get("results") or []:
                if len(rows) >= max_citations:
                    break
                rows.append(_flatten_result(item, source=doc_url))
        except Exception as exc:
            errors.append({"url": doc_url, "error": str(exc)})

    return rows, errors


def run_verification(actor_input: dict[str, Any]) -> list[dict[str, Any]]:
    """Run CiteGuard checks and return flattened dataset rows."""
    rows, _ = run_verification_with_errors(actor_input)
    return rows
