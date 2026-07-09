"""End-to-end audit: PDF → parse → resolve → detect → gate → ranked report.

Orchestration only. Every fact is produced by the deterministic modules; this
file just wires them together and assembles the AuditReport.
"""
from __future__ import annotations

from dataclasses import asdict
from typing import List, Optional

from .config import Config, DEFAULT_CONFIG
from .detect import existence, relevance, structural, gate, reconcile
from .models import AuditReport, Flag
from .pdf.grobid import ParsedPaper
from .resolve import resolver


def audit_parsed(
    parsed: ParsedPaper,
    paper_path: str,
    cfg: Config = DEFAULT_CONFIG,
    use_relevance: bool = True,
) -> AuditReport:
    """Run detectors over an already-parsed paper (separable for testing)."""
    flags: List[Flag] = []
    n_resolved = 0

    for ref in parsed.references:
        res, cand = resolver.resolve(ref, cfg)
        if res.found:
            n_resolved += 1

        # (3) Existence — standalone, no gate.
        ex = existence.check(ref, res, cfg)
        if ex is not None:
            flags.append(ex)
            # A non-existent reference has no meaningful relevance/COI layer.
            continue

        # (1) Relevance — soft signal, only flagged via the conjunction gate.
        dist = relevance.distance(ref, cand) if use_relevance else None
        ties = structural.find_ties(parsed.authors, parsed.affiliations, cand)
        rel = gate.relevance_gate(ref, res, cand, dist, ties, cfg)
        if rel is not None:
            flags.append(rel)

    ranked = gate.rank(flags, cfg)
    # Cross-check list vs body citations (only meaningful when mentions exist;
    # the pdfminer fallback supplies none, so this stays empty there).
    recon = reconcile.reconcile(parsed.references, parsed.mentions) if parsed.mentions else None
    return AuditReport(
        paper_title=parsed.title,
        paper_path=paper_path,
        config_snapshot={
            "declared_corpus": cfg.declared_corpus,
            "in_corpus_fields": cfg.in_corpus_fields,
            "thresholds": asdict(cfg.thresholds),
            "relevance_model_available": relevance.available() if use_relevance else False,
        },
        declared_corpus=cfg.declared_corpus_str(),
        n_references=len(parsed.references),
        n_resolved=n_resolved,
        flags=ranked,
        reconciliation=recon,
    )


def audit_pdf(
    pdf_path: str,
    cfg: Config = DEFAULT_CONFIG,
    grobid_url: Optional[str] = None,
    use_relevance: bool = True,
    parser: str = "docling",
) -> AuditReport:
    """parser: 'docling' (default, extractive, 2-col aware) | 'grobid' | 'fallback'."""
    if parser == "grobid":
        from .pdf.grobid import parse_pdf

        parsed = parse_pdf(pdf_path, grobid_url) if grobid_url else parse_pdf(pdf_path)
    elif parser == "fallback":
        from .pdf.fallback import parse_pdf

        parsed = parse_pdf(pdf_path)
    else:
        from .pdf.docling_parser import parse_pdf

        parsed = parse_pdf(pdf_path)
    return audit_parsed(parsed, pdf_path, cfg, use_relevance=use_relevance)
