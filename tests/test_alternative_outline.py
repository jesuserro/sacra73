# SPDX-License-Identifier: Apache-2.0
from dataclasses import replace
from pathlib import Path

import pytest

from sacra73 import alternative_outline as alt
from sacra73 import reference_outline as ref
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


def test_discontinuous_coverage_and_native_preview() -> None:
    book = fixture_book()
    tree = alt.resolve(fixture_proposal(), book)
    assert [[unit.locator for unit in span] for span in tree[1].passages] == [
        ["GEN.1.1-2"],
        ["GEN.1.5"],
    ]
    assert tree[0].passages == tree[1].passages
    assert alt.metrics(tree, book) == {
        "covered_units": 2,
        "witness_units": 4,
        "coverage_fraction": 0.5,
        "gaps": [{"start": "GEN.1.3", "end": "GEN.1.4", "units": 2}],
    }
    preview = ref.render(tree, name=alt.NAME)
    assert "Selección / Selection" in preview
    assert preview.count("GEN.1.1-2") == 4
    assert "GEN.1.4" not in preview


@pytest.mark.parametrize(
    ("ranges", "error"),
    [
        ((("GEN.1.1", "GEN.1.5"),), "unknown native endpoint"),
        ((("GEN.1.5", "GEN.1.3"),), "reversed range"),
        ((("GEN.1.3", "GEN.1.3"),) * 2, "duplicate range"),
        ((("GEN.1.1-2", "GEN.1.4"), ("GEN.1.4", "GEN.1.5")), "disjoint"),
        ((("GEN.1.5", "GEN.1.5"), ("GEN.1.3", "GEN.1.3")), "witness order"),
        ((), "leaf needs"),
    ],
)
def test_invalid_ranges(ranges: tuple[tuple[str, str], ...], error: str) -> None:
    proposal = fixture_proposal()
    root, leaf = proposal.sections
    with pytest.raises(ValueError, match=error):
        alt.resolve(
            replace(proposal, sections=(root, replace(leaf, ranges=ranges))),
            fixture_book(),
        )


def test_child_cannot_cross_discontinuous_parent_gap() -> None:
    proposal = fixture_proposal()
    root, parent = proposal.sections
    child = replace(
        parent,
        id=OUTLINE + ".002",
        parent=parent.id,
        ranges=(("GEN.1.1-2", "GEN.1.5"),),
    )
    with pytest.raises(ValueError, match="outside parent"):
        alt.resolve(
            replace(proposal, overlap=True, sections=(root, parent, child)),
            fixture_book(),
        )


def test_overlap_is_explicit_and_counted_once() -> None:
    proposal = fixture_proposal()
    root, leaf = proposal.sections
    sibling = replace(leaf, id=OUTLINE + ".002", ranges=(("GEN.1.4", "GEN.1.5"),))
    proposal = replace(proposal, sections=(root, leaf, sibling))
    book = fixture_book()
    with pytest.raises(ValueError, match="sections overlap"):
        alt.resolve(proposal, book)
    tree = alt.resolve(replace(proposal, overlap=True), book)
    assert alt.metrics(tree, book)["covered_units"] == 3
    assert tree[1].units[-1] == tree[2].units[-1]


def test_psalm_range_includes_title() -> None:
    book = webc.parse_book(
        "fixture.usfm",
        b"\\id PSA fixture\n\\c 1\n\\d Title.\n\\v 1 Verse.\n\\v 2 More.\n",
        "PSA",
        1,
        1,
    )
    (title,) = book.structural
    outline = "s73.alt.psa.fixture"
    section = alt.Section(
        outline, None, "Refugio", "Shelter", ranges=((title.locator, "PSA.1.2"),)
    )
    proposal = replace(fixture_proposal(), outline=outline, sections=(section,))
    assert alt.resolve(proposal, book)[0].units[0] == title
    truncated = replace(section, ranges=(("PSA.1.1", "PSA.1.2"),))
    with pytest.raises(ValueError, match="whole psalm"):
        alt.resolve(replace(proposal, sections=(truncated,)), book)


def test_pinned_pending_proposal_and_exact_review(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.json"
    payload = """
    {
      "status": "pending", "outline": "s73.alt.gen.fixture",
      "kind": "narrative", "overlap": false, "revision": 1,
      "predecessor_sha256": null, "reason": "Test", "proposer": "Proposer",
      "model": "Fixture model", "methodology": "Sample native units",
      "witness": WITNESS,
      "sections": [{"id": "s73.alt.gen.fixture", "parent": null,
        "es": "Libro", "en": "Book", "ranges": [["GEN.1.3", "GEN.1.3"]]}]
    }
    """.replace("WITNESS", ref.json_bytes(ref.WITNESS).decode())
    candidate.write_text(payload)
    proposal = alt.Proposal.read(candidate)
    alt.resolve(proposal, fixture_book())
    review = ref.Review("accepted", proposal.digest(), "Independent", "2026-12-12")
    review.accepted_date(proposal)
    with pytest.raises(PermissionError, match="exact proposal"):
        review.accepted_date(replace(proposal, overlap=True))
    with pytest.raises(PermissionError, match="independent"):
        replace(review, reviewer="proposer").accepted_date(proposal)
    candidate.write_text(payload.replace(webc.DIGEST, "wrong"))
    with pytest.raises(ValueError, match="pinned WEBC"):
        alt.Proposal.read(candidate)
    candidate.write_text(
        payload.replace('"overlap": false', '"overlap": false, "overlap": true')
    )
    with pytest.raises(ValueError, match="duplicate fields"):
        alt.Proposal.read(candidate)
