# SPDX-License-Identifier: Apache-2.0
"""Load the approved character, event and place Atlas layers into PostgreSQL.

The loader reads the pinned private proposals and their scoped approvals.
Native locators stay edition-specific. Verse wording is never copied. Unknown
event dates stay null. Only the three approved Pleiades points receive geometry.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, LiteralString, cast

import psycopg
from psycopg import sql

from sacra73 import chronology, geography
from sacra73.catalogue import json_bytes
from sacra73.torres_load import KEY as TA_KEY
from sacra73.webc_load import KEY as WEBC_KEY

ROOT = Path(__file__).resolve().parents[2]
Connection = psycopg.Connection[tuple[object, ...]]
Row = tuple[object, ...]
EDITIONS = ("es-torres-amat-1884", "webc")
EDITION_KEYS = {
    "es-torres-amat-1884": TA_KEY,
    "webc": WEBC_KEY,
}
SOURCE_PINS = {
    "es-torres-amat-1884": (
        "9eee3175e3ceb54e4dd7d0dcfd66934f6b5ceefb49c76cbc71afd2625516adf1"
    ),
    "webc": "6cf50e89acea4a906d62476877e90aede4fea828fcc57a2942f37ea4cedbcda6",
}
CHARACTERS_SHA256 = "b333bdb7ca50667868d984fb7443a445832e9a438e2195c2c0ee232e4e038ec2"
EVENTS_SHA256 = "b94ec5bae9c5f92942de5b6e2f35813821aecf891e705ba58fd688859f127644"
PLACES_SHA256 = "bc2e6dfb9af2d413ae2b07abf82ffad907cb27fd44bd31cedaed4690223a211f"
APPROVALS = {
    "characters": (
        ROOT / "releases/v0.12.2-characters-approval.json",
        "da333d7251f0eb3d7e92f575aedc14cc37b799072f5a0a9b88261b1b1bc49586",
        "S73-20261230-CHARACTERS-02",
        CHARACTERS_SHA256,
    ),
    "events": (
        ROOT / "releases/v0.12.3-events-approval.json",
        "45c6c18fbe9f891bd9578ac51220a9c85fe7ef456f5ba92ae93f3a589f694ad0",
        "S73-20261230-EVENTS-01",
        EVENTS_SHA256,
    ),
    "places": (
        ROOT / "releases/v0.12.4-places-approval.json",
        "0865ad049c8162e35adc2348f84ad5eeadd09ee50ef05a1395cd11573cefb6df",
        "S73-20261230-PLACES-01",
        PLACES_SHA256,
    ),
}
LAYERS = {
    "characters": ("s73.characters", "2", CHARACTERS_SHA256, "s73.characters/1"),
    "events": ("s73.events", "1", EVENTS_SHA256, "s73.events/1"),
    "places": ("s73.places", "1", PLACES_SHA256, "s73.places/1"),
}
PERSON_IDS = (
    "melchizedek",
    "abraham",
    "moses",
    "david",
    "adam",
    "noah",
    "isaac",
    "jacob",
    "joseph-egypt",
    "elijah",
    "isaiah",
    "jonah",
    "daniel",
    "mary-mother",
    "john-baptist",
    "peter",
    "paul",
    "jesus-christ",
)
EVENT_IDS = (
    "creacion",
    "diluvio",
    "sacrificio-de-isaac",
    "pascua-de-egipto",
    "cruce-del-mar",
    "serpiente-de-bronce",
    "jonas-y-el-pez",
    "anunciacion",
    "nacimiento",
    "bautismo",
    "transfiguracion",
    "crucifixion",
    "resurreccion",
    "pentecostes",
)
PLACE_IDS = (
    "belen",
    "nazaret",
    "jerusalen",
    "cafarnaum",
    "betania-cerca-de-jerusalen",
    "betania-al-otro-lado-del-jordan",
    "rio-jordan",
    "mar-de-galilea",
    "judea",
    "samaria",
    "cedron",
    "hermon",
)
POINTS = {
    "nazaret": (35.300148, 32.701029),
    "jerusalen": (35.234156, 31.776679),
    "cafarnaum": (35.576348, 32.881123),
}
PLEIADES = {
    "nazaret": {
        "place_id": "678299",
        "location_id": "darmc-location-13888",
        "uri": "https://pleiades.stoa.org/places/678299/darmc-location-13888",
        "revision": "2020-04-07T18:19:52Z",
        "retrieved": "2026-12-30",
        "sha256": "7a75d7f7f29630f9d60472d05a4c63a6d1c1817d501228d9c8ee081c89387d47",
        "accuracy_m": 10,
        "attribution": (
            "J.P. Brown, E.M. Meyers, DARMC, R. Talbert, T. Elliott, S. Gillies"
        ),
        "license": "CC-BY-3.0",
    },
    "jerusalen": {
        "place_id": "687928",
        "location_id": "darmc-location-18044",
        "uri": "https://pleiades.stoa.org/places/687928/darmc-location-18044",
        "revision": "2026-01-24T20:49:33Z",
        "retrieved": "2026-12-30",
        "sha256": "e816491b3e470d52fd50c9725e00e4917ce6a6359348b1658bdce3e2fd5dfa45",
        "accuracy_m": 10,
        "attribution": "B. Isaac, DARMC, R. Talbert, T. Elliott, S. Gillies",
        "license": "CC-BY-3.0",
    },
    "cafarnaum": {
        "place_id": "678231",
        "location_id": "darmc-location-13090",
        "uri": "https://pleiades.stoa.org/places/678231/darmc-location-13090",
        "revision": "2025-09-16T01:22:59Z",
        "retrieved": "2026-12-30",
        "sha256": "08e3bef92e1541adfe95b11b220798ea1d6315eddf208d904b8edfc5be263e5f",
        "accuracy_m": 10,
        "attribution": (
            "J.P. Brown, E.M. Meyers, DARMC, R. Talbert, T. Elliott, S. Gillies"
        ),
        "license": "CC-BY-3.0",
    },
}
EXPECTED = {
    "people": 18,
    "character_rows": 95,
    "character_ranges": 190,
    "character_reader_links": 342,
    "events": 14,
    "event_rows": 30,
    "event_ranges": 60,
    "event_roles": 37,
    "event_connections": 3,
    "places": 12,
    "place_rows": 18,
    "place_ranges": 36,
    "place_reader_links": 50,
    "place_people": 10,
    "place_events": 4,
    "representative_points": 3,
    "null_geometry": 9,
    "unknown_dates": 14,
}
TABLES: tuple[tuple[str, LiteralString], ...] = (
    ("person", "position"),
    (
        "person_alias",
        'person_id COLLATE "C", edition_id COLLATE "C", alias COLLATE "C"',
    ),
    ("character_passage", 'person_id COLLATE "C", position'),
    ("character_range", 'person_id COLLATE "C", passage_position, edition_position'),
    ("event", "position"),
    ("event_passage", 'event_id COLLATE "C", position'),
    ("event_range", 'event_id COLLATE "C", passage_position, edition_position'),
    ("event_role", 'event_id COLLATE "C", passage_position, position'),
    ("event_connection", 'event_id COLLATE "C", passage_position'),
    ("place", 'place_id COLLATE "C"'),
    ("place_profile", "position"),
    (
        "location",
        'place_id COLLATE "C", source_id COLLATE "C", source_version COLLATE "C"',
    ),
    ("place_passage", 'place_id COLLATE "C", position'),
    ("place_range", 'place_id COLLATE "C", passage_position, edition_position'),
    ("place_role", 'place_id COLLATE "C", passage_position, position'),
    ("event_time", 'event_id COLLATE "C", source_id COLLATE "C"'),
)
LOCATION_SELECT = """
    SELECT place_id, source_id, source_version, locator, attribution, license,
           role, status, reason, period_label, valid_years::text,
           CASE WHEN GeometryType(geometry) = 'POINT' THEN ST_X(geometry) END,
           CASE WHEN GeometryType(geometry) = 'POINT' THEN ST_Y(geometry) END,
           accuracy_m, source_revision, retrieved_on::text
    FROM atlas.location
    ORDER BY place_id COLLATE "C", source_id COLLATE "C", source_version COLLATE "C"
