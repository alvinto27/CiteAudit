"""The conjunction gate — the whole game (CLAUDE.md §The conjunction gate).

Category (1) surfaces ONLY when BOTH fire: semantically distant AND a concrete
structural tie. One without the other → discard. This is what prevents false
accusations. Categories (2)/(3) are self-defensible and bypass this gate.
"""
from __future__ import annotations

from typing import List, Optional

from ..config import Config, DEFAULT_CONFIG
from ..models import Category, Flag, Reference, Resolution, StructuralTie
from ..resolve.base import Candidate


def relevance_gate(
    ref: Reference,
    res: Resolution,
    cand: Optional[Candidate],
    distance: Optional[float],
    ties: List[StructuralTie],
    cfg: Config = DEFAULT_CONFIG,
) -> Optional[Flag]:
    """Emit a category-(1) flag only when the conjunction holds."""
    # Both arms of the gate must be present.
    if distance is None:
        return None
    semantically_distant = distance >= cfg.thresholds.relevance_distance_flag
    has_structural_tie = len(ties) > 0
    if not (semantically_distant and has_structural_tie):
        return None

    reasons = [
        f"Cited in semantically distant context (cosine distance {distance:.2f} "
        f"≥ {cfg.thresholds.relevance_distance_flag:.2f}).",
    ]
    reasons += [f"Structural tie — {t.kind}: {t.detail}" for t in ties]

    # Severity: distance scaled up by number of independent structural ties.
    severity = min(1.0, distance * (1.0 + 0.25 * (len(ties) - 1)))
    return Flag(
        reference=ref,
        category=Category.RELEVANCE,
        severity=round(severity, 3),
        resolution=res,
        relevance_distance=distance,
        structural_ties=ties,
        reasons=reasons,
    )


def rank(flags: List[Flag], cfg: Config = DEFAULT_CONFIG) -> List[Flag]:
    """Deterministic ranked shortlist (existence first, then by severity)."""
    order = {Category.EXISTENCE: 0, Category.VERSION_DIFF: 1, Category.RELEVANCE: 2}
    flags = sorted(flags, key=lambda f: (order[f.category], -f.severity))
    return flags[: cfg.thresholds.shortlist_size]
