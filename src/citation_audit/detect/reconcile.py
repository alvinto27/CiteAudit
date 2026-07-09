"""Reconcile the reference list against in-text citations (deterministic).

Having BOTH sides lets us compute a set difference no single view gives:

- **uncited references** — listed but never cited in the body. A soft, neutral
  signal (possible list padding / coerced citations / editing slip). Never a
  standalone accusation.
- **dangling citations** — an in-text marker pointing to no list entry (parser
  miss, or a fabricated marker).

Pure Python set logic over GROBID's mention→entry links — fully reproducible.
"""
from __future__ import annotations

from typing import Dict, List

from ..models import CitationMention, Reconciliation, Reference


def reconcile(references: List[Reference], mentions: List[CitationMention]) -> Reconciliation:
    mention_counts: Dict[int, int] = {}
    dangling: List[str] = []
    seen_dangling = set()
    for m in mentions:
        if m.ref_index is None:
            if m.target not in seen_dangling:
                seen_dangling.add(m.target)
                dangling.append(m.target)
        else:
            mention_counts[m.ref_index] = mention_counts.get(m.ref_index, 0) + 1

    uncited = [r.index for r in references if mention_counts.get(r.index, 0) == 0]

    return Reconciliation(
        n_mentions=len(mentions),
        mention_counts=mention_counts,
        uncited_ref_indices=uncited,
        dangling_targets=dangling,
    )
