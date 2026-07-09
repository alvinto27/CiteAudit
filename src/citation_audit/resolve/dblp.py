"""DBLP client — near-complete for reputable CS/EE venues.

The killer existence resource: absence from DBLP for a paper *claimed* at a
CS/EE venue is strong hallucination evidence (CLAUDE.md §Data resources).
"""
from __future__ import annotations

from typing import Optional

from ..config import DBLP_API
from ..http import get_json
from ..models import Reference
from .base import Candidate
from . import scoring

SOURCE = "dblp"


def _to_candidate(hit: dict) -> Candidate:
    info = hit.get("info", {})
    authors_field = (info.get("authors") or {}).get("author", [])
    if isinstance(authors_field, dict):
        authors_field = [authors_field]
    authors = [a.get("text", "") if isinstance(a, dict) else str(a) for a in authors_field]
    year = None
    try:
        year = int(info["year"]) if info.get("year") else None
    except (ValueError, TypeError):
        year = None
    return Candidate(
        source=SOURCE,
        matched_id=info.get("key") or info.get("url", ""),
        title=info.get("title", ""),
        authors=[a for a in authors if a],
        year=year,
        venue=info.get("venue"),
        doi=info.get("doi"),
    )


def search(ref: Reference) -> Optional[Candidate]:
    query = scoring.best_query(ref)
    if not query:
        return None
    try:
        data = get_json(DBLP_API, params={"q": query, "format": "json", "h": 5})
    except Exception:
        return None
    hits = data.get("result", {}).get("hits", {}).get("hit", [])
    best, best_score = None, 0.0
    for hit in hits:
        cand = _to_candidate(hit)
        s = scoring.score(ref, cand)
        if s > best_score:
            best, best_score = cand, s
    if best is None:
        return None
    best.score = best_score
    return best
