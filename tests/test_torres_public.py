# SPDX-License-Identifier: Apache-2.0
"""Torres Amat public corpus builder, exercised on an invented fixture only."""

import gzip
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from sacra73 import torres_public

BOOKS = (Path(__file__).resolve().parents[1] / "src/sacra73/books.tsv").read_text()
CODES = [line.split("\t")[0] for line in BOOKS.splitlines()]
NATIVE = [{"EST": "ESG", "DAN": "DAG"}.get(code, code) for code in CODES]


def fixture() -> dict[str, Any]:
    text = {
        code: {
            str(c): {str(v): f"[INVENTED] {code} {c}:{v}" for v in (1, 2, 4)}
            for c in (1, 2)
        }
        for code in NATIVE
    }
    return {
        "meta": {
            "id": "es-torres-amat-1884",
            "version": "1.0.0",
            "date_modified": "2026-11-20",
            "licence": "CC0-1.0",
            "language": "es",
            "canon": "catholic-73",
            "versification": "vulgate",
            "title": "[INVENTED]",
            "translator": "[INVENTED]",
            "printed_edition": {
                "place": "P",
                "publisher": "Q",
                "years": "Y",
                "volumes": 4,
            },
            "scans": [{"iiif": "https://iiif.example/scan"}],
            "digital_source": {"name": "Emendatio", "method": "secret method"},
            "residual_error_rate": {"faults": 1},
            "books": [
                {
                    "code": code,
                    "name": f"[INVENTED] {code}",
                    "chapter_numbers": ["1", "2"],
                }
                for code in NATIVE
            ],
        },
        "text": text,
        "corrections": [{"note": "excluded"}],
        "variants": [{"note": "excluded"}],
    }


def encode(value: dict[str, Any]) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode()


def build(value: dict[str, Any]) -> dict[str, bytes]:
    raw = encode(value)
    return torres_public.build(
        raw,
        source_sha256=hashlib.sha256(raw).hexdigest(),
        expected={"books": 73, "chapters": 146, "numbered_units": 438},
    )


def test_build_is_deterministic_and_sanitized() -> None:
    first, second = build(fixture()), build(fixture())
    assert first == second
    assert set(first) == {
        torres_public.CORPUS,
        torres_public.MANIFEST,
        torres_public.NOTICE,
        torres_public.SUMS,
    }
    corpus = json.loads(gzip.decompress(first[torres_public.CORPUS]))
    assert set(corpus) == {"schema", "edition", "source", "attribution", "books"}
    flat = json.dumps(corpus)
    for excluded in ("iiif", "secret method", "excluded", "faults", "volumes"):
        assert excluded not in flat
    assert [book["native"] for book in corpus["books"]] == NATIVE
    codes = {book["native"]: book["code"] for book in corpus["books"]}
    assert codes["ESG"] == "EST" and codes["DAG"] == "DAN"
    assert sorted(codes.values()) == sorted(CODES)
    est = next(book for book in corpus["books"] if book["native"] == "ESG")
    assert est["title"] == "[INVENTED] ESG"
    assert est["chapters"][1]["verses"][2] == ["4", "[INVENTED] ESG 2:4"]
    manifest = json.loads(first[torres_public.MANIFEST])
    packed = first[torres_public.CORPUS]
    assert (
        manifest["artifacts"][torres_public.CORPUS]["sha256"]
        == hashlib.sha256(packed).hexdigest()
    )
    assert manifest["coverage"]["numbered_units"] == 438
    sums = first[torres_public.SUMS].decode().splitlines()
    assert len(sums) == 3


def test_rejects_wrong_digest_and_bad_content() -> None:
    raw = encode(fixture())
    with pytest.raises(ValueError, match="checksum"):
        torres_public.build(raw)

    def empty(v: dict[str, Any]) -> None:
        v["text"]["GEN"]["1"]["1"] = ""

    def label(v: dict[str, Any]) -> None:
        v["text"]["GEN"]["1"]["x"] = "a"

    def licence(v: dict[str, Any]) -> None:
        v["meta"]["licence"] = "CC-BY-4.0"

    def order(v: dict[str, Any]) -> None:
        v["meta"]["books"] = v["meta"]["books"][::-1]

    for mutate in (empty, label, licence, order):
        value = fixture()
        mutate(value)
        with pytest.raises(ValueError):
            build(value)
    with pytest.raises(ValueError, match="coverage"):
        torres_public.build(raw, source_sha256=hashlib.sha256(raw).hexdigest())


def test_cli_refuses_repository_output(tmp_path: Path) -> None:
    source = tmp_path / "source.json"
    source.write_bytes(encode(fixture()))
    with pytest.raises(SystemExit, match="outside"):
        torres_public.main(
            [str(source), str(Path(torres_public.__file__).parent / "x")]
        )
