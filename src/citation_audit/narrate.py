"""Local LLM narrative assist (Ollama) — presentation only, never decides a flag.

Takes the deterministic evidence already attached to a Flag and drafts a neutral
one-paragraph summary. The output is stored in Flag.narrative and clearly
labelled in the report. If Ollama is unreachable, narration is silently skipped.
"""
from __future__ import annotations

from typing import Optional

import requests

from .config import OLLAMA_URL, OLLAMA_MODEL
from .models import Flag

_SYSTEM = (
    "You write a single neutral sentence summarising a citation anomaly for a "
    "research-integrity report. Report only the supplied evidence. Do not infer "
    "intent. Never use words like fraud, misconduct, or fake. State the anomaly, "
    "not a verdict."
)


def narrate(flag: Flag, model: str = OLLAMA_MODEL, url: str = OLLAMA_URL) -> Optional[str]:
    evidence = "; ".join(flag.reasons)
    prompt = (
        f"Category: {flag.category.value}. Reference title: "
        f"{flag.reference.title or flag.reference.raw[:120]}. Evidence: {evidence}."
    )
    try:
        resp = requests.post(
            f"{url}/api/generate",
            json={"model": model, "system": _SYSTEM, "prompt": prompt, "stream": False},
            timeout=60,
        )
        resp.raise_for_status()
        text = (resp.json().get("response") or "").strip()
        return text or None
    except requests.RequestException:
        return None


def narrate_all(flags, **kw) -> None:
    """Attach narratives in place; no-op if the service is down."""
    for f in flags:
        f.narrative = narrate(f, **kw)
