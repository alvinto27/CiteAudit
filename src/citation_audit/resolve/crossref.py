"""Crossref client — DOIs + published reference lists (needed for version-diff)."""
from __future__ import annotations

from typing import Optional

from ..config import CROSSREF_API, CONTACT_EMAIL
from ..http import get_json
from ..models import Reference
from .base import Candidate
from . import scoring

SOURCE = "crossref"


def _to_candidate(item: dict) -> Candidate:
    title = (item.get("title") or [""])[0]
    authors = [
        " ".join(p for p in [a.get("given"), a.get("family")] if p)
        for a in item.get("author", [])
    ]
    affs = [
        aff.get("name", "")
        for a in item.get("author", [])
        for aff in a.get("affiliation", [])
        if aff.get("name")
    ]
    year = None
    parts = (item.get("issued") or {}).get("date-parts") or [[]]
    if parts and parts[0]:
        year = parts[0][0]
    venue = (item.get("container-title") or [None])[0]
    return Candidate(
        source=SOURCE,
        matched_id=item.get("DOI", ""),
        title=title,
        authors=[a for a in authors if a],
        affiliations=sorted(set(affs)),
        year=year,
        venue=venue,
        doi=item.get("DOI"),
    )


def search(ref: Reference) -> Optional[Candidate]:
    if ref.doi:
        try:
            data = get_json(f"{CROSSREF_API}/works/{ref.doi}", params={"mailto": CONTACT_EMAIL})
            return _to_candidate(data["message"])
        except Exception:
            pass
    query = scoring.best_query(ref)
    if not query:
        return None
    try:
        data = get_json(
            f"{CROSSREF_API}/works",
            params={"query.bibliographic": query, "rows": 5, "mailto": CONTACT_EMAIL},
        )
    except Exception:
        return None
    best, best_score = None, 0.0
    for item in data.get("message", {}).get("items", []):
        cand = _to_candidate(item)
        s = scoring.score(ref, cand)
        if s > best_score:
            best, best_score = cand, s
    if best is None:
        return None
    best.score = best_score
    return best
