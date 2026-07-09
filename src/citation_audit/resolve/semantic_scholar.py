"""Semantic Scholar client — metadata + fields of study.

Unauthenticated access is rate-limited; failures degrade gracefully (the
reference is simply not confirmed by this source).
"""
from __future__ import annotations

from typing import Optional

from ..config import SEMANTIC_SCHOLAR_API
from ..http import get_json
from ..models import Reference
from .base import Candidate
from . import scoring

SOURCE = "semantic_scholar"
_FIELDS = "title,year,venue,externalIds,authors,fieldsOfStudy"


def _to_candidate(paper: dict) -> Candidate:
    authors = [a.get("name", "") for a in paper.get("authors", [])]
    author_ids = [a.get("authorId") for a in paper.get("authors", []) if a.get("authorId")]
    doi = (paper.get("externalIds") or {}).get("DOI")
    fields = [f.lower() for f in (paper.get("fieldsOfStudy") or [])]
    return Candidate(
        source=SOURCE,
        matched_id=paper.get("paperId", ""),
        title=paper.get("title", ""),
        authors=[a for a in authors if a],
        author_ids=author_ids,
        year=paper.get("year"),
        venue=paper.get("venue"),
        doi=doi,
        fields=fields,
    )


def search(ref: Reference) -> Optional[Candidate]:
    query = scoring.best_query(ref)
    if not query:
        return None
    try:
        data = get_json(
            f"{SEMANTIC_SCHOLAR_API}/paper/search",
            params={"query": query, "limit": 5, "fields": _FIELDS},
        )
    except Exception:
        return None
    best, best_score = None, 0.0
    for paper in data.get("data", []):
        cand = _to_candidate(paper)
        s = scoring.score(ref, cand)
        if s > best_score:
            best, best_score = cand, s
    if best is None:
        return None
    best.score = best_score
    return best
