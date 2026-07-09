"""Offline unit tests for the deterministic core (no network, no GROBID, no model)."""
from __future__ import annotations

from citation_audit.config import DEFAULT_CONFIG
from citation_audit.detect import existence, gate, structural
from citation_audit.models import Category, Reference, Resolution
from citation_audit.resolve.base import Candidate
from citation_audit.textutil import title_similarity


def _ref(**kw) -> Reference:
    base = dict(raw="raw", index=0, title="A Study of Things")
    base.update(kw)
    return Reference(**base)


def test_existence_flags_when_not_found():
    res = Resolution(found=False, match_score=0.2, searched=["dblp", "openalex"])
    flag = existence.check(_ref(), res)
    assert flag is not None
    assert flag.category == Category.EXISTENCE
    assert flag.severity > 0.5  # weak near-match → high severity


def test_existence_silent_when_found():
    res = Resolution(found=True, match_score=0.95, searched=["dblp"])
    assert existence.check(_ref(), res) is None


def test_existence_respects_cross_disciplinary_escape_hatch():
    res = Resolution(found=False, match_score=0.4, searched=["dblp"], out_of_corpus_field=True)
    assert existence.check(_ref(), res) is None


def test_structural_finds_shared_author_and_affiliation():
    cand = Candidate(
        source="openalex", matched_id="W1", title="t",
        authors=["Jane Q. Smith"], affiliations=["MIT"],
    )
    ties = structural.find_ties(["Jane Q Smith", "Bob Roe"], ["MIT"], cand)
    kinds = {t.kind for t in ties}
    assert "coauthor" in kinds and "same_affiliation" in kinds


def test_relevance_gate_requires_both_arms():
    res = Resolution(found=True, match_score=0.95, searched=["dblp"])
    ties = structural.find_ties(["A"], [], Candidate("openalex", "W1", "t", authors=["A"]))
    # distant + tie → flag
    assert gate.relevance_gate(_ref(), res, None, 0.8, ties) is not None
    # distant, no tie → no flag
    assert gate.relevance_gate(_ref(), res, None, 0.8, []) is None
    # close, with tie → no flag
    assert gate.relevance_gate(_ref(), res, None, 0.1, ties) is None
    # no distance signal → no flag
    assert gate.relevance_gate(_ref(), res, None, None, ties) is None


def test_rank_orders_existence_first_then_severity():
    res = Resolution(found=False, match_score=0.1, searched=["dblp"])
    ex = existence.check(_ref(), res)
    rel_ties = structural.find_ties(["A"], [], Candidate("openalex", "W1", "t", authors=["A"]))
    rel = gate.relevance_gate(_ref(index=1), Resolution(found=True), None, 0.9, rel_ties)
    ranked = gate.rank([rel, ex])
    assert ranked[0].category == Category.EXISTENCE


def test_title_similarity():
    assert title_similarity("Attention Is All You Need", "attention is all you need!") > 0.95
    assert title_similarity("Foo", "Completely Different") < 0.5
