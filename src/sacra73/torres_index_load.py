# SPDX-License-Identifier: Apache-2.0
"""Load the approved Torres Amat native printed index beside the CC0 corpus.

Chapter headings, arguments, printed parts and paratexts stay separate from
verse wording. Anchors join existing native locators. No cross-edition mapping
is stored.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, LiteralString, cast

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from sacra73.torres_load import KEY, digest, snapshot_digest
from sacra73.torres_public import CANONICAL_ALIASES

INDEX_SHA256 = "ae15b224ba87c82d7660e8067d84175142adb838daa8e1f3d6a455d07bafc117"
INDEX_SOURCE = ("torres-amat-native-index", "2")
INDEX_SCHEMA = "s73.torres.native-index/2"
INDEX_URI = (
    "https://github.com/jesuserro/sacra73/releases/download/v0.11.3/"
    "torres-native-index.json"
)
EXPECTED = {
    "books": 73,
    "chapters": 1334,
    "parts": 53,
    "book_paratexts": 68,
    "general_paratexts": 2,
    "null_headings": 4,
    "null_arguments": 3,
}
Connection = psycopg.Connection[tuple[object, ...]]
Row = tuple[object, ...]
TABLES: tuple[tuple[str, LiteralString], ...] = (
    ("native_printed_book", 'native_book COLLATE "C"'),
    ("native_chapter_heading", 'native_book COLLATE "C", chapter_label COLLATE "C"'),
    (
        "native_chapter_part",
        'native_book COLLATE "C", chapter_label COLLATE "C", position',
    ),
    ("native_book_paratext", 'native_book COLLATE "C", position'),
    ("native_general_paratext", "position"),
)


def authorize(conn: Connection) -> None:
    """Register the approved native-index artifact as owner."""
    with conn.transaction():
        conn.execute(
            "INSERT INTO source.revision VALUES (%s, %s, %s, %s)",
            (*INDEX_SOURCE, INDEX_SHA256, INDEX_URI),
        )
        conn.execute(
            """
            INSERT INTO scripture.native_index_authorization
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (*KEY, *INDEX_SOURCE, INDEX_SHA256, INDEX_SCHEMA),
        )


def read_index(path: Path, *, expected_sha256: str = INDEX_SHA256) -> dict[str, Any]:
    raw = path.read_bytes()
    if digest(raw) != expected_sha256:
        raise ValueError("Torres Amat native index checksum mismatch")
    value = cast(dict[str, Any], json.loads(raw))
    if value.get("schema") != INDEX_SCHEMA or value.get("edition") != KEY[0]:
        raise ValueError("unexpected Torres Amat native index identity")
    return value


def records(
    index: dict[str, Any], *, expected: dict[str, int] | None = None
) -> tuple[list[Row], list[Row], list[Row], list[Row], list[Row]]:
    books = cast(list[dict[str, Any]], index["books"])
    general = cast(list[dict[str, Any]], index["general_paratexts"])
    printed: list[Row] = []
    headings: list[Row] = []
    parts: list[Row] = []
    paratexts: list[Row] = []
    general_rows: list[Row] = []
    null_headings = 0
    null_arguments = 0
    for book in books:
        native = str(book["native"])
        code = str(book["code"])
        if CANONICAL_ALIASES.get(native, native) != code:
            raise ValueError(f"unexpected native mapping: {native}")
        title = cast(list[str], book["printed_title"])
        if not title:
            raise ValueError(f"missing printed title: {native}")
        printed.append((*KEY, native, str(book["volume"]), Jsonb(title)))
        for item_position, item in enumerate(
            cast(list[dict[str, Any]], book["paratexts"]), 1
        ):
            paratexts.append(
                (
                    *KEY,
                    native,
                    item_position,
                    item["kind"],
                    Jsonb(item["heading"]),
                    Jsonb(item["paragraphs"]),
                    None if item["covers"] is None else Jsonb(item["covers"]),
                )
            )
        for chapter in cast(list[dict[str, Any]], book["chapters"]):
            locator = str(chapter["locator"])
            label = locator.split(".", 1)[1]
            if locator != f"{native}.{label}":
                raise ValueError(f"unexpected chapter locator: {locator}")
            heading = chapter["heading"]
            argument = chapter["argument"]
            if heading is None:
                null_headings += 1
            if argument is None:
                null_arguments += 1
            headings.append(
                (
                    *KEY,
                    native,
                    label,
                    heading,
                    argument,
                    chapter["first"],
                    chapter["last"],
                )
            )
            for part_position, part in enumerate(
                cast(list[dict[str, Any]], chapter["parts"]), 1
            ):
                parts.append(
                    (
                        *KEY,
                        native,
                        label,
                        part_position,
                        part["kind"],
                        part["label"],
                        part["text"],
                        part["anchor"],
                        part["end"],
                        part["position"],
                    )
                )
    for position, item in enumerate(general, 1):
        general_rows.append(
            (
                *KEY,
                position,
                item["id"],
                item["before"],
                Jsonb(item["heading"]),
                Jsonb(item["paragraphs"]),
            )
        )
    counts = {
        "books": len(printed),
        "chapters": len(headings),
        "parts": len(parts),
        "book_paratexts": len(paratexts),
        "general_paratexts": len(general_rows),
        "null_headings": null_headings,
        "null_arguments": null_arguments,
    }
    for key, count in (EXPECTED if expected is None else expected).items():
        if counts[key] != count:
            raise ValueError(f"unexpected index coverage: {key}={counts[key]}")
    return printed, headings, parts, paratexts, general_rows


