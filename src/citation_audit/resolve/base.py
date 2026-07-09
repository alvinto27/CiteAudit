"""Shared types for resolver clients."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Candidate:
    """A normalised match returned by a single corpus client."""

    source: str
    matched_id: str
    title: str
    score: float = 0.0                    # title similarity vs the query
    authors: List[str] = field(default_factory=list)
    year: Optional[int] = None
    venue: Optional[str] = None
    doi: Optional[str] = None
    fields: List[str] = field(default_factory=list)   # subject areas
    # OpenAlex author ids / affiliations etc., kept for the structural layer.
    author_ids: List[str] = field(default_factory=list)
    affiliations: List[str] = field(default_factory=list)
