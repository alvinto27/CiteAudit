"""arXiv client — Atom XML API; also exposes version history for (2) version-diff.

Parsed with stdlib xml.etree (no extra dependency).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import List, Optional

from ..config import ARXIV_API
from ..http import get
from ..models import Reference
from .base import Candidate
from . import scoring

SOURCE = "arxiv"
_NS = {"a": "http://www.w3.org/2005/Atom"}


def _entry_to_candidate(entry: ET.Element) -> Candidate:
    title = (entry.findtext("a:title", default="", namespaces=_NS) or "").strip()
    authors = [
        (e.findtext("a:name", default="", namespaces=_NS) or "").strip()
        for e in entry.findall("a:author", _NS)
    ]
    arxiv_url = entry.findtext("a:id", default="", namespaces=_NS) or ""
    year = None
    published = entry.findtext("a:published", default="", namespaces=_NS)
    if published[:4].isdigit():
        year = int(published[:4])
    return Candidate(
        source=SOURCE,
        matched_id=arxiv_url,
        title=title,
        authors=[a for a in authors if a],
        year=year,
        venue="arXiv",
    )


def search(ref: Reference) -> Optional[Candidate]:
    if ref.arxiv_id:
        query = f"id:{ref.arxiv_id}"
    elif ref.title and len(ref.title) >= 8:
        query = f'ti:"{ref.title}"'
    else:
        query = f"all:{scoring.best_query(ref)}"
    if not query:
        return None
    try:
        resp = get(ARXIV_API, params={"search_query": query, "max_results": 5}, accept="application/atom+xml")
        root = ET.fromstring(resp.content)
    except Exception:
        return None
    best, best_score = None, 0.0
    for entry in root.findall("a:entry", _NS):
        cand = _entry_to_candidate(entry)
        s = scoring.score(ref, cand)
        if s > best_score:
            best, best_score = cand, s
    if best is None:
        return None
    best.score = best_score
    return best


def versions(arxiv_id: str) -> List[str]:
    """List available version ids (v1, v2, ...) for the (2) version-diff detector.

    Placeholder: the public API does not list versions directly; resolve via the
    arXiv abs page in V2. Returns [] for now so callers degrade gracefully.
    """
    return []
