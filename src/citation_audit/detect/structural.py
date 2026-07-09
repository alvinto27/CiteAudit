"""Structural / COI layer (HARD — accusations rest here).

Concrete author/institution ties between the citing paper and a cited work:
co-authorship, shared affiliation, reciprocal citation. All deterministic from
public metadata (OpenAlex/Crossref/S2/DBLP). This is the defensible half of the
category-(1) conjunction gate.
"""
from __future__ import annotations

from typing import List, Optional

from ..models import StructuralTie
from ..resolve.base import Candidate
from ..textutil import normalize


def _name_set(names: List[str]) -> set:
    return {normalize(n) for n in names if n}


def find_ties(
    citing_authors: List[str],
    citing_affiliations: List[str],
    cited: Optional[Candidate],
) -> List[StructuralTie]:
    """Compare the citing paper's authors/affiliations against a cited work."""
    ties: List[StructuralTie] = []
    if cited is None:
        return ties

    citing_a = _name_set(citing_authors)
    cited_a = _name_set(cited.authors)
    shared_authors = citing_a & cited_a
    if shared_authors:
        ties.append(
            StructuralTie(
                kind="coauthor",
                detail="Shared author(s): " + ", ".join(sorted(shared_authors)),
                evidence_ids=[cited.matched_id],
            )
        )

    citing_aff = _name_set(citing_affiliations)
    cited_aff = _name_set(cited.affiliations)
    shared_aff = citing_aff & cited_aff
    if shared_aff:
        ties.append(
            StructuralTie(
                kind="same_affiliation",
                detail="Shared affiliation(s): " + ", ".join(sorted(shared_aff)),
                evidence_ids=[cited.matched_id],
            )
        )

    return ties


def reciprocal_citation(citing_openalex_id: Optional[str], cited: Optional[Candidate]) -> Optional[StructuralTie]:
    """Whether the cited work also cites the citing paper.

    Requires walking the OpenAlex citation graph; deferred to V2/V3 (cartel
    detection). Returns None for now so the gate degrades gracefully.
    """
    return None
