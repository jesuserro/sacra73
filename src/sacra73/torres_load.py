# SPDX-License-Identifier: Apache-2.0
"""Load the approved public Torres Amat corpus into native scripture tables.

The loader reads the pinned gzip JSON artifact. Verse wording, native labels
and source order stay unchanged. Canonical EST/DAN mapping is book-level only.
Source offsets stay null: this projection has no raw publisher or USFM bytes.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, LiteralString, cast

import psycopg
from psycopg import sql

from sacra73.catalogue import json_bytes
from sacra73.torres_public import (
    CANONICAL_ALIASES,
    CORPUS,
    EXPECTED,
    SCHEMA,
    SOURCE_SHA256,
    SOURCE_URL,
)

KEY = ("es-torres-amat-1884", "es-torres-amat-1884", "1.0.0")
VERSIFICATION = ("torres-amat-vulgate", "1.0.0")
CORPUS_SHA256 = "9eee3175e3ceb54e4dd7d0dcfd66934f6b5ceefb49c76cbc71afd2625516adf1"
MANIFEST_SHA256 = "27b589f7f9268b00ae0ae0bf3d52dda0e22a9e70300f193677c47b297da73546"
TITLE = "La Sagrada Biblia"
LANGUAGE = "es"
METADATA = (CORPUS_SHA256, TITLE, LANGUAGE, KEY[2])
Connection = psycopg.Connection[tuple[object, ...]]
Row = tuple[object, ...]
TABLES: tuple[tuple[str, LiteralString], ...] = (
    ("native_book", "source_position"),
    ("native_chapter", 'native_book COLLATE "C", position'),
    ("native_unit", 'native_book COLLATE "C", position'),
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compact_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def authorize(conn: Connection) -> None:
    """Register the approved corpus from the migration owner."""
    with conn.transaction():
        conn.execute(
            "INSERT INTO source.revision VALUES (%s, %s, %s, %s)",
            (KEY[1], KEY[2], SOURCE_SHA256, SOURCE_URL),
        )
        conn.execute(
            "INSERT INTO scripture.versification VALUES (%s, %s, %s, %s)",
            (*VERSIFICATION, KEY[1], KEY[2]),
        )
        conn.execute(
            "INSERT INTO scripture.edition VALUES (%s, %s, %s, %s, %s)",
            (*KEY, *VERSIFICATION),
        )
        conn.execute(
            "INSERT INTO source.ingestion_authorization VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (*KEY, *METADATA),
        )


def read_corpus(path: Path, *, expected_sha256: str = CORPUS_SHA256) -> dict[str, Any]:
    raw = path.read_bytes()
    if digest(raw) != expected_sha256:
        raise ValueError("Torres Amat corpus checksum mismatch")
    value = cast(dict[str, Any], json.loads(gzip.decompress(raw)))
    if value.get("schema") != SCHEMA:
        raise ValueError("unexpected Torres Amat corpus schema")
    edition = value.get("edition")
    if not isinstance(edition, dict):
        raise ValueError("unexpected Torres Amat edition metadata")
    edition_map = cast(dict[str, Any], edition)
    if (
        edition_map.get("id"),
        edition_map.get("version"),
        edition_map.get("language"),
        edition_map.get("licence"),
    ) != (KEY[0], KEY[2], LANGUAGE, "CC0-1.0"):
        raise ValueError("unexpected Torres Amat edition metadata")
    if value.get("source") != {"sha256": SOURCE_SHA256}:
        raise ValueError("unexpected Torres Amat source revision")
    return value


def records(
    corpus: dict[str, Any], *, expected: dict[str, int] | None = None
) -> tuple[list[Row], list[Row], list[Row]]:
    books = cast(list[dict[str, Any]], corpus["books"])
    book_rows: list[Row] = []
    chapters: list[Row] = []
    units: list[Row] = []
    seen: set[str] = set()
    for position, book in enumerate(books, 1):
        native = str(book["native"])
        code = str(book["code"])
        title = book["title"]
        if CANONICAL_ALIASES.get(native, native) != code or code in seen:
            raise ValueError(f"unexpected native mapping: {native}")
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"missing native title: {native}")
        seen.add(code)
        book_rows.append(
            (
                *KEY,
                native,
                code,
                position,
                f"{CORPUS}#{native}",
                digest(compact_json(book)),
            )
        )
        chapter_list = cast(list[dict[str, Any]], book["chapters"])
        if not chapter_list:
            raise ValueError(f"empty chapters: {native}")
        unit_position = 0
        for chapter_position, chapter in enumerate(chapter_list, 1):
            label = chapter["label"]
            verses = cast(list[list[str]], chapter["verses"])
            if not isinstance(label, str) or not label or not verses:
                raise ValueError(f"invalid chapter: {native}")
            chapters.append((*KEY, native, label, chapter_position))
            previous = 0
            for verse in verses:
                if len(verse) != 2:
                    raise ValueError(f"invalid verse row: {native} {label}")
                verse_label, wording = verse
                number = int(verse_label)
                if number <= previous or not wording:
                    raise ValueError(
                        f"unexpected verse: {native} {label}:{verse_label}"
                    )
                previous = number
                unit_position += 1
                units.append(
                    (
                        *KEY,
                        native,
                        label,
                        f"{native}.{label}.{verse_label}",
                        verse_label,
                        number,
                        "",
                        number,
                        "",
                        unit_position,
                        None,
                        None,
                        wording,
                    )
                )
    counts = {
        "books": len(book_rows),
        "chapters": len(chapters),
        "numbered_units": len(units),
    }
    for key, count in (EXPECTED if expected is None else expected).items():
        if key in counts and counts[key] != count:
            raise ValueError(f"unexpected coverage: {key}={counts[key]}")
    if expected is None and len(seen) != EXPECTED["books"]:
        raise ValueError("incomplete Torres Amat canon")
    return book_rows, chapters, units


def snapshot_digest(groups: Sequence[Sequence[Row]]) -> str:
    hasher = hashlib.sha256()
    for rows in groups:
        for row in rows:
            hasher.update(json_bytes(list(row)))
    return hasher.hexdigest()


@dataclass(frozen=True)
class LoadResult:
    inserted: bool
    source_sha256: str
    database_sha256: str


def load(
    conn: Connection,
    corpus: dict[str, Any],
    *,
    expected: dict[str, int] | None = None,
    verify_only: bool = False,
) -> LoadResult:
    books, chapters, units = records(corpus, expected=expected)
    chapters.sort(key=lambda row: (str(row[3]), int(str(row[5]))))
    units.sort(key=lambda row: (str(row[3]), int(str(row[11]))))
    expected_rows = (books, chapters, units)
    source_digest = snapshot_digest(expected_rows)
    with conn.transaction():
        conn.execute("SET LOCAL statement_timeout = '60s'")
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("/".join(KEY),)
        )
        authorization = conn.execute(
            """
            SELECT a.archive_sha256, a.title, a.language, a.edition_version, r.sha256,
                   r.provenance_uri, e.versification_id, e.versification_version
            FROM source.ingestion_authorization a
            JOIN source.revision r
              ON (a.source_id, a.source_version) = (r.source_id, r.version)
            JOIN scripture.edition e ON (a.edition_id, a.source_id, a.source_version)
                                     = (e.edition_id, e.source_id, e.source_version)
            WHERE (a.edition_id, a.source_id, a.source_version) = (%s,%s,%s)
            """,
            KEY,
        ).fetchone()
        if authorization != (*METADATA, SOURCE_SHA256, SOURCE_URL, *VERSIFICATION):
            raise PermissionError(
                "missing or incompatible Torres Amat ingestion authorization"
            )

        def read_table(table: str, order: LiteralString) -> list[Row]:
            return conn.execute(
                sql.SQL(
                    "SELECT * FROM {}"
                    " WHERE (edition_id, source_id, source_version) = (%s,%s,%s)"
                    " ORDER BY {}"
                ).format(sql.Identifier("scripture", table), sql.SQL(order)),
                KEY,
            ).fetchall()

        actual = tuple(read_table(table, order) for table, order in TABLES)
        present = tuple(bool(rows) for rows in actual)
        if any(present) and not all(present):
            raise ValueError("partial Torres Amat revision is not accepted")
        inserted = not verify_only and not any(present)
        if inserted:
            with conn.cursor() as cursor:
                for (table, _), rows in zip(TABLES, expected_rows, strict=True):
                    with cursor.copy(
                        sql.SQL("COPY {} FROM STDIN").format(
                            sql.Identifier("scripture", table),
                        )
                    ) as copy:
                        for row in rows:
                            copy.write_row(row)
            actual = tuple(read_table(table, order) for table, order in TABLES)
        if actual != expected_rows:
            raise ValueError(
                "stored Torres Amat revision conflicts with the exact source records"
            )
        return LoadResult(inserted, source_digest, snapshot_digest(actual))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument(
        "--authorize", action="store_true", help="register the exact corpus as owner"
    )
    args = parser.parse_args()
    if (
        args.manifest is not None
        and digest(args.manifest.read_bytes()) != MANIFEST_SHA256
    ):
        raise SystemExit("Torres Amat manifest checksum mismatch")
    corpus = read_corpus(args.corpus)
    with psycopg.connect(
        host="127.0.0.1",
        hostaddr="127.0.0.1",
        port=args.port,
        dbname="sacra73",
        user="s73_owner" if args.authorize else "s73_ingest",
        connect_timeout=5,
    ) as conn:
        if args.authorize:
            authorize(conn)
        else:
            print(load(conn, corpus))


if __name__ == "__main__":
    main()
