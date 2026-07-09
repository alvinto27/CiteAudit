"""Markdown report — the MVP human-readable output (PDF in → .md out).

Neutral language: report anomalies, not intent. Never "fraud" (CLAUDE.md
§Critical guardrails).
"""
from __future__ import annotations

from pathlib import Path
from typing import List

from ..models import AuditReport, Category, Flag

_CATEGORY_TITLE = {
    Category.EXISTENCE: "Possibly non-existent reference (existence check)",
    Category.VERSION_DIFF: "Version-difference anomaly",
    Category.RELEVANCE: "Cited in unrelated context with a structural tie",
}


def _ref_line(f: Flag) -> str:
    r = f.reference
    bits = []
    if r.title:
        bits.append(f"*{r.title}*")
    if r.authors:
        bits.append(", ".join(r.authors[:4]) + ("et al." if len(r.authors) > 4 else ""))
    if r.year:
        bits.append(str(r.year))
    if r.venue:
        bits.append(r.venue)
    return " — ".join(bits) if bits else r.raw[:200]


def _render_flag(n: int, f: Flag) -> str:
    lines = [
        f"### {n}. {_CATEGORY_TITLE[f.category]}",
        "",
        f"- **Reference [{f.reference.index}]:** {_ref_line(f)}",
        f"- **Category:** `{f.category.value}` &nbsp; **Severity:** {f.severity:.2f}",
    ]
    if f.resolution:
        lines.append(
            f"- **Resolution:** searched {', '.join(f.resolution.searched)}; "
            + ("matched in " + str(f.resolution.source) if f.resolution.found else "no confident match")
        )
    lines.append("")
    lines.append("**Evidence:**")
    lines += [f"- {r}" for r in f.reasons]
    if f.reference.contexts:
        lines.append("")
        lines.append("**Citing context:**")
        for c in f.reference.contexts[:3]:
            lines.append(f"> {c.strip()}")
    if f.narrative:
        lines.append("")
        lines.append(f"**Summary (AI-drafted, non-authoritative):** {f.narrative}")
    lines.append("")
    return "\n".join(lines)


def _render_reconciliation(report: AuditReport) -> List[str]:
    rec = report.reconciliation
    if rec is None:
        return []  # no in-text mentions (e.g. fallback parser) → section omitted
    lines = [
        "## Reference / citation reconciliation",
        "",
        f"- **In-text citations:** {rec.n_mentions}",
        f"- **Uncited references** (listed, never cited in body): "
        f"{len(rec.uncited_ref_indices)}",
        f"- **Dangling citations** (cited, no matching list entry): "
        f"{len(rec.dangling_targets)}",
        "",
    ]
    if rec.uncited_ref_indices:
        lines.append("Uncited reference indices: " +
                     ", ".join(f"[{i}]" for i in rec.uncited_ref_indices))
        lines.append("")
    if rec.dangling_targets:
        lines.append("Dangling citation targets: " + ", ".join(rec.dangling_targets))
        lines.append("")
    lines.append(
        "_Reconciliation is a neutral diagnostic: uncited references and dangling "
        "markers can have benign causes (editing, parser limits) and are not "
        "themselves accusations._")
    lines.append("")
    return lines


def render(report: AuditReport) -> str:
    flags: List[Flag] = report.flags
    out = [
        f"# Citation Audit — {report.paper_title or Path(report.paper_path).name}",
        "",
        f"_Generated {report.created_at}_",
        "",
        "> Automated, neutral anomaly report. It surfaces patterns for human review; "
        "it does not establish intent or wrongdoing.",
        "",
        "## Summary",
        "",
        f"- **Source PDF:** `{report.paper_path}`",
        f"- **References parsed:** {report.n_references} "
        f"({report.n_resolved} resolved in the declared corpus)",
        f"- **Declared corpus:** {report.declared_corpus}",
        f"- **Flags surfaced:** {len(flags)}",
        "",
    ]
    if not flags:
        out += ["No citations met the flagging criteria.", ""]
    else:
        out += ["## Flagged citations", ""]
        for i, f in enumerate(flags, 1):
            out.append(_render_flag(i, f))

    out += _render_reconciliation(report)

    out += [
        "## Method & reproducibility",
        "",
        "Every flag above is derived deterministically from public metadata. "
        "The full evidence log (JSON) accompanies this report and regenerates "
        "these results without any language model. AI text, where present, is "
        "labelled and never determines a flag.",
        "",
    ]
    return "\n".join(out)


def write_markdown(report: AuditReport, path: str) -> str:
    Path(path).write_text(render(report), encoding="utf-8")
    return path
