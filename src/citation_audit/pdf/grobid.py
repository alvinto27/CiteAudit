"""GROBID client + TEI parser — the standard for scientific-PDF reference extraction.

Run the service first (Docker):
    docker run --rm -p 8070:8070 lfoppiano/grobid:0.8.0

Output: the citing paper's title/authors/affiliations, its reference list, and
the in-text citation contexts mapped to each reference. Citation-context
extraction for *hard* PDFs may later fall back to an LLM (CLAUDE.md §boundary),
but GROBID is the deterministic default.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import requests

from ..config import GROBID_URL, USER_AGENT
from ..models import CitationMention, Reference

_TEI = "{http://www.tei-c.org/ns/1.0}"
_XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


class GrobidError(RuntimeError):
    pass


@dataclass
class ParsedPaper:
    title: Optional[str]
    authors: List[str] = field(default_factory=list)
    affiliations: List[str] = field(default_factory=list)
    references: List[Reference] = field(default_factory=list)
    mentions: List[CitationMention] = field(default_factory=list)


# --- service call ----------------------------------------------------------
def process_pdf(pdf_path: str, grobid_url: str = GROBID_URL) -> bytes:
    """POST the PDF to GROBID, return raw TEI XML bytes."""
    url = f"{grobid_url}/api/processFulltextDocument"
    try:
        with open(pdf_path, "rb") as fh:
            resp = requests.post(
                url,
                files={"input": fh},
                data={"segmentSentences": "1", "consolidateCitations": "1"},
                headers={"User-Agent": USER_AGENT},
                timeout=300,
            )
        resp.raise_for_status()
    except requests.RequestException as e:
        raise GrobidError(
            f"GROBID request failed ({e}). Is the service running at {grobid_url}? "
            "Start it with: docker run --rm -p 8070:8070 lfoppiano/grobid:0.8.0"
        ) from e
    return resp.content


# --- TEI parsing -----------------------------------------------------------
def _text(el: Optional[ET.Element]) -> str:
    return "".join(el.itertext()).strip() if el is not None else ""


def _person_name(el: ET.Element) -> str:
    parts = [
        _text(el.find(f"{_TEI}persName/{_TEI}forename")) or _text(el.find(f".//{_TEI}forename")),
        _text(el.find(f"{_TEI}persName/{_TEI}surname")) or _text(el.find(f".//{_TEI}surname")),
    ]
    return " ".join(p for p in parts if p).strip()


def _parse_biblstruct(bs: ET.Element, index: int) -> Reference:
    title = _text(bs.find(f".//{_TEI}title[@level='a']")) or _text(bs.find(f".//{_TEI}title"))
    authors = [_person_name(a) for a in bs.findall(f".//{_TEI}author")]
    authors = [a for a in authors if a]
    venue = _text(bs.find(f".//{_TEI}title[@level='j']")) or _text(
        bs.find(f".//{_TEI}title[@level='m']")
    )
    year = None
    date = bs.find(f".//{_TEI}date[@when]")
    if date is not None and date.get("when", "")[:4].isdigit():
        year = int(date.get("when")[:4])
    doi = None
    arxiv_id = None
    for idno in bs.findall(f".//{_TEI}idno"):
        kind = (idno.get("type") or "").lower()
        if kind == "doi":
            doi = _text(idno)
        elif kind == "arxiv":
            arxiv_id = _text(idno)
    return Reference(
        raw=_text(bs),
        index=index,
        title=title or None,
        authors=authors,
        year=year,
        venue=venue or None,
        doi=doi,
        arxiv_id=arxiv_id,
    )


def _extract_mentions(
    root: ET.Element, parent: Dict[ET.Element, ET.Element]
) -> List[CitationMention]:
    """Every in-text citation instance, in document order.

    Each <ref type="bibr" target="#bN"> becomes one mention carrying its citing
    sentence (nearest ancestor <s>, else <p>). ref_index is filled later once the
    reference list is parsed.
    """
    mentions: List[CitationMention] = []
    for ref in root.iter(f"{_TEI}ref"):
        if ref.get("type") != "bibr":
            continue
        target = (ref.get("target") or "").lstrip("#")
        if not target:
            continue
        anc = parent.get(ref)
        while anc is not None and anc.tag not in (f"{_TEI}s", f"{_TEI}p"):
            anc = parent.get(anc)
        sentence = _text(anc) if anc is not None else _text(ref)
        if sentence:
            mentions.append(CitationMention(target=target, sentence=sentence))
    return mentions


def parse_tei(tei: bytes) -> ParsedPaper:
    root = ET.fromstring(tei)
    parent = {child: p for p in root.iter() for child in p}

    title = _text(root.find(f".//{_TEI}titleStmt/{_TEI}title"))
    # Citing-paper authors live under sourceDesc/biblStruct/analytic.
    header_bs = root.find(f".//{_TEI}sourceDesc/{_TEI}biblStruct")
    authors, affiliations = [], []
    if header_bs is not None:
        for a in header_bs.findall(f".//{_TEI}author"):
            name = _person_name(a)
            if name:
                authors.append(name)
            for org in a.findall(f".//{_TEI}affiliation//{_TEI}orgName"):
                if _text(org):
                    affiliations.append(_text(org))

    mentions = _extract_mentions(root, parent)

    references: List[Reference] = []
    id_to_index: Dict[str, int] = {}
    list_bibl = root.find(f".//{_TEI}back//{_TEI}listBibl")
    if list_bibl is not None:
        for i, bs in enumerate(list_bibl.findall(f"{_TEI}biblStruct")):
            ref = _parse_biblstruct(bs, i)
            ref.tei_id = bs.get(_XML_ID)
            if ref.tei_id:
                id_to_index[ref.tei_id] = i
            references.append(ref)

    # Link mentions to reference indices and back-fill per-reference contexts.
    for m in mentions:
        m.ref_index = id_to_index.get(m.target)
        if m.ref_index is not None:
            references[m.ref_index].contexts.append(m.sentence)

    return ParsedPaper(
        title=title or None,
        authors=[a for a in dict.fromkeys(authors)],
        affiliations=[a for a in dict.fromkeys(affiliations)],
        references=references,
        mentions=mentions,
    )


def parse_pdf(pdf_path: str, grobid_url: str = GROBID_URL) -> ParsedPaper:
    return parse_tei(process_pdf(pdf_path, grobid_url))
