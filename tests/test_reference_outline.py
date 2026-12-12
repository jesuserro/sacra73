# SPDX-License-Identifier: Apache-2.0
from dataclasses import replace
from pathlib import Path

import pytest

from sacra73 import reference_outline as ref
from sacra73 import webc


@pytest.fixture
def witness() -> webc.Book:
    numbered = webc.parse_book(
        "fixture.usfm",
        b"\\id GEN fixture\n\\c 1\n\\v 1-2 WITNESS TEXT.\n\\v 3\n\\c 2\n\\v 1 More.\n",
        "GEN",
        1,
        1,
    )
    heading = webc.StructuralUnit(
        "GEN.1.fixture", "GEN", "GEN", "1", "heading", "d", 0, 1, "PRIVATE TITLE"
    )
    return replace(numbered, structural=(heading,))


@pytest.fixture
def proposal() -> ref.Proposal:
    return ref.Proposal(
        1,
        None,
        "Pilot",
        "Proposer",
        "Fixture model",
        "Group the episodes",
        (
            ref.Section(ref.OUTLINE, None, "Libro", "Book"),
            ref.Section("s73.ref.gen.001", ref.OUTLINE, "Parte", "Part"),
            ref.Section(
                "s73.ref.gen.002",
                "s73.ref.gen.001",
                "Inicio",
                "Opening",
                "GEN.1.fixture",
                "GEN.1.3",
            ),
            ref.Section("s73.ref.gen.003", "s73.ref.gen.001", "Grupo", "Group"),
            ref.Section(
                "s73.ref.gen.004",
                "s73.ref.gen.003",
                "Cierre",
                "Closing",
                "GEN.2.1",
                "GEN.2.1",
            ),
        ),
    )


def test_whole_units_in_source_order(
    witness: webc.Book, proposal: ref.Proposal
) -> None:
    tree = ref.resolve(proposal, witness)
    assert [unit.locator for unit in tree[2].units] == [
        "GEN.1.fixture",
        "GEN.1.1-2",
        "GEN.1.3",
    ]
    assert tree[2].units[-1].wording == ""
    assert tree[0].units == tree[1].units == tree[2].units + tree[4].units
    assert ref.metrics(tree) == {
        "leaves": 2,
        "units": 4,
        "depth_distribution": {0: 1, 1: 1, 2: 2, 3: 1},
        "parent_coverage": {ref.OUTLINE: 4, "s73.ref.gen.001": 4, "s73.ref.gen.003": 1},
        "units_per_leaf": {"min": 1, "median": 2, "max": 3},
    }
    assert "Inicio / Opening" in ref.render(tree)


def test_render_preserves_prose_punctuation_and_escapes_markup(
    witness: webc.Book, proposal: ref.Proposal
) -> None:
    opening = replace(
        proposal.sections[2],
        es="1. Regreso, paso a paso [Betel] y *duelo*",
        en="Return, a step-by-step journey",
    )
    sections = (*proposal.sections[:2], opening, *proposal.sections[3:])
    tree = ref.resolve(replace(proposal, sections=sections), witness)
    preview = ref.render(tree)
    assert r"1\. Regreso, paso a paso \[Betel\] y \*duelo\*" in preview
    assert " / Return, a step-by-step journey" in preview


@pytest.mark.parametrize(
    ("updates", "message"),
    [
        ({"start": "GEN.1.1-2"}, "gap or overlap"),
        ({"end": "GEN.1.2"}, "gap or overlap"),
        ({"end": "GEN.2.1"}, "cross-chapter"),
        ({"parent": "s73.ref.gen.004"}, "preorder"),
        ({"en": " "}, "two single-line titles"),
    ],
)
def test_reject_invalid_sections(
    witness: webc.Book, proposal: ref.Proposal, updates: dict[str, str], message: str
) -> None:
    sections = list(proposal.sections)
    sections[2] = replace(sections[2], **updates)
    with pytest.raises(ValueError, match=message):
        ref.resolve(replace(proposal, sections=tuple(sections)), witness)


def test_separate_review_and_rights_gates(
    tmp_path: Path, witness: webc.Book, proposal: ref.Proposal
) -> None:
    review = ref.Review("accepted", proposal.digest(), "Independent", "2026-12-12")
    out = tmp_path / "bundle"
    approval: dict[str, object] = {
        "status": "approved",
        "outline": ref.OUTLINE,
        "content_sha256": proposal.digest(),
        "witness_sha256": webc.DIGEST,
        "formats": ["json", "markdown"],
        "fields": ["ids", "hierarchy", "editorial-titles", "native-locators"],
        "use": "public-distribution",
        "editorial_license": "CC-BY-4.0",
        "factual_license": "CC0-1.0",
        "approved_by": "Test authority",
        "decision": "Test-only evidence",
    }
    for bad in ({}, dict(approval, formats=["json"]), dict(approval, status="pending")):
        with pytest.raises(PermissionError, match="HOLD"):
            ref.stage(out, proposal, witness, review, bad)
        assert not out.exists()
    with pytest.raises(PermissionError, match="independent"):
        ref.stage(
            out, proposal, witness, replace(review, reviewer=" proposer "), approval
        )
    with pytest.raises(PermissionError, match="independent"):
        ref.stage(out, replace(proposal, reason="Different"), witness, review, approval)
    ref.stage(out, proposal, witness, review, approval)
    checksums = (out / "SHA256SUMS").read_text().splitlines()
    assert len(checksums) == 4
    for line in checksums:
        expected, name = line.split("  ")
        data = (out / name).read_bytes()
        assert webc.digest(data) == expected
        assert b"WITNESS TEXT" not in data and b"PRIVATE TITLE" not in data
    assert b'"es": "Inicio"' in (out / "outline.json").read_bytes()


def test_psalm_title_cannot_be_assigned_to_previous_leaf(
    proposal: ref.Proposal,
) -> None:
    book = webc.parse_book(
        "fixture.usfm",
        b"\\id PSA fixture\n\\c 1\n\\v 1 Verse.\n\\c 2\n\\d Heading.\n\\v 1 Next.\n",
        "PSA",
        1,
        1,
    )
    (title,) = book.structural
    outline = "s73.ref.psa"
    part = outline + ".001"
    sections = (
        ref.Section(outline, None, "Salmos", "Psalms"),
        ref.Section(part, outline, "Parte", "Part"),
        ref.Section(outline + ".002", part, "Uno", "One", "PSA.1.1", "PSA.1.1"),
        ref.Section(outline + ".003", part, "Dos", "Two", title.locator, "PSA.2.1"),
    )
    psalms = replace(proposal, outline=outline, sections=sections)
    assert ref.resolve(psalms, book)[-1].units[0] == title
    misplaced = (
        *sections[:2],
        replace(sections[2], end=title.locator, boundary_note="Test wrong assignment"),
        replace(sections[3], start="PSA.2.1"),
    )
    with pytest.raises(ValueError, match="whole psalm"):
        ref.resolve(replace(psalms, sections=misplaced), book)
