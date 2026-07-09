# Project Status & Handoff

_Continuation notes so a new conversation can resume without re-deriving context.
Read this + `CLAUDE.md` (concept/guardrails) + `docs/PIPELINE.md` (how stages work)._

_Last updated: 2026-06-19._

## One-line state
PDF → ranked citation-anomaly report (Markdown + JSON). Existence check (cat 3)
works end-to-end; parsing is solved via Docling; resolver robustness is the next
critical task.

---

## Key decisions made (this is the important part)

1. **Input = PDF.** We explored text-paste / author-entry inputs and **rejected
   them** — a database reference list can never reveal a *hallucinated* citation
   (DBs only contain works that exist), so cat-3 needs the references **as written
   in the paper**, i.e. the PDF.
2. **No generative AI in parsing — ever.** Zero hallucination / zero
   auto-correction is mandatory. **Extractive/labeling ML is acceptable** (it only
   labels/orders the PDF's actual text, never invents characters): GROBID, Docling.
   Forbidden: LLM/VLM parsers (Nougat, vision models, LlamaParse).
3. **Parser = Docling (default).** Extractive, layout/reading-order aware,
   handles two-column, **no Docker/Java**. Adopted after pdfminer failed on
   two-column PDFs. `pdfminer` fallback and `GROBID` branch are **kept, not
   deleted** (`--parser docling|grobid|fallback`).
4. **Citations: sentences only.** Citations in figures/tables/captions are
   excluded from scope (deferred — guard not yet implemented).
5. **Architecture rule (from CLAUDE.md):** Python/API resolution owns every
   evidence fact (existence, structural). GenAI only drafts narrative, never a flag.

---

## What's built (and tested)

- **Parsers** (`src/citation_audit/pdf/`):
  - `docling_parser.py` — **default**; PDF→clean text via Docling (OCR off →
    verbatim text layer) → shared reference parser.
  - `fallback.py` — pdfminer + regex; `references_from_text()` is the shared
    splitter/parser (numbered `[n]` IEEE/Elsevier **and** author-year AAAI styles;
    de-hyphenation, IEEE quoted-title + Elsevier `", in:"` title extraction,
    book/thesis guard).
  - `grobid.py` — GROBID TEI parser incl. **mention extraction** (in-text
    `<ref target>` → reference links) and citing-paper header. Needs a GROBID
    service (none installed).
- **Resolution** (`resolve/`): clients for DBLP, OpenAlex, Crossref, Semantic
  Scholar, arXiv + `resolver.py` (declared-corpus order, short-circuit at ≥0.85)
  + `scoring.py` (**containment** match — robust when title parse is imperfect).
- **Detectors** (`detect/`): `existence.py` (cat 3, active), `structural.py`
  (COI), `relevance.py` (cat 1, SPECTER2 — wired but **off**, model not
  installed), `gate.py` (conjunction gate + ranking), `reconcile.py` (uncited refs
  / dangling citations — **built & unit-tested vs synthetic TEI**).
- **Report** (`report/`): `evidence_log.py` (JSON source of truth) +
  `markdown.py` (human report incl. reconciliation section).
- **Pipeline/CLI**: `pipeline.py`, `cli.py`
  (`citation-audit paper.pdf --parser docling --no-relevance -o out.md`).
- **Tests**: `pytest` → **10 passing**, fully offline (synthetic TEI + detector
  logic; no network/GROBID/model needed).

---

## Test results on sample PDFs (`tests/1.pdf`, `2.pdf`, `3.pdf`)

| PDF | Layout / style | Parser | False positives |
|-----|---------------|--------|-----------------|
| 1.pdf | 1-col, IEEE `[n]` | pdfminer | **0** (after de-hyphenation + book guard) |
| 2.pdf | 1-col, Elsevier `[n]` | pdfminer | **0** (after Elsevier title extractor) |
| 3.pdf | **2-col**, author-year | pdfminer | 3 FP (column scramble) |
| 3.pdf | 2-col, author-year | **Docling** | **1 FP** (titles now clean) |

The first-run false positives were all real, well-known papers (CLIP, VGG, Duda &
Hart, "Network in Network", etc.) — i.e. **parsing artifacts, not misconduct**.
The lesson: at this stage almost every cat-3 "hit" is a parse/resolution failure,
so the guards matter more than the detector.

---

## Open issues / known bugs

1. **CRITICAL — resolver conflates "lookup failed" with "not found."** Clients
   catch any exception/timeout/throttle and return `None`, which existence treats
   as "searched & absent" → a **rate-limited request manufactures a phantom
   ghost**. The remaining 3.pdf flag ([28] "Towards Efficient Data Free Black-box
   Adversarial Attack", a real CVPR 2022 paper) is this bug. **Fix before any real
   use**: retry+backoff; on persistent failure mark **inconclusive**, never flag.
2. **No caching + slow/sequential resolution.** ~3–5 min per paper; Crossref
   ~4–5 s/call; Semantic Scholar rate-limits hard unauthenticated. Re-runs
   re-fetch everything (caused the ~30-min multi-run cost earlier).
3. **OpenAlex query uses noisy general `search`.** Switch to `title.search` filter
   for precision/recall; resolve by DOI/arXiv-id when present.
4. **Mentions/reconciliation only available via GROBID** (Docling/pdfminer don't
   produce `<ref→reference>` links yet).
5. **Paper title heuristic is weak** in fallback (can grab a header line) — cosmetic
   only (report header); affects nothing once GROBID/structural is used.

---

## Not yet built (planned)

- **Resolver robustness + SQLite cache** (issue #1, #2) — **next task**.
- **Abstracts** (req 4): fetch cited-work abstracts (OpenAlex inverted-index / S2).
- **Per-mention relevance** (req 3): sentence↔cited-abstract & theme↔cited-abstract
  distance → conjunction gate. Needs `sentence-transformers` (SPECTER2) + GROBID
  mentions (or marker detection in Docling text).
- **Sentence-only citation extraction** from Docling text (figures/tables excluded).
- **Cat 2** (version-diff arXiv vs published), fabricated-venue detector, UI.

---

## Environment (this machine)

- Windows 11, **Python 3.9.21 (anaconda)**. **No Docker, no Java** (so GROBID can't
  run here; Docling chosen partly for this reason).
- Installed: `requests`, `pdfminer.six`, `docling` (+ torch/models, OCR off).
  **Not installed**: `sentence-transformers` (SPECTER2), GROBID service.
- Run tests: `PYTHONPATH=src python -m pytest -q`.
- Run audit: `PYTHONPATH=src python -m citation_audit.cli tests/3.pdf --parser docling --no-relevance -o tests/3.md`.

## Immediate next step
Build resolver robustness (distinguish not-found vs lookup-failed; retry/backoff;
inconclusive state) + SQLite cache, then re-run all three PDFs cleanly via Docling.
