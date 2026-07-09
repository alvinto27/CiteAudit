"""OpenAlex client — 260M works, authors, affiliations, concepts.

Primary source for the structural/COI layer (author ids + affiliations).
"""
from __future__ import annotations

from typing import Optional

from ..config import OPENALEX_API, CONTACT_EMAIL
from ..http import get_json
from ..models import Reference
from .base import Candidate
from . import scoring

SOURCE = "openalex"


def _to_candidate(work: dict) -> Candidate:
    authors, author_ids, affs = [], [], []
    for au in work.get("authorships", []):
        name = (au.get("author") or {}).get("display_name")
        aid = (au.get("author") or {}).get("id")
        if name:
            authors.append(name)
        if aid:
            author_ids.append(aid)
        for inst in au.get("institutions", []):
            if inst.get("display_name"):
                affs.append(inst["display_name"])
    fields = [
        (c.get("display_name") or "").lower()
        for c in work.get("concepts", [])
        if c.get("level", 99) == 0
    ]
    venue = ((work.get("primary_location") or {}).get("source") or {}).get("display_name")
    return Candidate(
        source=SOURCE,
        matched_id=work.get("id", ""),
        title=work.get("title") or work.get("display_name") or "",
        authors=authors,
        author_ids=author_ids,
        affiliations=sorted(set(affs)),
        year=work.get("publication_year"),
        venue=venue,
        doi=(work.get("doi") or None),
        fields=fields,
    )


def search(ref: Reference) -> Optional[Candidate]:
    """Find the best work matching this reference, or None."""
    if ref.doi:
        try:
            work = get_json(f"{OPENALEX_API}/works/doi:{ref.doi}", params={"mailto": CONTACT_EMAIL})
            return _to_candidate(work)
        except Exception:
            pass
    query = scoring.best_query(ref)
    if not query:
        return None
    try:
        data = get_json(
            f"{OPENALEX_API}/works",
            params={"search": query, "per-page": 5, "mailto": CONTACT_EMAIL},
        )
    except Exception:
        return None
    best, best_score = None, 0.0
    for work in data.get("results", []):
        cand = _to_candidate(work)
        s = scoring.score(ref, cand)
        if s > best_score:
            best, best_score = cand, s
    if best is None:
        return None
    best.score = best_score
    return best