def _plain(value: object) -> object:
    if isinstance(value, Jsonb):
        return value.obj
    return value


def _normalize(rows: Sequence[Row]) -> list[tuple[object, ...]]:
    return [tuple(_plain(item) for item in row) for row in rows]


@dataclass(frozen=True)
class LoadResult:
    inserted: bool
    source_sha256: str
    database_sha256: str


def load(
    conn: Connection,
    index: dict[str, Any],
    *,
    expected: dict[str, int] | None = None,
    verify_only: bool = False,
) -> LoadResult:
    expected_rows = records(index, expected=expected)
    source_digest = snapshot_digest(
        tuple(sorted(_normalize(group), key=repr) for group in expected_rows)
    )
    with conn.transaction():
        conn.execute("SET LOCAL statement_timeout = '60s'")
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            ("/".join((*KEY, "native-index")),),
        )
        authorization = conn.execute(
            """
            SELECT a.artifact_sha256, a.schema_id, a.index_source_id,
                   a.index_source_version, r.sha256
            FROM scripture.native_index_authorization a
            JOIN source.revision r
              ON (a.index_source_id, a.index_source_version) = (r.source_id, r.version)
            WHERE (a.edition_id, a.source_id, a.source_version) = (%s,%s,%s)
            """,
            KEY,
        ).fetchone()
        if authorization != (INDEX_SHA256, INDEX_SCHEMA, *INDEX_SOURCE, INDEX_SHA256):
            raise PermissionError(
                "missing or incompatible Torres Amat native-index authorization"
            )
        if conn.execute(
            """
            SELECT count(*) FROM scripture.native_unit
            WHERE (edition_id, source_id, source_version) = (%s,%s,%s)
            """,
            KEY,
        ).fetchone() == (0,):
            raise ValueError(
                "Torres Amat corpus must be loaded before the native index"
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
        core = (actual[0], actual[1], actual[4])
        extras = (actual[2], actual[3])
        if any(core) and not all(core):
            raise ValueError("partial Torres Amat native index is not accepted")
        if not any(core) and any(extras):
            raise ValueError("partial Torres Amat native index is not accepted")
        inserted = not verify_only and not any(core)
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
        ordered_expected = tuple(
            sorted(_normalize(group), key=repr) for group in expected_rows
        )
        ordered_actual = tuple(sorted(_normalize(group), key=repr) for group in actual)
        if ordered_actual != ordered_expected:
            raise ValueError(
                "stored Torres native index conflicts with the exact source records"
            )
        target = snapshot_digest(ordered_actual)
        return LoadResult(inserted, source_digest, target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument(
        "--authorize", action="store_true", help="register the exact index as owner"
    )
    args = parser.parse_args()
    index = read_index(args.index)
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
            print(load(conn, index))


if __name__ == "__main__":
    main()
