"""Category (3): hallucinated / nonexistent citation.

Existence is a binary claim and self-defensible — no COI gate required. We only
assert non-existence within the *declared corpus*, and we honour the
cross-disciplinary escape hatch (never ghost-flag an out-of-corpus field).
"""
from __future__ import annotations

import re
from typing import Optional

from ..config import Config, DEFAULT_CONFIG
from ..models import Category, Flag, Reference, Resolution

# Reference types that are legitimately under-indexed in the declared corpus
# (books, theses, standards, tech reports, patents). Absence here is NOT a
# hallucination signal — CLAUDE.md's main failure mode for category (3).
_NON_INDEXABLE = re.compile(
    r"\b(thesis|dissertation|tech(\.|nical)?\s*rep(\.|ort)|"
    r"\d(st|nd|rd|th)?\s*ed(\.|ition)|"
    r"wiley|mcgraw|mit press|cambridge univ|oxford univ|academic press|"
    r"morgan kaufmann|crc press|prentice[ -]hall|o'reilly|springer-verlag|"
    r"\brfc\s*\d+|patent|white\s*paper|user\s*manual|datasheet|standard\b)",
    re.IGNORECASE,
)


def looks_non_indexable(raw: str) -> bool:
    return bool(_NON_INDEXABLE.search(raw or ""))


def check(ref: Reference, res: Resolution, cfg: Config = DEFAULT_CONFIG) -> Optional[Flag]:
    if res.found:
        return None
    if res.out_of_corpus_field:
        # Routed out: absence here is not evidence of non-existence.
        return None
    if looks_non_indexable(ref.raw):
        # Book / thesis / report / standard — under-indexed, not a ghost.
        return None

    reasons = [
        f"Not found in declared corpus ({', '.join(res.searched)}).",
        f"Best near-match similarity: {res.match_score:.2f} "
        f"(accept threshold {cfg.thresholds.match_accept:.2f}).",
    ]
    reasons.extend(res.notes)

    # Severity: the weaker the best near-match, the more likely a true ghost.
    severity = 1.0 - res.match_score
    return Flag(
        reference=ref,
        category=Category.EXISTENCE,
        severity=round(severity, 3),
        resolution=res,
        reasons=reasons,
    )