"""
EVENT_TIME_SELECT = """
    SELECT event_id, source_id, source_version, locator, axis, years::text,
           month, day, precision, certainty
    FROM atlas.event_time
    ORDER BY event_id COLLATE "C", source_id COLLATE "C"
"""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compact_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or value.strip() != value:
        raise ValueError(f"invalid {field}")
    return value


def _edition_key(edition: str) -> tuple[str, str, str]:
    try:
        return EDITION_KEYS[edition]
    except KeyError as exc:
        raise ValueError(f"unexpected edition: {edition}") from exc


def read_proposal(path: Path, *, expected_sha256: str, schema: str) -> dict[str, Any]:
    raw = path.read_bytes()
    if digest(raw) != expected_sha256:
        raise ValueError("Atlas proposal checksum mismatch")
    value = cast(dict[str, Any], json.loads(raw))
    if compact_json(value) != raw:
        raise ValueError("Atlas proposal is not the approved compact JSON")
    if value.get("schema") != schema or value.get("coverage") != "partial":
        raise ValueError("unexpected Atlas proposal identity")
    sources = value.get("sources")
    if sources != SOURCE_PINS:
        raise ValueError("Atlas proposal source pins mismatch")
    return value


def check_approvals(
    *, approvals: dict[str, tuple[Path, str, str, str]] | None = None
) -> None:
    for layer, (path, expected, decision, proposal) in (
        APPROVALS if approvals is None else approvals
    ).items():
        raw = path.read_bytes()
        if digest(raw) != expected:
            raise ValueError(f"{layer} approval checksum mismatch")
        record = cast(dict[str, Any], json.loads(raw))
        rights = cast(dict[str, Any], record.get("rights_decision"))
        if (
            record.get("status") != "approved-scoped"
            or record.get("decision") != decision
            or record.get("proposal_sha256") != proposal
            or rights.get("status") != "approved"
            or rights.get("dataset_export") != "denied"
        ):
            raise ValueError(f"{layer} approval is not the scoped grant")
        terms = cast(dict[str, Any], rights.get("terms"))
        if not any("CC-BY-4.0" in str(item) for item in terms.values()):
            raise ValueError(f"{layer} approval is missing CC-BY-4.0")


def _reader_links(first: str, last: str) -> int:
    return 1 + int(first != last)


def character_records(
    proposal: dict[str, Any], *, expected: dict[str, int] | None = None
) -> tuple[list[Row], list[Row], list[Row], list[Row], dict[str, int]]:
    people_in = cast(list[dict[str, Any]], proposal["characters"])
    if expected is None and tuple(person["id"] for person in people_in) != PERSON_IDS:
        raise ValueError("unexpected character identity list")
    source = LAYERS["characters"][:2]
    people: list[Row] = []
    aliases: list[Row] = []
    passages: list[Row] = []
    ranges: list[Row] = []
    seen_alias: set[tuple[str, str, str]] = set()
    reader_links = 0
    for position, person in enumerate(people_in, 1):
        person_id = _text(person["id"], "person id")
        people.append(
            (person_id, _text(person["name"], "person name"), *source, position)
        )
        for passage_position, row in enumerate(
            cast(list[dict[str, Any]], person["passages"]), 1
        ):
            passages.append(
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
            references = cast(list[dict[str, Any]], row["references"])
            if [ref["edition"] for ref in references] != list(EDITIONS):
                raise ValueError("character ranges must keep Torres then WEBC order")
            for edition_position, ref in enumerate(references, 1):
                first = _text(ref["first"], "first locator")
                last = _text(ref["last"], "last locator")
                alias = ref["alias"]
                if alias is not None:
                    alias = _text(alias, "alias")
                    key = (person_id, str(ref["edition"]), alias)
                    if key not in seen_alias:
                        aliases.append(key)
                        seen_alias.add(key)
                reader_links += _reader_links(first, last)
                ranges.append(
                    (
                        person_id,
                        passage_position,
                        edition_position,
                        *_edition_key(str(ref["edition"])),
                        first,
                        last,
                        alias,
                    )
                )
    counts = {
        "people": len(people),
        "character_rows": len(passages),
        "character_ranges": len(ranges),
        "character_reader_links": reader_links,
    }
    _expect(counts, expected)
    return people, aliases, passages, ranges, counts


def event_records(
    proposal: dict[str, Any],
    *,
    characters_sha256: str = CHARACTERS_SHA256,
    expected: dict[str, int] | None = None,
) -> tuple[
    list[Row], list[Row], list[Row], list[Row], list[Row], list[Row], dict[str, int]
]:
    if proposal.get("characters_sha256") != characters_sha256:
        raise ValueError("events proposal characters pin mismatch")
    events_in = cast(list[dict[str, Any]], proposal["events"])
    if expected is None and tuple(event["id"] for event in events_in) != EVENT_IDS:
        raise ValueError("unexpected event identity list")
    source = LAYERS["events"][:2]
    events: list[Row] = []
    passages: list[Row] = []
    ranges: list[Row] = []
    roles: list[Row] = []
    connections: list[Row] = []
    times: list[Row] = []
    reader_links = 0
    for position, event in enumerate(events_in, 1):
        event_id = _text(event["id"], "event id")
        events.append(
            (
                event_id,
                _text(event["title"], "event title"),
                _text(event["summary"], "event summary"),
                *source,
                position,
            )
        )
        first_locator = None
        for passage_position, row in enumerate(
            cast(list[dict[str, Any]], event["passages"]), 1
        ):
            passages.append(
                (
                    event_id,
                    passage_position,
                    _text(row["kind"], "event kind"),
                    _text(row["description"], "event description"),
                )
            )
            references = cast(list[dict[str, Any]], row["references"])
            if [ref["edition"] for ref in references] != list(EDITIONS):
                raise ValueError("event ranges must keep Torres then WEBC order")
            for edition_position, ref in enumerate(references, 1):
                first = _text(ref["first"], "first locator")
                last = _text(ref["last"], "last locator")
                if first_locator is None:
                    first_locator = first
                reader_links += _reader_links(first, last)
                ranges.append(
                    (
                        event_id,
                        passage_position,
                        edition_position,
                        *_edition_key(str(ref["edition"])),
                        first,
                        last,
                    )
                )
            for role_position, person in enumerate(
                cast(list[dict[str, Any]], row["people"]), 1
            ):
                roles.append(
                    (
                        event_id,
                        passage_position,
                        role_position,
                        _text(person["id"], "role person"),
                        _text(person["role"], "role"),
                    )
                )
            if "connection" in row:
                connections.append(
                    (event_id, passage_position, _text(row["connection"], "connection"))
                )
        if first_locator is None:
            raise ValueError(f"event has no native range: {event_id}")
        times.append(
            (
                event_id,
                *source,
                first_locator,
                None,
                None,
                None,
                None,
                "unknown",
                "unknown",
            )
        )
    counts = {
        "events": len(events),
        "event_rows": len(passages),
        "event_ranges": len(ranges),
        "event_reader_links": reader_links,
        "event_roles": len(roles),
        "event_connections": len(connections),
        "unknown_dates": len(times),
    }
    _expect(counts, expected)
    return events, passages, ranges, roles, connections, times, counts


def place_records(
    proposal: dict[str, Any],
    *,
    characters_sha256: str = CHARACTERS_SHA256,
    events_sha256: str = EVENTS_SHA256,
    expected: dict[str, int] | None = None,
) -> tuple[
    list[Row],
    list[Row],
    list[Row],
    list[Row],
    list[Row],
    list[Row],
    dict[str, int],
]:
    if proposal.get("characters_sha256") != characters_sha256:
        raise ValueError("places proposal characters pin mismatch")
    if proposal.get("events_sha256") != events_sha256:
        raise ValueError("places proposal events pin mismatch")
    places_in = cast(list[dict[str, Any]], proposal["places"])
    if expected is None and tuple(place["id"] for place in places_in) != PLACE_IDS:
        raise ValueError("unexpected place identity list")
    source = LAYERS["places"][:2]
    places: list[Row] = []
    profiles: list[Row] = []
    locations: list[Row] = []
    passages: list[Row] = []
    ranges: list[Row] = []
    roles: list[Row] = []
    reader_links = 0
    people_links = 0
    event_links = 0
    points = 0
    null_geometry = 0
    for position, place in enumerate(places_in, 1):
        place_id = _text(place["id"], "place id")
        status = _text(place["status"], "place status")
        reason = place["reason"]
        if reason is not None:
            reason = _text(reason, "place reason")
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
                *source,
                position,
            )
        )
        location = place["location"]
        if location is None:
            if status == "located" or reason is None:
                raise ValueError(f"unlocated place is missing a reason: {place_id}")
            locations.append(
                (
                    place_id,
                    *source,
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
            null_geometry += 1
        else:
            record = cast(dict[str, Any], location)
            expected_record = PLEIADES.get(place_id)
            geometry = cast(dict[str, Any], record["geometry"])
            coords = cast(list[float], geometry["coordinates"])
            if expected is None and (
                expected_record is None
                or any(record[key] != expected_record[key] for key in expected_record)
                or geometry.get("type") != "Point"
                or tuple(coords) != POINTS[place_id]
                or record.get("role") != "modern_representative"
            ):
                raise ValueError(f"unexpected Pleiades record: {place_id}")
            if expected is not None and (
                geometry.get("type") != "Point" or len(coords) != 2
            ):
                raise ValueError(f"fixture geometry must be a Point: {place_id}")
            locations.append(
                (
                    place_id,
                    "pleiades",
                    str(record["location_id"]),
                    str(record["uri"]),
                    str(record["attribution"]),
                    str(record["license"]),
                    str(record["role"]),
                    status,
                    reason,
                    None,
                    None,
                    float(coords[0]),
                    float(coords[1]),
                    record["accuracy_m"],
                    str(record["revision"]),
                    str(record["retrieved"]),
                )
            )
            points += 1
        for passage_position, row in enumerate(
            cast(list[dict[str, Any]], place["passages"]), 1
        ):
            event_id = row["event"]
            if event_id is not None:
                event_id = _text(event_id, "place event")
                event_links += 1
            passages.append(
                (place_id, passage_position, _text(row["role"], "place role"), event_id)
            )
            references = cast(list[dict[str, Any]], row["references"])
            if [ref["edition"] for ref in references] != list(EDITIONS):
                raise ValueError("place ranges must keep Torres then WEBC order")
            for edition_position, ref in enumerate(references, 1):
                first = _text(ref["first"], "first locator")
                last = _text(ref["last"], "last locator")
                reader_links += _reader_links(first, last)
                ranges.append(
                    (
                        place_id,
                        passage_position,
                        edition_position,
                        *_edition_key(str(ref["edition"])),
                        first,
                        last,
                    )
                )
            for role_position, person in enumerate(
                cast(list[dict[str, Any]], row["people"]), 1
            ):
                people_links += 1
                roles.append(
                    (
                        place_id,
                        passage_position,
                        role_position,
                        _text(person["id"], "place person"),
                        _text(person["role"], "place person role"),
                    )
                )
    counts = {
        "places": len(places),
        "place_rows": len(passages),
        "place_ranges": len(ranges),
        "place_reader_links": reader_links,
        "place_people": people_links,
        "place_events": event_links,
        "representative_points": points,
        "null_geometry": null_geometry,
    }
    _expect(counts, expected)
    return places, profiles, locations, passages, ranges, roles, counts


def _expect(counts: dict[str, int], expected: dict[str, int] | None) -> None:
    target = EXPECTED if expected is None else expected
    for key, value in counts.items():
        if key in target and target[key] != value:
            raise ValueError(f"unexpected coverage: {key}={value}")


def snapshot_digest(groups: Sequence[Sequence[Row]]) -> str:
    hasher = hashlib.sha256()
    for rows in groups:
        for row in rows:
            hasher.update(json_bytes([_plain(item) for item in row]))
    return hasher.hexdigest()


def _plain(value: object) -> object:
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral() else float(value)
    if isinstance(value, float):
        return value
    return value


def authorize(conn: Connection) -> None:
    """Register the approved Atlas artifacts and Pleiades records as owner."""
    check_approvals()
    with conn.transaction():
        for layer, (source_id, version, sha256, schema) in LAYERS.items():
            _, approval_sha, decision, _ = APPROVALS[layer]
            conn.execute(
                "INSERT INTO source.revision VALUES (%s, %s, %s, %s)",
                (
                    source_id,
                    version,
                    sha256,
                    f"releases/{path_for_approval(layer)}",
                ),
            )
            conn.execute(
                """
                INSERT INTO atlas.layer_authorization
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    layer,
                    source_id,
                    version,
                    sha256,
                    approval_sha,
                    decision,
                    schema,
                    "partial",
                ),
            )
        for record in PLEIADES.values():
            conn.execute(
                "INSERT INTO source.revision VALUES (%s, %s, %s, %s)",
                (
                    "pleiades",
                    record["location_id"],
                    record["sha256"],
                    record["uri"],
                ),
            )


