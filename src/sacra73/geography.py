# SPDX-License-Identifier: Apache-2.0
"""Append pinned geography observations to the Atlas.

The loader accepts one exact proposal and one exact approval record. It adds
`atlas.location` rows with their source revisions and never updates or
deletes. An exact replay is a no-op; anything else under the same identities
fails closed. The default run rolls back.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import psycopg

from sacra73.catalogue import json_bytes

Connection = psycopg.Connection[tuple[object, ...]]
Row = tuple[object, ...]

SCHEMA = "s73.geography/1"
PROJECTION_SCHEMA = "s73.geography-projection/1"
APPROVAL_SCHEMA = "s73.geography-approval/1"
PROPOSAL_ID = ("s73.geography", "1")
PROPOSAL_SHA256 = "72f0b4e0151873630a158ad5f3ba192355b93bb5b61082c268abb3b74e398a76"
SOURCE_ID = "natural-earth"
# Canonical readback of the three appended rows, geometry as EWKB.
ROWS_SHA256 = "6bf5d11e8175e5b9c6ade28513e260db91d7ecc2b2ec7c7c58cf53692ce65c83"
SCOPE_PATH = "releases/v0.13.2-geography-scope.json"
RELEASE = "v5.1.2"
RETRIEVED = "2026-12-30"
TERMS = "https://www.naturalearthdata.com/about/terms-of-use/"
LICENSE = "Natural Earth public domain"
PERIOD = "Representación contemporánea · Natural Earth 5.1.2"
# layer: (SHA-256 of the official GeoJSON, layer version)
LAYERS = {
    "ne_10m_land": (
        "1ac90796408bc6ad6911d69448485d3c4dbf2190370080368a09976e1c9f7416",
        "5.1.1",
    ),
    "ne_10m_lakes": (
        "2d036f53dedec578001c5c30c2959ee7d4eebc1306900fa4367c49929ec8f2d9",
        "5.0.0",
    ),
    "ne_10m_rivers_lake_centerlines": (
        "bb854a900ecbd3b408df46d5e16e3e0f974ba55993f9d8b5c26e855273c0905a",
        "5.0.0",
    ),
    "ne_10m_geography_regions_elevation_points": (
        "f98a16867867146ec4146d6d4b18c823eeedb2825947de666116cf9a4e3f43cb",
        "5.0.0",
    ),
}


def source_uri(layer: str) -> str:
    return (
        "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
        f"{RELEASE}/geojson/{layer}.geojson"
    )


@dataclass(frozen=True)
class Feature:
    place_id: str
    layer: str
    match: tuple[tuple[str, object], ...]
    feature: str
    name: str
    role: str
    geometry_type: str
    attribution: str

    def record(self) -> dict[str, Any]:
        sha256, version = LAYERS[self.layer]
        return {
            "place_id": self.place_id,
            "source_id": SOURCE_ID,
            "source_version": f"{RELEASE}/{self.layer}/{self.feature}",
            "locator": f"{self.layer} {self.feature}",
            "name": self.name,
            "role": self.role,
            "status": "located",
            "period_label": PERIOD,
            "attribution": self.attribution,
            "license": LICENSE,
            "accuracy_m": None,
            "source_revision": f"{RELEASE} · capa {version}",
            "retrieved": RETRIEVED,
            "uri": source_uri(self.layer),
            "sha256": sha256,
        }


FEATURES = (
    Feature(
        "rio-jordan",
        "ne_10m_rivers_lake_centerlines",
        (("name", "Jordan"), ("featurecla", "River"), ("rivernum", 229)),
        "rivernum=229 featurecla=River",
        "Jordan",
        "course",
        "MultiLineString",
        "Natural Earth",
    ),
    Feature(
        "mar-de-galilea",
        "ne_10m_lakes",
        (("ne_id", 1159114879),),
        "ne_id=1159114879",
        "Sea of Galilee",
        "extent",
        "Polygon",
        "Natural Earth",
    ),
    Feature(
        "hermon",
        "ne_10m_geography_regions_elevation_points",
        (("ne_id", 1159105831),),
        "ne_id=1159105831",
        "Jabal ash Shaykh (Mount Hermon)",
        "modern_representative",
        "Point",
        "Natural Earth; cota: From PeakBagger.com, with kind permission.",
    ),
)
UNRESOLVED = (
    (
        "belen",
        "Natural Earth has no populated place for this Bethlehem; the Pleiades "
        "687856 location is OpenStreetMap-derived.",
    ),
    (
        "betania-cerca-de-jerusalen",
        "The Pleiades Bethania location is OpenStreetMap-derived.",
    ),
    (
        "betania-al-otro-lado-del-jordan",
        "The identification is disputed; Bethabara is a different name.",
    ),
    ("judea", "No period-specific licensed boundary."),
    ("samaria", "No period-specific licensed boundary."),
    ("cedron", "No licensed course for this torrent in the pinned layers."),
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compact_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"


def check_proposal(value: dict[str, Any]) -> None:
    if value.get("schema") != SCHEMA or value.get("coverage") != "partial":
        raise ValueError("unexpected geography proposal identity")
    observations = cast(list[dict[str, Any]], value["observations"])
    if len(observations) != len(FEATURES):
        raise ValueError("unexpected geography observation list")
    for spec, row in zip(FEATURES, observations, strict=True):
        geometry = cast(dict[str, Any], row.get("geometry"))
        if (
            {k: v for k, v in row.items() if k != "geometry"} != spec.record()
            or geometry.get("type") != spec.geometry_type
            or set(geometry) != {"type", "coordinates"}
        ):
            raise ValueError(f"unexpected geography record: {spec.place_id}")


@dataclass(frozen=True)
class Scope:
    source: str
    proposal: tuple[str, str]
    checksum: str
    path: str
    license: str
    approval_schema: str
    projection_schema: str
    order: tuple[str, ...]


NATURAL = Scope(
    SOURCE_ID,
    PROPOSAL_ID,
    PROPOSAL_SHA256,
    SCOPE_PATH,
    LICENSE,
    APPROVAL_SCHEMA,
    PROJECTION_SCHEMA,
    tuple(spec.place_id for spec in FEATURES),
)


def read_proposal(path: Path, scope: Scope = NATURAL) -> dict[str, Any]:
    raw = path.read_bytes()
    if digest(raw) != scope.checksum:
        raise ValueError("geography proposal checksum mismatch")
    value = cast(dict[str, Any], json.loads(raw))
    if scope == NATURAL:
        check_proposal(value)
    return value


def read_approval(path: Path, scope: Scope = NATURAL) -> dict[str, str]:
    value = cast(dict[str, Any], json.loads(path.read_bytes()))
    check_approval(value, scope)
    return cast(dict[str, str], value)


def check_approval(value: dict[str, Any], scope: Scope) -> None:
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
        or not all(isinstance(item, str) for item in value.values())
        or value["schema"] != scope.approval_schema
        or value["status"] != "approved-scoped"
        or value["proposal_sha256"] != scope.checksum
        or not value["decision"].strip()
        or not value["reviewer"].strip()
    ):
        raise PermissionError("geography approval is not an exact scoped grant")
    if (
        datetime.date.fromisoformat(value["decided_on"]).isoformat()
        != value["decided_on"]
    ):
        raise ValueError("expected an ISO decision date")


KEYS = tuple(
    (spec.place_id, SOURCE_ID, str(spec.record()["source_version"]))
    for spec in FEATURES
)
ROW_SELECT = """
    SELECT place_id, source_id, source_version, locator, attribution, license,
           role, status, reason, period_label, valid_years::text,
           encode(ST_AsEWKB(geometry, 'NDR'), 'hex'), accuracy_m::text,
           source_revision, retrieved_on::text
    FROM atlas.location
    WHERE source_id = %s
    ORDER BY place_id COLLATE "C", source_version COLLATE "C", locator COLLATE "C"
