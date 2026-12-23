# 🛡️ CiteGuard — Scientific Citation, DOI & Retraction Verifier (Apify Actor)

**Detect LLM-hallucinated DOIs, Chimera author/title/year mismatches, and retracted papers across Crossref, DataCite, PubMed (NCBI), OpenAlex, and arXiv — powered by [`citeguard-mcp`](https://pypi.org/project/citeguard-mcp/).**

## What it accepts
- **`identifiers`** — bulk list of DOIs, `PMID:...`, or `arXiv:...` IDs.
- **`text`** — raw Markdown, LaTeX, BibTeX/BibLaTeX, Zotero `.ris`, PubMed `.nbib`, EndNote `.enw`, or plain reference lines.
- **`urls`** — public HTTP/HTTPS links to `.pdf`, `.tex`, `.bib`, `.ris`, `.nbib`, `.md`, or `.txt` files (SSRF-protected per redirect hop).

## Output (1 dataset row per citation)
Each row includes:
- `verdict` (`VERIFIED`, `CHIMERA_MISMATCH`, `RETRACTED`, `FABRICATED_OR_UNRESOLVED`, `REGISTRY_UNAVAILABLE`)
- `registry`, official `title`, `authors`, `year`, `journal`, `doi`, `pmid`, `arxiv_id`, `url`
- `issues` (exact mismatches or retraction notices)
- Normalized **`bibtex`** and **`ris`** entries ready for LaTeX / Zotero / EndNote

## Links
- **Web App (PDF/DOCX/Overleaf `.zip` + Vector PDF Certificates):** https://lucacelebrano.me/citeguard/
- **Open-Source Core (`citeguard-mcp`):** https://github.com/Lukecele/citeguard-mcp
- **Author:** Luca Celebrano (`luca.celebrano1@gmail.com`) · MIT License
