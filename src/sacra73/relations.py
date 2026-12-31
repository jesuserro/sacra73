# SPDX-License-Identifier: Apache-2.0
"""Reconcile approved Acts links and project native navigation for the static build."""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import psycopg

from sacra73 import atlas_load as atlas
from sacra73 import connections as xref
from sacra73 import webc

ACTS = "s73.xref.act"
PENTECOST = "s73.xref.act.fcf29ec3c82986df"
GOSPELS = "ff136fe14a96327915654d570c71ef2d53b977fc6f8cd593780e7ea67c56c59c"
APPROVAL = atlas.ROOT / "releases/v0.12.0-acts-connections-approval.json"
PINS = {
    "proposal": "bc134fc4cc74ad2960de17bf45017343698cf5b843ac8678acb88c7c45008a48",
    "review": "b0020f462329af84d9999a887db5fc9d2962bf0ca9825e1dad5d3cd2e8af3150",
    "export": "eac393d66589a1850f81c20929224bb0c2d565cb3af79145d9bfcbac81240c17",
    "approval": "43dd1611c86a48d01bb72db6a770b44b316a6d61769662ac213b376301610754",
}


def pinned(path: Path, key: str) -> bytes:
    raw = path.read_bytes()
    if webc.digest(raw) != PINS[key]:
        raise ValueError(f"{key} checksum mismatch")
    return raw


def approved(
    archive: Path, proposal_path: Path, review_path: Path, export: Path
) -> tuple[list[webc.Book], xref.Proposal, xref.Review]:
    pinned(proposal_path, "proposal")
    proposal = xref.Proposal.read(proposal_path)
    review = xref.Review(**json.loads(pinned(review_path, "review")))
    approval = json.loads(pinned(APPROVAL, "approval"))
    review.accepted_date(proposal)
    if (proposal.dataset, proposal.revision) != (ACTS, 1):
        raise ValueError("unexpected Acts revision")
    books, _ = webc.parse(archive)
    tree = xref.validate(proposal, books)
    xref.require_export_approval(approval, xref.export_scope(proposal, tree, review))
    if pinned(export, "export") != xref.payload(tree)["connections.json"]:
        raise ValueError("Acts export differs from the approved proposal")
    return books, proposal, review


def native_ranges(conn: psycopg.Connection[atlas.Row]) -> list[atlas.Row]:
    return conn.execute("""
        WITH ranges AS (
            SELECT 'person' AS kind, person_id AS id, passage_position, edition_id,
                   source_id, source_version, first_locator, last_locator
            FROM atlas.character_range
            UNION ALL
            SELECT 'event', event_id, passage_position, edition_id,
                   source_id, source_version, first_locator, last_locator
            FROM atlas.event_range
            UNION ALL
            SELECT 'place', place_id, passage_position, edition_id,
                   source_id, source_version, first_locator, last_locator
            FROM atlas.place_range
        )
        SELECT r.kind, r.id, r.passage_position, r.edition_id, r.first_locator,
               r.last_locator, array_agg(u.locator ORDER BY u.position)
        FROM ranges r
        JOIN scripture.native_unit a USING (edition_id, source_id, source_version)
        JOIN scripture.native_unit b USING (edition_id, source_id, source_version)
        JOIN scripture.native_unit u USING (edition_id, source_id, source_version)
        WHERE a.locator = r.first_locator AND b.locator = r.last_locator
          AND a.native_book = b.native_book AND a.chapter_label = b.chapter_label
          AND u.native_book = a.native_book AND u.chapter_label = a.chapter_label
          AND u.position BETWEEN a.position AND b.position
        GROUP BY 1,2,3,4,5,6
        ORDER BY r.kind COLLATE "C", r.id COLLATE "C",
                 r.passage_position, r.edition_id COLLATE "C"
    """).fetchall()


def checked(
    ranges: Sequence[atlas.Row],
    roles: Sequence[atlas.Row],
    links: Sequence[atlas.Row],
    public: dict[str, Any],
) -> bytes:
    """Serialize the projection only when counts and digest match the approved pins."""
    counts = public.get("atlas_counts", {})
    expected = tuple(counts.get(key) for key in ("ranges", "roles", "citations"))
    if (len(ranges), len(roles), len(links)) != expected:
        raise ValueError("incomplete navigation projection")
    data = atlas.compact_json({"ranges": ranges, "roles": roles, "links": links})
    if webc.digest(data) != public["sha256"]["S73_PUBLIC_RELATIONS"]:
        raise ValueError("navigation projection checksum mismatch")
    return data