"""


def stored_rows(conn: Connection, scope: Scope = NATURAL) -> list[Row]:
    return conn.execute(ROW_SELECT, (scope.source,)).fetchall()


def rows_digest(rows: Sequence[Row]) -> str:
    return digest(b"".join(json_bytes(list(row)) for row in rows))


def expected_rows(conn: Connection, proposal: dict[str, Any]) -> list[Row]:
    """The exact rows the proposal produces, with geometry encoded by PostGIS."""
    rows: list[Row] = []
    for row in cast(list[dict[str, Any]], proposal["observations"]):
        found = conn.execute(
            """
            SELECT encode(ST_AsEWKB(geom, 'NDR'), 'hex'),
                   ST_SRID(geom) = 4326 AND ST_NDims(geom) = 2
                   AND ST_IsValid(geom) AND atlas.valid_native_geometry(geom)
            FROM (SELECT ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326) AS geom) source
            """,
            (json.dumps(row["geometry"]),),
        ).fetchone()
        assert found is not None
        if not found[1]:
            raise ValueError(f"invalid geometry: {row['place_id']}")
        rows.append(
            (
                row["place_id"],
                row["source_id"],
                row["source_version"],
                row["locator"],
                row["attribution"],
                row["license"],
                row["role"],
                row["status"],
                None,
                row["period_label"],
                None,
                found[0],
                str(row["accuracy_m"]) if row["accuracy_m"] is not None else None,
                row["source_revision"],
                row["retrieved"],
            )
        )
    return sorted(rows, key=lambda item: (str(item[0]), str(item[2]), str(item[3])))


def revision_rows(proposal: dict[str, Any], scope: Scope = NATURAL) -> list[Row]:
    rows: list[Row] = [(*scope.proposal, scope.checksum, scope.path)]
    rows += [
        (row["source_id"], row["source_version"], row["sha256"], row["uri"])
        for row in cast(list[dict[str, Any]], proposal["observations"])
    ]
    return sorted(set(rows), key=repr)


def approval_row(approval: dict[str, str], scope: Scope = NATURAL) -> Row:
    return (
        *scope.proposal,
        "postgis-geography",
        scope.license,
        approval["reviewer"],
        approval["decided_on"],
        f"{approval['decision']} {scope.checksum}",
    )


def state(
    conn: Connection, scope: Scope = NATURAL
) -> tuple[list[Row], list[Row], list[Row]]:
    revisions = conn.execute(
        """
        SELECT source_id, version, sha256, provenance_uri FROM source.revision
        WHERE source_id IN (%s, %s)
        """,
        (scope.source, scope.proposal[0]),
    ).fetchall()
    approvals = conn.execute(
        """
        SELECT source_id, version, format, license, reviewer, decided_on::text, scope
        FROM source.publication_approval
        WHERE source_id IN (%s, %s)
        """,
        (scope.source, scope.proposal[0]),
    ).fetchall()
    return stored_rows(conn, scope), sorted(revisions, key=repr), approvals


def apply(
    conn: Connection,
    proposal: dict[str, Any],
    approval: dict[str, str],
    *,
    verify_only: bool = False,
    scope: Scope = NATURAL,
) -> bool:
    """Insert the observations, or confirm them. Returns True on insert."""
    if scope != NATURAL:
        check_approval(approval, scope)
        if digest(compact_json(proposal)) != scope.checksum:
            raise ValueError("geography proposal checksum mismatch")
    wanted = expected_rows(conn, proposal)
    revisions = revision_rows(proposal, scope)
    approvals = [approval_row(approval, scope)]
    current = state(conn, scope)
    if current == (wanted, revisions, approvals):
        return False
    if any(current) or verify_only:
        raise ValueError("stored geography conflicts with the exact revision")
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO source.revision VALUES (%s,%s,%s,%s)", revisions
        )
        cursor.executemany(
            "INSERT INTO source.publication_approval VALUES (%s,%s,%s,%s,%s,%s,%s)",
            approvals,
        )
        for row in cast(list[dict[str, Any]], proposal["observations"]):
            cursor.execute(
                """
                INSERT INTO atlas.location (
                    place_id, source_id, source_version, locator, attribution,
                    license, role, status, period_label, geometry,
                    accuracy_m, source_revision, retrieved_on
                ) VALUES (
                    %s,%s,%s,%s,%s,%s,%s,%s,%s,
                    ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326),%s,%s,%s
                )
                """,
                (
                    row["place_id"],
                    row["source_id"],
                    row["source_version"],
                    row["locator"],
                    row["attribution"],
                    row["license"],
                    row["role"],
                    row["status"],
                    row["period_label"],
                    json.dumps(row["geometry"]),
                    row["accuracy_m"],
                    row["source_revision"],
                    row["retrieved"],
                ),
            )
    if state(conn, scope) != (wanted, revisions, approvals):
        raise ValueError("geography insert did not reproduce the exact revision")
    return True


def project(conn: Connection, scope: Scope = NATURAL) -> bytes:
    """Project the stored geography rows for the static build, from SQL."""
    rows = conn.execute(
        """
        SELECT l.place_id, l.source_id, l.source_version, l.locator,
               l.role, l.status, l.period_label, l.attribution, l.license,
               l.accuracy_m::float8, l.source_revision, l.retrieved_on::text,
               r.provenance_uri, r.sha256, ST_AsGeoJSON(l.geometry, 9)
        FROM atlas.location l
        JOIN source.revision r
          ON (r.source_id, r.version) = (l.source_id, l.source_version)
        WHERE l.source_id = %s
        ORDER BY l.place_id COLLATE "C", l.locator COLLATE "C"
        """,
        (scope.source,),
    ).fetchall()
    names = [
        "place_id",
        "source_id",
        "source_version",
        "locator",
        "role",
        "status",
        "period_label",
        "attribution",
        "license",
        "accuracy_m",
        "source_revision",
        "retrieved",
        "uri",
        "sha256",
    ]
    order = scope.order
    observations = sorted(
        (
            {
                **dict(zip(names, row[:14], strict=True)),
                "geometry": json.loads(str(row[14])),
            }
            for row in rows
        ),
        key=lambda item: order.index(str(item["place_id"])),
    )
    return compact_json(
        {
            "schema": scope.projection_schema,
            "coverage": "partial",
            "proposal_sha256": scope.checksum,
            "observations": observations,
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
    scope: Scope = NATURAL,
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
            raise PermissionError("geography changes require the owner")
        before = atlas.load(conn, *layers, verify_only=True)
        if scope != NATURAL:
            from sacra73 import atlas_append, jerusalen, judea, openbible, poblaciones

            if not all(
                atlas_append.stored_exact(conn, batch)
                for batch in (*jerusalen.BATCH.after, jerusalen.BATCH)
            ):
                raise ValueError(
                    "geography requires the exact Atlas batches through Jerusalem"
                )
            if scope == poblaciones.SCOPE:
                if not openbible.present(conn):
                    raise ValueError(
                        "settlement geography requires the exact OpenBible pilot"
                    )
                if not atlas_append.stored_exact(conn, judea.BATCH):
                    raise ValueError(
                        "settlement geography requires the exact Judea batch"
                    )
        inserted = apply(conn, proposal, approval, verify_only=verify_only, scope=scope)
        after = atlas.load(conn, *layers, verify_only=True)
        if before.database_sha256 != after.database_sha256:
            raise ValueError("approved Atlas layers changed")
        result = inserted, project(conn, scope)
    return result


def main(scope: Scope = NATURAL) -> None:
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
    if output.exists():
        raise FileExistsError(output)
    proposal = read_proposal(args.proposal, scope)
    approval = read_approval(args.approval, scope)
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
            scope=scope,
        )
    with output.open("xb") as handle:
        output.chmod(0o600)
        handle.write(data)
    action = "apply" if args.apply else "verify" if args.verify else "rollback"
    print(action, "append" if inserted else "NOOP", digest(data))


if __name__ == "__main__":
    main()
