# SPDX-License-Identifier: Apache-2.0
"""Pinned Atlas batches: scope records, order and refusals. Invented rows only."""

import json
from pathlib import Path
from typing import Any

import pytest

from sacra73 import atlas_append, atlas_load, betania, galilea, infancia, ministerio

ROOT = atlas_load.ROOT
BATCHES = (infancia.BATCH, ministerio.BATCH, galilea.BATCH, betania.BATCH)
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
    assert (len(people), len(events), len(places)) == (41, 35, 23)
    assert len({*people, *events, *places}) == 99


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
