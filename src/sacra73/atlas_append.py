# SPDX-License-Identifier: Apache-2.0
"""Append one pinned batch of Atlas identities after the approved layers.

A batch accepts one exact proposal and one exact approval record. It adds new
people, events and places with their native ranges and documented roles, new
passages after the last one of an existing place, or both. It never updates or
deletes earlier rows. An exact replay is a no-op; a partial, tampered or
unexpected revision fails closed. The default run rolls back.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import psycopg

from sacra73.geography import compact_json, digest

Connection = psycopg.Connection[tuple[object, ...]]
Row = tuple[object, ...]

LICENSE = "Original Sacra73 descriptions CC-BY-4.0; factual metadata CC0-1.0"
ALIAS_TOKEN = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*", re.UNICODE)


@dataclass(frozen=True)
class Batch:
    """The reviewed identity of one append and the batches it follows."""

    name: str
    source: tuple[str, str]
    schema: str
    approval_schema: str
    approval_format: str
    proposal_sha256: str
    rows_sha256: str
    scope_path: str
    prior: dict[str, str]
    person_ids: tuple[str, ...]
    event_ids: tuple[str, ...]
    place_ids: tuple[str, ...]
    after: tuple[Batch, ...] = ()
    # Exact (place, position) keys added to places of earlier revisions.
    passages: tuple[tuple[str, int], ...] = ()


def batches() -> tuple[Batch, ...]:
    """Every reviewed batch in append order."""
    from sacra73 import (
        betania,
        egipto,
        encuentros,
        exodo,
        galilea,
        infancia,
        jerusalen,
        judea,
        ministerio,
        relaciones,
        samuel,
        sicar,
    )

    return (
        infancia.BATCH,
        ministerio.BATCH,
        galilea.BATCH,
        betania.BATCH,
        relaciones.BATCH,
        sicar.BATCH,
        encuentros.BATCH,
        exodo.BATCH,
        samuel.BATCH,
        egipto.BATCH,
        jerusalen.BATCH,
        judea.BATCH,
    )


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or value.strip() != value:
        raise ValueError(f"invalid {field}")
    return value


def _edition_key(edition: str) -> tuple[str, str, str]:
    from sacra73.atlas_load import EDITION_KEYS

    try:
        return EDITION_KEYS[edition]
    except KeyError as exc:
        raise ValueError(f"unexpected edition: {edition}") from exc


def _plain(value: object) -> object:
    from decimal import Decimal

    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral() else float(value)
    return value


def read_proposal(batch: Batch, path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if digest(raw) != batch.proposal_sha256:
        raise ValueError(f"{batch.name} proposal checksum mismatch")
    value = cast(dict[str, Any], json.loads(raw))
    check_proposal(batch, value)
    if compact_json(value) != raw:
        raise ValueError(f"{batch.name} proposal is not the approved compact JSON")
    return value


def check_proposal(batch: Batch, value: dict[str, Any]) -> None:
    from sacra73 import atlas_load as atlas

    if value.get("schema") != batch.schema or value.get("coverage") != "partial":
        raise ValueError(f"unexpected {batch.name} proposal identity")
    if value.get("sources") != atlas.SOURCE_PINS or value.get("prior") != batch.prior:
        raise ValueError(f"{batch.name} proposal source pins mismatch")
    if tuple(row["id"] for row in value["characters"]) != batch.person_ids:
        raise ValueError(f"unexpected {batch.name} character identities")
    if tuple(row["id"] for row in value["events"]) != batch.event_ids:
        raise ValueError(f"unexpected {batch.name} event identities")
    if tuple(row["id"] for row in value["places"]) != batch.place_ids:
        raise ValueError(f"unexpected {batch.name} place identities")
    keys = tuple((row["place"], row["position"]) for row in value.get("passages", ()))
    if keys != batch.passages:
        raise ValueError(f"unexpected {batch.name} place passages")


def read_approval(batch: Batch, path: Path) -> dict[str, str]:
    value = cast(dict[str, str], json.loads(path.read_bytes()))
    fields = {
        "schema",
        "status",
        "decision",
        "proposal_sha256",
        "reviewer",
        "decided_on",
    }
    if (
        set(value) != fields
        or value["schema"] != batch.approval_schema
        or value["status"] != "approved-scoped"
        or value["proposal_sha256"] != batch.proposal_sha256
        or not value["decision"].strip()
        or not value["reviewer"].strip()
    ):
        raise PermissionError(f"{batch.name} approval is not an exact scoped grant")
    datetime.date.fromisoformat(value["decided_on"])
    return value


def records(batch: Batch, proposal: dict[str, Any]) -> dict[str, list[Row]]:
    from sacra73 import atlas_load as atlas

    known_people = {*atlas.PERSON_IDS, *batch.person_ids}
    known_events = {*atlas.EVENT_IDS, *batch.event_ids}
    known_places: set[str] = {*atlas.PLACE_IDS}
    first_person = len(atlas.PERSON_IDS) + 1
    first_event = len(atlas.EVENT_IDS) + 1
    first_place = len(atlas.PLACE_IDS) + 1
    for earlier in batch.after:
        known_people.update(earlier.person_ids)
        known_events.update(earlier.event_ids)
        known_places.update(earlier.place_ids)
        first_person += len(earlier.person_ids)
        first_event += len(earlier.event_ids)
        first_place += len(earlier.place_ids)
    people: list[Row] = []
    aliases: list[Row] = []
    char_passages: list[Row] = []
    char_ranges: list[Row] = []
    seen_alias: set[tuple[str, str, str]] = set()
    for offset, person in enumerate(proposal["characters"], first_person):
        person_id = _text(person["id"], "person id")
        people.append(
            (
                person_id,
                _text(person["name"], "person name"),
                *batch.source,
                offset,
            )
        )
        for passage_position, row in enumerate(person["passages"], 1):
            char_passages.append(
                (
                    person_id,
                    passage_position,
                    _text(row["type"], "character type"),
                    _text(row["description"], "character description"),
                    None
                    if row["uncertainty"] is None
                    else _text(row["uncertainty"], "uncertainty"),
                )
            )
            references = row["references"]
            if [ref["edition"] for ref in references] != list(atlas.EDITIONS):
                raise ValueError("character ranges must keep Torres then WEBC order")
            for edition_position, ref in enumerate(references, 1):
                alias = _text(ref["alias"], "alias")
                key = (person_id, str(ref["edition"]), alias)
                if key not in seen_alias:
                    aliases.append(key)
                    seen_alias.add(key)
                char_ranges.append(
                    (
                        person_id,
                        passage_position,
                        edition_position,
                        *_edition_key(str(ref["edition"])),
                        _text(ref["first"], "first locator"),
                        _text(ref["last"], "last locator"),
                        alias,
                    )
                )
    events: list[Row] = []
    event_passages: list[Row] = []
    event_ranges: list[Row] = []
    event_roles: list[Row] = []
    times: list[Row] = []
    for offset, event in enumerate(proposal["events"], first_event):
        event_id = _text(event["id"], "event id")
        events.append(
            (
                event_id,
                _text(event["title"], "event title"),
                _text(event["summary"], "event summary"),
                *batch.source,
                offset,
            )
        )
        first_locator = None
        for passage_position, row in enumerate(event["passages"], 1):
            event_passages.append(
                (
                    event_id,
                    passage_position,
                    _text(row["kind"], "event kind"),
                    _text(row["description"], "event description"),
                )
            )
            references = row["references"]
            if [ref["edition"] for ref in references] != list(atlas.EDITIONS):
                raise ValueError("event ranges must keep Torres then WEBC order")
            for edition_position, ref in enumerate(references, 1):
                first = _text(ref["first"], "first locator")
                last = _text(ref["last"], "last locator")
                if first_locator is None:
                    first_locator = first
                event_ranges.append(
                    (
                        event_id,
                        passage_position,
                        edition_position,
                        *_edition_key(str(ref["edition"])),
                        first,
                        last,
                    )
                )
            for role_position, person in enumerate(row["people"], 1):
                person_id = _text(person["id"], "role person")
                if person_id not in known_people:
                    raise ValueError(f"unknown role person: {person_id}")
                event_roles.append(
                    (
                        event_id,
                        passage_position,
                        role_position,
                        person_id,
                        _text(person["role"], "role"),
                    )
                )
        if first_locator is None:
            raise ValueError(f"event has no native range: {event_id}")
        times.append(
            (
                event_id,
                *batch.source,
                first_locator,
                None,
                None,
                None,
                None,
                "unknown",
                "unknown",
            )
        )
    places: list[Row] = []
    profiles: list[Row] = []
    locations: list[Row] = []
    place_passages: list[Row] = []
    place_ranges: list[Row] = []
    place_roles: list[Row] = []

    def add_place_passage(place_id: str, passage_position: int, row: Any) -> None:
        event_id = row["event"]
        if event_id is not None:
            event_id = _text(event_id, "place event")
            if event_id not in known_events:
                raise ValueError(f"unknown place event: {event_id}")
        place_passages.append(
            (
                place_id,
                passage_position,
                _text(row["role"], "place role"),
                event_id,
            )
        )
        references = row["references"]
        if [ref["edition"] for ref in references] != list(atlas.EDITIONS):
            raise ValueError("place ranges must keep Torres then WEBC order")
        for edition_position, ref in enumerate(references, 1):
            place_ranges.append(
                (
                    place_id,
                    passage_position,
                    edition_position,
                    *_edition_key(str(ref["edition"])),
                    _text(ref["first"], "first locator"),
                    _text(ref["last"], "last locator"),
                )
            )
        for role_position, person in enumerate(row["people"], 1):
            person_id = _text(person["id"], "place person")
            if person_id not in known_people:
                raise ValueError(f"unknown place person: {person_id}")
            place_roles.append(
                (
                    place_id,
                    passage_position,
                    role_position,
                    person_id,
                    _text(person["role"], "place person role"),
                )
            )

    for offset, place in enumerate(proposal["places"], first_place):
        place_id = _text(place["id"], "place id")
        status = _text(place["status"], "place status")
        reason = _text(place["reason"], "place reason")
        if place["location"] is not None or status == "located":
            raise ValueError(f"{batch.name} place must stay unlocated: {place_id}")
        places.append(
            (
                place_id,
                _text(place["name"], "place name"),
                _text(place["kind"], "place kind"),
            )
        )
        profiles.append(
            (
                place_id,
                _text(place["summary"], "place summary"),
                status,
                reason,
                *batch.source,
                offset,
            )
        )
        locations.append(
            (
                place_id,
                *batch.source,
                place_id,
                "Sacra73",
                "CC-BY-4.0",
                "modern_representative",
                status,
                reason,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
            )
        )
        for passage_position, row in enumerate(place["passages"], 1):
            add_place_passage(place_id, passage_position, row)
    for row in proposal.get("passages", ()):
        place_id = _text(row["place"], "place id")
        if place_id not in known_places:
            raise ValueError(f"unknown passage place: {place_id}")
        add_place_passage(place_id, row["position"], row)
    return {
        "people": people,
        "aliases": aliases,
        "char_passages": char_passages,
        "char_ranges": char_ranges,
        "events": events,
        "event_passages": event_passages,
        "event_ranges": event_ranges,
        "event_roles": event_roles,
        "times": times,
        "places": places,
        "profiles": profiles,
        "locations": locations,
        "place_passages": place_passages,
        "place_ranges": place_ranges,
        "place_roles": place_roles,
    }


def revision_rows(batch: Batch) -> list[Row]:
    return [(*batch.source, batch.proposal_sha256, batch.scope_path)]


def approval_row(batch: Batch, approval: dict[str, str]) -> Row:
    return (
        *batch.source,
        batch.approval_format,
        LICENSE,
        approval["reviewer"],
        approval["decided_on"],
        f"{approval['decision']} {batch.proposal_sha256}",
    )


def stored_groups(conn: Connection, batch: Batch) -> dict[str, list[Row]]:
    people = conn.execute(
        """
        SELECT person_id, name, source_id, source_version, position
        FROM atlas.person WHERE source_id = %s
        ORDER BY position
        """,
        (batch.source[0],),
    ).fetchall()
    ids = list(batch.person_ids)
    later = _later_passages(conn, batch)

    def place_rows(query: str) -> list[Row]:
        extended = {place_id for place_id, _ in batch.passages}
        rows = _by_ids(conn, query, [*batch.place_ids, *sorted(extended)])
        return [
            row
            for row in rows
            if (row[0] in batch.place_ids and row[:2] not in later)
            or row[:2] in batch.passages
        ]

    aliases = (
        conn.execute(
            """
            SELECT person_id, edition_id, alias FROM atlas.person_alias
            WHERE person_id = ANY(%s)
            ORDER BY person_id COLLATE "C", edition_id COLLATE "C", alias COLLATE "C"
            """,
            (ids,),
        ).fetchall()
        if ids
        else []
    )
    return {
        "people": people,
        "aliases": aliases,
        "char_passages": _by_ids(
            conn,
            "SELECT * FROM atlas.character_passage WHERE person_id = ANY(%s) "
            'ORDER BY person_id COLLATE "C", position',
            ids,
        ),
        "char_ranges": _by_ids(
            conn,
            "SELECT * FROM atlas.character_range WHERE person_id = ANY(%s) "
            'ORDER BY person_id COLLATE "C", passage_position, edition_position',
            ids,
        ),
        "events": conn.execute(
            """
            SELECT event_id, title, summary, source_id, source_version, position
            FROM atlas.event WHERE source_id = %s
            ORDER BY position
            """,
            (batch.source[0],),
        ).fetchall(),
        "event_passages": _by_ids(
            conn,
            "SELECT * FROM atlas.event_passage WHERE event_id = ANY(%s) "
            'ORDER BY event_id COLLATE "C", position',
            list(batch.event_ids),
        ),
        "event_ranges": _by_ids(
            conn,
            "SELECT * FROM atlas.event_range WHERE event_id = ANY(%s) "
            'ORDER BY event_id COLLATE "C", passage_position, edition_position',
            list(batch.event_ids),
        ),
        "event_roles": _by_ids(
            conn,
            "SELECT * FROM atlas.event_role WHERE event_id = ANY(%s) "
            'ORDER BY event_id COLLATE "C", passage_position, position',
            list(batch.event_ids),
        ),
        "times": conn.execute(
            """
            SELECT event_id, source_id, source_version, locator, axis, years::text,
                   month, day, precision, certainty
            FROM atlas.event_time
            WHERE source_id = %s
            ORDER BY event_id COLLATE "C"
            """,
            (batch.source[0],),
        ).fetchall(),
        "places": _by_ids(
            conn,
            "SELECT * FROM atlas.place WHERE place_id = ANY(%s) "
            'ORDER BY place_id COLLATE "C"',
            list(batch.place_ids),
        ),
        "profiles": conn.execute(
            """
            SELECT place_id, summary, status, reason, source_id,
                   source_version, position
            FROM atlas.place_profile WHERE source_id = %s
            ORDER BY position
            """,
            (batch.source[0],),
        ).fetchall(),
        "locations": conn.execute(
            """
            SELECT place_id, source_id, source_version, locator, attribution, license,
                   role, status, reason, period_label, valid_years::text,
                   CASE WHEN GeometryType(geometry) = 'POINT' THEN ST_X(geometry) END,
                   CASE WHEN GeometryType(geometry) = 'POINT' THEN ST_Y(geometry) END,
                   accuracy_m, source_revision, retrieved_on::text
            FROM atlas.location
            WHERE source_id = %s
            ORDER BY place_id COLLATE "C"
            """,
            (batch.source[0],),
        ).fetchall(),
        "place_passages": place_rows(
            "SELECT * FROM atlas.place_passage WHERE place_id = ANY(%s) "
            'ORDER BY place_id COLLATE "C", position'
        ),
        "place_ranges": place_rows(
            "SELECT * FROM atlas.place_range WHERE place_id = ANY(%s) "
            'ORDER BY place_id COLLATE "C", passage_position, edition_position'
        ),
        "place_roles": place_rows(
            "SELECT * FROM atlas.place_role WHERE place_id = ANY(%s) "
            'ORDER BY place_id COLLATE "C", passage_position, position'
        ),
    }


def _later_passages(conn: Connection, batch: Batch) -> set[Row]:
    """Passages a later batch added, only while that whole batch is exact."""
    return {
        key
        for later in batches()
        if later.passages and batch in later.after and stored_exact(conn, later)
        for key in later.passages
    }


def _by_ids(conn: Connection, query: str, ids: Sequence[object]) -> list[Row]:
    if not ids:
        return []
    return conn.execute(cast(Any, query), (list(ids),)).fetchall()


def _comparable(groups: dict[str, list[Row]]) -> dict[str, list[list[object]]]:
    return {
        key: sorted(([_plain(item) for item in row] for row in rows), key=repr)
        for key, rows in groups.items()
    }


def rows_digest(groups: dict[str, list[Row]]) -> str:
    """Digest of the logical rows. No generated identifier takes part."""
    return digest(compact_json(_comparable(groups)))


def _revisions(conn: Connection, batch: Batch) -> list[Row]:
    return conn.execute(
        """
        SELECT source_id, version, sha256, provenance_uri FROM source.revision
        WHERE source_id = %s
        """,
        (batch.source[0],),
    ).fetchall()


def _approvals(conn: Connection, batch: Batch) -> list[Row]:
    return conn.execute(
        """
        SELECT source_id, version, format, license, reviewer, decided_on::text, scope
        FROM source.publication_approval WHERE source_id = %s
        """,
        (batch.source[0],),
    ).fetchall()


def stored_exact(conn: Connection, batch: Batch) -> bool:
    """True only when every stored row is exactly the reviewed batch."""
    approvals = _approvals(conn, batch)
    return (
        _revisions(conn, batch) == revision_rows(batch)
        and len(approvals) == 1
        and approvals[0][:4] == (*batch.source, batch.approval_format, LICENSE)
        and str(approvals[0][6]).endswith(f" {batch.proposal_sha256}")
        and rows_digest(stored_groups(conn, batch)) == batch.rows_sha256
    )


def strip_tables(actual: tuple[list[Row], ...], batch: Batch) -> tuple[list[Row], ...]:
    """Remove the rows `stored_exact` has checked. Any other row stays."""
    from sacra73.atlas_load import TABLES

    kept: list[list[Row]] = []
    for (table, _), rows in zip(TABLES, actual, strict=True):
        if table.startswith(("person", "character")):
            ids = batch.person_ids
        elif table.startswith("event"):
            ids = batch.event_ids
        else:
            ids = batch.place_ids
        if table == "event_connection":
            kept.append(list(rows))
        elif table in {"location", "event_time"}:
            kept.append(
                [row for row in rows if row[0] not in ids or row[1] != batch.source[0]]
            )
        elif table in {"place_passage", "place_range", "place_role"}:
            kept.append(
                [
                    row
                    for row in rows
                    if row[0] not in ids and row[:2] not in batch.passages
                ]
            )
        else:
            kept.append([row for row in rows if row[0] not in ids])
    return tuple(kept)


def without_batches(
    conn: Connection, actual: tuple[list[Row], ...]
) -> tuple[list[Row], ...]:
    """Set aside each batch in order, stopping at the first inexact one."""
    for batch in batches():
        if not stored_exact(conn, batch):
            break
        actual = strip_tables(actual, batch)
    return actual


def _require_locators(conn: Connection, *groups: Sequence[Row]) -> None:
    missing: list[str] = []
    for rows in groups:
        for row in rows:
            edition_id, source_id, source_version = row[3], row[4], row[5]
            for locator in (row[6], row[7]):
                found = conn.execute(
                    """
                    SELECT 1 FROM scripture.native_unit
                    WHERE (edition_id, source_id, source_version, locator)
                        = (%s,%s,%s,%s)
                    """,
                    (edition_id, source_id, source_version, locator),
                ).fetchone()
                if found is None:
                    missing.append(f"{edition_id}:{locator}")
    if missing:
        raise ValueError("native locator endpoints are missing")


def _require_aliases(conn: Connection, ranges: Sequence[Row]) -> None:
    missing: list[str] = []
    for row in ranges:
        alias = str(row[8])
        edition_id, source_id, source_version = row[3], row[4], row[5]
        first, last = str(row[6]), str(row[7])
        book, chapter, start = first.split(".")
        end = int(last.split(".")[2])
        found = False
        for number in range(int(start), end + 1):
            wording = conn.execute(
                """
                SELECT wording FROM scripture.native_unit
                WHERE (edition_id, source_id, source_version, locator)
                    = (%s,%s,%s,%s)
                """,
                (edition_id, source_id, source_version, f"{book}.{chapter}.{number}"),
            ).fetchone()
            if wording is not None and alias in ALIAS_TOKEN.findall(str(wording[0])):
                found = True
                break
        if not found:
            missing.append(f"{edition_id}:{first}:{alias}")
    if missing:
        raise ValueError("character alias is missing from the native range")


def apply(
    conn: Connection,
    batch: Batch,
    proposal: dict[str, Any],
    approval: dict[str, str],
    *,
    verify_only: bool = False,
) -> bool:
    wanted = records(batch, proposal)
    if rows_digest(wanted) != batch.rows_sha256:
        raise ValueError(f"{batch.name} proposal rows differ from the reviewed digest")
    for earlier in batch.after:
        if not stored_exact(conn, earlier):
            raise ValueError(f"{batch.name} requires the exact {earlier.name} revision")
    stored = stored_groups(conn, batch)
    revisions, approvals = _revisions(conn, batch), _approvals(conn, batch)
    if stored_exact(conn, batch) and approvals == [approval_row(batch, approval)]:
        return False
    if any(stored.values()) or revisions or approvals or verify_only:
        raise ValueError(f"stored {batch.name} conflicts with the exact revision")
    _require_locators(
        conn, wanted["char_ranges"], wanted["event_ranges"], wanted["place_ranges"]
    )
    _require_aliases(conn, wanted["char_ranges"])
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO source.revision VALUES (%s,%s,%s,%s)",
            revision_rows(batch),
        )
        cursor.executemany(
            "INSERT INTO source.publication_approval VALUES (%s,%s,%s,%s,%s,%s,%s)",
            [approval_row(batch, approval)],
        )
        cursor.executemany(
            "INSERT INTO atlas.person VALUES (%s,%s,%s,%s,%s)", wanted["people"]
        )
        cursor.executemany(
            "INSERT INTO atlas.person_alias VALUES (%s,%s,%s)", wanted["aliases"]
        )
        cursor.executemany(
            "INSERT INTO atlas.character_passage VALUES (%s,%s,%s,%s,%s)",
            wanted["char_passages"],
        )
        cursor.executemany(
            """
            INSERT INTO atlas.character_range
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            wanted["char_ranges"],
        )
        cursor.executemany(
            "INSERT INTO atlas.event VALUES (%s,%s,%s,%s,%s,%s)", wanted["events"]
        )
        cursor.executemany(
            "INSERT INTO atlas.event_passage VALUES (%s,%s,%s,%s)",
            wanted["event_passages"],
        )
        cursor.executemany(
            "INSERT INTO atlas.event_range VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            wanted["event_ranges"],
        )
        cursor.executemany(
            "INSERT INTO atlas.event_role VALUES (%s,%s,%s,%s,%s)",
            wanted["event_roles"],
        )
        cursor.executemany(
            "INSERT INTO atlas.place VALUES (%s,%s,%s)", wanted["places"]
        )
        cursor.executemany(
            "INSERT INTO atlas.place_profile VALUES (%s,%s,%s,%s,%s,%s,%s)",
            wanted["profiles"],
        )
        for row in wanted["locations"]:
            cursor.execute(
                """
                INSERT INTO atlas.location (
                    place_id, source_id, source_version, locator, attribution,
                    license, role, status, reason, period_label, valid_years,
                    geometry, accuracy_m, source_revision, retrieved_on
                ) VALUES (
                    %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                    CASE WHEN %s::float8 IS NULL THEN NULL
                         ELSE ST_SetSRID(ST_MakePoint(%s,%s), 4326) END,
                    %s,%s,%s
                )
                """,
                (*row[:11], row[11], row[11], row[12], row[13], row[14], row[15]),
            )
        cursor.executemany(
            "INSERT INTO atlas.place_passage VALUES (%s,%s,%s,%s)",
            wanted["place_passages"],
        )
        cursor.executemany(
            "INSERT INTO atlas.place_range VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            wanted["place_ranges"],
        )
        cursor.executemany(
            "INSERT INTO atlas.place_role VALUES (%s,%s,%s,%s,%s)",
            wanted["place_roles"],
        )
        cursor.executemany(
            """
            INSERT INTO atlas.event_time (
                event_id, source_id, source_version, locator, axis, years,
                month, day, precision, certainty
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            wanted["times"],
        )
    if not stored_exact(conn, batch):
        raise ValueError(f"{batch.name} insert did not reproduce the exact revision")
    return True


def run(
    conn: Connection,
    batch: Batch,
    proposal: dict[str, Any],
    approval: dict[str, str],
    layers: tuple[dict[str, Any], dict[str, Any], dict[str, Any]],
    *,
    dry_run: bool = True,
    verify_only: bool = False,
) -> tuple[bool, bytes]:
    from sacra73 import atlas_load as atlas
    from sacra73 import relations

    atlas.check_approvals()
    result: tuple[bool, bytes]
    with conn.transaction(force_rollback=dry_run or verify_only):
        conn.execute("SET LOCAL statement_timeout = '60s'")
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            ("s73.atlas.layers",),
        )
        if conn.execute("SELECT current_user").fetchone() != ("s73_owner",):
            raise PermissionError(f"{batch.name} changes require the owner")
        before = atlas.load(conn, *layers, verify_only=True)
        inserted = apply(conn, batch, proposal, approval, verify_only=verify_only)
        after = atlas.load(conn, *layers, verify_only=True)
        if before.database_sha256 != after.database_sha256:
            raise ValueError("approved Atlas layers changed")
        result = inserted, relations.project(conn)
    return result


def main(batch: Batch, description: str | None) -> None:
    from sacra73 import atlas_load as atlas

    parser = argparse.ArgumentParser(description=description)
    for name in (
        "proposal",
        "approval",
        "characters",
        "events",
        "places",
        "output",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="commit the append")
    mode.add_argument("--verify", action="store_true", help="require the exact rows")
    args = parser.parse_args()
    output = args.output.resolve()
    if (
        output.is_relative_to(atlas.ROOT)
        or output.exists()
        or output.parent.stat().st_mode & 0o077
    ):
        raise ValueError("use a new file in a private directory outside the repository")
    proposal = read_proposal(batch, args.proposal)
    approval = read_approval(batch, args.approval)
    layers = (
        atlas.read_proposal(
            args.characters,
            expected_sha256=atlas.CHARACTERS_SHA256,
            schema="s73.characters/1",
        ),
        atlas.read_proposal(
            args.events, expected_sha256=atlas.EVENTS_SHA256, schema="s73.events/1"
        ),
        atlas.read_proposal(
            args.places, expected_sha256=atlas.PLACES_SHA256, schema="s73.places/1"
        ),
    )
    with psycopg.connect(
        host="127.0.0.1",
        hostaddr="127.0.0.1",
        port=args.port,
        dbname="sacra73",
        user="s73_owner",
        connect_timeout=5,
    ) as conn:
        inserted, data = run(
            conn,
            batch,
            proposal,
            approval,
            layers,
            dry_run=not args.apply,
            verify_only=args.verify,
        )
    with output.open("xb") as handle:
        output.chmod(0o600)
        handle.write(data)
    action = "apply" if args.apply else "verify" if args.verify else "rollback"
    print(action, "append" if inserted else "NOOP", digest(data))
