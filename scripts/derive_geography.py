# SPDX-License-Identifier: Apache-2.0
"""Derive the cropped basemap and the private geography proposal from Natural Earth.

The inputs are the official Natural Earth v5.1.2 GeoJSON layers, checked by
SHA-256 before use. PostGIS does the clipping and ring orientation; nothing is
simplified or drawn by hand. The connection is used only to compute geometry,
so point it at a disposable database (libpq PG* variables).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import psycopg

from sacra73 import geography as geo
from sacra73.atlas_load import PLACES_SHA256, compact_json

# West, south, east, north: the eastern Mediterranean coast and the Levant.
BOX = (33.9, 30.9, 36.5, 33.8)


def read_layer(directory: Path, layer: str) -> list[dict[str, Any]]:
    raw = (directory / f"{layer}.geojson").read_bytes()
    if hashlib.sha256(raw).hexdigest() != geo.LAYERS[layer][0]:
        raise ValueError(f"{layer} checksum mismatch")
    return json.loads(raw)["features"]


def clip(conn: psycopg.Connection[Any], geometry: object, dimension: int) -> Any:
    row = conn.execute(
        """
        WITH source AS (
            SELECT ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326) AS geom
        ), cut AS (
            SELECT ST_Multi(ST_CollectionExtract(
                ST_Intersection(geom, ST_MakeEnvelope(%s,%s,%s,%s,4326)), %s
            )) AS geom
            FROM source
            WHERE geom && ST_MakeEnvelope(%s,%s,%s,%s,4326)
        )
        SELECT ST_AsGeoJSON(geom, 6) FROM cut WHERE NOT ST_IsEmpty(geom)
        """,
        (json.dumps(geometry), *BOX, dimension, *BOX),
    ).fetchone()
    return None if row is None else json.loads(row[0])["coordinates"]


def basemap(conn: psycopg.Connection[Any], directory: Path) -> dict[str, Any]:
    layers: dict[str, list[Any]] = {"land": [], "water": [], "rivers": []}
    for feature in read_layer(directory, "ne_10m_land"):
        parts = clip(conn, feature["geometry"], 3)
        if parts:
            layers["land"].extend(parts)
    for feature in read_layer(directory, "ne_10m_lakes"):
        parts = clip(conn, feature["geometry"], 3) if feature["geometry"] else None
        if parts:
            layers["water"].extend(parts)
    for feature in read_layer(directory, "ne_10m_rivers_lake_centerlines"):
        if feature["properties"]["featurecla"] != "River" or not feature["geometry"]:
            continue
        parts = clip(conn, feature["geometry"], 2)
        if parts:
            layers["rivers"].extend(parts)
    return {
        "schema": "s73.basemap/1",
        "credit": "Made with Natural Earth.",
        "license": "Natural Earth public domain",
        "terms": geo.TERMS,
        "release": geo.RELEASE,
        "retrieved": geo.RETRIEVED,
        "derivation": (
            "PostGIS ST_Intersection with the bounds; no simplification; "
            "six decimal places; contemporary generalized context."
        ),
        "bounds": list(BOX),
        "sources": [
            {
                "layer": layer,
                "version": geo.LAYERS[layer][1],
                "uri": geo.source_uri(layer),
                "sha256": geo.LAYERS[layer][0],
            }
            for layer in (
                "ne_10m_land",
                "ne_10m_lakes",
                "ne_10m_rivers_lake_centerlines",
            )
        ],
        **layers,
    }


def observation(
    conn: psycopg.Connection[Any], directory: Path, spec: geo.Feature
) -> dict[str, Any]:
    matches = [
        feature
        for feature in read_layer(directory, spec.layer)
        if all(feature["properties"].get(k) == v for k, v in spec.match)
    ]
    if len(matches) != 1:
        raise ValueError(f"ambiguous source feature: {spec.place_id}")
    row = conn.execute(
        """
        WITH source AS (
            SELECT ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326) AS geom
        )
        SELECT ST_AsGeoJSON(ST_ForcePolygonCCW(geom), 9), ST_IsValid(geom)
        FROM source
        """,
        (json.dumps(matches[0]["geometry"]),),
    ).fetchone()
    assert row is not None
    if not row[1]:
        raise ValueError(f"invalid source geometry: {spec.place_id}")
    return {**spec.record(), "geometry": json.loads(row[0])}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--basemap", type=Path, required=True)
    parser.add_argument("--proposal", type=Path, required=True)
    args = parser.parse_args()
    with psycopg.connect(connect_timeout=5) as conn:
        context = basemap(conn, args.sources)
        proposal = {
            "schema": geo.SCHEMA,
            "coverage": "partial",
            "places_sha256": PLACES_SHA256,
            "observations": [
                observation(conn, args.sources, spec) for spec in geo.FEATURES
            ],
            "unresolved": [
                {"place_id": place_id, "reason": reason}
                for place_id, reason in geo.UNRESOLVED
            ],
        }
        conn.rollback()
    args.basemap.write_bytes(compact_json(context))
    args.proposal.write_bytes(compact_json(proposal))
    for path in (args.basemap, args.proposal):
        print(path.name, hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
