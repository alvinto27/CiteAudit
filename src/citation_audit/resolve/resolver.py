"""Orchestrate resolution across the declared corpus.

Walks corpus members in priority order, accepts the first confident match, and
records exactly what was searched — the reproducible boundary behind any
"not found in {declared_corpus}" claim.
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple

from ..config import Config, DEFAULT_CONFIG
from ..models import Reference, Resolution
from .base import Candidate
from . import openalex, crossref, dblp, semantic_scholar, arxiv

# Map declared-corpus name -> client module.
_CLIENTS = {
    "openalex": openalex,
    "crossref": crossref,
    "dblp": dblp,
    "semantic_scholar": semantic_scholar,
    "arxiv": arxiv,
}


def _is_out_of_corpus(cand: Optional[Candidate], cfg: Config) -> bool:
    """Cross-disciplinary escape hatch: if a near-match's field is outside the
    declared fields, do not treat absence as hallucination."""
    if cand is None or not cand.fields:
        return False
    return not any(
        any(inf in f or f in inf for inf in cfg.in_corpus_fields) for f in cand.fields
    )


def resolve(ref: Reference, cfg: Config = DEFAULT_CONFIG) -> Tuple[Resolution, Optional[Candidate]]:
    """Return (Resolution, best Candidate found). Candidate is kept for the
    relevance/structural layers even when below the acceptance threshold."""
    searched = []
    best_overall: Optional[Candidate] = None
    accept = cfg.thresholds.match_accept

    for name in cfg.declared_corpus:
        client = _CLIENTS.get(name)
        if client is None:
            continue
        searched.append(name)
        cand = client.search(ref)
        if cand is None:
            continue
        if best_overall is None or cand.score > best_overall.score:
            best_overall = cand
        if cand.score >= accept:
            return (
                Resolution(
                    found=True,
                    source=name,
                    matched_id=cand.matched_id,
                    matched_title=cand.title,
                    match_score=round(cand.score, 3),
                    searched=searched,
                ),
                cand,
            )

    # No confident match anywhere in the declared corpus.
    out_of_corpus = _is_out_of_corpus(best_overall, cfg)
    notes = []
    if best_overall is not None:
        notes.append(
            f"best near-match {best_overall.score:.2f} in {best_overall.source}: "
            f"{best_overall.title!r}"
        )
    if out_of_corpus:
        notes.append("near-match field outside declared corpus → not ghost-flagged")
    return (
        Resolution(
            found=False,
            match_score=round(best_overall.score, 3) if best_overall else 0.0,
            searched=searched,
            out_of_corpus_field=out_of_corpus,
            notes=notes,
        ),
        best_overall,
    )
