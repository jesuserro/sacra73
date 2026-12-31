# SPDX-License-Identifier: Apache-2.0
"""Append the pinned childhood Atlas identities after the approved layers.

The loader accepts one exact proposal and one exact approval record. It adds
new people, events and places with their native ranges and documented roles.
It never updates or deletes original rows. An exact replay is a no-op; a
partial, tampered or unexpected revision fails closed. The default run rolls
back.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

import psycopg

from sacra73.geography import compact_json, digest

Connection = psycopg.Connection[tuple[object, ...]]
Row = tuple[object, ...]

SCHEMA = "s73.infancia/1"
APPROVAL_SCHEMA = "s73.infancia-approval/1"
PROPOSAL_ID = ("s73.infancia", "1")
PROPOSAL_SHA256 = "3531caf31fcd185aad157fc42e80e45917c893c923df17c346ef0618e80c89f1"
SCOPE_PATH = "releases/v0.14.1-infancia-scope.json"
LICENSE = "Original Sacra73 descriptions CC-BY-4.0; factual metadata CC0-1.0"
SOURCE = PROPOSAL_ID
PRIOR = {
    "characters_sha256": (
        "b333bdb7ca50667868d984fb7443a445832e9a438e2195c2c0ee232e4e038ec2"
    ),
    "events_sha256": "b94ec5bae9c5f92942de5b6e2f35813821aecf891e705ba58fd688859f127644",
    "places_sha256": "bc2e6dfb9af2d413ae2b07abf82ffad907cb27fd44bd31cedaed4690223a211f",
}
PERSON_IDS = (
    "joseph-husband",
    "elizabeth",
    "zacharias",
    "simeon",
    "anna",
    "herod-great",
)
EVENT_IDS = (
    "visitacion",
    "visita-de-los-magos",
    "presentacion-en-el-templo",
    "huida-a-egipto",
    "hallazgo-en-el-templo",
)
PLACE_IDS = ("egipto", "templo-de-jerusalen")
ALIAS_TOKEN = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*", re.UNICODE)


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


def read_proposal(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if digest(raw) != PROPOSAL_SHA256:
        raise ValueError("infancia proposal checksum mismatch")
    value = cast(dict[str, Any], json.loads(raw))
    check_proposal(value)
    if compact_json(value) != raw:
        raise ValueError("infancia proposal is not the approved compact JSON")
    return value


def check_proposal(value: dict[str, Any]) -> None:
    from sacra73 import atlas_load as atlas

    if value.get("schema") != SCHEMA or value.get("coverage") != "partial":
        raise ValueError("unexpected infancia proposal identity")
    if value.get("sources") != atlas.SOURCE_PINS or value.get("prior") != PRIOR:
        raise ValueError("infancia proposal source pins mismatch")
    if tuple(row["id"] for row in value["characters"]) != PERSON_IDS:
        raise ValueError("unexpected infancia character identities")
    if tuple(row["id"] for row in value["events"]) != EVENT_IDS:
        raise ValueError("unexpected infancia event identities")
    if tuple(row["id"] for row in value["places"]) != PLACE_IDS:
        raise ValueError("unexpected infancia place identities")


def read_approval(path: Path) -> dict[str, str]:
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
        or value["schema"] != APPROVAL_SCHEMA
        or value["status"] != "approved-scoped"
        or value["proposal_sha256"] != PROPOSAL_SHA256
        or not value["decision"].strip()
        or not value["reviewer"].strip()
    ):
        raise PermissionError("infancia approval is not an exact scoped grant")
    datetime.date.fromisoformat(value["decided_on"])
    return value


def records(proposal: dict[str, Any]) -> dict[str, list[Row]]:
    from sacra73 import atlas_load as atlas

    people: list[Row] = []
    aliases: list[Row] = []
    char_passages: list[Row] = []
    char_ranges: list[Row] = []
    seen_alias: set[tuple[str, str, str]] = set()
    for offset, person in enumerate(proposal["characters"], 19):
        person_id = _text(person["id"], "person id")
        people.append(
            (
                person_id,
                _text(person["name"], "person name"),
                *SOURCE,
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
    known_people = set(atlas.PERSON_IDS) | set(PERSON_IDS)
    for offset, event in enumerate(proposal["events"], 15):
        event_id = _text(event["id"], "event id")
        events.append(
            (
                event_id,
                _text(event["title"], "event title"),
                _text(event["summary"], "event summary"),
                *SOURCE,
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
                *SOURCE,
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
    known_events = set(atlas.EVENT_IDS) | set(EVENT_IDS)
    for offset, place in enumerate(proposal["places"], 13):
        place_id = _text(place["id"], "place id")
        status = _text(place["status"], "place status")
        reason = _text(place["reason"], "place reason")
        if place["location"] is not None or status == "located":
            raise ValueError(f"infancia place must stay unlocated: {place_id}")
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
                *SOURCE,
                offset,
            )
        )
        locations.append(
            (
                place_id,
                *SOURCE,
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


def revision_rows() -> list[Row]:
    return [(*PROPOSAL_ID, PROPOSAL_SHA256, SCOPE_PATH)]


def approval_row(approval: dict[str, str]) -> Row:
    return (
        *PROPOSAL_ID,
        "postgis-infancia",
        LICENSE,
        approval["reviewer"],
        approval["decided_on"],
        f"{approval['decision']} {PROPOSAL_SHA256}",
    )


def stored_groups(conn: Connection) -> dict[str, list[Row]]:
    people = conn.execute(
        """
        SELECT person_id, name, source_id, source_version, position
        FROM atlas.person WHERE source_id = %s
        ORDER BY position
        """,
        (SOURCE[0],),
    ).fetchall()
    ids = [row[0] for row in people]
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
            (SOURCE[0],),
        ).fetchall(),
        "event_passages": _by_ids(
            conn,
            "SELECT * FROM atlas.event_passage WHERE event_id = ANY(%s) "
            'ORDER BY event_id COLLATE "C", position',
            list(EVENT_IDS),
        ),
        "event_ranges": _by_ids(
            conn,
            "SELECT * FROM atlas.event_range WHERE event_id = ANY(%s) "
            'ORDER BY event_id COLLATE "C", passage_position, edition_position',
            list(EVENT_IDS),
        ),
        "event_roles": _by_ids(
            conn,
            "SELECT * FROM atlas.event_role WHERE event_id = ANY(%s) "
            'ORDER BY event_id COLLATE "C", passage_position, position',
            list(EVENT_IDS),
        ),
        "times": conn.execute(
            """
            SELECT event_id, source_id, source_version, locator, axis, years::text,
                   month, day, precision, certainty
            FROM atlas.event_time
            WHERE source_id = %s
            ORDER BY event_id COLLATE "C"
            """,
            (SOURCE[0],),
        ).fetchall(),
        "places": _by_ids(
            conn,
            "SELECT * FROM atlas.place WHERE place_id = ANY(%s) "
            'ORDER BY place_id COLLATE "C"',
            list(PLACE_IDS),
        ),
        "profiles": conn.execute(
            """
            SELECT place_id, summary, status, reason, source_id,
                   source_version, position
            FROM atlas.place_profile WHERE source_id = %s
            ORDER BY position
            """,
            (SOURCE[0],),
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
            (SOURCE[0],),
        ).fetchall(),
        "place_passages": _by_ids(
            conn,
            "SELECT * FROM atlas.place_passage WHERE place_id = ANY(%s) "
            'ORDER BY place_id COLLATE "C", position',
            list(PLACE_IDS),
        ),
        "place_ranges": _by_ids(
            conn,
            "SELECT * FROM atlas.place_range WHERE place_id = ANY(%s) "
            'ORDER BY place_id COLLATE "C", passage_position, edition_position',
            list(PLACE_IDS),
        ),
        "place_roles": _by_ids(
            conn,
            "SELECT * FROM atlas.place_role WHERE place_id = ANY(%s) "
            'ORDER BY place_id COLLATE "C", passage_position, position',
            list(PLACE_IDS),
        ),
    }


def _by_ids(conn: Connection, query: str, ids: Sequence[object]) -> list[Row]:
    if not ids:
        return []
    return conn.execute(cast(Any, query), (list(ids),)).fetchall()


def _present(groups: dict[str, list[Row]]) -> tuple[bool, ...]:
    return tuple(bool(rows) for rows in groups.values())


def exact(conn: Connection, proposal: dict[str, Any]) -> bool:
    from sacra73.atlas_load import table_sorted

    wanted = records(proposal)
    stored = stored_groups(conn)
    return all(
        table_sorted([tuple(_plain(item) for item in row) for row in stored[key]])
        == table_sorted([tuple(_plain(item) for item in row) for row in wanted[key]])
        for key in wanted
    )


def identity_exact(conn: Connection) -> bool:
    """True only when the infancia revision and identity set are complete."""
    revision = conn.execute(
        """
        SELECT source_id, version, sha256, provenance_uri FROM source.revision
        WHERE (source_id, version) = (%s, %s)
        """,
        PROPOSAL_ID,
    ).fetchall()
    people = conn.execute(
        """
        SELECT person_id FROM atlas.person
        WHERE source_id = %s ORDER BY position
        """,
        (SOURCE[0],),
    ).fetchall()
    events = conn.execute(
        """
        SELECT event_id FROM atlas.event
        WHERE source_id = %s ORDER BY position
        """,
        (SOURCE[0],),
    ).fetchall()
    places = conn.execute(
        """
        SELECT place_id FROM atlas.place_profile
        WHERE source_id = %s ORDER BY position
        """,
        (SOURCE[0],),
    ).fetchall()
    totals = conn.execute(
        """
        SELECT
          (SELECT count(*) FROM atlas.person),
          (SELECT count(*) FROM atlas.event),
          (SELECT count(*) FROM atlas.place)
        """
    ).fetchone()
    return (
        revision == revision_rows()
        and tuple(row[0] for row in people) == PERSON_IDS
        and tuple(row[0] for row in events) == EVENT_IDS
        and tuple(row[0] for row in places) == PLACE_IDS
        and totals == (24, 19, 14)
    )


def strip_tables(actual: tuple[list[Row], ...]) -> tuple[list[Row], ...]:
    people, events, places = set(PERSON_IDS), set(EVENT_IDS), set(PLACE_IDS)
    kept: list[list[Row]] = []
    for index, rows in enumerate(actual):
        if index in {0, 1, 2, 3}:
            kept.append([row for row in rows if row[0] not in people])
        elif index in {4, 5, 6, 7, 8, 15}:
            kept.append([row for row in rows if row[0] not in events])
        elif index in {9, 10, 11, 12, 13, 14}:
            kept.append([row for row in rows if row[0] not in places])
        else:
            kept.append(list(rows))
    return tuple(kept)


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
    proposal: dict[str, Any],
    approval: dict[str, str],
    *,
    verify_only: bool = False,
) -> bool:
    wanted = records(proposal)
    stored = stored_groups(conn)
    revisions = conn.execute(
        """
        SELECT source_id, version, sha256, provenance_uri FROM source.revision
        WHERE (source_id, version) = (%s, %s)
        """,
        PROPOSAL_ID,
    ).fetchall()
    approvals = conn.execute(
        """
        SELECT source_id, version, format, license, reviewer, decided_on::text, scope
        FROM source.publication_approval
        WHERE (source_id, version) = (%s, %s)
        """,
        PROPOSAL_ID,
    ).fetchall()
    complete = (
        exact(conn, proposal)
        and revisions == revision_rows()
        and approvals == [approval_row(approval)]
    )
    if complete:
        return False
    present = _present(stored)
    if any(present) or revisions or approvals or verify_only:
        raise ValueError("stored infancia conflicts with the exact revision")
    _require_locators(
        conn, wanted["char_ranges"], wanted["event_ranges"], wanted["place_ranges"]
    )
    _require_aliases(conn, wanted["char_ranges"])
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO source.revision VALUES (%s,%s,%s,%s)", revision_rows()
        )
        cursor.executemany(
            "INSERT INTO source.publication_approval VALUES (%s,%s,%s,%s,%s,%s,%s)",
            [approval_row(approval)],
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
    if not exact(conn, proposal):
        raise ValueError("infancia insert did not reproduce the exact revision")
    return True


def run(
    conn: Connection,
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
            raise PermissionError("infancia changes require the owner")
        before = atlas.load(conn, *layers, verify_only=True)
        inserted = apply(conn, proposal, approval, verify_only=verify_only)
        after = atlas.load(conn, *layers, verify_only=True)
        if before.database_sha256 != after.database_sha256:
            raise ValueError("approved Atlas layers changed")
        result = inserted, relations.project(conn)
    return result


def main() -> None:
    from sacra73 import atlas_load as atlas

    parser = argparse.ArgumentParser(description=__doc__)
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
    proposal = read_proposal(args.proposal)
    approval = read_approval(args.approval)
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


if __name__ == "__main__":
    main()
