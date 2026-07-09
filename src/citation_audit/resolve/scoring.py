"""Unified match scoring for resolution.

A reference is the same work as a candidate if EITHER the parsed titles align
(title_similarity) OR the candidate's real title appears (almost) verbatim inside
the raw reference string (containment). Containment makes resolution robust when
the PDF title couldn't be cleanly parsed (e.g. unquoted Elsevier-style refs).
"""
from __future__ import annotations

from ..models import Reference
from ..resolve.base import Candidate
from ..textutil import title_similarity, normalize


def best_query(ref: Reference) -> str:
    """Best text to send to a search API."""
    if ref.title and len(ref.title) >= 8:
        return ref.title
    return ref.raw[:300]


def containment(candidate_title: str, raw_reference: str) -> float:
    """Fraction of the candidate title's tokens present in the raw reference."""
    toks = [t for t in normalize(candidate_title).split() if len(t) > 2]
    if not toks:
        return 0.0
    hay = set(normalize(raw_reference).split())
    return sum(1 for t in toks if t in hay) / len(toks)


def score(ref: Reference, cand: Candidate) -> float:
    s_title = title_similarity(ref.title or "", cand.title) if ref.title else 0.0
    s_contain = containment(cand.title, ref.raw)
    return max(s_title, s_contain)
