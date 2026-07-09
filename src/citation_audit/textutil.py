"""Deterministic string helpers used in resolution (no LLM, no embeddings)."""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

_WS = re.compile(r"\s+")
_NONALNUM = re.compile(r"[^a-z0-9 ]+")


def normalize(text: str) -> str:
    """Lowercase, strip accents/punctuation, collapse whitespace."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower()
    text = _NONALNUM.sub(" ", text)
    return _WS.sub(" ", text).strip()


def title_similarity(a: str, b: str) -> float:
    """0..1 similarity of two titles after normalisation."""
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, normalize(a), normalize(b)).ratio()
