# Citation Audit Tool & Pilot — Working Notes

_Discussion summary. Not final spec. Working title candidates below._

## Concept
Open-source tool + anonymous research-integrity "movement" to detect inappropriate
citations in EE/CS/AI papers. Submit one paper (or paper ID / author / ORCID) → get a
ranked shortlist of suspicious citations, each backed by reproducible evidence. Goal is
integrity exposure, not money, not a grant (Tier 1 already spent). Start narrow in a
subfield I can personally judge; extend later.

## Contribution = a taxonomy of citation misconduct
Three categories, which are NOT the same kind of claim — that difference is what makes
the tool defensible. Each category gets its own detector and its own evidence standard.
Fine-grained sub-levels possible (relevance: totally unrelated → broad area).

| Cat | What | Claim type | Hardness | Needs COI gate? | Main failure mode |
|-----|------|-----------|----------|-----------------|-------------------|
| (3) | Hallucinated / nonexistent cite | Existence (binary) | Hardest | No | Real but non-indexed (book, thesis, obscure/non-English venue, metadata mismatch) |
| (2) | Version-diff: arXiv vs peer-reviewed refs differ + unrelated | Behavioral anomaly | Hard | No (self-evident) | Legit reviewer-requested related work; direction ambiguity |
| (1) | Directly citing unrelated papers (relevance levels) | Relevance (squishy) | Soft | **Yes — mandatory** | Tangential-but-legit cites; subjective relevance |

Key insight: **(2) and (3) are self-defensible and do NOT need the structural/COI layer**
— they are the airtight first pilot cases. **(1) is the only squishy one and still
requires the conjunction gate.**

## The conjunction gate (the whole game)
- **Structural / COI layer (HARD — accusations rest here):** citing↔cited authors are
  co-authors; reciprocal citation; same institution; citation added only in revision;
  abnormal reciprocity rate.
- **Semantic relevance layer (SOFT — triage only):** cited paper topically distant from
  the citing context.
- **Gate:** for category (1), surface a citation only when BOTH fire (semantically
  distant AND a concrete structural tie). One without the other → discard. This prevents
  false accusations.

## Honest positioning
- NOT novel research. Citation-relevance (CiteCheck, SemanticCite, CiteGuard, GhostCite),
  citation-cartel detection (CIDRE, Louvain, Turing Institute), co-authorship-COI all
  mature. A misconduct taxonomy also already exists in the lit.
- The real value = **integration**: a paper-level audit fusing relevance + author-COI +
  existence for a single submitted paper. Ship as an open application, not a grant.

## Data resources (declare the corpus explicitly)
"Declared corpus" turns the absence-of-evidence weakness into a stated, reproducible
boundary: "Searched {set}; not found in any" is defensible; "couldn't find it" is not.

- **DBLP** — free, near-complete for reputable CS/EE venues. Absence from DBLP for a paper
  claimed at a CS/EE venue is strong hallucination evidence. The killer resource here.
- **OpenAlex** (`pyalex`) — 260M works, 2.8B citation links, authors + affiliations +
  dates; the citation/co-author graph.
- **Crossref** (`habanero`) — usually has published reference lists (needed for version-diff).
- **Semantic Scholar** — already returns a co-authorship-based COI score.
- **arXiv** — free version history (v1/v2…) for the version-diff detector.
- IEEE Xplore / ACM DL / ScienceDirect / Springer cover the venues but are paywalled / not
  clean APIs → rely on DBLP+Crossref+OpenAlex+S2 metadata instead.
- Reference also carries **venue** → use for (a) resolution/disambiguation, (b) a
  fabricated-venue detector. Do NOT conflate "weak/predatory venue" with misconduct —
  citing a real paper at a weak venue is normal; venue quality is at most a triage weight.
- **Cross-disciplinary escape hatch:** AI papers legitimately cite stats/neuro/physics/math
  outside CS/EE DBs. If a ref's venue/field is outside the declared corpus, route to a
  broader index (OpenAlex/Crossref) or exclude from the hallucination check — never flag as
  a ghost.
- Reference: Citation-Constellation (existing OpenAlex citation-network tool) to learn from.

## Architecture principle
**Python owns every fact that becomes evidence. GenAI only touches soft relevance and
presentation — always logged, never the final flag.** Any number/claim in a published case
must be regenerable deterministically from public data without an LLM.

