# SPDX-License-Identifier: Apache-2.0
"""Append the pinned, source-attributed event dates to the Atlas.

The loader accepts one exact proposal and one exact approval record. It adds
ten `atlas.event_time` rows with their source revisions and never updates or
deletes, so the fourteen original unknown assertions stay. An exact replay is a
no-op; anything else under the same identities fails closed. The default run
rolls back.
"""

from __future__ import annotations

import argparse
import datetime
import json
from pathlib import Path
from typing import Any, cast

import psycopg

from sacra73.geography import compact_json, digest

Connection = psycopg.Connection[tuple[object, ...]]
Row = tuple[object, ...]

SCHEMA = "s73.chronology/1"
PROJECTION_SCHEMA = "s73.chronology-projection/1"
APPROVAL_SCHEMA = "s73.chronology-approval/1"
PROPOSAL_ID = ("s73.chronology", "1")
PROPOSAL_SHA256 = "02f07669514a7bc0c428abd3321ac860466c589932a68469ce3076aa64317f57"
SCOPE_PATH = "releases/v0.13.3-chronology-scope.json"
LICENSE = "Factual years; original Sacra73 notes CC-BY-4.0"
AXIS = "astronomical_gregorian"

CE = "catholic-encyclopedia"
# (source_id, version): (SHA-256 of the private retrieval evidence, public URI)
MAAS = (CE, "maas-1910-life-of-jesus")
KEATING = (CE, "keating-1908-christianity")
GENESIS = ("usccb-nabre-introductions", "genesis-2026-12-30")
HUMPHREYS = ("tyndale-bulletin", "humphreys-waddington-1992-43-2")
BOND = ("new-testament-studies", "bond-2013-59-4")
SOURCES = {
    MAAS: (
        "4e981c0a87beb55199f3df68f196af67eadcc1c6c44b14be113e9ca5f6d04335",
        "https://www.newadvent.org/cathen/08377a.htm",
    ),
    KEATING: (
        "3674f9ac5125109c46a6786ce59cc29e9bd90594b4600011486a74e80b3659d3",
        "https://www.newadvent.org/cathen/03712a.htm",
    ),
    GENESIS: (
        "b8a9adeb7bea5309682eea8c60afbb541d3e42976f2ad422ed556b450fbff88e",
        "https://bible.usccb.org/bible/genesis/0",
    ),
    HUMPHREYS: (
        "dd37faace3b486f6e8d784dda7f55732e8a24b00334ff856f6b5a0a30e5b9bb2",
        "https://www.tyndalebulletin.org/article/30487",
    ),
    BOND: (
        "2252ea105802a7aa33e52bc0182a5183406d3afd5113b598ea5d91f84ff62a23",
        "https://www.cambridge.org/core/journals/new-testament-studies/article/"
        "dating-the-death-of-jesus-memory-and-the-religious-imagination/"
        "0458FC0CA55BEF810BCC411AC2765860",
    ),
}
SOURCE_IDS = sorted({source_id for source_id, _ in SOURCES})

_EXODUS = "Génesis, introducción: Genesis 11–50"  # noqa: RUF001
_TABLE = "§ XI y tabla 4"
# event, source, source locator, first and last astronomical year (inclusive)
ASSERTIONS: tuple[tuple[str, tuple[str, str], str, int, int], ...] = (
    ("pascua-de-egipto", GENESIS, _EXODUS, -1299, -1200),
    ("cruce-del-mar", GENESIS, _EXODUS, -1299, -1200),
    ("nacimiento", MAAS, "The year of the birth of Christ", -6, -4),
    ("nacimiento", HUMPHREYS, _TABLE, -4, -4),
    ("bautismo", HUMPHREYS, _TABLE, 29, 29),
    ("crucifixion", MAAS, "The year of the death of Christ", 29, 29),
    ("crucifixion", BOND, "Conclusion", 29, 34),
    ("crucifixion", BOND, "Why 7 April 30 CE?", 30, 30),
    ("crucifixion", HUMPHREYS, "Conclusions", 33, 33),
    ("pentecostes", KEATING, "Christianity, introducción", 29, 29),
)

