"""No-Docker fallback PDF parser (pdfminer.six).

Lower fidelity than GROBID: extracts the reference *list* heuristically from the
raw text so the existence/structural layers can run without a GROBID service.
For publication-grade runs use GROBID. Citing-paper authors/affiliations are
filled best-effort via OpenAlex from the parsed title.
"""
from __future__ import annotations

import re
from typing import List, Optional

from ..models import Reference
from .grobid import ParsedPaper

# A reference entry begins with a bracketed number: "[12] ...".
_ENTRY = re.compile(r"\[(\d{1,3})\]\s")
# Tolerate Markdown heading markers ("## References") from the Docling parser.
_HEADING = re.compile(r"\n#{0,6}\s*(references|bibliography)\s*\n", re.IGNORECASE)
# IEEE-style quoted titles (smart or straight quotes).
_QUOTED = re.compile(r"[“\"‘]([^”\"’]{8,})[”\"’]")
# An Elsevier-style author token: initials then surname, e.g. "X. Zhao", "C.S. Chan".
_AUTHOR = re.compile(r"^(?:[A-Z]\.[ -]?){1,4}\s*[A-Z][A-Za-z'’\-]+$")
_ARXIV = re.compile(r"arxiv\s*:?\s*([0-9]{4}\.[0-9]{4,5})", re.IGNORECASE)
_DOI = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+")
_YEAR = re.compile(r"\b(19|20)\d{2}\b")


def _extract_text(path: str) -> str:
    from pdfminer.high_level import extract_text

    return extract_text(path)


def _references_block(text: str) -> Optional[str]:
    """Return text from the last References/Bibliography heading onward."""
    matches = list(_HEADING.finditer(text))
    if not matches:
        return None
    return text[matches[-1].end():]


def _split_entries(block: str) -> List[str]:
    """Split a references block into individual '[n] ...' entries."""
    marks = list(_ENTRY.finditer(block))
    if not marks:
        return []
    entries = []
    for i, m in enumerate(marks):
        start = m.start()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(block)
        chunk = block[start:end]
        # Collapse layout line-breaks into single spaces.
        chunk = re.sub(r"\s+", " ", chunk).strip()
        # Re-join words split by hyphenation at a line wrap ("compensa- tion"),
        # but leave true compound hyphens ("few-shot", no following space) alone.
        chunk = re.sub(r"(\w)-\s+(\w)", r"\1\2", chunk)
        entries.append(chunk)
    return entries


# --- author-year (APA / AAAI / ACL) style: no [n] numbering -----------------
# A new entry begins with "Surname, F." at the start of a line.
_AY_START = re.compile(r"^[A-Z][A-Za-z'’\-]+,\s+[A-Z]\.")
_AY_YEAR = re.compile(r"\b(?:19|20)\d{2}[a-z]?\b")
# Title is the sentence right after the year token: "... 2023. <Title>. <Venue>."
_AY_AFTER_YEAR = re.compile(r"\b(?:19|20)\d{2}[a-z]?\.\s+(.+)")


def _clean(chunk: str) -> str:
    """Collapse layout line-breaks; rejoin words hyphenated across a line wrap."""
    chunk = re.sub(r"\s+", " ", chunk).strip()
    return re.sub(r"(\w)-\s+(\w)", r"\1\2", chunk)


def _split_authoryear(block: str) -> List[str]:
    """Split an unnumbered author-year reference block into entries.

    A line starting with 'Surname, F.' opens a new entry only once the current
    buffer already contains a year — so wrapped co-author lines (which also start
    'Surname, F.') don't trigger a false split before the year appears.
    """
    entries: List[str] = []
    buf: List[str] = []
    for line in block.splitlines():
        s = line.strip()
        if not s:
            continue
        if _AY_START.match(s) and buf and _AY_YEAR.search(" ".join(buf)):
            entries.append(_clean(" ".join(buf)))
            buf = [s]
        else:
            buf.append(s)
    if buf and _AY_YEAR.search(" ".join(buf)):
        entries.append(_clean(" ".join(buf)))
    return entries


def _parse_entry_ay(raw: str, index: int) -> Reference:
    title = None
    m = _AY_AFTER_YEAR.search(raw)
    if m:
        title = re.split(r"\.\s", m.group(1), 1)[0].strip().rstrip(".")
        if len(title) < 8:
            title = None
    doi = _DOI.search(raw)
    arxiv = _ARXIV.search(raw)
    year = _YEAR.search(raw)
    return Reference(
        raw=raw,
        index=index,
        title=title,
        year=int(year.group(0)) if year else None,
        doi=doi.group(0).rstrip(".,;") if doi else None,
        arxiv_id=arxiv.group(1) if arxiv else None,
    )


def _elsevier_conf_title(body: str) -> Optional[str]:
    """For unquoted Elsevier conference refs ('Authors, Title, in: Proc ...'),
    return the title between the author list and ', in:'."""
    m = re.search(r",\s*in:\s", body)
    if not m:
        return None
    parts = [p.strip() for p in body[: m.start()].split(", ")]
    i = 0
    while i < len(parts) and _AUTHOR.match(parts[i]):
        i += 1
    title = ", ".join(parts[i:]).strip()
    return title if len(title) >= 8 else None


def _parse_entry(raw: str, index: int) -> Reference:
    body = _ENTRY.sub("", raw, count=1).strip()  # drop leading "[n] "
    title = None
    q = _QUOTED.search(raw)
    if q:
        title = q.group(1).strip().rstrip(",.")
    if title is None:
        title = _elsevier_conf_title(body)
    doi = None
    md = _DOI.search(raw)
    if md:
        doi = md.group(0).rstrip(".,;")
    arxiv_id = None
    ma = _ARXIV.search(raw)
    if ma:
        arxiv_id = ma.group(1)
    year = None
    my = _YEAR.findall(raw)
    if my:
        year = int(_YEAR.search(raw).group(0))
    return Reference(
        raw=body,
        index=index,
        title=title,
        year=year,
        doi=doi,
        arxiv_id=arxiv_id,
    )


def _guess_paper_title(text: str) -> Optional[str]:
    """Heuristic: longest line among the first non-empty lines before 'Abstract'."""
    head = text[:3000]
    cut = re.split(r"\babstract\b", head, flags=re.IGNORECASE)[0] or head
    lines = [ln.strip() for ln in cut.splitlines() if len(ln.strip()) > 12]
    if not lines:
        return None
    # Skip obvious journal/header lines; pick the longest of the first several.
    candidates = lines[:12]
    return max(candidates, key=len)


def references_from_text(text: str) -> List[Reference]:
    """Split + parse a reference list out of already-extracted plain text.

    Shared by the pdfminer fallback and the Docling parser — both feed clean text
    here. Auto-detects numbered ([n]) vs author-year style.
    """
    block = _references_block(text)
    if not block:
        return []
    if _ENTRY.search(block):
        # Numbered style: "[1] ... [2] ..." (IEEE / Elsevier).
        return [_parse_entry(e, i) for i, e in enumerate(_split_entries(block))]
    # Unnumbered author-year style (APA / AAAI / ACL).
    return [_parse_entry_ay(e, i) for i, e in enumerate(_split_authoryear(block))]


def parse_pdf(path: str) -> ParsedPaper:
    text = _extract_text(path)
    return ParsedPaper(
        title=_guess_paper_title(text),
        authors=[],
        affiliations=[],
        references=references_from_text(text),
    )
