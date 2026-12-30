# SPDX-License-Identifier: Apache-2.0
"""Torres Amat SQL loaders on invented fixtures. No published wording."""

import gzip
from pathlib import Path
from typing import Any

import pytest

from sacra73 import torres_index_load, torres_load
from sacra73.torres_public import CANONICAL_ALIASES, SCHEMA

BOOKS = (Path(__file__).resolve().parents[1] / "src/sacra73/books.tsv").read_text()
CODES = [line.split("\t")[0] for line in BOOKS.splitlines()]
NATIVE = [
    {v: k for k, v in CANONICAL_ALIASES.items()}.get(code, code) for code in CODES
]


def corpus_fixture() -> dict[str, Any]:
    books: list[dict[str, Any]] = []
    for code, native in zip(CODES, NATIVE, strict=True):
        books.append(
            {
                "code": code,
                "native": native,
                "title": f"[INVENTED] {native}",
                "chapters": [
                    {"label": "1", "verses": [["1", f"[INVENTED] {native} 1:1"]]}
                ],
            }
        )
    return {
        "schema": SCHEMA,
        "edition": {
            "id": "es-torres-amat-1884",
            "version": "1.0.0",
            "language": "es",
            "licence": "CC0-1.0",
        },
        "source": {"sha256": torres_load.SOURCE_SHA256},
        "books": books,
    }


def index_fixture() -> dict[str, Any]:
    books: list[dict[str, Any]] = []
    for code, native in zip(CODES, NATIVE, strict=True):
        books.append(
            {
                "code": code,
                "native": native,
                "volume": "I",
                "printed_title": [f"[INVENTED TITLE] {native}"],
                "paratexts": [],
                "chapters": [
                    {
                        "locator": f"{native}.1",
                        "heading": None if native == "PHM" else f"[INVENTED] {native}",
                        "argument": None if native == "SNG" else "[INVENTED ARG]",
                        "first": f"{native}.1.1",
                        "last": f"{native}.1.1",
                        "parts": [],
                    }
                ],
            }
        )
    return {
        "schema": "s73.torres.native-index/2",
        "edition": "es-torres-amat-1884",
        "books": books,
        "general_paratexts": [
            {
                "id": "general_prophets",
                "before": "ISA",
                "heading": ["[INVENTED]"],
                "paragraphs": ["[INVENTED]"],
            }
        ],
    }


EXPECTED_CORPUS = {"books": 73, "chapters": 73, "numbered_units": 73}
EXPECTED_INDEX = {
    "books": 73,
    "chapters": 73,
    "parts": 0,
    "book_paratexts": 0,
    "general_paratexts": 1,
    "null_headings": 1,
    "null_arguments": 1,
}


def test_corpus_records_keep_native_aliases_and_null_offsets() -> None:
    books, chapters, units = torres_load.records(
        corpus_fixture(), expected=EXPECTED_CORPUS
    )
    assert len(books) == 73 and len(chapters) == 73 and len(units) == 73
    esther = next(row for row in books if row[3] == "ESG")
    assert esther[4] == "EST"
    unit = next(row for row in units if row[3] == "DAG")
    assert unit[5] == "DAG.1.1" and unit[12] is None and unit[13] is None
    assert unit[14] == "[INVENTED] DAG 1:1"


def test_corpus_rejects_changed_bytes(tmp_path: Path) -> None:
    path = tmp_path / "corpus.json.gz"
    path.write_bytes(gzip.compress(b'{"schema":"nope"}', mtime=0))
    with pytest.raises(ValueError, match="checksum"):
        torres_load.read_corpus(path)


def test_index_records_keep_null_heading_exceptions() -> None:
    printed, headings, parts, paratexts, general = torres_index_load.records(
        index_fixture(), expected=EXPECTED_INDEX
    )
    assert len(printed) == 73 and not parts and not paratexts and len(general) == 1
    heading = next(row for row in headings if row[3] == "PHM")
    assert heading[5] is None