def path_for_approval(layer: str) -> str:
    return {
        "characters": "v0.12.2-characters-approval.json",
        "events": "v0.12.3-events-approval.json",
        "places": "v0.12.4-places-approval.json",
    }[layer]


@dataclass(frozen=True)
class LoadResult:
    inserted: bool
    source_sha256: str
    database_sha256: str
    counts: dict[str, int]


def _connection_row(
    conn: Connection, event_id: str, passage_position: int, link_id: str
) -> Row:
    found = conn.execute(
        """
        SELECT dataset_id, revision
        FROM connection.link
        WHERE link_id = %s
        """,
        (link_id,),
    ).fetchone()
    if found is None:
        if not link_id.startswith("s73.xref.act."):
            raise ValueError(f"stored connection is missing: {link_id}")
        return (event_id, passage_position, link_id, "deferred", None, None)
    return (event_id, passage_position, link_id, "stored", found[0], found[1])


def load(
    conn: Connection,
    characters: dict[str, Any],
    events: dict[str, Any],
    places: dict[str, Any],
    *,
    expected: dict[str, int] | None = None,
    verify_only: bool = False,
) -> LoadResult:
    char_expected = (
        None
        if expected is None
        else {
            key: expected[key]
            for key in (
                "people",
                "character_rows",
                "character_ranges",
                "character_reader_links",
            )
            if key in expected
        }
    )
    event_expected = (
        None
        if expected is None
        else {
            key: expected[key]
            for key in (
                "events",
                "event_rows",
                "event_ranges",
                "event_roles",
                "event_connections",
                "unknown_dates",
            )
            if key in expected
        }
    )
    place_expected = (
        None
        if expected is None
        else {
            key: expected[key]
            for key in (
                "places",
                "place_rows",
                "place_ranges",
                "place_reader_links",
                "place_people",
                "place_events",
                "representative_points",
                "null_geometry",
            )
            if key in expected
        }
    )
    people, aliases, char_passages, char_ranges, char_counts = character_records(
        characters, expected=char_expected or None
    )
    (
        event_rows,
        event_passages,
        event_ranges,
        event_roles,
        event_links,
        times,
        event_counts,
    ) = event_records(
        events,
        characters_sha256=CHARACTERS_SHA256
        if expected is None
        else str(events["characters_sha256"]),
        expected=event_expected or None,
    )
    (
        place_rows,
        profiles,
        locations,
        place_passages,
        place_ranges,
        place_roles,
        place_counts,
    ) = place_records(
        places,
        characters_sha256=CHARACTERS_SHA256
        if expected is None
        else str(places["characters_sha256"]),
        events_sha256=EVENTS_SHA256
        if expected is None
        else str(places["events_sha256"]),
        expected=place_expected or None,
    )
    counts = {**char_counts, **event_counts, **place_counts}
    with conn.transaction():
        conn.execute("SET LOCAL statement_timeout = '60s'")
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            ("s73.atlas.layers",),
        )
        authorizations = conn.execute(
            """
            SELECT layer, source_id, source_version, artifact_sha256,
                   approval_sha256, decision, schema_id, coverage
            FROM atlas.layer_authorization
            ORDER BY layer COLLATE "C"
            """
        ).fetchall()
        expected_auth = tuple(
            (
                layer,
                *LAYERS[layer][:3],
                APPROVALS[layer][1],
                APPROVALS[layer][2],
                LAYERS[layer][3],
                "partial",
            )
            for layer in ("characters", "events", "places")
        )
        stored_auth = tuple(tuple(row) for row in authorizations)
        if stored_auth != expected_auth:
            raise PermissionError("missing or incompatible Atlas layer authorization")
        _require_editions(conn)
        _require_locators(conn, char_ranges, event_ranges, place_ranges)
        resolved_connections = [
            _connection_row(conn, str(row[0]), int(cast(Any, row[1])), str(row[2]))
            for row in event_links
        ]
        expected_groups = (
            people,
            aliases,
            char_passages,
            char_ranges,
            event_rows,
            event_passages,
            event_ranges,
            event_roles,
            resolved_connections,
            place_rows,
            profiles,
            locations,
            place_passages,
            place_ranges,
            place_roles,
            times,
        )
        actual = _without_appends(conn, _read_all(conn))
        present = tuple(bool(rows) for rows in actual)
        if any(present) and not all(present):
            raise ValueError("partial Atlas layer revision is not accepted")
        inserted = not verify_only and not any(present)
        if inserted:
            _insert(conn, expected_groups)
            actual = _without_appends(conn, _read_all(conn))
        if not _same(actual, expected_groups):
            raise ValueError(
                "stored Atlas layers conflict with the exact source records"
            )
        source_digest = snapshot_digest(expected_groups)
        return LoadResult(inserted, source_digest, snapshot_digest(actual), counts)


