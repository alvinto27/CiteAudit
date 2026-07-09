"""Category (1) soft layer: semantic distance between citing context and cited work.

SPECTER2 / SciNCL embeddings via sentence-transformers. Paper-level N is tiny,
so we use plain numpy cosine — no vector DB (CLAUDE.md §Toolchain).

This layer is TRIAGE ONLY. On its own it never produces a flag; the gate
requires a concrete structural tie as well.
"""
from __future__ import annotations

from typing import List, Optional

from ..models import Reference
from ..resolve.base import Candidate

# Default open model. SciNCL is a drop-in alternative.
_MODEL_NAME = "allenai/specter2_base"
_model = None
_load_error: Optional[str] = None


def _load():
    """Lazy-load the embedding model; cache failure so we degrade quietly."""
    global _model, _load_error
    if _model is not None or _load_error is not None:
        return
    try:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(_MODEL_NAME)
    except Exception as e:  # missing dep or model not downloaded
        _load_error = f"{type(e).__name__}: {e}"


def available() -> bool:
    _load()
    return _model is not None


def _cosine_distance(a, b) -> float:
    import numpy as np

    a, b = np.asarray(a), np.asarray(b)
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1.0
    return float(1.0 - (a @ b) / denom)


def distance(ref: Reference, cand: Optional[Candidate]) -> Optional[float]:
    """Min cosine distance between any citing context and the cited title.

    Returns None when the model is unavailable or there is nothing to compare —
    the pipeline then simply omits the relevance signal (no false flag).
    """
    _load()
    if _model is None:
        return None
    cited_text = (cand.title if cand else None) or ref.title
    contexts: List[str] = ref.contexts or ([ref.title] if ref.title else [])
    if not cited_text or not contexts:
        return None
    embs = _model.encode([cited_text] + contexts, show_progress_bar=False)
    cited_emb, ctx_embs = embs[0], embs[1:]
    return round(min(_cosine_distance(cited_emb, c) for c in ctx_embs), 3)
