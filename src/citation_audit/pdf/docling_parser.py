"""Docling-based PDF parser — extractive, layout/reading-order aware, no Docker.

Docling's ML labels/orders the PDF's *actual* embedded text; it never invents
characters (no generative model), so it satisfies the zero-hallucination rule
while correctly handling two-column layouts that defeat plain pdfminer.

It yields clean reading-order text; we reuse the shared reference splitter/parser
(`fallback.references_from_text`) on that text. OCR is disabled so extraction is
guaranteed verbatim from the text layer (OCR only matters for scanned pages).
"""
from __future__ import annotations

from .grobid import ParsedPaper
from .fallback import references_from_text, _guess_paper_title

_converter = None


def _get_converter():
    """Build a cached DocumentConverter with OCR off (verbatim text layer)."""
    global _converter
    if _converter is not None:
        return _converter
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions

    opts = PdfPipelineOptions()
    opts.do_ocr = False  # use the embedded text layer only — never OCR-guess
    _converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
    )
    return _converter


def to_markdown(path: str) -> str:
    """PDF → clean reading-order Markdown."""
    return _get_converter().convert(path).document.export_to_markdown()


def parse_pdf(path: str) -> ParsedPaper:
    text = to_markdown(path)
    return ParsedPaper(
        title=_guess_paper_title(text),
        authors=[],
        affiliations=[],
        references=references_from_text(text),
    )
