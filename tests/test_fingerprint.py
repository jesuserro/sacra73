# SPDX-License-Identifier: Apache-2.0
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from sacra73 import alternative_outline as alt
from sacra73 import fingerprint as fp
from sacra73 import webc

OUTLINE = "s73.alt.gen.fixture"


def fixture_book() -> webc.Book:
    return webc.parse_book(
        "fixture.usfm",
        b"\\id GEN fixture\n\\c 1\n\\v 1-2 First.\n\\v 3\n\\v 4 Gap.\n\\v 5 Last.\n",
        "GEN",
        1,
        1,
    )


def fixture_proposal() -> alt.Proposal:
    return alt.Proposal(
        revision=1,
        predecessor_sha256=None,
        reason="Test candidate",
        proposer="Proposer",
        model="Fixture model",
        methodology="Select separated units",
        outline=OUTLINE,
        kind="narrative",
        overlap=False,
        sections=(
            alt.Section(OUTLINE, None, "Libro", "Book"),
            alt.Section(
                OUTLINE + ".001",
                OUTLINE,
                "Selección",
                "Selection",
                ranges=(("GEN.1.1-2", "GEN.1.1-2"), ("GEN.1.5", "GEN.1.5")),
            ),
        ),
    )


def test_disjoint_and_overlapping_sections() -> None:
    proposal = fixture_proposal()
    root, leaf = proposal.sections
    extra = replace(
        leaf,
        id=root.id + ".002",
        ranges=(("GEN.1.1-2", "GEN.1.3"),),
    )
    result = fp.measure(
        replace(proposal, overlap=True, sections=(root, leaf, extra)), fixture_book()
    )
    assert result.witness_units == 4
    assert result.covered_units == 3
    assert result.coverage_fraction == "0.750000"
    assert result.gaps == [(2, 3)]
    assert result.leaf_count == 2
    assert result.branching == {2: 1}
    assert result.sections_per_100_units == "50.000000"
    assert result.by_chapter == [
        dict(
            chapter="1", witness_units=4, sections=2, sections_per_100_units="50.000000"
        )
    ]
    assert result.by_depth[1]["lengths"] == dict(
        min=2, q1="2.000000", median="2.000000", q3="2.000000", max=2
    )
    assert result.sections[1].relative_length == "0.666667"
    assert result.sections[1].boundaries == [
        ("0.000000", "0.250000"),
        ("0.750000", "1.000000"),
    ]


def test_record_identity_and_exact_reruns(tmp_path: Path) -> None:
    proposal = fixture_proposal()
    book = fixture_book()
    original = fp.record(tmp_path, proposal, book)
    first = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    assert len(first) == 2
    assert fp.record(tmp_path, proposal, book) == original
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == first
    root, leaf = proposal.sections
    title_revision = replace(
        proposal,
        revision=2,
        predecessor_sha256=proposal.digest(),
        sections=(root, replace(leaf, es="Otro título", en="A different title")),
    )
    assert fp.record(tmp_path, title_revision, book) == original
    assert len(list(tmp_path.iterdir())) == 3
    assert (
        fp.record(tmp_path, proposal, book, replace(fp.ALGORITHM, version=2))
        == original
    )
    assert len(list(tmp_path.iterdir())) == 5
    assert fp.render([original]) == fp.render([fp.measure(title_revision, book)])
    assert b"Selection" not in fp.render([original])

    (result,) = (name for name in first if not name.startswith("s73."))
    path = tmp_path / result
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="stored record mismatch"):
        fp.record(tmp_path, proposal, book)

    (tmp_path / "s73.fp.structure-v1.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="stored record mismatch"):
        fp.record(tmp_path, title_revision, book)


def test_round_half_even_and_interpolated_quartiles() -> None:
    assert fp.fixed(Fraction(1, 2_000_000)) == "0.000000"
    assert fp.fixed(Fraction(3, 2_000_000)) == "0.000002"
    assert fp.fixed(Fraction(2, 3)) == "0.666667"
    assert fp.distribution([9, 2]) == dict(
        min=2, q1="3.750000", median="5.500000", q3="7.250000", max=9
    )
