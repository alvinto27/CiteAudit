# citation-audit

Open-source, paper-level **citation-misconduct audit**. One PDF in → a ranked,
evidence-backed Markdown report out. Detects three distinct anomaly types:

| Cat | What | Gate |
|-----|------|------|
| (3) | Hallucinated / non-existent citation | self-defensible (existence) |
| (2) | Version-difference (arXiv vs published) | self-defensible — *V2* |
| (1) | Citing unrelated papers | **conjunction gate**: distant *and* a structural tie |

Design principle: **Python owns every fact that becomes evidence; GenAI only
drafts narrative, never the final flag.** Every result regenerates
deterministically from public data without an LLM. See `CLAUDE.md` for the full
rationale and guardrails.

## Install
```bash
pip install -e ".[pdf,embeddings]"   # core + GROBID TEI parsing + SPECTER2
```
Core install (`pip install -e .`) only needs `requests`; the extras enable the
heavy/optional layers.

## Run
```bash
# 1. start GROBID (reference extraction)
docker run --rm -p 8070:8070 lfoppiano/grobid:0.8.0

# 2. audit a paper
citation-audit paper.pdf -o paper.md
```
Outputs `paper.md` (human report) and `paper.audit.json` (the reproducible
evidence log — the source of truth).

Useful flags: `--no-relevance` (skip SPECTER2 / category 1), `--narrate` (add
local-LLM summaries via Ollama), `--grobid-url`.

## How it works
See [`docs/PIPELINE.md`](docs/PIPELINE.md) for the full step-by-step:
PDF → text → reference list → resolution → detectors → conjunction gate →
ranked report, with the exact rules and code locations for each stage.

## Layout
```
src/citation_audit/
  pdf/grobid.py     PDF → refs + citation contexts (GROBID TEI)
  resolve/          openalex · crossref · dblp · semantic_scholar · arxiv → resolver
  detect/           existence · relevance(SPECTER2) · structural(COI) · gate
  report/           evidence_log(JSON) · markdown
  pipeline.py       PDF → flags → report
  cli.py            command-line entry point
```

## Status (MVP)
> **Continuing work?** See [`docs/STATUS.md`](docs/STATUS.md) — decisions, current
> state, known bugs, and the next task (a cold-start handoff).

Working: resolvers (free APIs), existence check (3), structural COI, conjunction
gate, JSON + Markdown reports, CLI. Tests: `pytest` (offline, no network).
Needs external setup to fully exercise: GROBID (Docker) and SPECTER2 (model
download). Deferred: (2) version-diff, reciprocal-citation graph, fabricated
venue, UI.

## Guardrails
Neutral language, anomalies not intent — never "fraud". False positives kill the
project; category (1) only ever surfaces through the conjunction gate.
