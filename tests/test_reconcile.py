"""TEI mention extraction + reconciliation, tested against synthetic GROBID TEI.

No GROBID service needed — we feed parse_tei a hand-written TEI document shaped
like GROBID's output (header, body <ref> mentions, back/listBibl entries).
"""
from __future__ import annotations

from citation_audit.detect.reconcile import reconcile
from citation_audit.pdf.grobid import parse_tei

TEI = b"""<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader><fileDesc>
    <titleStmt><title>A Citing Paper</title></titleStmt>
    <sourceDesc><biblStruct><analytic>
      <author><persName><forename>Jane</forename><surname>Doe</surname></persName>
        <affiliation><orgName>MIT</orgName></affiliation></author>
    </analytic></biblStruct></sourceDesc>
  </fileDesc></teiHeader>
  <text><body><p>
    <s>We build on prior work <ref type="bibr" target="#b0">[1]</ref> for X.</s>
    <s>An unrelated method <ref type="bibr" target="#b1">[2]</ref> is noted.</s>
    <s>We again use the first idea <ref type="bibr" target="#b0">[1]</ref>.</s>
    <s>This marker points nowhere <ref type="bibr" target="#b9">[10]</ref>.</s>
  </p></body>
  <back><div><listBibl>
    <biblStruct xml:id="b0"><analytic><title level="a">First Cited Paper</title>
      <author><persName><surname>Smith</surname></persName></author></analytic>
      <monogr><title level="j">Journal A</title>
        <imprint><date when="2019"/></imprint></monogr></biblStruct>
    <biblStruct xml:id="b1"><analytic><title level="a">Second Cited Paper</title></analytic>
      <monogr><imprint><date when="2020"/></imprint></monogr></biblStruct>
    <biblStruct xml:id="b2"><analytic><title level="a">Never Cited Paper</title></analytic>
      <monogr><imprint><date when="2021"/></imprint></monogr></biblStruct>
  </listBibl></div></back>
  </text>
</TEI>"""


def test_header_and_references_parsed():
    p = parse_tei(TEI)
    assert p.title == "A Citing Paper"
    assert p.authors == ["Jane Doe"]
    assert "MIT" in p.affiliations
    assert len(p.references) == 3
    assert p.references[0].title == "First Cited Paper"
    assert p.references[0].tei_id == "b0"
    assert p.references[0].year == 2019


def test_mentions_linked_to_references():
    p = parse_tei(TEI)
    # 4 in-text markers total (b0 twice, b1, b9).
    assert len(p.mentions) == 4
    by_target = [m.target for m in p.mentions]
    assert by_target == ["b0", "b1", "b0", "b9"]
    # b0/b1 resolve to indices; b9 is dangling.
    idx = {m.target: m.ref_index for m in p.mentions}
    assert idx["b0"] == 0 and idx["b1"] == 1 and idx["b9"] is None
    # Per-reference contexts back-filled from mentions.
    assert len(p.references[0].contexts) == 2
    assert "prior work" in p.references[0].contexts[0]


def test_reconciliation():
    p = parse_tei(TEI)
    rec = reconcile(p.references, p.mentions)
    assert rec.n_mentions == 4
    assert rec.mention_counts == {0: 2, 1: 1}
    assert rec.uncited_ref_indices == [2]      # "Never Cited Paper"
    assert rec.dangling_targets == ["b9"]