### Audit engine — Python / GenAI boundary
| Layer | Owner |
|-------|-------|
| Reference resolution & existence | Python only |
| Version-diff | Python only |
| Structural / COI graph | Python only |
| Relevance score (embeddings) | Python (SPECTER2 / SciNCL) |
| Relevance explanation / neutral draft text | GenAI assist (narrative only) |
| Citation-context extraction (hard PDFs) | GenAI assist (fallback after GROBID) |
| Final flag decision (the gate) | Python only |

GenAI never decides existence, structural ties, or the final flag. Every LLM output is
logged next to the deterministic score it accompanies.

## Toolchain (open-source first)
| Concern | Pick | Notes |
|---------|------|-------|
| PDF → refs + citation contexts | **GROBID** | Standard for scientific-PDF reference extraction |
| Bib resolution | OpenAlex, Crossref, Semantic Scholar, DBLP, arXiv APIs | All free |
| Embeddings | **SPECTER2 / SciNCL** via `sentence-transformers` | Paper-level N is tiny → plain numpy, no vector DB |
| Graph / cartel | `networkx`, later `cdlib` / CIDRE / `python-louvain` | |
| API backend | **FastAPI** | |
| Storage | **SQLite** → Postgres later; evidence logs as JSON | |
| Queue (author/batch scale only) | RQ or Celery + Redis | MVP doesn't need it |
| LLM assist | **Ollama** (Qwen/Llama/Mistral, local) | Local = free + no account tied to identity (anonymity) |
| Frontend — MVP | **Streamlit** (or Gradio) | "Upload paper → ranked flags" in hours |
| Frontend — later | SvelteKit / Next.js, or FastAPI + HTMX | |
| Public methodology site | MkDocs / Astro / Hugo (static) | Cheap, anonymous hosting |

## Functionality roadmap
**MVP (one paper in):** upload PDF/paper ID → GROBID parse refs + contexts → resolve against
declared corpus → (3) existence/hallucination check → (1) relevance distance (SPECTER2) →
structural/COI (co-author, same affiliation, reciprocal) → conjunction gate → ranked
shortlist → per-flag evidence log (timestamped JSON).

**V2:** fabricated-venue detector; (2) version-diff (arXiv vN vs published); added-in-revision
detector; better citation-context extraction.

**V3:** author / ORCID entry (internal lens, paper-level output only); cartel/community
detection across a corpus (CIDRE/Louvain); venue/year batch sweep; aggregate stats for the
methodology site.

## Critical guardrails
- False positives kill the movement. Structural evidence is the defensible part; relevance
  is squishy (legit cites are often tangential).
- Neutral language; report anomalies, not intent. Never "fraud." E.g. "Ref cited in
  unrelated context; authors are frequent co-authors / reciprocal citers."
- Channel: verified cases → PubPeer (right of reply, legal armor); methodology + aggregate
  stats → anonymous site/Substack.
- Anonymity: pseudonym, separate email, VPN, scrubbed metadata, flattened writing style;
  stay broad (avoid small-suspect-pool de-anonymization); don't target personal circle.
  Author/ORCID entry stays internal — never publish a dossier on a named person.
  Non-defamatory framing is half the anonymity.
- Per-case evidence log: timestamped, reproducible from public data.

## Pilot plan
1. Build weekend MVP (OpenAlex + Semantic Scholar + DBLP/Crossref/arXiv), input = one paper.
2. Scope to one venue/year I can personally judge.
3. Publish only 3–5 airtight cases — not a flood. Start with categories (2) and (3).
4. Learn/kill gate: did cases survive author rebuttal + skeptic re-run? Yes → scale
   carefully. No → tighten the gate before publishing more.
5. Check SIT outside-activity / public-commentary policy once before publishing.

## Open items
- Name: candidates — **CiteLens** (clear, neutral default), **Marginalia** (distinctive,
  scholarly brand), Plumbline (evocative, non-accusatory), Apparatus (insider term).
  Constraint: neutral / non-accusatory (no fraud/police/watch/guard) — half the anonymity.
- Clarify category (2) direction: extra cites in arXiv that peer review *removed*
  (self-promotion dump) vs cites *added* in revision (reviewer coercion) — opposite
  behaviors, different detectors.
- Decide exact declared-corpus boundary before pilot.