def _require_editions(conn: Connection) -> None:
    for edition, key in EDITION_KEYS.items():
        row = conn.execute(
            """
            SELECT count(*) FROM scripture.native_unit
            WHERE (edition_id, source_id, source_version) = (%s,%s,%s)
            """,
            key,
        ).fetchone()
        if row == (0,):
            raise ValueError(f"{edition} native units must be loaded first")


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


def _insert(conn: Connection, groups: tuple[Sequence[Row], ...]) -> None:
    (
        people,
        aliases,
        char_passages,
        char_ranges,
        events,
        event_passages,
        event_ranges,
        event_roles,
        connections,
        places,
        profiles,
        locations,
        place_passages,
        place_ranges,
        place_roles,
        times,
    ) = groups
    with conn.cursor() as cursor:
        cursor.executemany("INSERT INTO atlas.person VALUES (%s,%s,%s,%s,%s)", people)
        cursor.executemany("INSERT INTO atlas.person_alias VALUES (%s,%s,%s)", aliases)
        cursor.executemany(
            "INSERT INTO atlas.character_passage VALUES (%s,%s,%s,%s,%s)",
            char_passages,
        )
        cursor.executemany(
            """
            INSERT INTO atlas.character_range
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            char_ranges,
        )
        cursor.executemany("INSERT INTO atlas.event VALUES (%s,%s,%s,%s,%s,%s)", events)
        cursor.executemany(
            "INSERT INTO atlas.event_passage VALUES (%s,%s,%s,%s)",
            event_passages,
        )
        cursor.executemany(
            "INSERT INTO atlas.event_range VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            event_ranges,
        )
        cursor.executemany(
            "INSERT INTO atlas.event_role VALUES (%s,%s,%s,%s,%s)", event_roles
        )
        cursor.executemany(
            """
            INSERT INTO atlas.event_connection
            VALUES (%s,%s,%s,%s,%s,%s)
            """,
            connections,
        )
        cursor.executemany("INSERT INTO atlas.place VALUES (%s,%s,%s)", places)
        cursor.executemany(
            "INSERT INTO atlas.place_profile VALUES (%s,%s,%s,%s,%s,%s,%s)",
            profiles,
        )
        for row in locations:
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
                (
                    *row[:11],
                    row[11],
                    row[11],
                    row[12],
                    row[13],
                    row[14],
                    row[15],
                ),
            )
        cursor.executemany(
            "INSERT INTO atlas.place_passage VALUES (%s,%s,%s,%s)",
            place_passages,
        )
        cursor.executemany(
            "INSERT INTO atlas.place_range VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            place_ranges,
        )
        cursor.executemany(
            "INSERT INTO atlas.place_role VALUES (%s,%s,%s,%s,%s)", place_roles
        )
        cursor.executemany(
            """
            INSERT INTO atlas.event_time (
                event_id, source_id, source_version, locator, axis, years,
                month, day, precision, certainty
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            times,
        )


def _read_all(conn: Connection) -> tuple[list[Row], ...]:
    rows: list[list[Row]] = []
    for table, order in TABLES:
        if table == "location":
            rows.append(conn.execute(LOCATION_SELECT).fetchall())
        elif table == "event_time":
            rows.append(conn.execute(EVENT_TIME_SELECT).fetchall())
        else:
            rows.append(
                conn.execute(
                    sql.SQL("SELECT * FROM {} ORDER BY {}").format(
                        sql.Identifier("atlas", table), sql.SQL(order)
                    )
                ).fetchall()
            )
    return tuple(rows)


def _without_appends(
    conn: Connection, actual: tuple[list[Row], ...]
) -> tuple[list[Row], ...]:
    """Set aside the reviewed appends, each only as its exact revision."""
    return _without_infancia(
        conn, _without_chronology(conn, _without_geography(conn, actual))
    )


def _without_infancia(
    conn: Connection, actual: tuple[list[Row], ...]
) -> tuple[list[Row], ...]:
    """Set aside the childhood Atlas append, only when it is exactly that revision."""
    from sacra73 import infancia

    if not infancia.identity_exact(conn):
        return actual
    return infancia.strip_tables(actual)


def _without_chronology(
    conn: Connection, actual: tuple[list[Row], ...]
) -> tuple[list[Row], ...]:
    """Set aside the dated event assertions, only when they are exactly those rows.

    A missing, changed, duplicated or additional dated row stays in the
    comparison and makes it fail. The original unknown rows are always compared.
    """
    index = [table for table, _ in TABLES].index("event_time")
    if not any(row[1] in chronology.SOURCE_IDS for row in actual[index]):
        return actual
    if chronology.stored_rows(conn) != chronology.expected_rows():
        return actual
    kept = [row for row in actual[index] if row[1] not in chronology.SOURCE_IDS]
    return (*actual[:index], kept, *actual[index + 1 :])


def _without_geography(
    conn: Connection, actual: tuple[list[Row], ...]
) -> tuple[list[Row], ...]:
    """Set aside the later geography append, only when it is exactly that revision.

    Any other location row, or a changed geography row, stays in the comparison
    and makes it fail.
    """
    index = [table for table, _ in TABLES].index("location")
    later = [row for row in actual[index] if row[1] == geography.SOURCE_ID]
    if not later:
        return actual
    if geography.rows_digest(geography.stored_rows(conn)) != geography.ROWS_SHA256:
        return actual
    kept = [row for row in actual[index] if row[1] != geography.SOURCE_ID]
    return (*actual[:index], kept, *actual[index + 1 :])


def _same(actual: tuple[list[Row], ...], expected: tuple[Sequence[Row], ...]) -> bool:
    for stored, wanted in zip(actual, expected, strict=True):
        left = [tuple(_plain(item) for item in row) for row in stored]
        right = [tuple(_plain(item) for item in row) for row in wanted]
        if table_sorted(left) != table_sorted(right):
            return False
    return True


def table_sorted(rows: list[tuple[object, ...]]) -> list[tuple[object, ...]]:
    return sorted(rows, key=repr)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--characters", type=Path, required=True)
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--places", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument(
        "--authorize",
        action="store_true",
        help="register the exact Atlas artifacts as owner",
    )
    args = parser.parse_args()
    check_approvals()
    characters = read_proposal(
        args.characters, expected_sha256=CHARACTERS_SHA256, schema="s73.characters/1"
    )
    events = read_proposal(
        args.events, expected_sha256=EVENTS_SHA256, schema="s73.events/1"
    )
    places = read_proposal(
        args.places, expected_sha256=PLACES_SHA256, schema="s73.places/1"
    )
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
            print(load(conn, characters, events, places))


if __name__ == "__main__":
    main()
