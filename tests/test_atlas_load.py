# SPDX-License-Identifier: Apache-2.0
"""Atlas layer proposal checks on invented fixtures. No published wording."""

import json
from pathlib import Path
from typing import Any

import pytest

from sacra73 import atlas_load

EXPECTED = {
    "people": 1,
    "character_rows": 1,
    "character_ranges": 2,
    "character_reader_links": 2,
    "events": 1,
    "event_rows": 1,
    "event_ranges": 2,
    "event_roles": 1,
    "event_connections": 1,
    "unknown_dates": 1,
    "places": 2,
    "place_rows": 2,
    "place_ranges": 4,
    "place_reader_links": 4,
    "place_people": 1,
    "place_events": 1,
    "representative_points": 1,
    "null_geometry": 1,
}


def characters_fixture() -> dict[str, Any]:
    return {
        "schema": "s73.characters/1",
        "coverage": "partial",
        "sources": dict(atlas_load.SOURCE_PINS),
        "characters": [
            {
                "id": "melchizedek",
                "name": "Melquisedec",
                "passages": [
                    {
                        "type": "quotation",
                        "description": "[INVENTED] unnamed quotation",
                        "uncertainty": "[INVENTED] alias absent",
                        "references": [
                            {
                                "edition": "es-torres-amat-1884",
                                "first": "GEN.1.1",
                                "last": "GEN.1.1",
                                "alias": None,
                            },
                            {
                                "edition": "webc",
                                "first": "GEN.1.1",
                                "last": "GEN.1.1",
                                "alias": "Melchizedek",
                            },
                        ],
                    }
                ],
            }
        ],
    }


def events_fixture() -> dict[str, Any]:
    return {
        "schema": "s73.events/1",
        "coverage": "partial",
        "sources": dict(atlas_load.SOURCE_PINS),
        "characters_sha256": "fixture-characters",
        "events": [
            {
                "id": "creacion",
                "title": "[INVENTED] creation",
                "summary": "[INVENTED] summary",
                "passages": [
                    {
                        "kind": "narrative",
                        "description": "[INVENTED] event row",
                        "people": [{"id": "melchizedek", "role": "[INVENTED] witness"}],
                        "references": [
                            {
                                "edition": "es-torres-amat-1884",
                                "first": "GEN.1.1",
                                "last": "GEN.1.1",
                            },
                            {
                                "edition": "webc",
                                "first": "GEN.1.1",
                                "last": "GEN.1.1",
                            },
                        ],
                        "connection": "s73.xref.act.fixturedeferred",
                    }
                ],
            }
        ],
    }


def places_fixture() -> dict[str, Any]:
    record = atlas_load.PLEIADES["nazaret"]
    return {
        "schema": "s73.places/1",
        "coverage": "partial",
        "sources": dict(atlas_load.SOURCE_PINS),
        "characters_sha256": "fixture-characters",
        "events_sha256": "fixture-events",
        "places": [
            {
                "id": "belen",
                "name": "Belén",
                "kind": "Ciudad",
                "summary": "[INVENTED] Bethlehem",
                "status": "unlocated",
                "reason": "[INVENTED] no vetted geometry",
                "location": None,
                "passages": [
                    {
                        "role": "[INVENTED] birth",
                        "event": "creacion",
                        "people": [{"id": "melchizedek", "role": "[INVENTED] present"}],
                        "references": [
                            {
                                "edition": "es-torres-amat-1884",
                                "first": "GEN.1.1",
                                "last": "GEN.1.1",
                            },
                            {
                                "edition": "webc",
                                "first": "GEN.1.1",
                                "last": "GEN.1.1",
                            },
                        ],
                    }
                ],
            },
            {
                "id": "nazaret",
                "name": "Nazaret",
                "kind": "Ciudad",
                "summary": "[INVENTED] Nazareth",
                "status": "located",
                "reason": None,
                "location": {
                    "role": "modern_representative",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [35.300148, 32.701029],
                    },
                    **record,
                },
                "passages": [
                    {
                        "role": "[INVENTED] town",
                        "event": None,
                        "people": [],
                        "references": [
                            {
                                "edition": "es-torres-amat-1884",
                                "first": "GEN.1.1",
                                "last": "GEN.1.1",
                            },
                            {
                                "edition": "webc",
                                "first": "GEN.1.1",
                                "last": "GEN.1.1",
                            },
                        ],
                    }
                ],
            },
        ],
    }


def test_character_records_keep_null_alias_and_native_order() -> None:
    people, aliases, passages, ranges, counts = atlas_load.character_records(
        characters_fixture(), expected=EXPECTED
    )
    assert counts["character_reader_links"] == 2
    assert people[0][0] == "melchizedek"
    assert aliases == [("melchizedek", "webc", "Melchizedek")]
    assert passages[0][4] == "[INVENTED] alias absent"
    assert ranges[0][3:6] == atlas_load.TA_KEY
    assert ranges[0][8] is None
    assert ranges[1][3:6] == atlas_load.WEBC_KEY


def test_event_and_place_records_keep_unknown_dates_and_split_bethlehem() -> None:
    events = atlas_load.event_records(
        events_fixture(),
        characters_sha256="fixture-characters",
        expected=EXPECTED,
    )
    times = events[5]
    assert times[0][4:] == (None, None, None, None, "unknown", "unknown")
    places = atlas_load.place_records(
        places_fixture(),
        characters_sha256="fixture-characters",
        events_sha256="fixture-events",
        expected=EXPECTED,
    )
    assert places[0][0][0] == "belen" and places[0][1][0] == "nazaret"
    assert places[2][0][11] is None
    assert places[2][1][11:13] == (35.300148, 32.701029)


def test_proposal_rejects_changed_bytes(tmp_path: Path) -> None:
    path = tmp_path / "characters.json"
    path.write_bytes(atlas_load.compact_json(characters_fixture()))
    with pytest.raises(ValueError, match="checksum"):
        atlas_load.read_proposal(
            path,
            expected_sha256=atlas_load.CHARACTERS_SHA256,
            schema="s73.characters/1",
        )


def test_approved_layer_records_match_pinned_counts() -> None:
    atlas_load.check_approvals()
    root = Path("/home/jesus/.local/share/sacra73")
    characters = root / "characters-expansion-1230/out/characters.json"
    events = root / "events-1230/out/events.json"
    places = root / "places-1230/out/places.json"
    if not characters.is_file():
        pytest.skip("approved private Atlas proposals are not present")
    char = atlas_load.read_proposal(
        characters,
        expected_sha256=atlas_load.CHARACTERS_SHA256,
        schema="s73.characters/1",
    )
    ev = atlas_load.read_proposal(
        events, expected_sha256=atlas_load.EVENTS_SHA256, schema="s73.events/1"
    )
    pl = atlas_load.read_proposal(
        places, expected_sha256=atlas_load.PLACES_SHA256, schema="s73.places/1"
    )
    assert atlas_load.character_records(char)[4]["people"] == 18
    assert atlas_load.event_records(ev)[6]["unknown_dates"] == 14
    counts = atlas_load.place_records(pl)[6]
    assert counts["representative_points"] == 3 and counts["null_geometry"] == 9


def test_compact_roundtrip(tmp_path: Path) -> None:
    payload = characters_fixture()
    path = tmp_path / "fixture.json"
    raw = atlas_load.compact_json(payload)
    path.write_bytes(raw)
    assert json.loads(path.read_bytes()) == payload