def project(conn: psycopg.Connection[atlas.Row]) -> bytes:
    """One row per approved range, role or citation. Keep each direction only once."""
    ranges = native_ranges(conn)
    roles = conn.execute("""
        SELECT kind, id, passage_position, related, role FROM (
            SELECT 'event' AS kind, event_id AS id, passage_position,
                   person_id AS related, role
            FROM atlas.event_role
            UNION ALL
            SELECT 'place', place_id, passage_position, person_id, role
            FROM atlas.place_role
            UNION ALL
            SELECT 'place-event', place_id, position, event_id, role
            FROM atlas.place_passage WHERE event_id IS NOT NULL
        ) evidence
        ORDER BY kind COLLATE "C", id COLLATE "C", passage_position,
                 related COLLATE "C"
    """).fetchall()
    links = conn.execute("""
        WITH spans AS (
            SELECT passage_id, array_agg(numbered_locator ORDER BY position) AS locators
            FROM scripture.native_passage_span
            WHERE (edition_id, source_id, source_version) =
                  ('webc','eng-web-c','2026-12-07')
            GROUP BY passage_id
        )
        SELECT l.link_id, s.locators, t.locators, l.relation, l.confidence
        FROM connection.link l
        JOIN spans s ON s.passage_id = l.source_passage
        LEFT JOIN spans t ON t.passage_id = l.target_passage
        ORDER BY l.link_id COLLATE "C"
    """).fetchall()
    profiles = json.loads((atlas.ROOT / "web/profiles.json").read_bytes())
    return checked(ranges, roles, links, profiles["public"])


def check_state(conn: psycopg.Connection[atlas.Row], *, loaded: bool) -> None:
    gospels = conn.execute(
        """
        SELECT * FROM connection.link WHERE dataset_id <> %s ORDER BY 1, 2, 3
    """,
        (ACTS,),
    ).fetchall()
    if atlas.snapshot_digest((gospels,)) != GOSPELS:
        raise ValueError("Gospel baseline mismatch")
    links = conn.execute("""
        SELECT count(*), count(*) FILTER (WHERE resolution = 'mapped'),
               count(*) FILTER (WHERE relation = 'explicit-quotation')
        FROM connection.link
    """).fetchone()
    if loaded:
        if links != (113, 97, 80):
            raise ValueError("unexpected reconciled totals")
    elif links is None or links[0] != 102:
        raise ValueError("partial Acts revision")
    status = conn.execute(
        """
        SELECT status, dataset_id, revision FROM atlas.event_connection
        WHERE event_id = 'pentecostes' AND passage_position = 2 AND link_id = %s
    """,
        (PENTECOST,),
    ).fetchone()
    expected = ("stored", ACTS, 1) if loaded else ("deferred", None, None)
    if status != expected:
        raise ValueError("unexpected Pentecost provenance")


def reconcile(
    conn: psycopg.Connection[atlas.Row],
    acts: tuple[list[webc.Book], xref.Proposal, xref.Review],
    layers: tuple[dict[str, Any], dict[str, Any], dict[str, Any]],
    *,
    dry_run: bool = True,
) -> tuple[bool, bytes]:
    books, proposal, review = acts
    with conn.transaction(force_rollback=dry_run):
        if conn.execute("SELECT current_user").fetchone() != ("s73_owner",):
            raise PermissionError("reconciliation requires s73_owner")
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (xref.ENDPOINT_PREFIX,),
        )
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            ("s73.atlas.layers",),
        )
        loaded = (
            conn.execute(
                "SELECT 1 FROM connection.revision WHERE dataset_id = %s", (ACTS,)
            ).fetchone()
            is not None
        )
        check_state(conn, loaded=loaded)
        atlas.load(conn, *layers, verify_only=True)
        inserted = xref.load(conn, books, proposal, review=review, dry_run=False)
        if inserted == loaded:
            raise ValueError("unexpected Acts revision state")
        if inserted:
            updated = conn.execute(
                """
                UPDATE atlas.event_connection e
                SET status = 'stored', dataset_id = l.dataset_id, revision = l.revision
                FROM connection.link l
                WHERE e.event_id = 'pentecostes' AND e.passage_position = 2
                  AND e.link_id = %s AND e.status = 'deferred'
                  AND e.dataset_id IS NULL AND e.revision IS NULL
                  AND l.link_id = e.link_id AND l.dataset_id = %s AND l.revision = 1
            """,
                (PENTECOST, ACTS),
            )
            if updated.rowcount != 1:
                raise ValueError("Pentecost reconciliation failed")
        check_state(conn, loaded=True)
        atlas.load(conn, *layers, verify_only=True)
        data = project(conn)
        return inserted, data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "archive",
        "proposal",
        "review",
        "export",
        "characters",
        "events",
        "places",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument(
        "--apply", action="store_true", help="commit instead of rolling back"
    )
    args = parser.parse_args()
    output = args.output.resolve()
    if (
        output.is_relative_to(atlas.ROOT)
        or output.exists()
        or output.parent.stat().st_mode & 0o077
    ):
        raise ValueError("use a new file in a private directory outside the repository")
    atlas.check_approvals()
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
    acts = approved(args.archive, args.proposal, args.review, args.export)
    with psycopg.connect(
        host="127.0.0.1",
        hostaddr="127.0.0.1",
        port=args.port,
        dbname="sacra73",
        user="s73_owner",
        connect_timeout=5,
    ) as conn:
        inserted, data = reconcile(conn, acts, layers, dry_run=not args.apply)
    with output.open("xb") as handle:
        handle.write(data)
    print(
        "apply" if args.apply else "rollback",
        "append" if inserted else "NOOP",
        webc.digest(data),
    )


if __name__ == "__main__":
    main()
