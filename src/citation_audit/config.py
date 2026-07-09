"""Central configuration: declared corpus, endpoints, thresholds.

Every constant that affects a *flag* lives here so a published case is
reproducible: "run with this config against this paper".
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List

# A polite contact string is required by Crossref / OpenAlex etiquette and
# unlocks the faster "polite pool". Keep it generic for anonymity.
CONTACT_EMAIL = os.environ.get("CITATION_AUDIT_EMAIL", "citation-audit@example.org")
USER_AGENT = f"citation-audit/0.0.1 (mailto:{CONTACT_EMAIL})"

# --- API endpoints (all free) ---------------------------------------------
OPENALEX_API = "https://api.openalex.org"
CROSSREF_API = "https://api.crossref.org"
DBLP_API = "https://dblp.org/search/publ/api"
SEMANTIC_SCHOLAR_API = "https://api.semanticscholar.org/graph/v1"
ARXIV_API = "http://export.arxiv.org/api/query"

# GROBID service (run via Docker: lfoppiano/grobid). Off by default.
GROBID_URL = os.environ.get("GROBID_URL", "http://localhost:8070")

# Local LLM (Ollama) for narrative assist only — never decides a flag.
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("CITATION_AUDIT_MODEL", "qwen2.5:7b")


@dataclass
class Thresholds:
    """Tunable knobs for the gate. Conservative by default — false positives
    kill the movement (CLAUDE.md §Critical guardrails)."""

    # Title similarity at/above this counts a corpus match as the same work.
    match_accept: float = 0.85
    # Relevance: cosine-distance above this = "semantically distant" (soft).
    relevance_distance_flag: float = 0.65
    # Number of top suspicious citations to surface per paper.
    shortlist_size: int = 5
    # Network politeness: seconds between API calls to the same host.
    request_delay_s: float = 0.2
    request_timeout_s: float = 30.0


@dataclass
class Config:
    """Declared corpus = the explicit, reproducible search boundary.

    "Searched {declared_corpus}; not found in any" is the defensible
    hallucination claim (CLAUDE.md §Data resources).
    """

    # Sources consulted for existence resolution, in priority order.
    declared_corpus: List[str] = field(
        default_factory=lambda: ["dblp", "openalex", "crossref", "semantic_scholar", "arxiv"]
    )
    # Fields outside this set route to a broad index and are NOT ghost-flagged
    # (cross-disciplinary escape hatch).
    in_corpus_fields: List[str] = field(
        default_factory=lambda: ["computer science", "engineering", "mathematics"]
    )
    thresholds: Thresholds = field(default_factory=Thresholds)
    contact_email: str = CONTACT_EMAIL

    def declared_corpus_str(self) -> str:
        return ", ".join(self.declared_corpus)


DEFAULT_CONFIG = Config()
