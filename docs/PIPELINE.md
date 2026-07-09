# Pipeline — how an audit runs, step by step

End to end: **PDF → text → reference list → resolution → detectors → gate →
ranked report**. Every evidence-bearing fact is produced deterministically; the
LLM (if enabled) only drafts narrative. This document describes what each stage
actually does and where it lives in the code.

Two PDF front-ends exist:

- **GROBID** (`pdf/grobid.py`) — the standard, model-based scientific-PDF parser.
  Deterministic, handles arbitrary reference styles, also extracts citing-paper
  authors/affiliations and in-text citation contexts. Needs a running service.
- **pdfminer fallback** (`pdf/fallback.py`) — no Docker required, pure heuristics.
  Lower fidelity: extracts the reference *list* only (no authors/affiliations/
  contexts). Used for quick runs; not publication-grade.

Steps 1–5 below describe the **fallback** parser (the GROBID path produces the
same `ParsedPaper` shape via TEI XML instead). Steps 6–9 are identical for both.

---

## Step 1 — PDF → one text string
`fallback._extract_text` → `pdfminer.high_level.extract_text(path)`. Returns the
whole document as plain text with the PDF's original line breaks. No structure
yet.

## Step 2 — Locate the reference section
`_references_block`: regex for a `References` / `Bibliography` heading
(`_HEADING`), taking the **last** match to end-of-document (the word can appear
earlier in the body). Everything after the heading is the references block.

## Step 3 — Split into individual entries
`_split_entries`: both common styles number references `[1] … [2] …`. Find every
`[\d+]` marker (`_ENTRY`) and slice the text *between consecutive markers*, so
each slice is one full reference even when it wrapped across PDF lines.

## Step 4 — Clean each entry
Per entry, two transforms — both were sources of false positives until fixed:

- **Collapse whitespace:** `\s+ → " "` (removes mid-entry line breaks).
- **De-hyphenate line wraps:** `(\w)-\s+(\w) → \1\2`. PDFs break words as
  `Embed-\nding`; after whitespace-collapse that is `Embed- ding`, which corrupts
  the title. This rejoins it to `Embedding`, while leaving true compounds like
  `few-shot` (no space after the hyphen) untouched.

## Step 5 — Parse fields (`_parse_entry`)
Extracts only what is needed, with format-specific title rules:

- **Title**
  - *IEEE-style* quotes titles → `_QUOTED` grabs text between smart/straight
    quotes (reliable).
  - *Elsevier-style* does not quote titles. For conference refs,
    `_elsevier_conf_title` splits on `, `, drops leading author tokens
    (`_AUTHOR`: initials + surname, e.g. `X. Zhao`, `C.S. Chan`), and takes the
    remainder up to `", in:"` as the title.
  - If neither fires, `title = None` and resolution matches on the **raw string**
    (see Step 6 containment).
- **DOI** — `10.\d{4,9}/…`; **arXiv id** — `arxiv:NNNN.NNNNN`; **year** — first
  `19xx`/`20xx`.
- **`raw`** — the cleaned entry minus the leading `[n]`, kept verbatim as the
  matching safety net.

Result is a `Reference` (`models.py`):
`{index, raw, title, year, doi, arxiv_id, authors=[], venue=None, contexts=[]}`.
In fallback mode `authors`, `venue`, `contexts` are **empty** — only GROBID fills
them.

## Step 6 — Resolve against the declared corpus
`resolve/resolver.py` walks the corpus **in priority order** (default:
DBLP → OpenAlex → Crossref → Semantic Scholar → arXiv). For each source:

1. **Query** = parsed `title` if present, else the `raw` string
   (`scoring.best_query`).
2. Call the API, take up to 5 candidates (one client per source under
   `resolve/`, each normalising to a `Candidate`).
3. **Score** each candidate (`scoring.score`) = **max of**
   - `title_similarity(our_title, candidate_title)` (fuzzy ratio), and
   - `containment(candidate_title, raw)` = fraction of the candidate title's
     words present in our raw entry. *Key trick:* even with no parsed title, a
     correct match's title appears verbatim inside the raw reference, so
     containment ≈ 1.0.
4. If best score ≥ **`match_accept` (0.85)** → accept, mark `found`, **stop**
   (short-circuit — remaining sources not queried).
5. If no source clears the threshold → `found = False`, recording exactly which
   sources were searched (the reproducible "declared corpus" boundary).

## Step 7 — Existence detector (category 3)
`detect/existence.py`: a **not-found** reference is flagged as possibly
non-existent — **unless** routed out by:

- **non-indexable guard** (`looks_non_indexable`): books / theses / tech reports
  / standards / patents (regex on `raw`) — the documented "real but non-indexed"
  failure mode, and
- **cross-disciplinary escape hatch** (`Resolution.out_of_corpus_field`).

Severity = `1.0 − best_near_match_score`. Existence is self-defensible and needs
no COI gate.

## Step 8 — Relevance, structural, and the conjunction gate (category 1)
- **Relevance** (`detect/relevance.py`): SPECTER2/SciNCL cosine distance between
  the citation context and the cited title (triage only).
- **Structural / COI** (`detect/structural.py`): shared authors / affiliations /
  reciprocal citation between citing and cited paper (the hard, defensible
  layer).
- **Gate** (`detect/gate.py`): a category-(1) flag is emitted **only when BOTH**
  fire — semantically distant **and** a concrete structural tie. One without the
  other is discarded.

This stage is skipped when embeddings aren't installed or (in fallback mode) when
no citing-paper authors/contexts are available.

## Step 9 — Rank and write outputs
`gate.rank` orders flags (existence first, then by severity, capped at
`shortlist_size`). Then:

- `report/markdown.py` → the human-readable `.md` report (neutral language,
  anomalies not intent).
- `report/evidence_log.py` → the timestamped `.audit.json` evidence log — the
  reproducible source of truth that regenerates every flag without an LLM.

---

## Known limitations of the fallback parser
- Title parsing is heuristic and tuned to common IEEE/Elsevier styles; unusual
  formats may not parse a clean title (resolution then leans on containment).
- The citing-paper title guess is weak (a header/affiliation line can win) — it
  only affects the report header, not flagging.
- No authors/affiliations/contexts → the structural and relevance layers cannot
  run. Use GROBID for those.
