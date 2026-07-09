"""CLI: `citation-audit paper.pdf -o paper.md`.

MVP entry point. Writes a Markdown report and a sibling JSON evidence log.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import DEFAULT_CONFIG, GROBID_URL
from .pipeline import audit_pdf
from .pdf.grobid import GrobidError
from .report.evidence_log import write_json
from .report.markdown import write_markdown


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="citation-audit", description=__doc__)
    p.add_argument("pdf", help="path to the paper PDF")
    p.add_argument("-o", "--out", help="output Markdown path (default: <pdf>.md)")
    p.add_argument("--json", help="output JSON evidence log (default: <pdf>.audit.json)")
    p.add_argument("--parser", choices=["docling", "grobid", "fallback"], default="docling",
                   help="PDF parser (default: docling — extractive, two-column aware)")
    p.add_argument("--grobid-url", default=GROBID_URL, help=f"GROBID base URL (default: {GROBID_URL})")
    p.add_argument("--no-relevance", action="store_true", help="skip SPECTER2 relevance (category 1)")
    p.add_argument("--narrate", action="store_true", help="add local-LLM (Ollama) narrative summaries")
    args = p.parse_args(argv)

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print(f"error: file not found: {pdf_path}", file=sys.stderr)
        return 2
    out_md = Path(args.out) if args.out else pdf_path.with_suffix(".md")
    out_json = Path(args.json) if args.json else pdf_path.with_suffix(".audit.json")

    print(f"[1/3] parsing {pdf_path.name} via {args.parser} …", file=sys.stderr)
    try:
        report = audit_pdf(
            str(pdf_path),
            cfg=DEFAULT_CONFIG,
            grobid_url=args.grobid_url,
            use_relevance=not args.no_relevance,
            parser=args.parser,
        )
    except GrobidError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    print(f"[2/3] {report.n_references} refs, {len(report.flags)} flags surfaced", file=sys.stderr)

    if args.narrate:
        from .narrate import narrate_all

        narrate_all(report.flags)

    write_json(report, str(out_json))
    write_markdown(report, str(out_md))
    print(f"[3/3] wrote {out_md} and {out_json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
