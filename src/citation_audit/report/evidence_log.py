"""Timestamped JSON evidence log — the reproducible source of truth.

Every number/claim must be regenerable deterministically from public data
without an LLM (CLAUDE.md §Architecture principle). The Markdown report is a
view over this; the JSON is what survives scrutiny.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..models import AuditReport


def write_json(report: AuditReport, path: str) -> str:
    Path(path).write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return path
