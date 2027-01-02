# SPDX-License-Identifier: Apache-2.0
"""Pinned Atlas batches: scope records, order and refusals. Invented rows only."""

import json
from pathlib import Path
from typing import Any

import pytest

from sacra73 import (
    atlas_append,
    atlas_load,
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

ROOT = atlas_load.ROOT
BATCHES = (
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
PROFILES = json.loads((ROOT / "web/profiles.json").read_bytes())


@pytest.mark.parametrize("batch", BATCHES, ids=lambda batch: batch.name)
def test_scope_is_a_pending_candidate(batch: atlas_append.Batch) -> None:
    scope = json.loads((ROOT / batch.scope_path).read_bytes())
    assert scope["schema"] == f"s73.{batch.name}-scope/1"
    assert scope["status"] == "candidate-pending-director-review"
    assert scope["proposal_sha256"] == batch.proposal_sha256
    assert scope["prior"] == batch.prior
    assert scope["people"] == list(batch.person_ids)
    assert scope["events"] == list(batch.event_ids)
    assert scope["places"] == list(batch.place_ids)
    assert scope.get("passages", []) == [list(key) for key in batch.passages]
    assert scope["counts"]["entities"] == sum(
        len(ids) for ids in (batch.person_ids, batch.event_ids, batch.place_ids)
    )
    assert scope["public_export"] == "denied"
    assert scope["editorial_review"] is scope["rights_decision"] is None


def test_batches_form_one_chain_up_to_the_public_inputs() -> None:
    assert atlas_append.batches() == BATCHES
    assert [batch.after for batch in BATCHES] == [
        BATCHES[:index] for index in range(len(BATCHES))
    ]
    expected = {
        "characters_sha256": atlas_load.CHARACTERS_SHA256,
        "events_sha256": atlas_load.EVENTS_SHA256,
        "places_sha256": atlas_load.PLACES_SHA256,
    }
    for batch in BATCHES:
        assert batch.prior == expected
        expected = json.loads((ROOT / batch.scope_path).read_bytes())["merged"]
    pins = PROFILES["public"]["sha256"]
    assert expected == {
        f"{layer}_sha256": pins[f"S73_PUBLIC_{layer.upper()}"]
        for layer in ("characters", "events", "places")
    }
    people, events, places = (
        [*base, *(identity for ids in added for identity in ids)]
        for base, added in (
            (atlas_load.PERSON_IDS, [batch.person_ids for batch in BATCHES]),
            (atlas_load.EVENT_IDS, [batch.event_ids for batch in BATCHES]),
            (atlas_load.PLACE_IDS, [batch.place_ids for batch in BATCHES]),
        )
    )
    counts = PROFILES["public"]["atlas_counts"]
    assert (len(people), len(events), len(places)) == tuple(
        counts[key] for key in ("people", "events", "places")
    )
    identities = {*people, *events, *places}
    assert len(identities) == len(people) + len(events) + len(places)


@pytest.mark.parametrize("batch", BATCHES, ids=lambda batch: batch.name)
def test_rejects_changed_proposal_bytes(
    tmp_path: Path, batch: atlas_append.Batch
) -> None:
    path = tmp_path / "proposal.json"
    path.write_bytes(b"{}\n")
    with pytest.raises(ValueError, match="checksum mismatch"):
        atlas_append.read_proposal(batch, path)


@pytest.mark.parametrize("batch", BATCHES, ids=lambda batch: batch.name)
@pytest.mark.parametrize(
    "change",
    [{"decision": ""}, {"proposal_sha256": "0" * 64}, {"status": "candidate"}],
)
def test_rejects_incomplete_approval(
    tmp_path: Path, batch: atlas_append.Batch, change: dict[str, str]
) -> None:
    grant = {
        "schema": batch.approval_schema,
        "status": "approved-scoped",
        "decision": "[INVENTED]",
        "proposal_sha256": batch.proposal_sha256,
        "reviewer": "rehearsal",
        "decided_on": "2026-12-31",
    }
    path = tmp_path / "approval.json"
    path.write_text(json.dumps(grant), encoding="utf-8")
    assert atlas_append.read_approval(batch, path) == grant
    path.write_text(json.dumps(grant | change), encoding="utf-8")
    with pytest.raises(PermissionError, match="scoped grant"):
        atlas_append.read_approval(batch, path)


def invented(role_person: str) -> dict[str, Any]:
    references = [
        {"edition": edition, "first": "TST.1.1", "last": "TST.1.2"}
        for edition in atlas_load.EDITIONS
    ]
    return {
        "characters": [],
        "events": [
            {
                "id": "invented",
                "title": "[INVENTED]",
                "summary": "[INVENTED]",
                "passages": [
                    {
                        "kind": "narrative",
                        "description": "[INVENTED]",
                        "references": references,
                        "people": [{"id": role_person, "role": "[INVENTED]"}],
                    }
                ],
            }
        ],
        "places": [],
    }


def test_records_follow_the_earlier_batch_and_reject_unknown_roles() -> None:
    rows = atlas_append.records(ministerio.BATCH, invented("anna"))
    assert rows["events"][0][-1] == 20
    assert rows["times"][0][3:] == ("TST.1.1", *[None] * 4, "unknown", "unknown")
    with pytest.raises(ValueError, match="unknown role person"):
        atlas_append.records(infancia.BATCH, invented("nicodemus"))
    later = atlas_append.records(galilea.BATCH, invented("nicodemus"))
    assert later["events"][0][-1] == 25
    latest = atlas_append.records(betania.BATCH, invented("jairus"))
    assert latest["events"][0][-1] == 31
    with pytest.raises(ValueError, match="unknown role person"):
        atlas_append.records(ministerio.BATCH, invented("jairus"))
    changed = atlas_append.records(ministerio.BATCH, invented("simeon"))
    assert atlas_append.rows_digest(rows) != atlas_append.rows_digest(changed)


def test_strip_keeps_rows_the_batch_did_not_add() -> None:
    batch = ministerio.BATCH
    tables = [table for table, _ in atlas_load.TABLES]
    event = batch.event_ids[0]
    added: dict[str, atlas_load.Row] = {
        "person": (batch.person_ids[0],),
        "event_time": (event, batch.source[0]),
    }
    other: dict[str, atlas_load.Row] = {
        "person": ("peter",),
        "event_time": (event, "other-source"),
        "event_connection": (event, 1, "s73.xref.invented"),
    }
    actual = tuple(
        [rows[table] for rows in (added, other) if table in rows] for table in tables
    )
    kept = atlas_append.strip_tables(actual, batch)
    assert dict(zip(tables, kept, strict=True)) == {
        table: [other[table]] if table in other else [] for table in tables
    }


def overlay(place: str = "cana", **changes: Any) -> dict[str, Any]:
    row = {
        "place": place,
        "position": 4,
        "role": "[INVENTED]",
        "references": [
            {"edition": edition, "first": "TST.1.1", "last": "TST.1.2"}
            for edition in atlas_load.EDITIONS
        ],
        "people": [{"id": "peter", "role": "[INVENTED]"}],
        "event": "bodas-de-cana",
    }
    return {"characters": [], "events": [], "places": [], "passages": [row | changes]}


def test_overlay_adds_only_passages_of_existing_places() -> None:
    batch = relaciones.BATCH
    rows = atlas_append.records(batch, overlay())
    assert {name for name, group in rows.items() if group} == {
        "place_passages",
        "place_ranges",
        "place_roles",
    }
    assert rows["place_passages"] == [("cana", 4, "[INVENTED]", "bodas-de-cana")]
    assert [row[:3] for row in rows["place_ranges"]] == [("cana", 4, 1), ("cana", 4, 2)]
    for value, message in (
        (overlay("roma"), "unknown passage place"),
        (overlay(event="invented"), "unknown place event"),
        (overlay(people=[{"id": "x", "role": "y"}]), "unknown place person"),
    ):
        with pytest.raises(ValueError, match=message):
            atlas_append.records(batch, value)
    # An earlier batch cannot reach a place that did not exist yet.
    with pytest.raises(ValueError, match="unknown passage place"):
        atlas_append.records(infancia.BATCH, overlay())


def test_one_batch_links_its_own_event_to_an_existing_place() -> None:
    batch = encuentros.BATCH
    linked = overlay("sicar", position=5, event=batch.event_ids[0])
    value = invented("peter") | {"passages": linked["passages"]}
    value["events"][0]["id"] = batch.event_ids[0]
    rows = atlas_append.records(batch, value)
    assert rows["events"][0][-1] == 36
    assert rows["place_passages"] == [("sicar", 5, "[INVENTED]", batch.event_ids[0])]
    # No earlier batch may link an event that did not exist yet.
    with pytest.raises(ValueError, match="unknown place event"):
        atlas_append.records(sicar.BATCH, linked)
    tables = [table for table, _ in atlas_load.TABLES]
    stored: dict[str, list[atlas_load.Row]] = {
        "event": [(batch.event_ids[0],), ("bautismo",)],
        "place_passage": [("sicar", 4), ("sicar", 5), ("sicar", 6)],
    }
    actual = tuple(stored.get(table, []) for table in tables)
    kept = dict(zip(tables, atlas_append.strip_tables(actual, batch), strict=True))
    assert kept["event"] == [("bautismo",)]
    assert kept["place_passage"] == [("sicar", 4), ("sicar", 6)]


def test_exodo_keeps_two_unlocated_mountains_and_its_order() -> None:
    batch = exodo.BATCH
    assert batch.place_ids == ("horeb", "monte-sinai") and not batch.passages
    place = {
        "id": "horeb",
        "name": "[INVENTED]",
        "kind": "Monte",
        "summary": "[INVENTED]",
        "status": "unlocated",
        "reason": "[INVENTED]",
        "location": None,
        "passages": overlay(event="zarza-ardiente")["passages"],
    }
    value = invented("moses") | {"places": [place]}
    value["events"][0]["id"] = "zarza-ardiente"
    rows = atlas_append.records(batch, value)
    assert rows["events"][0][-1] == 41 and rows["profiles"][0][-1] == 24
    assert rows["times"][0][-6:] == (None, None, None, None, "unknown", "unknown")
    assert rows["locations"][0][-7:] == (None,) * 7
    place["status"] = "located"
    with pytest.raises(ValueError, match="must stay unlocated"):
        atlas_append.records(batch, value)


def test_samuel_adds_identities_and_one_passage_of_an_original_place() -> None:
    batch = samuel.BATCH
    assert batch.passages == (("belen", 3),)
    assert batch.after == (*exodo.BATCH.after, exodo.BATCH)
    linked = overlay("belen", position=3, event="uncion-de-david")
    value = invented("david") | {"passages": linked["passages"]}
    value["events"][0]["id"] = "uncion-de-david"
    rows = atlas_append.records(batch, value)
    assert rows["events"][0][-1] == 43
    assert rows["place_passages"] == [("belen", 3, "[INVENTED]", "uncion-de-david")]
    # An earlier batch cannot link the event, and Goliath is unknown to it.
    with pytest.raises(ValueError, match="unknown place event"):
        atlas_append.records(exodo.BATCH, linked)
    with pytest.raises(ValueError, match="unknown role person"):
        atlas_append.records(exodo.BATCH, invented("goliath"))


def proposal_of(batch: atlas_append.Batch) -> dict[str, Any]:
    return {
        "schema": batch.schema,
        "coverage": "partial",
        "sources": atlas_load.SOURCE_PINS,
        "prior": batch.prior,
        "characters": [],
        "events": [],
        "places": [],
        "passages": [{"place": p, "position": n} for p, n in batch.passages],
    }


def test_overlay_requires_its_exact_keys() -> None:
    batch = relaciones.BATCH
    value = proposal_of(batch)
    atlas_append.check_proposal(batch, value)
    keys = value["passages"]
    shifted = [*keys[:-1], {"place": "cafarnaum", "position": 3}]
    extra = [*keys, {"place": "nazaret", "position": 3}]
    for changed in (keys[1:], shifted, extra, []):
        with pytest.raises(ValueError, match="place passages"):
            atlas_append.check_proposal(batch, value | {"passages": changed})


class StoredPlaces:
    """Answer the place queries of `stored_groups` from invented rows."""

    def __init__(self, tables: dict[str, list[atlas_load.Row]]) -> None:
        self.tables = tables
        self.found: list[atlas_load.Row] = []

    def execute(self, query: str, params: tuple[Any, ...]) -> "StoredPlaces":
        table = query.split("FROM ")[1].split()[0]
        ids = params[0] if "ANY" in query else ()
        self.found = [row for row in self.tables.get(table, []) if row[0] in ids]
        return self

    def fetchall(self) -> list[atlas_load.Row]:
        return self.found


@pytest.mark.parametrize("exact", [True, False])
def test_earlier_batch_ignores_an_overlay_only_while_it_is_exact(
    monkeypatch: pytest.MonkeyPatch, exact: bool
) -> None:
    own, added, extra = ("cana", 3, "x"), ("cana", 4, "x"), ("cana", 5, "x")
    conn: Any = StoredPlaces({"atlas.place_passage": [own, added, extra]})

    def stored(_conn: object, _batch: atlas_append.Batch) -> bool:
        return exact

    monkeypatch.setattr(atlas_append, "stored_exact", stored)
    rows = atlas_append.stored_groups(conn, ministerio.BATCH)["place_passages"]
    # A row outside the pinned keys always stays in the comparison.
    assert rows == ([own, extra] if exact else [own, added, extra])
    overlay_rows = atlas_append.stored_groups(conn, relaciones.BATCH)
    assert overlay_rows["place_passages"] == [added]


def test_two_overlays_share_a_place_without_hiding_each_other(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows: list[atlas_load.Row] = [("cafarnaum", n, "x") for n in (1, 2, 3, 4, 5)]
    first, second = ("relaciones", [rows[1]]), ("sicar", rows[2:4])
    conn: Any = StoredPlaces({"atlas.place_passage": rows})
    exact: set[str] = set()

    def stored(_conn: object, batch: atlas_append.Batch) -> bool:
        return batch.name in exact

    monkeypatch.setattr(atlas_append, "stored_exact", stored)
    for batch, (_, own) in ((relaciones.BATCH, first), (sicar.BATCH, second)):
        assert atlas_append.stored_groups(conn, batch)["place_passages"] == own
    # An original place keeps every row until each overlay is exact in turn.
    tables = [table for table, _ in atlas_load.TABLES]
    actual = tuple(list(rows) if table == "place_passage" else [] for table in tables)
    position = tables.index("place_passage")
    earlier = {batch.name for batch in BATCHES[:4]}
    for names, kept in (
        (set[str](), rows),
        ({"sicar"}, rows),
        ({"relaciones"}, [rows[0], *rows[2:]]),
        ({"relaciones", "sicar"}, [rows[0], rows[4]]),
    ):
        exact.clear()
        exact.update(earlier | names)
        assert atlas_append.without_batches(conn, actual)[position] == kept


def test_strip_removes_only_the_overlay_keys() -> None:
    tables = [table for table, _ in atlas_load.TABLES]
    place = {"place_passage", "place_range", "place_role"}
    rows: list[atlas_load.Row] = [("jerusalen", 2), ("jerusalen", 3), ("jerusalen", 9)]
    actual = tuple(list(rows) if table in place else [] for table in tables)
    kept = atlas_append.strip_tables(actual, relaciones.BATCH)
    assert dict(zip(tables, kept, strict=True)) == {
        table: [rows[0], rows[2]] if table in place else [] for table in tables
    }
