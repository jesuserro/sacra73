# SPDX-License-Identifier: Apache-2.0
"""Build the minimal public Torres Amat corpus from the pinned publisher JSON.

The output keeps only the exact CC0 verse wording, native book, chapter and
verse labels in source order, the edition's own book titles, attribution and a
factual canonical book mapping. Scans, transcription notes, corrections,
variants, error-rate notes and every other publisher field are dropped.
"""

import argparse
import gzip
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from sacra73.catalogue import json_bytes, load_books

SOURCE_SHA256 = "b4ec5390bdb35378ca79c343876f22b81022942ee98bcca56e59bd9e74d8f78a"
SOURCE_URL = "https://emendatio.reverdin.eu/scarica/es-torres-amat-1884.json"
EDITION_URL = "https://emendatio.reverdin.eu/es/bibles/es-torres-amat-1884/"
LICENCE_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
RELEASE = "v0.8.0"
RELEASE_URL = f"https://github.com/jesuserro/sacra73/releases/download/{RELEASE}/"
CORPUS = "torres-amat-public.json.gz"
MANIFEST = "torres-amat-public-manifest.json"
NOTICE = "NOTICE.txt"
SUMS = "SHA256SUMS"
SCHEMA = "s73-torres-public/1"
EXPECTED = {"books": 73, "chapters": 1334, "numbered_units": 35807}
CANONICAL_ALIASES = {"ESG": "EST", "DAG": "DAN"}
ATTRIBUTION = (
    "La Sagrada Biblia, translated by Félix Torres Amat; Barcelona, Montaner y "
    "Simón, 1883\u20131884. Transcription and collation: Emendatio (Reverdin Fides), "
    "2026, edition es-torres-amat-1884 version 1.0.0, CC0-1.0."
)
EXCLUDED = (
    "raw publisher file",
    "scans, facsimile images and IIIF pointers",
    "transcription notes, corrections and variants",
    "digital-source method and error-rate notes",
    "OCR, Scriptura, Navarra and private projections",
)
NOTICE_TEXT = f"""Sacra73 public Torres Amat corpus ({RELEASE})

{ATTRIBUTION}
Edition: {EDITION_URL}
Publisher file: {SOURCE_URL}
Publisher file SHA-256: {SOURCE_SHA256}

The verse wording, native labels and book titles are reproduced unchanged from
the publisher file under CC0-1.0 ({LICENCE_URL}). Sacra73 dedicates its factual
canonical book mapping and coverage metadata under CC0-1.0 where permitted.
Native Torres Amat numbering is retained; no verse equivalence with any other
edition is implied. Sacra73 is an independent study project with no official
Church affiliation or endorsement.
"""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _catalogue() -> set[str]:
    books = load_books(Path(__file__).with_name("books.tsv").read_bytes())
    return {book["id"] for book in books}


def corpus(raw: bytes, *, source_sha256: str = SOURCE_SHA256) -> dict[str, Any]:
    """Validate the publisher JSON and return the sanitized corpus object."""
    if digest(raw) != source_sha256:
        raise ValueError("publisher JSON checksum mismatch")
    data = json.loads(raw)
    meta = data["meta"]
    expected_meta = {
        "id": "es-torres-amat-1884",
        "version": "1.0.0",
        "licence": "CC0-1.0",
        "language": "es",
        "canon": "catholic-73",
        "versification": "vulgate",
    }
    if {key: meta.get(key) for key in expected_meta} != expected_meta:
        raise ValueError("unexpected publisher edition metadata")
    text = data["text"]
    listed = meta["books"]
    if [book["code"] for book in listed] != list(text):
        raise ValueError("book list and text disagree")
    codes = _catalogue()
    books: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in listed:
        native = entry["code"]
        code = CANONICAL_ALIASES.get(native, native)
        if code not in codes or code in seen:
            raise ValueError(f"unexpected or duplicate canonical book: {native}")
        seen.add(code)
        title = entry["name"]
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"missing native title: {native}")
        chapters: list[dict[str, Any]] = []
        if list(text[native]) != entry["chapter_numbers"]:
            raise ValueError(f"chapter list disagrees: {native}")
        for label, verses in text[native].items():
            if not re.fullmatch(r"[1-9]\d*", label):
                raise ValueError(f"unexpected chapter label: {native} {label}")
            previous = 0
            rows: list[list[str]] = []
            for verse, wording in verses.items():
                if not re.fullmatch(r"[1-9]\d*", verse) or int(verse) <= previous:
                    raise ValueError(
                        f"unexpected verse label: {native} {label}:{verse}"
                    )
                if not isinstance(wording, str) or not wording.strip():
                    raise ValueError(f"empty wording: {native} {label}:{verse}")
                previous = int(verse)
                rows.append([verse, wording])
            if not rows:
                raise ValueError(f"empty chapter: {native} {label}")
            chapters.append({"label": label, "verses": rows})
        books.append(
            {"code": code, "native": native, "title": title, "chapters": chapters}
        )
    return {
        "schema": SCHEMA,
        "edition": {
            "id": meta["id"],
            "version": meta["version"],
            "date_modified": meta["date_modified"],
            "language": meta["language"],
            "title": meta["title"],
            "translator": meta["translator"],
            "printed": {
                key: meta["printed_edition"][key]
                for key in ("place", "publisher", "years")
            },
            "digital_source": "Emendatio",
            "publisher": "Reverdin Fides",
            "licence": meta["licence"],
            "canon": meta["canon"],
            "versification": meta["versification"],
            "edition_url": EDITION_URL,
            "source_url": SOURCE_URL,
        },
        "source": {"sha256": source_sha256},
        "attribution": ATTRIBUTION,
        "books": books,
    }