_ORDER = 'event_id COLLATE "C", source_id COLLATE "C", source_version COLLATE "C"'
ROW_SELECT = f"""
    SELECT event_id, source_id, source_version, locator, axis, years::text,
           month, day, precision, certainty
    FROM atlas.event_time
    WHERE source_id = ANY(%s)
    ORDER BY {_ORDER}, years
"""


def expected_rows() -> list[Row]:
    """The canonical SQL readback of the appended rows."""
    ordered = sorted(ASSERTIONS, key=lambda a: (a[0], *a[1], a[3], a[4]))
    return [
        (
            event,
            *source,
            locator,
            AXIS,
            f"[{first},{last}]",
            None,
            None,
            "year",
            "uncertain",
        )
        for event, source, locator, first, last in ordered
    ]


def read_proposal(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if digest(raw) != PROPOSAL_SHA256:
        raise ValueError("chronology proposal checksum mismatch")
    value = cast(dict[str, Any], json.loads(raw))
    check_proposal(value)
    return value


def check_proposal(value: dict[str, Any]) -> None:
    """The pinned document must say what this loader writes, and nothing else."""
    if value.get("schema") != SCHEMA or value.get("coverage") != "partial":
        raise ValueError("unexpected chronology proposal identity")
    sources = {
        (row["source_id"], row["source_version"]): (row["sha256"], row["uri"])
        for row in cast(list[dict[str, Any]], value["sources"])
    }
    if sources != SOURCES or len(value["sources"]) != len(SOURCES):
        raise ValueError("unexpected chronology source list")
    rows = cast(list[dict[str, Any]], value["assertions"])
    stated = [
        (
            row["event_id"],
            (row["source_id"], row["source_version"]),
            row["locator"],
            *row["years"],
        )
        for row in rows
    ]
    if stated != list(ASSERTIONS):
        raise ValueError("unexpected chronology assertion list")
    for row in rows:
        fixed = (row["axis"], row["precision"], row["certainty"])
        if fixed != (AXIS, "year", "uncertain"):
            raise ValueError(f"unexpected chronology record: {row['event_id']}")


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
        raise PermissionError("chronology approval is not an exact scoped grant")
    datetime.date.fromisoformat(value["decided_on"])
    return value


def stored_rows(conn: Connection) -> list[Row]:
    return conn.execute(ROW_SELECT, (SOURCE_IDS,)).fetchall()


def revision_rows() -> list[Row]:
    rows: list[Row] = [(*PROPOSAL_ID, PROPOSAL_SHA256, SCOPE_PATH)]
    rows += [(*key, *value) for key, value in SOURCES.items()]
    return sorted(rows, key=repr)


def approval_row(approval: dict[str, str]) -> Row:
    return (
        *PROPOSAL_ID,
        "postgis-chronology",
        LICENSE,
        approval["reviewer"],
        approval["decided_on"],
        f"{approval['decision']} {PROPOSAL_SHA256}",
    )


def _state(conn: Connection) -> tuple[list[Row], list[Row], list[Row]]:
    ids = [*SOURCE_IDS, PROPOSAL_ID[0]]
    revisions = conn.execute(
        """
        SELECT source_id, version, sha256, provenance_uri FROM source.revision
        WHERE source_id = ANY(%s)
        """,
        (ids,),
    ).fetchall()
    approvals = conn.execute(
        """
        SELECT source_id, version, format, license, reviewer, decided_on::text, scope
        FROM source.publication_approval
        WHERE source_id = ANY(%s)
        """,
        (ids,),
    ).fetchall()
    return stored_rows(conn), sorted(revisions, key=repr), approvals


def apply(
    conn: Connection, approval: dict[str, str], *, verify_only: bool = False
) -> bool:
    """Insert the assertions, or confirm them. Returns True on insert."""
    wanted = (expected_rows(), revision_rows(), [approval_row(approval)])
    state = _state(conn)
    if state == wanted:
        return False
    if any(state) or verify_only:
        raise ValueError("stored chronology conflicts with the exact revision")
    events = {str(row[0]) for row in conn.execute("SELECT event_id FROM atlas.event")}
    if not {assertion[0] for assertion in ASSERTIONS} <= events:
        raise ValueError("chronology refers to an unknown event")
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO source.revision VALUES (%s,%s,%s,%s)", wanted[1]
        )
        cursor.executemany(
            "INSERT INTO source.publication_approval VALUES (%s,%s,%s,%s,%s,%s,%s)",
            wanted[2],
        )
        cursor.executemany(
            """
            INSERT INTO atlas.event_time (
                event_id, source_id, source_version, locator, axis, years,
                precision, certainty
            ) VALUES (%s,%s,%s,%s,%s,numrange(%s,%s,'[]'),'year','uncertain')
            """,
            [
                (event, *source, locator, AXIS, first, last)
                for event, source, locator, first, last in ASSERTIONS
            ],
        )
    if _state(conn) != wanted:
        raise ValueError("chronology insert did not reproduce the exact revision")
    return True


