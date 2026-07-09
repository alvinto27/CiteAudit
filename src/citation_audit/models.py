"""Core data structures shared across the pipeline.

Plain dataclasses → JSON-serialisable evidence logs. Python owns every field
that becomes evidence; LLM-authored text lives only in `*_narrative` fields and
is always logged next to the deterministic score it accompanies.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Category(str, Enum):
    EXISTENCE = "existence"        # (3) hallucinated / nonexistent cite
    VERSION_DIFF = "version_diff"  # (2) arXiv vs peer-reviewed refs differ
    RELEVANCE = "relevance"        # (1) directly citing unrelated papers
    UNCITED_REFERENCE = "uncited_reference"   # in list, never cited in body
    DANGLING_CITATION = "dangling_citation"   # cited in body, no list entry


@dataclass
class Reference:
    """A reference as extracted from the citing PDF (pre-resolution)."""

    raw: str                              # raw bibliography string
    index: int                            # position in the reference list
    title: Optional[str] = None
    authors: List[str] = field(default_factory=list)
    year: Optional[int] = None
    venue: Optional[str] = None
    doi: Optional[str] = None
    arxiv_id: Optional[str] = None
    tei_id: Optional[str] = None          # GROBID biblStruct xml:id (e.g. "b0")
    # Sentences/contexts in the body where this ref is cited (for relevance).
    contexts: List[str] = field(default_factory=list)


@dataclass
class CitationMention:
    """One in-text citation instance: a sentence that cites a reference.

    The unit of a category-(1) relevance judgement (a ref cited N times yields N
    mentions). Produced from GROBID TEI <ref type="bibr" target="#bN">.
    """

    target: str                           # TEI target id without '#', e.g. "b0"
    sentence: str                         # citing sentence (the local context)
    ref_index: Optional[int] = None       # mapped reference index; None = dangling
    section: Optional[str] = None         # enclosing section head, if known


@dataclass
class Reconciliation:
    """Deterministic cross-check between the reference list and body citations."""

    n_mentions: int
    mention_counts: Dict[int, int] = field(default_factory=dict)   # ref index -> count
    uncited_ref_indices: List[int] = field(default_factory=list)   # listed, never cited
    dangling_targets: List[str] = field(default_factory=list)      # cited, not in list


@dataclass
class Resolution:
    """Result of trying to locate a Reference in the declared corpus."""

    found: bool
    source: Optional[str] = None          # which corpus member matched
    matched_id: Optional[str] = None      # e.g. OpenAlex/DBLP id, DOI
    matched_title: Optional[str] = None
    match_score: float = 0.0              # title-similarity of the match
    searched: List[str] = field(default_factory=list)  # corpus actually queried
    out_of_corpus_field: bool = False     # cross-disciplinary escape hatch fired
    notes: List[str] = field(default_factory=list)


@dataclass
class StructuralTie:
    """A concrete author/institution link between citing and cited paper."""

    kind: str                             # coauthor | same_affiliation | reciprocal
    detail: str
    evidence_ids: List[str] = field(default_factory=list)


@dataclass
class Flag:
    """One surfaced suspicious citation, with its deterministic evidence."""

    reference: Reference
    category: Category
    severity: float                       # ranking score (deterministic)
    resolution: Optional[Resolution] = None
    relevance_distance: Optional[float] = None
    structural_ties: List[StructuralTie] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)   # deterministic statements
    narrative: Optional[str] = None       # LLM-drafted summary (presentation only)
    created_at: str = field(default_factory=utcnow_iso)


@dataclass
class AuditReport:
    paper_title: Optional[str]
    paper_path: str
    config_snapshot: Dict[str, Any]
    declared_corpus: str
    n_references: int
    n_resolved: int
    flags: List[Flag] = field(default_factory=list)
    reconciliation: Optional[Reconciliation] = None
    created_at: str = field(default_factory=utcnow_iso)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
