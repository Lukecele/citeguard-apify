"""Core verification pipeline for the CiteGuard Apify Actor."""

from __future__ import annotations

import ipaddress
import re
import socket
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
import pymupdf
from citeguard_mcp.verifier import audit_text, verify_citation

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
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            raise ValueError(f"Refusing to fetch non-public IP address for '{host}'.")
    return clean


def fetch_document_text(url: str, *, timeout: float = 15.0) -> str:
    """Safely download a public PDF or text-based manuscript/bibliography URL (SSRF-protected per hop)."""
    current = validate_public_url(url)
    with httpx.Client(
        timeout=timeout,
        follow_redirects=False,
        headers={"User-Agent": "CiteGuardApify/0.1 (+https://lucacelebrano.me/citeguard/)"},
    ) as client:
        resp: httpx.Response | None = None
        for _ in range(6):
            resp = client.get(current)
            if resp.status_code in {301, 302, 303, 307, 308}:
                loc = resp.headers.get("location")
                if not loc:
                    break
                current = validate_public_url(urljoin(str(resp.url), loc))
                continue
            break
        assert resp is not None
        resp.raise_for_status()
        if len(resp.content) > MAX_DOC_BYTES:
            raise ValueError("Remote document exceeds 20 MB limit.")
        ctype = (resp.headers.get("content-type") or "").lower()
        if "application/pdf" in ctype or str(resp.url).lower().endswith(".pdf"):
            doc = pymupdf.open(stream=resp.content, filetype="pdf")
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
        return resp.content.decode("utf-8", errors="replace")


def _flatten_result(raw: dict[str, Any], *, source: str) -> dict[str, Any]:
    rec = raw.get("record") or {}
    return {
        "source": source,
        "query": raw.get("query") or raw.get("source_label") or "",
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
        "checks": raw.get("checks") or {},
        "bibtex": raw.get("bibtex"),
        "ris": raw.get("ris"),
    }


def run_verification(actor_input: dict[str, Any]) -> list[dict[str, Any]]:
    """Run CiteGuard checks across identifiers, pasted text, and public document URLs."""
    max_citations = max(1, min(int(actor_input.get("maxCitations") or 100), 500))
    identifiers: list[str] = [str(x).strip() for x in (actor_input.get("identifiers") or []) if str(x).strip()]
    text: str = str(actor_input.get("text") or "").strip()
    urls: list[str] = [str(u).strip() for u in (actor_input.get("urls") or []) if str(u).strip()][:10]

    rows: list[dict[str, Any]] = []

    for ident in identifiers:
        if len(rows) >= max_citations:
            break
        res = verify_citation(ident)
        rows.append(_flatten_result(res, source="identifiers"))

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
            rows.append(
                {
                    "source": doc_url,
                    "query": doc_url,
                    "verified": False,
                    "verdict": "ERROR",
                    "registry": None,
                    "title": None,
                    "authors": [],
                    "year": None,
                    "journal": None,
                    "doi": None,
                    "pmid": None,
                    "arxiv_id": None,
                    "url": None,
                    "issues": [f"Failed to fetch or parse URL: {exc}"],
                    "checks": {},
                    "bibtex": None,
                    "ris": None,
                }
            )

    return rows