def project(conn: Connection, proposal: dict[str, Any]) -> bytes:
    """Project the stored rows for the static build.

    Dates, locators and source revisions come from SQL. The schema has no prose
    column, so attribution and notes come from the pinned proposal.
    """
    stored = conn.execute(
        """
        SELECT t.event_id, t.source_id, t.source_version, t.locator, t.axis,
               lower(t.years)::int, upper(t.years)::int, t.precision, t.certainty,
               r.provenance_uri, r.sha256
        FROM atlas.event_time t
        JOIN source.revision r
          ON (r.source_id, r.version) = (t.source_id, t.source_version)
        WHERE t.source_id = ANY(%s)
        """,
        (SOURCE_IDS,),
    ).fetchall()
    by_key = {(*row[:4], row[5], row[6]): row for row in stored}
    retrieved = {
        (row["source_id"], row["source_version"]): row["retrieved"]
        for row in cast(list[dict[str, Any]], proposal["sources"])
    }
    assertions: list[dict[str, Any]] = []
    for stated in cast(list[dict[str, Any]], proposal["assertions"]):
        source = (stated["source_id"], stated["source_version"])
        row = by_key.pop(
            (stated["event_id"], *source, stated["locator"], *stated["years"])
        )
        assertions.append(
            {
                "event_id": row[0],
                "source_id": row[1],
                "source_version": row[2],
                "locator": row[3],
                "axis": row[4],
                "years": [row[5], row[6]],
                "precision": row[7],
                "certainty": row[8],
                "uri": row[9],
                "sha256": row[10],
                "retrieved": retrieved[source],
                "kind": stated["kind"],
                "attribution": stated["attribution"],
                "note": stated["note"],
            }
        )
    if by_key:
        raise ValueError("stored chronology has rows outside the proposal")
    return compact_json(
        {
            "schema": PROJECTION_SCHEMA,
            "coverage": "partial",
            "proposal_sha256": PROPOSAL_SHA256,
            "assertions": assertions,
        }
    )


def run(
    conn: Connection,
    proposal: dict[str, Any],
    approval: dict[str, str],
    layers: tuple[dict[str, Any], dict[str, Any], dict[str, Any]],
    *,
    dry_run: bool = True,
    verify_only: bool = False,
) -> tuple[bool, bytes]:
    """One owner transaction: check the base layers, append, check, project."""
    # atlas_load imports this module to recognise the append.
    from sacra73 import atlas_load as atlas

    atlas.check_approvals()
    result: tuple[bool, bytes]
    with conn.transaction(force_rollback=dry_run or verify_only):
        conn.execute("SET LOCAL statement_timeout = '60s'")
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            ("s73.atlas.layers",),
        )
        if conn.execute("SELECT current_user").fetchone() != ("s73_owner",):
            raise PermissionError("chronology changes require the owner")
        before = atlas.load(conn, *layers, verify_only=True)
        inserted = apply(conn, approval, verify_only=verify_only)
        after = atlas.load(conn, *layers, verify_only=True)
        if before.database_sha256 != after.database_sha256:
            raise ValueError("approved Atlas layers changed")
        result = inserted, project(conn, proposal)
    return result


def main() -> None:
    from sacra73 import atlas_load as atlas

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("proposal", "approval", "characters", "events", "places", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="commit the append")
    mode.add_argument("--verify", action="store_true", help="require the exact rows")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(atlas.ROOT):
        raise ValueError("the projection output must stay outside the repository")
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
