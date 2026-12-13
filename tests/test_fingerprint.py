# SPDX-License-Identifier: Apache-2.0
import sys
from dataclasses import asdict, replace
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from sacra73 import alternative_outline as alt
from sacra73 import fingerprint as fp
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


def test_observatory_opt_in_preserves_legacy_preview(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    book = fixture_book()
    proposal = fixture_proposal()

    def parse_fixture(
        _archive: Path,
    ) -> tuple[list[webc.Book], dict[str, dict[str, int | str]]]:
        return [book], {}

    def write_proposal(path: str, value: ref.Proposal) -> None:
        data: dict[str, object] = dict(
            status="pending", witness=ref.WITNESS, **asdict(value)
        )
        if isinstance(value, alt.Proposal):
            data["sections"] = [
                {
                    key: item
                    for key, item in asdict(section).items()
                    if key not in {"start", "end"}
                }
                for section in value.sections
            ]
        Path(path).write_bytes(fp.canonical(data))

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(webc, "parse", parse_fixture)
    write_proposal("alternative.json", proposal)
    args = ["fingerprint", "fixture.zip", "--alternative", "alternative.json"]
    monkeypatch.setattr(sys, "argv", args)
    fp.main()
    directory = tmp_path / ".webc"
    assert not list(directory.glob("observatory-*"))
    (preview,) = directory.glob("fingerprints-*.svg")
    legacy = preview.read_bytes()
    assert webc.digest(legacy) == (
        "12f57d6608e4eb6fe6bb31a38714379f0613d5dcf5c845bb675f203129b0617c"
    )

    root, leaf = proposal.sections
    extra = replace(leaf, id=root.id + ".002", ranges=(("GEN.1.1-2", "GEN.1.1-2"),))
    proposal = replace(proposal, overlap=True, sections=(root, leaf, extra))
    reference = ref.Proposal(
        1,
        None,
        "Fixture",
        "Proposer",
        "Model",
        "Outline the witness",
        (
            ref.Section(ref.OUTLINE, None, "Libro", "Book"),
            ref.Section(ref.OUTLINE + ".001", ref.OUTLINE, "Parte", "Part"),
            ref.Section(
                ref.OUTLINE + ".002",
                ref.OUTLINE + ".001",
                "Todo",
                "Whole",
                "GEN.1.1-2",
                "GEN.1.5",
            ),
        ),
    )
    write_proposal("alternative.json", proposal)
    write_proposal("reference.json", reference)
    monkeypatch.setattr(
        sys, "argv", [*args, "--reference", "reference.json", "--observatory", "v1"]
    )
    fp.main()
    assert preview.read_bytes() == legacy
    (svg,) = directory.glob("observatory-v1-*.svg")
    (csv,) = directory.glob("observatory-v1-*.csv")

    drawing = ET.fromstring(svg.read_bytes())
    ns = {"s": "http://www.w3.org/2000/svg"}
    assert drawing.attrib["data-display-version"] == "1"
    assert drawing.attrib["aria-labelledby"] == "heading"
    assert drawing.attrib["aria-describedby"] == "description"
    assert (
        drawing.findtext("s:title", namespaces=ns) == "Sacra73 structural observatory"
    )
    description = drawing.findtext("s:desc", namespaces=ns, default="")
    assert "overlapping sections at the same depth" in description
    titles = [node.text for node in drawing.findall(".//s:rect/s:title", ns)]
    assert "Overlap [0, 1)" in titles
    assert "Witness gap [1, 3)" in titles
    assert csv.read_text().splitlines() == [
        "outline,outline_type,witness_units,covered_units,leaf_count,"
        "leaves_per_100_witness_units,max_depth,leaf_units_min,leaf_units_q1,"
        "leaf_units_median,leaf_units_q3,leaf_units_max",
        f"{ref.OUTLINE},reference,4,4,1,25.000000,2,4,4.000000,4.000000,4.000000,4",
        f"{OUTLINE},alternative,4,2,2,50.000000,1,1,1.250000,1.500000,1.750000,2",
    ]
    first = {
        path.name: path.read_bytes() for path in directory.iterdir() if path.is_file()
    }
    fp.main()
    assert {
        path.name: path.read_bytes() for path in directory.iterdir() if path.is_file()
    } == first