def coverage(value: dict[str, Any]) -> dict[str, int]:
    chapters = [chapter for book in value["books"] for chapter in book["chapters"]]
    return {
        "books": len(value["books"]),
        "chapters": len(chapters),
        "numbered_units": sum(len(chapter["verses"]) for chapter in chapters),
        "structural_units": 0,
        "empty_numbered_units": 0,
    }


def build(
    raw: bytes,
    *,
    source_sha256: str = SOURCE_SHA256,
    expected: dict[str, int] | None = None,
) -> dict[str, bytes]:
    """Return the deterministic public files keyed by file name."""
    value = corpus(raw, source_sha256=source_sha256)
    counts = coverage(value)
    for key, count in (EXPECTED if expected is None else expected).items():
        if counts[key] != count:
            raise ValueError(f"unexpected coverage: {key}={counts[key]}")
    plain = (
        json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
    ).encode()
    packed = gzip.compress(plain, compresslevel=9, mtime=0)
    notice = NOTICE_TEXT.encode()
    manifest = json_bytes(
        {
            "dataset_id": "s73-torres-amat-public",
            "dataset_version": "0.1.0",
            "software_version": RELEASE.removeprefix("v"),
            "schema": SCHEMA,
            "artifacts": {
                CORPUS: {
                    "sha256": digest(packed),
                    "bytes": len(packed),
                    "uncompressed_sha256": digest(plain),
                    "url": RELEASE_URL + CORPUS,
                },
                NOTICE: {"sha256": digest(notice), "bytes": len(notice)},
            },
            "source": {
                "edition_id": value["edition"]["id"],
                "version": value["edition"]["version"],
                "licence": value["edition"]["licence"],
                "edition_url": EDITION_URL,
                "source_url": SOURCE_URL,
                "sha256": source_sha256,
            },
            "coverage": counts,
            "canonical_mapping": {
                "basis": "book-level canonical identifiers only; "
                "native chapters and verses unchanged",
                "aliases": CANONICAL_ALIASES,
            },
            "fields": [
                "canonical book",
                "native book",
                "native book title",
                "chapter label",
                "verse label",
                "wording",
                "source order",
            ],
            "attribution": ATTRIBUTION,
            "rights": "Publisher CC0-1.0 wording, labels and titles unchanged; "
            "Sacra73 factual mapping and metadata CC0-1.0 where permitted",
            "excluded": list(EXCLUDED),
            "generator": "python -m sacra73.torres_public SOURCE OUTPUT",
        }
    )
    files = {CORPUS: packed, MANIFEST: manifest, NOTICE: notice}
    files[SUMS] = "".join(
        f"{digest(files[name])}  {name}\n" for name in sorted(files)
    ).encode()
    return files


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="pinned publisher torres-amat.json")
    parser.add_argument("output", type=Path, help="new or empty directory outside Git")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[2]
    output = args.output.resolve()
    if output == root or root in output.parents:
        raise SystemExit("output must be outside the repository")
    if output.exists() and any(output.iterdir()):
        raise SystemExit("output directory must be empty")
    files = build(args.source.read_bytes())
    output.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (output / name).write_bytes(data)
    print(files[SUMS].decode(), end="")


if __name__ == "__main__":
    main()
