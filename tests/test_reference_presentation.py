# SPDX-License-Identifier: Apache-2.0
import hashlib
import json
from pathlib import Path

import pytest

from sacra73 import reference_presentation as pres

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path("/home/jesus/.local/share/sacra73/director-v06/v0617-review/build1")
PINNED_SOURCE_SHA256 = {
    "reference-outline.json": (
        "1ff2dcb38bb730cbf7cbbcb22eb65f926c10380058eb7c30ea3a5623c616e089"
    ),
    "reference-outline.md": (
        "4b981c7c99bb43e0421a26060b7a748ee24700491e6347fbb8b5990bb1ee2217"
    ),
}
EXPECTED_ORDER = tuple(
    f"s73.ref.{book.lower()}" for book in pres.presentation_book_ids()
)
SECTION_COUNT = 3401


@pytest.fixture
def source_dir() -> Path:
    if not (SOURCE / "reference-outline.md").is_file():
        pytest.skip("private v0.6.17 presentation source inputs")
    return SOURCE


def test_presentation_order_moves_maccabees_after_esther() -> None:
    books = pres.presentation_book_ids()
    assert books[0] == "GEN"
    assert books[-1] == "REV"
    assert books[18:22] == ("EST", "1MA", "2MA", "JOB")
    nt = books.index("MAT")
    assert books[nt - 1] == "MAL"
    assert books[45:51] == ("MAL", "MAT", "MRK", "LUK", "JHN", "ACT")
    assert len(books) == len(set(books)) == 73


def test_presentation_outline_order_matches_book_ids() -> None:
    assert pres.presentation_outline_order() == EXPECTED_ORDER


def test_reorder_preserves_book_blocks_and_applies_canonical_order(
    tmp_path: Path, source_dir: Path
) -> None:
    scope = json.loads((ROOT / "releases/v0.6.17-structure-approval.json").read_bytes())
    for name, digest in PINNED_SOURCE_SHA256.items():
        payload = (source_dir / name).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == digest
        assert digest == scope["sha256"][name]

    out = tmp_path / "build"
    pres.reorder_directory(source_dir, out)
    md_source = pres.split_markdown_blocks(
        (source_dir / pres.BOOK_ARTIFACTS[0]).read_bytes()
    )
    md_output = pres.split_markdown_blocks((out / pres.BOOK_ARTIFACTS[0]).read_bytes())
    json_source, source_rows = pres.load_json_blocks(
        source_dir / pres.BOOK_ARTIFACTS[1]
    )
    json_output, output_rows = pres.load_json_blocks(out / pres.BOOK_ARTIFACTS[1])

    assert md_source == md_output
    assert json_source == json_output
    assert set(md_output) == set(json_output) == set(EXPECTED_ORDER)
    assert list(md_output) == list(json_output) == list(EXPECTED_ORDER)
    assert source_rows == output_rows == SECTION_COUNT
    assert (out / pres.BOOK_ARTIFACTS[0]).read_bytes() != (
        source_dir / pres.BOOK_ARTIFACTS[0]
    ).read_bytes()


def test_reorder_rejects_in_place_source(source_dir: Path) -> None:
    with pytest.raises(ValueError, match="must differ"):
        pres.reorder_directory(source_dir, source_dir)


def test_incomplete_json_writes_no_outputs(tmp_path: Path, source_dir: Path) -> None:
    broken = tmp_path / "broken-source"
    broken.mkdir()
    for name in pres.BOOK_ARTIFACTS:
        (broken / name).write_bytes((source_dir / name).read_bytes())
    rows = json.loads((broken / pres.BOOK_ARTIFACTS[1]).read_bytes())
    (broken / pres.BOOK_ARTIFACTS[1]).write_bytes(
        json.dumps(rows[:10], ensure_ascii=False, indent=2).encode() + b"\n"
    )
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="73 book roots"):
        pres.reorder_directory(broken, out)
    assert not out.exists()
    for name in pres.BOOK_ARTIFACTS:
        assert not (out / name).exists()


def test_reorder_is_deterministic(tmp_path: Path, source_dir: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    pres.reorder_directory(source_dir, first)
    pres.reorder_directory(source_dir, second)
    for name in pres.BOOK_ARTIFACTS:
        assert (first / name).read_bytes() == (second / name).read_bytes()


