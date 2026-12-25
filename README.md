# 🛡️ CiteGuard — Scientific Citation, DOI & Retraction Verifier

**Detect LLM-hallucinated DOIs, Chimera author/title/year mismatches, and retracted papers across Crossref, DataCite, PubMed (NCBI), OpenAlex, and arXiv — powered by [`citeguard-mcp`](https://pypi.org/project/citeguard-mcp/).**

No API keys required. Deterministic verification across 5 authoritative scholarly registries in seconds, with clean BibTeX and RIS export for every verified citation.

---

## 🎯 Why use CiteGuard?

Even frontier LLMs regularly produce three types of citation failures that simple DOI regex checks miss:

1. **Fabricated / Broken IDs (`FABRICATED_OR_UNRESOLVED`)** — plausible-looking DOIs, PMIDs, or arXiv IDs that do not exist.
2. **Chimera Citations (`CHIMERA_MISMATCH`)** — a real, resolving DOI paired with a hallucinated title, wrong lead author, or wrong publication year.
3. **Silent Retractions (`RETRACTED`)** — papers formally retracted in Crossref, PubMed, or OpenAlex.

CiteGuard verifies every citation against **Crossref, DataCite (Zenodo), PubMed (NCBI E-utilities), OpenAlex, and arXiv** concurrently and flags every mismatch with machine-readable diagnostics.

---

## 📥 Supported Inputs

- **`identifiers`** — Bulk array of DOIs (`10.1038/...`), PubMed IDs (`PMID:34265844`), or arXiv IDs (`arXiv:1706.03762`).
- **`text`** — Raw Markdown, LaTeX (`.tex`), BibTeX/BibLaTeX (`.bib`), Zotero `.ris`, PubMed `.nbib`, EndNote `.enw`, or plain-text reference lists.
- **`urls`** — Public HTTP/HTTPS links to `.pdf`, `.tex`, `.bib`, `.ris`, `.nbib`, `.md`, or `.txt` documents (SSRF-protected across every redirect hop).
- **`maxCitations`** — Cap how many extracted citations to verify in a single run (default `100`).

---

## 📤 Example Output (JSON)

Each citation produces one structured dataset row:

```json
{
  "source": "identifiers",
  "query": "10.1016/S0140-6736(97)11096-0",
  "verified": false,
  "verdict": "RETRACTED",
  "registry": "Crossref",
  "title": "Ileal-lymphoid-nodular hyperplasia, non-specific colitis, and pervasive developmental disorder in children",
  "authors": ["AJ Wakefield", "SH Murch", "A Anthony"],
  "year": 1998,
  "journal": "The Lancet",
  "doi": "10.1016/s0140-6736(97)11096-0",
  "pmid": "9500320",
  "arxiv_id": null,
  "url": "https://doi.org/10.1016/s0140-6736(97)11096-0",
  "issues": [
    "RETRACTED PAPER ALERT: This work has been flagged as RETRACTED."
  ],
  "checks": {},
  "bibtex": "@article{wakefield1998ileallymphoidnodular,\n  author = {AJ Wakefield and SH Murch and A Anthony},\n  title = {Ileal-lymphoid-nodular hyperplasia, non-specific colitis, and pervasive developmental disorder in children},\n  journal = {The Lancet},\n  year = {1998},\n  doi = {10.1016/s0140-6736(97)11096-0}\n}",
  "ris": "TY  - JOUR\nTI  - Ileal-lymphoid-nodular hyperplasia...\nDO  - 10.1016/s0140-6736(97)11096-0\nER  -"
}
```

### Possible Verdicts
| Verdict | Meaning |
| :--- | :--- |
| `VERIFIED` | Identifier resolves and title/author/year match official registry metadata; not retracted. |
| `CHIMERA_MISMATCH` | Identifier exists, but claimed title, lead author, or publication year conflicts with registry metadata. |
| `RETRACTED` | Paper is flagged as retracted or has an editorial retraction notice in Crossref / OpenAlex / PubMed. |
| `FABRICATED_OR_UNRESOLVED` | Identifier could not be found in any of the 5 registries. |
| `REGISTRY_UNAVAILABLE` | Temporary upstream registry timeout (retryable). |

---

## ⚙️ Common Use Cases

- **AI Agents & RAG Pipelines** — Post-process LLM-generated research summaries via Apify API, MCP, n8n, or Make before delivering citations to users.
- **Editorial & Peer-Review Screening** — Batch-screen `.bib`, `.ris`, or `.pdf` bibliographies for retracted papers and broken DOIs.
- **Medical Writing & Systematic Reviews** — Export clean, normalized BibTeX and Zotero/EndNote RIS entries directly from raw DOI/PMID lists.
- **CI/CD Academic Guardrails** — Trigger automated reference checks on manuscript pull requests or scheduled literature databases.

---

## ❓ FAQ

**Do I get charged if a document URL fails to download?**  
No. Unreachable or oversized (>20 MB) document URLs are logged to the Key-Value Store (`ERRORS`) and are not pushed as billable dataset items.

**Do I need Crossref, NCBI, or OpenAlex API keys?**  
No. CiteGuard queries public scholarly APIs out of the box with polite rate handling and automatic retries.

**How does it catch Chimera citations?**  
When you pass BibTeX, RIS, Markdown, or LaTeX text, CiteGuard compares the claimed title (Jaccard overlap over normalized content words), lead author surname (handling Vancouver initials, particles, and 2-letter surnames), and publication year against official registry records.

**Can I use CiteGuard directly in a browser with Word `.docx` or Overleaf `.zip` files?**  
Yes — use **[CiteGuard Web](https://lucacelebrano.me/citeguard/)** for drag-and-drop two-column PDFs, `.docx`, Overleaf `.zip`, and Vector PDF Citation Integrity Certificates.

---

## 🔗 Related Actors & Attribution

- **Live Examples on Apify:** [Verify DOIs & Retractions](https://apify.com/accessguard-eaa/citeguard-apify/examples/verify-dois-fake-citations-retractions) · [Audit BibTeX / Markdown](https://apify.com/accessguard-eaa/citeguard-apify/examples/audit-bibtex-markdown-references)
- **Web App:** [lucacelebrano.me/citeguard](https://lucacelebrano.me/citeguard/)
- **Open-Source Core (`citeguard-mcp`):** [github.com/Lukecele/citeguard-mcp](https://github.com/Lukecele/citeguard-mcp)
- **Related Apify Actors by the Same Author:**
  - **[Paper Pulse — PubMed, bioRxiv & medRxiv Literature Scraper](https://apify.com/accessguard-eaa/paper-pulse-apify)** — Discover recent clinical papers & preprints with extracted N, HR, OR, p-values, and BibTeX, then verify them with CiteGuard.
  - **[GEO & AEO Audit — AI Search Readiness & `llms.txt` Checker](https://apify.com/accessguard-eaa/geo-aeo-llms-audit)** — Audit websites for 12 AI crawlers, `/llms.txt`, JSON-LD Schema.org, and SSR citability.
  - **[AccessGuard — EAA & WCAG 2.1 Website & PDF Accessibility](https://apify.com/accessguard-eaa/accessguard-eaa)** — Audit websites and PDFs against EU EAA & WCAG 2.1 AA in EN/IT.
- **Author:** [Luca Celebrano](https://lucacelebrano.me/) (`luca.celebrano1@gmail.com`) · MIT License
