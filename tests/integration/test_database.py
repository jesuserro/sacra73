# SPDX-License-Identifier: Apache-2.0
import csv
import gzip
import io
import json
import os
import secrets
import subprocess
import tomllib
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from time import perf_counter
from typing import Any, cast
from uuid import uuid4
from zipfile import ZipFile

import psycopg
import pytest

from sacra73 import alternative_outline as alt
from sacra73 import (
    atlas_load,
    catalogue,
    chronology,
    geography,
    native_outlines,
    relations,
    structure_bundle,
    torres_index_load,
    torres_load,
    webc,
    webc_candidate,
    webc_load,
    webc_promote,
    webc_verify,
)
from sacra73 import connections as xref
from sacra73 import (
    reference_outline as ref,
)
from sacra73.ingest import CANON, RELEASE_DIGESTS, RELEASE_MANIFEST, load_catalogue

pytestmark = pytest.mark.database
ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Database:
    compose: list[str]
    env: dict[str, str] = field(repr=False)
    port: int = 0

    def run(self, *args: str, data: bytes | None = None) -> bytes:
        result = subprocess.run(
            [*self.compose, *args],
            cwd=ROOT,
            env=self.env,
            input=data,
            capture_output=True,
            timeout=300,
            check=False,
        )
        if result.returncode:
            diagnostic = result.stderr.decode(errors="replace") + result.stdout.decode(
                errors="replace"
            )
            for key, value in self.env.items():
                if key.startswith("S73_"):
                    diagnostic = diagnostic.replace(value, "[redacted]")
            pytest.fail(f"Compose {args[0]} exited {result.returncode}\n{diagnostic}")
        return result.stdout

    def connect(
        self, role: str, *, dbname: str = "sacra73"
    ) -> psycopg.Connection[tuple[object, ...]]:
        return psycopg.connect(
            host="127.0.0.1",
            hostaddr="127.0.0.1",
            port=self.port,
            dbname=dbname,
            user=f"s73_{role}",
            password=self.env[f"S73_{role.upper()}_PASSWORD"],
            connect_timeout=5,
            sslmode="disable",
        )


@pytest.fixture
def database() -> Iterator[Database]:
    project = f"sacra73-db-test-{uuid4().hex[:12]}"
    compose = [
        "docker",
        "compose",
        "--profile",
        "migration",
        "--env-file",
        "/dev/null",
        "-f",
        "compose.test.yml",
        "-p",
        project,
    ]
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("COMPOSE_", "PG"))
    }
    env.update(
        {
            f"S73_{role}_PASSWORD": secrets.token_hex(24)
            for role in ("ADMIN", "OWNER", "INGEST", "READER")
        }
    )
    setup = Database(compose, env)
    config = json.loads(setup.run("config", "--format", "json", "--no-interpolate"))
    assert config["name"] == project
    assert config["volumes"]["pgdata"]["name"] == f"{project}_pgdata"
    assert not config["volumes"]["pgdata"].get("external")
    assert config["networks"]["default"]["name"] == f"{project}_default"
    assert not config["networks"]["default"].get("external")
    assert [
        (mount["source"], mount["target"])
        for mount in config["services"]["db"]["volumes"]
        if mount["type"] == "volume"
    ] == [("pgdata", "/var/lib/postgresql")]
    assert config["services"]["migrate"]["environment"]["LIQUIBASE_COMMAND_URL"] == (
        "jdbc:postgresql://db:5432/sacra73"
    )
    ports = config["services"]["db"]["ports"]
    assert len(ports) == 1
    assert ports[0]["host_ip"] == "127.0.0.1"
    assert "published" not in ports[0]
    assert all(
        mount["source"].startswith(str(ROOT / "db") + "/") and mount["read_only"]
        for service in config["services"].values()
        for mount in service.get("volumes", [])
        if mount["type"] == "bind"
    )
    try:
        setup.run("up", "-d", "--wait", "--wait-timeout", "60", "db")
        address = setup.run("port", "db", "5432").decode().strip()
        host, port = address.split(":")
        assert host == "127.0.0.1"
        yield Database(compose, env, int(port))
    finally:
        setup.run("down", "--volumes", "--timeout", "5")


def records(conn: psycopg.Connection[tuple[object, ...]]) -> list[dict[str, object]]:
    return [
        dict(position=position, id=book_id, testament=testament, en=en, es=es)
        for position, book_id, testament, en, es in conn.execute(
            """
            SELECT m.position, m.book_id, m.testament, en.label, es.label
            FROM scripture.canon_member m
            JOIN scripture.book_name en USING (canon_id, book_id)
            JOIN scripture.book_name es USING (canon_id, book_id)
            WHERE m.canon_id = %s AND en.language = 'en' AND es.language = 'es'
            ORDER BY m.position
            """,
            (CANON,),
        )
    ]


def check_passages(owner: psycopg.Connection[tuple[object, ...]]) -> None:
    owner.execute(
        """
        INSERT INTO source.revision VALUES ('test', '1', repeat('0',64), 'synthetic');
        INSERT INTO scripture.versification VALUES
            ('source-v','1','test','1'), ('target-v','1','test','1');
        INSERT INTO scripture.chapter VALUES
            ('source-v','1','GEN',1), ('target-v','1','GEN',1),
            ('target-v','1','EXO',1);
        INSERT INTO scripture.verse VALUES
            ('source-v','1','GEN',1,1,0), ('source-v','1','GEN',1,2,0),
            ('target-v','1','GEN',1,1,1), ('target-v','1','GEN',1,1,2),
            ('target-v','1','EXO',1,1,0);
        INSERT INTO scripture.edition VALUES ('synthetic','test','1','source-v','1');
        INSERT INTO scripture.verse_text VALUES
            ('synthetic','test','1','source-v','1','GEN',1,1,0,'native','i','a',NULL,'fixture');
        INSERT INTO scripture.passage VALUES
            ('single','source-v','1'), ('missing','source-v','1'),
            ('segments','target-v','1');
        INSERT INTO scripture.passage_span VALUES
            ('single','source-v','1',1,'GEN',1,1,0,1,1,0),
            ('missing','source-v','1',1,'GEN',1,2,0,1,2,0),
            ('segments','target-v','1',1,'GEN',1,1,1,1,1,2),
            ('segments','target-v','1',2,'EXO',1,1,0,1,1,0);
        INSERT INTO scripture.passage_mapping VALUES
            ('split','test','1','single','source-v','1','segments','target-v','1','split'),
            ('join','test','1','segments','target-v','1','single','source-v','1','join'),
            ('omit','test','1','missing','source-v','1',NULL,'target-v','1','omission');
        """
    )
    assert owner.execute(
        "SELECT position, book_id FROM scripture.passage_span"
        " WHERE passage_id = 'segments' ORDER BY position"
    ).fetchall() == [(1, "GEN"), (2, "EXO")]
    with pytest.raises(psycopg.errors.CheckViolation), owner.transaction():
        owner.execute(
            "INSERT INTO scripture.passage_span"
            " VALUES ('segments','target-v','1',3,'GEN',1,1,2,1,1,1)"
        )
    with pytest.raises(psycopg.errors.CheckViolation), owner.transaction():
        owner.execute(
            "UPDATE scripture.passage_mapping SET to_passage = NULL"
            " WHERE mapping_id = 'split'"
        )
    assert owner.execute(
        "SELECT count(*) FROM source.publication_approval WHERE source_id = 'test'"
    ).fetchone() == (0,)
    owner.rollback()


def geojson(shape: str, coords: object) -> str:
    return json.dumps(dict(type=shape, coordinates=coords))


def enable_postgis(database: Database, dbname: str) -> None:
    database.run(
        "exec",
        "-T",
        "db",
        "psql",
        "-X",
        "-U",
        "postgres",
        "-d",
        dbname,
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        "CREATE EXTENSION IF NOT EXISTS postgis;",
    )


CHANGELOG = [
    ("001-foundation",),
    ("002-native-scripture",),
    ("003-native-outlines",),
    ("004-connections",),
    ("005-atlas-assertions",),
    ("006-native-geometry",),
    ("007-torres-native-storage",),
    ("008-atlas-layers",),
]


def test_atlas_assertions(database: Database) -> None:
    database.run("run", "--rm", "--build", "migrate")
    database.run("run", "--rm", "migrate")
    with database.connect("owner") as db:
        assert db.execute(
            "SELECT extname FROM pg_extension WHERE extname = 'postgis'"
        ).fetchone() == ("postgis",)
        assert db.execute(
            "SELECT id FROM databasechangelog ORDER BY orderexecuted DESC LIMIT 1"
        ).fetchone() == ("008-atlas-layers",)
        db.execute("""
            INSERT INTO source.revision
            VALUES ('fixture','1',repeat('a',64),'synthetic');
            INSERT INTO atlas.place VALUES ('a','A','region'), ('b','A','river');
            INSERT INTO atlas.alias VALUES ('a','B','es','fixture','1');
            INSERT INTO atlas.location
                (place_id, source_id, source_version, locator, attribution,
                 role, status, reason)
            VALUES ('a','fixture','1','x','test','extent','unknown','missing'),
                   ('b','fixture','1','x','test','course','unlocated','missing');
        """)
        point = [10, 20]
        line = [point, [12, 20]]
        ring = [point, [12, 20], [12, 22], [10, 22], point]
        hole = [[11, 21], [11, 21.5], [11.5, 21.5], [11.5, 21], [11, 21]]
        other = [[30, 40], [31, 40], [31, 41], [30, 40]]
        valid = [
            ("Point", point),
            ("MultiPoint", [point, [180, -90]]),
            ("LineString", line),
            ("MultiLineString", [line, other]),
            ("Polygon", [ring, hole]),
            ("MultiPolygon", [[ring], [other]]),
        ]
        for shape, coords in valid:
            db.execute(
                """
                INSERT INTO atlas.location
                    (place_id,source_id,source_version,locator,attribution,
                     role,status,geometry,valid_years)
                VALUES ('a','fixture','1','x','test','extent','uncertain',
                    ST_SetSRID(ST_GeomFromGeoJSON(%s),4326),'[-50,0]')
            """,
                (geojson(shape, coords),),
            )
        db.execute("""
            INSERT INTO atlas.location
                (place_id,source_id,source_version,locator,attribution,
                     role,status,geometry,valid_years)
            VALUES ('b','fixture','1','y','test','course','located',
                ST_SetSRID(ST_GeomFromGeoJSON(
                    '{"type":"LineString","coordinates":[[10,20],[11,21]]}'),4326),'[0,)'),
                ('b','fixture','1','z','test','ancient_site','uncertain',
                ST_SetSRID(ST_GeomFromGeoJSON(
                    '{"type":"Point","coordinates":[9,21]}'),4326),'(,0]');
        """)
        assert db.execute(
            "SELECT count(*) FROM atlas.location WHERE place_id='a'"
        ).fetchone() == (7,)
        assert db.execute(
            """
            SELECT GeometryType(geometry), ST_SRID(geometry), ST_NDims(geometry),
                   ST_X(geometry), ST_Y(geometry)
            FROM atlas.location
            WHERE place_id='a' AND GeometryType(geometry)='POINT'
            """
        ).fetchone() == ("POINT", 4326, 2, 10.0, 20.0)
        invalid: list[tuple[str, object]] = [
            ("Point", [0, 0]),
            ("Point", [181, 0]),
            ("Point", [0, -91]),
            ("Point", [1, 2, 3]),
            ("LineString", [[170, 1], [-170, 1]]),
            ("MultiPoint", []),
            ("MultiPoint", [point, [0, 100]]),
            ("LineString", [point]),
            ("LineString", [point, point]),
            ("MultiLineString", [line, [point]]),
            ("Polygon", [ring[:-1]]),
            ("Polygon", [ring, other[::-1]]),
            ("Polygon", [ring, hole, hole]),
            ("Polygon", [[point, [12, 22], [10, 22], [12, 20], point]]),
            ("Polygon", [[point, [13, 23], [10, 22], [12, 20], point]]),
            ("MultiPolygon", [[ring], [ring]]),
            ("GeometryCollection", [point]),
        ]
        for shape, coords in invalid:
            with pytest.raises(psycopg.Error), db.transaction():
                db.execute(
                    "UPDATE atlas.location SET geometry="
                    "ST_SetSRID(ST_GeomFromGeoJSON(%s),4326)"
                    " WHERE status='uncertain' AND place_id='a'",
                    (geojson(shape, coords),),
                )
        with pytest.raises(psycopg.Error), db.transaction():
            db.execute(
                "UPDATE atlas.location SET geometry="
                "ST_GeomFromText('POLYGON((10 20, 10 22, 12 22, 12 20, 10 20))',4326)"
                " WHERE status='uncertain' AND place_id='a'"
            )
        for change in (
            "geometry = NULL",
            "status = 'unknown'",
            "accuracy_m = -1",
            "role = 'modern_representative'",
            "valid_years = '[1.5,2]'",
        ):
            with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
                db.execute(
                    f"UPDATE atlas.location SET {change}"
                    " WHERE status='uncertain' AND place_id='a'"
                    " AND GeometryType(geometry) <> 'POINT'"
                )
        with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
            db.execute(
                "UPDATE atlas.location SET status='located' WHERE geometry IS NULL"
            )
        with pytest.raises(psycopg.errors.ForeignKeyViolation), db.transaction():
            db.execute("UPDATE atlas.location SET source_version='missing'")
        db.execute("""
            INSERT INTO atlas.event_time
                (event_id,source_id,source_version,locator,axis,years,
                 month,day,precision,certainty)
            VALUES ('test','fixture','1','x',NULL,NULL,NULL,NULL,'unknown','unknown'),
                   ('test','fixture','1','x','astronomical_gregorian',
                    '[0,0]',2,29,'day','asserted'),
                   ('test','fixture','1','x','astronomical_gregorian',
                    '[-45,-45]',3,NULL,'month','uncertain'),
                   ('test','fixture','1','x','astronomical_gregorian',
                    '(,-6000000000]',NULL,NULL,'year','approximate'),
                   ('test','fixture','1','x','years_before_1950',
                    '[4500000000.125,)',NULL,NULL,'fractional_year','approximate'),
                   ('test','fixture','1','x','years_after_big_bang',
                    '[0.000000001,13800000000]',NULL,NULL,'fractional_year','uncertain');
        """)
        for change in (
            "day=30",
            "month=NULL",
            "years='[1,1]'",
            "years='[0,1]'",
            "years='empty'",
            "years='(,)'",
            "axis=NULL",
            "certainty='unknown'",
            "axis='years_before_1950'",
            "years='[NaN,NaN]'",
            "years='[Infinity,Infinity]'",
            "years='[0.5,0.5]'",
            "years='(,0]'",
            "years=NULL",
        ):
            with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
                db.execute(
                    f"UPDATE atlas.event_time SET {change} WHERE precision='day'"
                )
        with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
            db.execute(
                "UPDATE atlas.event_time SET years='[-1,1]'"
                " WHERE axis='years_after_big_bang'"
            )
        with pytest.raises(psycopg.errors.ForeignKeyViolation), db.transaction():
            db.execute("UPDATE atlas.event_time SET source_version='missing'")
        db.rollback()


def test_native_spatial_predicates(database: Database) -> None:
    database.run("run", "--rm", "--build", "migrate")
    with database.connect("owner") as db:
        db.execute("""
            INSERT INTO source.revision
            VALUES ('fixture','1',repeat('a',64),'synthetic');
            INSERT INTO atlas.place VALUES ('a','A','region');
            INSERT INTO atlas.location
                (place_id,source_id,source_version,locator,attribution,
                 role,status,geometry)
            VALUES
                ('a','fixture','1','p','test','extent','located',
                 ST_SetSRID(ST_GeomFromGeoJSON(
                    '{"type":"Point","coordinates":[10,20]}'),4326)),
                ('a','fixture','1','q','test','extent','located',
                 ST_SetSRID(ST_GeomFromGeoJSON(
                    '{"type":"Polygon","coordinates":[[[9,19],[11,19],[11,21],[9,21],[9,19]]]}'),4326));
        """)
        nearby = db.execute(
            """
            SELECT ST_DWithin(
                a.geometry::geography, b.geometry::geography, 250000)
            FROM atlas.location a, atlas.location b
            WHERE a.locator='p' AND b.locator='q'
            """
        ).fetchone()
        assert nearby == (True,)
        assert db.execute(
            """
            SELECT ST_Intersects(a.geometry, b.geometry)
            FROM atlas.location a, atlas.location b
            WHERE a.locator='p' AND b.locator='q'
            """
        ).fetchone() == (True,)
        indexdef = db.execute(
            """
            SELECT indexdef FROM pg_indexes
            WHERE schemaname='atlas' AND indexname='location_geometry'
            """
        ).fetchone()
        assert indexdef is not None
        assert str(indexdef[0]).startswith(
            "CREATE INDEX location_geometry ON atlas.location USING gist (geometry)"
        )
        db.execute("SET enable_seqscan = off")
        plan = "\n".join(
            str(row[0])
            for row in db.execute(
                """
                EXPLAIN SELECT assertion_id FROM atlas.location
                WHERE geometry && ST_SetSRID(ST_MakeEnvelope(9,19,11,21),4326)
                """
            )
        )
        assert "location_geometry" in plan
        db.rollback()


def test_schema_five_to_native_geometry(database: Database) -> None:
    database.run(
        "run",
        "--rm",
        "--build",
        "migrate",
        "--search-path=/liquibase/changelog",
        "--changelog-file=schema.sql",
        "update-count",
        "--count=5",
    )
    with database.connect("owner") as db:
        assert db.execute(
            "SELECT id FROM databasechangelog ORDER BY orderexecuted DESC LIMIT 1"
        ).fetchone() == ("005-atlas-assertions",)
        db.execute("""
            INSERT INTO source.revision
            VALUES ('fixture','1',repeat('a',64),'synthetic');
            INSERT INTO atlas.place VALUES ('a','A','region');
            INSERT INTO atlas.location
                (place_id,source_id,source_version,locator,attribution,
                 role,status,reason)
            VALUES ('a','fixture','1','n','test','extent','unknown','missing');
            INSERT INTO atlas.location
                (place_id,source_id,source_version,locator,attribution,
                 role,status,geometry)
            VALUES
                ('a','fixture','1','p','test','modern_representative','located',
                 '{"type":"Point","coordinates":[10,20]}'),
                ('a','fixture','1','l','test','course','located',
                 '{"type":"LineString","coordinates":[[10,20],[12,20]]}'),
                ('a','fixture','1','g','test','extent','uncertain',
                 '{"type":"Polygon","coordinates":[[[10,20],[12,20],[12,22],[10,22],[10,20]]]}');
        """)
        db.commit()
    database.run("run", "--rm", "migrate")
    database.run("run", "--rm", "migrate")
    with database.connect("owner") as db:
        assert (
            db.execute(
                "SELECT id FROM databasechangelog ORDER BY orderexecuted"
            ).fetchall()
            == CHANGELOG
        )
        rows = db.execute(
            """
            SELECT locator, geometry IS NULL, GeometryType(geometry),
                   ST_SRID(geometry), ST_AsGeoJSON(geometry, 15, 0)::json
            FROM atlas.location ORDER BY locator
            """
        ).fetchall()
        assert rows[0][0:2] == ("g", False)
        assert rows[0][2:] == (
            "POLYGON",
            4326,
            {
                "type": "Polygon",
                "coordinates": [[[10, 20], [12, 20], [12, 22], [10, 22], [10, 20]]],
            },
        )
        assert rows[1] == (
            "l",
            False,
            "LINESTRING",
            4326,
            {"type": "LineString", "coordinates": [[10, 20], [12, 20]]},
        )
        assert rows[2] == ("n", True, None, None, None)
        assert rows[3] == (
            "p",
            False,
            "POINT",
            4326,
            {"type": "Point", "coordinates": [10, 20]},
        )
        db.rollback()


def test_postgresql_foundation(
    database: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PGHOSTADDR", "192.0.2.1")
    database.run("run", "--rm", "--build", "migrate")
    database.run("run", "--rm", "migrate")

    with database.connect("owner") as owner:
        assert owner.execute("SHOW server_version_num").fetchone() == ("190000",)
        assert (
            owner.execute(
                "SELECT id FROM databasechangelog ORDER BY orderexecuted"
            ).fetchall()
            == CHANGELOG
        )
        for role in ("s73_owner", "s73_ingest", "s73_reader"):
            assert owner.execute(
                "SELECT rolsuper, rolcreatedb, rolcreaterole"
                " FROM pg_roles WHERE rolname = %s",
                (role,),
            ).fetchone() == (False, False, False)
        # Verify rollback preserves the unexpected row.
        owner.execute(
            "INSERT INTO source.revision VALUES ('other', '1', repeat('0',64), 'test')"
        )
        owner.execute("INSERT INTO scripture.book VALUES ('ZZZ')")
        owner.execute(
            "INSERT INTO scripture.canon_member"
            " VALUES ('sacra73','ZZZ',1,'OT','other','1')"
        )
        owner.commit()
        with (
            database.connect("ingest") as ingest,
            pytest.raises(ValueError, match="conflicting catalogue membership"),
        ):
            load_catalogue(ingest)
        assert owner.execute("SELECT book_id FROM scripture.book").fetchall() == [
            ("ZZZ",)
        ]
        assert owner.execute("SELECT count(*) FROM source.revision").fetchone() == (1,)
        assert owner.execute(
            "SELECT count(*) FROM source.publication_approval"
        ).fetchone() == (0,)
        owner.execute("DELETE FROM scripture.canon_member")
        owner.execute("DELETE FROM scripture.book")
        owner.execute("DELETE FROM source.revision")
        owner.commit()

    with database.connect("owner") as owner:
        owner.execute(
            "INSERT INTO source.revision"
            " VALUES (%s, 'conflicting', repeat('0',64), 'test')",
            (catalogue.SOURCE_ID,),
        )
        owner.commit()
        with (
            database.connect("ingest") as ingest,
            pytest.raises(ValueError, match="conflicting catalogue source revision"),
        ):
            load_catalogue(ingest)
        assert owner.execute("SELECT version FROM source.revision").fetchall() == [
            ("conflicting",)
        ]
        owner.execute("DELETE FROM source.revision")

    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        before = ingest.execute(
            "SELECT xmin, * FROM scripture.book_name ORDER BY 2,3,4"
        ).fetchall()
        load_catalogue(ingest)
        assert (
            ingest.execute(
                "SELECT xmin, * FROM scripture.book_name ORDER BY 2,3,4"
            ).fetchall()
            == before
        )
        with pytest.raises(psycopg.errors.InsufficientPrivilege), ingest.transaction():
            ingest.execute("DELETE FROM scripture.book")
        with pytest.raises(psycopg.errors.InsufficientPrivilege), ingest.transaction():
            ingest.execute("CREATE TABLE scripture.unexpected (id int)")

    files = catalogue.export_files()
    for name, digest in RELEASE_DIGESTS.items():
        assert catalogue.sha256(files[name]) == digest
    with database.connect("reader") as reader:
        rows = records(reader)
        assert rows == json.loads(files["books.json"])
        assert [
            {key: "" if value is None else str(value) for key, value in row.items()}
            for row in rows
        ] == list(csv.DictReader(io.StringIO(files["books.csv"].decode())))
        assert Counter(row["testament"] for row in rows) == {"OT": 46, "NT": 27}
        assert reader.execute(
            "SELECT count(*) FROM scripture.book_name"
        ).fetchone() == (146,)
        with pytest.raises(psycopg.errors.InsufficientPrivilege), reader.transaction():
            reader.execute("INSERT INTO scripture.book VALUES ('ZZZ')")
        with pytest.raises(psycopg.errors.InsufficientPrivilege), reader.transaction():
            reader.execute("SELECT * FROM scripture.verse_text")

    with database.connect("owner") as owner:
        assert owner.execute(
            "SELECT provenance_uri FROM source.revision"
        ).fetchall() == [(RELEASE_MANIFEST,)]
        with pytest.raises(psycopg.errors.CheckViolation), owner.transaction():
            owner.execute("INSERT INTO scripture.book VALUES ('ESG')")
        with pytest.raises(psycopg.errors.ForeignKeyViolation), owner.transaction():
            owner.execute(
                "INSERT INTO scripture.verse VALUES ('unknown','1','GEN',1,1,0)"
            )
        owner.execute(
            "UPDATE source.publication_approval SET license = 'conflict'"
            " WHERE format = 'CSV'"
        )
        owner.commit()
        with (
            database.connect("ingest") as ingest,
            pytest.raises(ValueError, match="conflicting catalogue rights"),
        ):
            load_catalogue(ingest)
        assert owner.execute(
            "SELECT license FROM source.publication_approval WHERE format = 'CSV'"
        ).fetchone() == ("conflict",)
        owner.execute(
            "UPDATE source.publication_approval SET license = 'CC0-1.0'"
            " WHERE format = 'CSV'"
        )

    with database.connect("owner") as owner:
        check_passages(owner)
        assert owner.execute(
            "SELECT count(*) FROM scripture.verse_text"
        ).fetchone() == (0,)

    archive = tmp_path / "catalogue.dump"
    archive.write_bytes(
        database.run("exec", "-T", "db", "pg_dump", "-U", "s73_owner", "-Fc", "sacra73")
    )
    database.run(
        "exec",
        "-T",
        "db",
        "createdb",
        "-U",
        "postgres",
        "-O",
        "s73_owner",
        "s73_restore",
    )
    database.run(
        "exec",
        "-T",
        "db",
        "psql",
        "-X",
        "-U",
        "postgres",
        "-d",
        "s73_restore",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        "REVOKE ALL ON DATABASE s73_restore FROM PUBLIC;"
        " GRANT CONNECT ON DATABASE s73_restore TO s73_ingest, s73_reader;"
        " REVOKE ALL ON SCHEMA public FROM PUBLIC;",
    )
    enable_postgis(database, "s73_restore")
    database.run(
        "exec",
        "-T",
        "db",
        "pg_restore",
        "-U",
        "postgres",
        "--exit-on-error",
        "--single-transaction",
        "-d",
        "s73_restore",
        data=archive.read_bytes(),
    )
    database.run(
        "exec",
        "-T",
        "db",
        "psql",
        "-X",
        "-U",
        "postgres",
        "-d",
        "s73_restore",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        "REVOKE ALL ON SCHEMA topology FROM PUBLIC;"
        " GRANT USAGE ON SCHEMA topology TO s73_owner;"
        " GRANT SELECT ON ALL TABLES IN SCHEMA topology TO s73_owner;"
        " GRANT SELECT ON ALL SEQUENCES IN SCHEMA topology TO s73_owner;",
    )
    with database.connect("reader", dbname="s73_restore") as reader:
        assert records(reader) == rows
        with pytest.raises(psycopg.errors.InsufficientPrivilege), reader.transaction():
            reader.execute("INSERT INTO scripture.book VALUES ('ZZZ')")
    with database.connect("owner", dbname="s73_restore") as owner:
        assert owner.execute(
            "SELECT format, license FROM source.publication_approval ORDER BY format"
        ).fetchall() == [("CSV", "CC0-1.0"), ("JSON", "CC0-1.0")]
        assert (
            owner.execute(
                "SELECT id FROM databasechangelog ORDER BY orderexecuted"
            ).fetchall()
            == CHANGELOG
        )
        assert owner.execute(
            "SELECT extname FROM pg_extension WHERE extname = 'postgis'"
        ).fetchone() == ("postgis",)


def test_webc_ingest_transaction(
    database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    database.run("run", "--rm", "--build", "migrate")
    book = webc.parse_book(
        "synthetic.usfm",
        b"\\id PSA fixture\n\\c 1\n\\d Title.\n\\v 1-2 Example.\n",
        "PSA",
        1,
        1,
    )
    books = [book]
    monkeypatch.setattr(
        webc_load, "SILVER_SHA256", webc_load.snapshot_digest(webc_load.records(books))
    )
    monkeypatch.setattr(
        webc_load,
        "STRUCTURAL_SHA256",
        webc_load.snapshot_digest((webc_load.structural_records(books),)),
    )
    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        with pytest.raises(PermissionError):
            webc_load.load(ingest, books)
        with pytest.raises(psycopg.errors.InsufficientPrivilege), ingest.transaction():
            webc_load.authorize(ingest)
    with database.connect("owner") as owner:
        webc_load.authorize(owner)
    with database.connect("ingest") as ingest:
        duplicate = replace(book, structural=(book.structural[0], book.structural[0]))
        with monkeypatch.context() as patched:
            patched.setattr(
                webc_load,
                "STRUCTURAL_SHA256",
                webc_load.snapshot_digest((webc_load.structural_records([duplicate]),)),
            )
            with pytest.raises(psycopg.errors.UniqueViolation):
                webc_load.load(ingest, [duplicate])
        assert ingest.execute(
            "SELECT COUNT(*) FROM scripture.native_book"
        ).fetchone() == (0,)
        ingest.rollback()
        first = webc_load.load(ingest, books)
        assert first.inserted
        second = webc_load.load(ingest, books)
        assert not second.inserted
        assert first.source_sha256 == second.database_sha256
        assert first.structural_sha256 == second.database_structural_sha256
        with pytest.raises(psycopg.errors.InsufficientPrivilege), ingest.transaction():
            ingest.execute("UPDATE scripture.native_unit SET wording = 'changed'")
    with database.connect("owner") as owner:
        check_outline_constraints(owner, book)
    with database.connect("owner") as owner:
        owner.execute(
            "UPDATE scripture.native_structural_unit SET wording = 'conflict fixture'"
        )
    with database.connect("ingest") as ingest:
        with pytest.raises(ValueError, match="conflicts"):
            webc_load.load(ingest, books)
        assert ingest.execute(
            "SELECT wording FROM scripture.native_structural_unit"
        ).fetchall() == [("conflict fixture",)]
    with (
        database.connect("reader") as reader,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
    ):
        reader.execute("SELECT * FROM scripture.native_structural_unit")


def synthetic_proposal(
    book: webc.Book,
    outline: str,
    chapters: list[list[webc.Unit | webc.StructuralUnit]],
    *,
    revision: int = 1,
    predecessor: ref.Proposal | None = None,
    title: str = "Fixture",
) -> ref.Proposal:
    sections = [ref.Section(outline, None, f"{title} es", f"{title} en")]
    sections.append(ref.Section(f"{outline}.001", outline, "Parte", "Part"))
    for number, units in enumerate(chapters, 2):
        sections.append(
            ref.Section(
                f"{outline}.{number:03}",
                f"{outline}.001",
                f"Sección {number}",
                f"Section {number}",
                units[0].locator,
                units[-1].locator,
            )
        )
    return ref.Proposal(
        revision,
        predecessor.digest() if predecessor else None,
        "Synthetic regression fixture",
        "Fixture proposer",
        "Fixture model",
        "Fixture methodology",
        tuple(sections),
        outline,
    )


def test_chained_outline_loads_are_atomic(
    database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    database.run("run", "--rm", "--build", "migrate")
    genesis = webc.parse_book(
        "gen.usfm",
        b"\\id GEN fixture\n\\c 1\n\\p\n\\v 1 A.\n\\v 2 B.\n\\c 2\n\\p\n\\v 1 C.\n",
        "GEN",
        1,
        1,
    )
    psalms = webc.parse_book(
        "psa.usfm",
        b"\\id PSA fixture\n\\c 1\n\\d One.\n\\v 1 A.\n\\c 2\n\\d Two.\n\\v 1 B.\n",
        "PSA",
        2,
        2,
    )
    books = [genesis, psalms]
    monkeypatch.setattr(
        webc_load, "SILVER_SHA256", webc_load.snapshot_digest(webc_load.records(books))
    )
    monkeypatch.setattr(
        webc_load,
        "STRUCTURAL_SHA256",
        webc_load.snapshot_digest((webc_load.structural_records(books),)),
    )
    with database.connect("owner") as owner:
        webc_load.authorize(owner)
    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        webc_load.load(ingest, books)

    def split(book: webc.Book) -> list[list[webc.Unit | webc.StructuralUnit]]:
        units = webc_candidate.source_order(book)
        return [[unit for unit in units if unit.chapter == c] for c in book.chapters]

    first = synthetic_proposal(genesis, "s73.ref.gen", split(genesis))
    second = synthetic_proposal(psalms, "s73.ref.psa", split(psalms))
    third = synthetic_proposal(
        psalms,
        "s73.ref.psa",
        split(psalms),
        revision=2,
        predecessor=second,
        title="Revised",
    )
    bad = replace(third, predecessor_sha256="0" * 64)
    chain = (first, second, third)
    reviews = {
        proposal.digest(): ref.Review(
            "accepted", proposal.digest(), "Disposable fixture reviewer", "2026-12-12"
        )
        for proposal in (*chain, bad)
    }

    def load_all(owner: psycopg.Connection[tuple[object, ...]]) -> list[bool]:
        return [
            ref.load(
                owner,
                books,
                proposal,
                review=reviews[proposal.digest()],
                dry_run=False,
            )
            for proposal in chain
        ]

    def counts(owner: psycopg.Connection[tuple[object, ...]]) -> tuple[object, ...]:
        row = owner.execute(
            "SELECT (SELECT count(*) FROM outline.revision),"
            " (SELECT count(*) FROM outline.section),"
            " (SELECT count(*) FROM outline.title),"
            " (SELECT count(*) FROM scripture.native_passage)"
        ).fetchone()
        assert row is not None
        return row

    with database.connect("owner") as owner:
        # A rejected later proposal rolls back every earlier load in the batch.
        with pytest.raises(ValueError, match="predecessor"), owner.transaction():
            assert ref.load(
                owner, books, first, review=reviews[first.digest()], dry_run=False
            )
            assert ref.load(
                owner, books, second, review=reviews[second.digest()], dry_run=False
            )
            ref.load(owner, books, bad, review=reviews[bad.digest()], dry_run=False)
        assert counts(owner) == (0, 0, 0, 0)

        with owner.transaction():
            assert load_all(owner) == [True, True, True]
            # Validation is immediate again after each load.
            with (
                pytest.raises(psycopg.errors.ForeignKeyViolation),
                owner.transaction(),
            ):
                owner.execute(
                    "INSERT INTO outline.section VALUES"
                    " ('s73.ref.gen', 9, 'orphan', 99, NULL,"
                    " jsonb_build_object('a', 1))"
                )
        persisted = counts(owner)
        assert persisted == (3, 12, 24, 12)

        # Exact replay of the whole batch inserts nothing.
        with owner.transaction():
            assert load_all(owner) == [False, False, False]
        assert counts(owner) == persisted

        # The native recovery uses the same ordering after another load.
        snapshot = native_outlines.Snapshot([], [], [], [], [])
        marker = psalms.structural[0]
        native_outlines.recover_book(
            psalms,
            [native_outlines.Marker(marker.marker, marker.offset, marker.end)],
            snapshot,
        )
        with owner.transaction():
            assert not ref.load(
                owner, books, first, review=reviews[first.digest()], dry_run=False
            )
            assert native_outlines.load(
                owner,
                books,
                snapshot,
                reviewer="Synthetic fixture",
                reviewed_on=date(2026, 12, 12),
                dry_run=False,
            )
        assert counts(owner)[0] == 4


def test_connection_loads_are_exact_and_append_only(
    database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    database.run("run", "--rm", "--build", "migrate")
    books = [
        webc.parse_book(
            "isa.usfm", b"\\id ISA x\n\\c 7\n\\p\n\\v 1 A.\n\\v 2 B.\n", "ISA", 1, 23
        ),
        webc.parse_book(
            "jer.usfm", b"\\id JER x\n\\c 1\n\\p\n\\v 1 C.\n", "JER", 2, 24
        ),
        webc.parse_book(
            "mat.usfm",
            b"\\id MAT x\n\\c 1\n\\p\n\\v 1 D.\n\\v 2 E.\n\\v 3 F.\n",
            "MAT",
            3,
            47,
        ),
    ]
    monkeypatch.setattr(
        webc_load, "SILVER_SHA256", webc_load.snapshot_digest(webc_load.records(books))
    )
    monkeypatch.setattr(
        webc_load,
        "STRUCTURAL_SHA256",
        webc_load.snapshot_digest((webc_load.structural_records(books),)),
    )
    with database.connect("owner") as owner:
        webc_load.authorize(owner)
    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        webc_load.load(ingest, books)

    def evidence(locator: str, note: str = "") -> dict[str, str]:
        return {
            "formula_locator": locator,
            "formula": "Fixture formula.",
            "correspondence": "Fixture correspondence.",
            "uncertainty": note,
        }

    quote = xref.Link(
        "explicit-quotation",
        xref.Range("MAT.1.1", "MAT.1.2"),
        xref.Range("ISA.7.1", "ISA.7.2"),
        None,
        "mapped",
        "high",
        evidence("MAT.1.1"),
    )
    open_claims = [
        xref.Link(
            "explicit-quotation",
            xref.Range("MAT.1.3", "MAT.1.3"),
            None,
            xref.Unresolved(book, claim),
            "unresolved",
            None,
            evidence("MAT.1.3", "No witness verse identified."),
        )
        for book, claim in ((None, "alpha"), ("JER", "beta"))
    ]
    first = xref.Proposal(
        "s73.xref.mat",
        1,
        None,
        "Fixture",
        "Fixture proposer",
        "Fixture model",
        "Fixture methodology",
        "partial",
        (quote, *open_claims),
    )
    added = xref.Link(
        "explicit-quotation",
        xref.Range("MAT.1.1", "MAT.1.1"),
        xref.Range("JER.1.1", "JER.1.1"),
        None,
        "mapped",
        "medium",
        evidence("MAT.1.1", "Fixture uncertainty."),
    )
    second = replace(
        first,
        revision=2,
        predecessor_sha256=first.digest(),
        links=(added, quote, *open_claims),
    )

    def review(proposal: xref.Proposal) -> xref.Review:
        return xref.Review(
            "accepted", proposal.digest(), "Fixture reviewer", "2026-12-18"
        )

    def counts(owner: psycopg.Connection[tuple[object, ...]]) -> tuple[object, ...]:
        row = owner.execute(
            "SELECT (SELECT count(*) FROM connection.revision),"
            " (SELECT count(*) FROM connection.link),"
            " (SELECT count(*) FROM scripture.native_passage),"
            " (SELECT count(*) FROM scripture.native_passage_span)"
        ).fetchone()
        assert row is not None
        return row

    with database.connect("owner") as owner:
        assert xref.load(owner, books, first)
        assert counts(owner) == (0, 0, 0, 0)
        with pytest.raises(PermissionError):
            xref.load(owner, books, first, dry_run=False)
        with pytest.raises(ValueError, match="predecessor"):
            xref.load(owner, books, second, review=review(second), dry_run=False)
        assert xref.load(owner, books, first, review=review(first), dry_run=False)
        # Three endpoint passages (five spans) carry three links, two unresolved.
        assert counts(owner) == (1, 3, 3, 5)
        assert not xref.load(owner, books, first, review=review(first), dry_run=False)
        assert owner.execute(
            "SELECT target_key, target_book FROM connection.link"
            " WHERE resolution = 'unresolved' ORDER BY position"
        ).fetchall() == [
            ("unresolved:canon:alpha", None),
            ("unresolved:JER:beta", "JER"),
        ]

        assert xref.load(owner, books, second, review=review(second), dry_run=False)
        # Endpoints are reused; only the two new ranges are added.
        assert counts(owner) == (2, 7, 5, 7)
        ids = owner.execute(
            "SELECT revision, link_id, position FROM connection.link"
            " WHERE source_passage = %s AND relation = 'explicit-quotation'"
            " AND target_passage = %s ORDER BY revision",
            (
                quote.source.endpoint(),
                quote.target.endpoint() if quote.target else None,
            ),
        ).fetchall()
        assert [(r, p) for r, _, p in ids] == [(1, 1), (2, 2)]
        assert ids[0][1] == ids[1][1] == quote.link_id("s73.xref.mat")

        with pytest.raises(psycopg.errors.RaiseException), owner.transaction():
            owner.execute("UPDATE connection.link SET confidence = 'low'")
        with pytest.raises(psycopg.errors.RaiseException), owner.transaction():
            owner.execute("DELETE FROM connection.revision")
        with (
            pytest.raises(psycopg.errors.RaiseException, match="immutable"),
            owner.transaction(),
        ):
            owner.execute(
                "INSERT INTO scripture.native_passage_span VALUES"
                " (%s, 9, 'webc', 'eng-web-c', '2026-12-07', 'MAT.1.3', NULL)",
                (quote.source.endpoint(),),
            )
        source = quote.source.endpoint()
        evidence_json = '{"a": 1}'
        bad_rows = (
            (psycopg.errors.CheckViolation, "unresolved:canon:Bad Claim", None),
            (psycopg.errors.CheckViolation, "unresolved:JER:x", None),
            (psycopg.errors.ForeignKeyViolation, "unresolved:ZZZ:x", "ZZZ"),
        )
        for error, key, book in bad_rows:
            with pytest.raises(error), owner.transaction():
                owner.execute("SET CONSTRAINTS ALL DEFERRED")
                owner.execute(
                    "INSERT INTO connection.link VALUES ('s73.xref.mat', 9,"
                    " 's73.xref.mat.0123456789abcdef', 1, 'source-to-target',"
                    " 'explicit-quotation', %s, NULL, %s, %s, 'unresolved', NULL, %s)",
                    (source, key, book, evidence_json),
                )
        with pytest.raises(psycopg.errors.UniqueViolation), owner.transaction():
            owner.execute("SET CONSTRAINTS ALL DEFERRED")
            for position, link_id in enumerate(("0" * 16, "1" * 16), 1):
                owner.execute(
                    "INSERT INTO connection.link VALUES ('s73.xref.mat', 9, %s, %s,"
                    " 'source-to-target', 'explicit-quotation', %s, NULL,"
                    " 'unresolved:canon:same', NULL, 'unresolved', NULL, %s)",
                    (f"s73.xref.mat.{link_id}", position, source, evidence_json),
                )
        with pytest.raises(psycopg.errors.CheckViolation), owner.transaction():
            owner.execute("SET CONSTRAINTS ALL DEFERRED")
            owner.execute(
                "INSERT INTO connection.link VALUES ('s73.xref.mat', 9,"
                " 's73.xref.gen.0123456789abcdef', 1, 'source-to-target',"
                " 'explicit-quotation', %s, NULL, 'unresolved:canon:x', NULL,"
                " 'unresolved', NULL, %s)",
                (source, evidence_json),
            )
        assert counts(owner) == (2, 7, 5, 7)


def test_connection_datasets_share_endpoints_without_schema_change(
    database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A second source dataset loads into the 004 schema beside the first."""
    database.run("run", "--rm", "--build", "migrate")
    books = [
        webc.parse_book(
            "isa.usfm", b"\\id ISA x\n\\c 7\n\\p\n\\v 1 A.\n\\v 2 B.\n", "ISA", 1, 23
        ),
        webc.parse_book(
            "mat.usfm", b"\\id MAT x\n\\c 1\n\\p\n\\v 1 D.\n\\v 2 E.\n", "MAT", 2, 47
        ),
        webc.parse_book(
            "mrk.usfm", b"\\id MRK x\n\\c 1\n\\p\n\\v 1 H.\n\\v 2 I.\n", "MRK", 3, 48
        ),
    ]
    monkeypatch.setattr(
        webc_load, "SILVER_SHA256", webc_load.snapshot_digest(webc_load.records(books))
    )
    monkeypatch.setattr(
        webc_load,
        "STRUCTURAL_SHA256",
        webc_load.snapshot_digest((webc_load.structural_records(books),)),
    )
    with database.connect("owner") as owner:
        webc_load.authorize(owner)
    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        webc_load.load(ingest, books)

    def link(source: str, claim: str | None = None) -> xref.Link:
        evidence = {
            "formula_locator": source,
            "formula": "Fixture formula.",
            "correspondence": "Fixture correspondence.",
            "uncertainty": "" if claim is None else "Fixture note.",
        }
        if claim is not None:
            return xref.Link(
                "explicit-reference",
                xref.Range(source, source),
                None,
                xref.Unresolved(None, claim),
                "unresolved",
                None,
                evidence,
            )
        return xref.Link(
            "explicit-quotation",
            xref.Range(source, source),
            xref.Range("ISA.7.1", "ISA.7.2"),
            None,
            "mapped",
            "high",
            evidence,
        )

    def proposal(dataset: str, *links: xref.Link) -> xref.Proposal:
        return xref.Proposal(
            dataset, 1, None, "Fixture", "Fixture proposer", "Fixture model",
            "Fixture methodology", "partial", links,
        )  # fmt: skip

    matthew = proposal("s73.xref.mat", link("MAT.1.1"))
    mark = proposal("s73.xref.mrk", link("MRK.1.1"), link("MRK.1.2", "alpha"))

    def accept(value: xref.Proposal) -> xref.Review:
        return xref.Review("accepted", value.digest(), "Fixture reviewer", "2026-12-18")

    def counts(owner: psycopg.Connection[tuple[object, ...]]) -> tuple[object, ...]:
        row = owner.execute(
            "SELECT (SELECT count(*) FROM connection.identity),"
            " (SELECT count(*) FROM connection.revision),"
            " (SELECT count(*) FROM connection.link),"
            " (SELECT count(*) FROM scripture.native_passage)"
        ).fetchone()
        assert row is not None
        return row

    with database.connect("owner") as owner:
        assert xref.load(owner, books, matthew, review=accept(matthew), dry_run=False)
        assert counts(owner) == (1, 1, 1, 2)
        # Rehearsal of the second dataset rolls back completely.
        assert xref.load(owner, books, mark)
        assert counts(owner) == (1, 1, 1, 2)
        assert xref.load(owner, books, mark, review=accept(mark), dry_run=False)
        # The shared Isaiah target endpoint is reused; only the two Mark
        # source ranges are new.
        assert counts(owner) == (2, 2, 3, 4)
        assert not xref.load(owner, books, mark, review=accept(mark), dry_run=False)
        assert not xref.load(
            owner, books, matthew, review=accept(matthew), dry_run=False
        )
        assert owner.execute(
            "SELECT dataset_id, count(*), count(DISTINCT target_passage),"
            " count(*) FILTER (WHERE resolution = 'unresolved')"
            " FROM connection.link GROUP BY dataset_id ORDER BY dataset_id"
        ).fetchall() == [("s73.xref.mat", 1, 1, 0), ("s73.xref.mrk", 2, 1, 1)]
        assert owner.execute(
            "SELECT count(DISTINCT target_passage) FROM connection.link"
        ).fetchone() == (1,)
        with pytest.raises(psycopg.errors.CheckViolation), owner.transaction():
            owner.execute("SET CONSTRAINTS ALL DEFERRED")
            owner.execute(
                "INSERT INTO connection.link VALUES ('s73.xref.mrk', 2,"
                " 's73.xref.mat.0123456789abcdef', 1, 'source-to-target',"
                " 'explicit-quotation', %s, NULL, 'unresolved:canon:x', NULL,"
                " 'unresolved', NULL, '{\"a\": 1}')",
                (mark.links[0].source.endpoint(),),
            )
        with pytest.raises(psycopg.errors.RaiseException), owner.transaction():
            owner.execute(
                "UPDATE connection.link SET confidence = 'low'"
                " WHERE dataset_id = 's73.xref.mrk'"
            )
        assert counts(owner) == (2, 2, 3, 4)


@pytest.mark.skipif(
    "S73_CONNECTIONS_PROPOSAL" not in os.environ,
    reason="provide the private connections proposal, review and pinned archive",
)
def test_connections_full_source(database: Database, tmp_path: Path) -> None:
    proposal = xref.Proposal.read(Path(os.environ["S73_CONNECTIONS_PROPOSAL"]))
    review = xref.Review(
        **json.loads(Path(os.environ["S73_CONNECTIONS_REVIEW"]).read_bytes())
    )
    books, _ = webc.parse(Path(os.environ["S73_REFERENCE_USFM"]))
    assert len(books) == 73
    tree = xref.validate(proposal, books)
    database.run("run", "--rm", "--build", "migrate")
    with database.connect("owner") as owner:
        webc_load.authorize(owner)
    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        webc_load.load(ingest, books)
    with database.connect("owner") as owner:
        assert xref.load(owner, books, proposal)
        assert xref.load(owner, books, proposal, review=review, dry_run=False)
        assert not xref.load(owner, books, proposal, review=review, dry_run=False)
        assert owner.execute(
            "SELECT count(*), count(DISTINCT link_id),"
            " count(*) FILTER (WHERE resolution = 'unresolved')"
            " FROM connection.link"
        ).fetchone() == (len(tree), len(tree), 1)
        assert owner.execute(
            "SELECT count(*) FROM scripture.native_passage"
            " WHERE passage_id LIKE 's73.range/%'"
        ).fetchone() == (len(xref.endpoints(tree)),)
    first = xref.candidate(tmp_path / "one", proposal, books, ROOT)
    assert first == xref.candidate(tmp_path / "two", proposal, books, ROOT)


@pytest.mark.skipif(
    os.environ.get("S73_FULL_WEBC") != "1",
    reason="requires private pinned eBible snapshots",
)
def test_webc_full_source(database: Database) -> None:
    raw = ROOT / ".webc" / f"{webc.DIGEST}.zip"
    usfx = ROOT / ".webc" / f"{webc.USFX_DIGEST}.zip"
    candidate = ROOT / ".webc" / f"candidate-{uuid4().hex[:12]}"
    started = perf_counter()
    books, inventory = webc.parse(raw)
    parsing = perf_counter() - started
    started = perf_counter()
    private_markers = webc_verify.verify_source(raw, books)
    comparison = webc_verify.compare_usfx(usfx, books)
    assert comparison == {
        "matched": 35408,
        "structural_matched": 139,
        "coordinate_differences": 0,
        "wording_differences": 0,
    }
    validated = perf_counter() - started
    database.run(
        "run",
        "--rm",
        "--build",
        "migrate",
        "--search-path=/liquibase/changelog",
        "--changelog-file=schema.sql",
        "update-count",
        "--count=2",
    )
    with database.connect("owner") as owner:
        assert owner.execute(
            "SELECT id FROM databasechangelog ORDER BY orderexecuted"
        ).fetchall() == [
            ("001-foundation",),
            ("002-native-scripture",),
        ]
    with database.connect("owner") as owner:
        webc_load.authorize(owner)
    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        started = perf_counter()
        first = webc_load.load(ingest, books)
        first_seconds = perf_counter() - started
        started = perf_counter()
        second = webc_load.load(ingest, books)
        second_seconds = perf_counter() - started
        assert first.inserted and not second.inserted
        assert first.source_sha256 == first.database_sha256 == second.database_sha256
    assert (
        first.structural_sha256
        == first.database_structural_sha256
        == second.database_structural_sha256
    )
    database.run("run", "--rm", "migrate")
    check_native_outline(
        database, raw, usfx, books, candidate.with_name(candidate.name + "-outline")
    )
    database.run(
        "exec",
        "-T",
        "db",
        "createdb",
        "-U",
        "postgres",
        "-O",
        "s73_owner",
        "s73_webc_candidate",
    )
    started = perf_counter()
    with database.connect("owner", dbname="s73_webc_candidate") as publisher:
        webc_candidate.write_publication_db(publisher, books)
    publication_copy = perf_counter() - started

    def dump(form: str) -> bytes:
        # The psql restrict token is deterministic for this isolated, trusted source.
        token = "Sacra73WEBC" + webc.REVISION.replace("-", "")
        extra = ["--restrict-key", token] if form == "plain" else []
        return database.run(
            "exec",
            "-T",
            "db",
            "pg_dump",
            "-U",
            "s73_owner",
            "--no-owner",
            "--no-acl",
            "--schema=webc",
            f"--format={form}",
            *extra,
            "s73_webc_candidate",
        )

    timings = webc_candidate.build_candidate(candidate, books, dump)
    started = perf_counter()
    expected = list(webc_candidate.projection(books))
    assert (
        json.loads((candidate / "webc.json").read_bytes())["native_units"] == expected
    )
    assert [
        json.loads(row) for row in (candidate / "webc.jsonl").read_bytes().splitlines()
    ] == expected
    with (candidate / "webc.csv").open(newline="", encoding="utf-8") as stream:
        assert list(csv.DictReader(stream)) == [
            {key: "" if value is None else str(value) for key, value in row.items()}
            for row in expected
        ]
    txt = (candidate / "webc.txt").read_text(encoding="utf-8")
    cursor = 0
    for book in books:
        md = (candidate / "markdown" / f"{book.units[0].native_book}.md").read_text(
            "utf-8"
        )
        for unit in webc_candidate.source_order(book):
            lines = "".join(f"    {line}\n" for line in unit.wording.split("\n"))
            if (
                f"**{webc_candidate.display_label(unit)}**\n\n{lines}\n"
                f"^{unit.locator.replace('.', '-')}\n" not in md
            ):
                raise ValueError(f"{unit.locator}: Markdown reconstruction differs")
            suffix = (
                "" if isinstance(unit, webc.Unit) else f" {unit.kind} (\\{unit.marker})"
            )
            block = f"[{unit.locator}{suffix}]\n{unit.wording}\n\n"
            found = txt.find(block, cursor)
            if found == -1:
                raise ValueError(f"{unit.locator}: TXT reconstruction differs")
            cursor = found + len(block)
    projection_validation = perf_counter() - started

    candidate_digest = webc.digest((candidate / "manifest.json").read_bytes())
    staged = candidate.with_name(candidate.name.replace("candidate-", "upload-"))
    registry = tomllib.loads((ROOT / "docs/sources.toml").read_text("utf-8"))
    webc_promote.stage(candidate, candidate_digest, staged, books, registry)
    with ZipFile(staged / "webc-markdown.zip") as zipped:
        markdown = {f"markdown/{b.units[0].native_book}.md" for b in books}
        assert len(markdown) == 73
        assert set(zipped.namelist()) == markdown | {
            "NOTICE.txt",
            "CC0-1.0.txt",
            "metadata.json",
        }
        for name in markdown:
            assert zipped.read(name) == (candidate / name).read_bytes()
    checksums = (staged / "SHA256SUMS").read_text().splitlines()
    assert {line.split("  ")[1] for line in checksums} == {
        file.name for file in staged.iterdir() if file.name != "SHA256SUMS"
    }
    for line in checksums:
        checksum, name = line.split("  ")
        assert webc.digest((staged / name).read_bytes()) == checksum

    started = perf_counter()
    for dbname, artifact in (
        ("webc_restore_sql", "webc.sql"),
        ("webc_restore_dump", "webc.dump"),
    ):
        database.run(
            "exec", "-T", "db", "createdb", "-U", "postgres", "-O", "s73_owner", dbname
        )
        if artifact.endswith(".sql"):
            data = gzip.decompress((staged / "webc.sql.gz").read_bytes())
            args = [
                "psql",
                "-X",
                "-v",
                "ON_ERROR_STOP=1",
                "--single-transaction",
                "-f",
                "-",
            ]
        else:
            data = (staged / artifact).read_bytes()
            args = [
                "pg_restore",
                "--no-owner",
                "--no-acl",
                "--exit-on-error",
                "--single-transaction",
            ]
            toc = database.run(
                "exec",
                "-T",
                "db",
                "pg_restore",
                "--list",
                data=data,
            )
            assert b" native_unit " in toc and b" edition " in toc
            assert all(
                name not in toc for name in (b"native_chapter", b"book_name", b"ACL")
            )
        database.run(
            "exec",
            "-T",
            "db",
            *args,
            "-U",
            "s73_owner",
            "-d",
            dbname,
            data=data,
        )
        with database.connect("owner", dbname=dbname) as restored:
            webc_candidate.check_publication_db(restored, books)
            assert restored.execute(
                """
                SELECT schemaname, tablename FROM pg_tables
                WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
                ORDER BY schemaname, tablename
                """
            ).fetchall() == [("webc", "edition"), ("webc", "native_unit")]
    restore_seconds = perf_counter() - started
    evidence = {
        "parsing_seconds": parsing,
        "source_validation_seconds": validated,
        "first_copy_seconds": first.copy_seconds,
        "first_load_seconds": first_seconds,
        "first_load_validation_and_overhead_seconds": first_seconds
        - first.copy_seconds,
        "rerun_seconds": second_seconds,
        "rerun_copy_seconds": second.copy_seconds,
        "publication_copy_and_validation_seconds": publication_copy,
        "projection_seconds": timings,
        "projection_validation_seconds": projection_validation,
        "restore_checks_seconds": restore_seconds,
        "database_sha256": first.database_sha256,
        "source_sha256": first.source_sha256,
        "comparison": comparison,
        "private_unnumbered_markers": private_markers,
        "structural_sha256": first.structural_sha256,
        "database_structural_sha256": first.database_structural_sha256,
        "candidate_manifest_sha256": candidate_digest,
        "publishable_manifest_sha256": webc.digest(
            (staged / "manifest.json").read_bytes()
        ),
        "source_archive": {"bytes": raw.stat().st_size, "members": inventory},
    }
    evidence_path = candidate.with_suffix(".validation.json")
    evidence_path.write_bytes(catalogue.json_bytes(evidence))
    print(f"WEBC evidence: {evidence_path}; upload staging: {staged}")
    print(f"WEBC candidate manifest SHA-256: {candidate_digest}")


def check_native_outline(
    database: Database, raw: Path, usfx: Path, books: list[webc.Book], out: Path
) -> None:
    recovered, snapshot = native_outlines.recover(raw, usfx)
    assert recovered == books
    assert tuple(map(len, snapshot.rows())) == (257, 151, 149, 2853, 149)
    assert (
        snapshot.digest()
        == "df2783814ea191ed03c4120c9a223d3faabe099508ffc4c96f34b9b2dd131eb2"
    )
    assert [len(books), sum(len(book.chapters) for book in books)] == [73, 1328]
    reviewer, reviewed_on = "Disposable test reviewer", date(2026, 12, 12)
    with database.connect("owner") as owner:
        assert native_outlines.load(
            owner,
            books,
            snapshot,
            reviewer=reviewer,
            reviewed_on=reviewed_on,
            dry_run=True,
        )
        assert owner.execute("SELECT count(*) FROM outline.revision").fetchone() == (0,)
        assert native_outlines.load(
            owner,
            books,
            snapshot,
            reviewer=reviewer,
            reviewed_on=reviewed_on,
            dry_run=False,
        )
        assert not native_outlines.load(
            owner,
            books,
            snapshot,
            reviewer=reviewer,
            reviewed_on=reviewed_on,
            dry_run=False,
        )
    for role in ("reader", "ingest"):
        with (
            database.connect(role) as conn,
            pytest.raises(psycopg.errors.InsufficientPrivilege),
        ):
            conn.execute("SELECT * FROM outline.marker")
    database.run(
        "exec",
        "-T",
        "db",
        "createdb",
        "-U",
        "postgres",
        "-O",
        "s73_owner",
        "outline_restore",
    )
    dump = database.run(
        "exec", "-T", "db", "pg_dump", "-U", "s73_owner", "-Fc", "sacra73"
    )
    database.run(
        "exec",
        "-T",
        "db",
        "pg_restore",
        "-U",
        "s73_owner",
        "--exit-on-error",
        "--single-transaction",
        "-d",
        "outline_restore",
        data=dump,
    )
    with database.connect("owner", dbname="outline_restore") as restored:
        assert not native_outlines.load(
            restored,
            books,
            snapshot,
            reviewer=reviewer,
            reviewed_on=reviewed_on,
            dry_run=True,
        )
    check_outline_export(out, snapshot)


def check_outline_export(out: Path, snapshot: native_outlines.Snapshot) -> None:
    native_outlines.export_candidate(out, snapshot)
    duplicate = out.with_name(out.name + "-repeat")
    native_outlines.export_candidate(duplicate, snapshot)
    files = {f.name: f.read_bytes() for f in out.iterdir()}
    assert files == {f.name: f.read_bytes() for f in duplicate.iterdir()}
    assert set(files) == {
        "outline.json",
        "outline-manifest.json",
        "NOTICE.txt",
        "SHA256SUMS",
    }
    for line in files["SHA256SUMS"].decode().splitlines():
        checksum, name = line.split("  ")
        assert webc.digest(files[name]) == checksum
    manifest = json.loads(files["outline-manifest.json"])
    technical = json.loads((ROOT / "releases/v0.4.0.json").read_bytes())
    assert technical["datasets"][-1]["manifest_sha256"] == webc.digest(
        files["outline-manifest.json"]
    )
    assert manifest["wording_dataset"] == technical["datasets"][1]
    assert manifest["approval"]["snapshot_sha256"] == snapshot.digest()
    for name in ("outline.json", "NOTICE.txt"):
        assert manifest["artifacts"][name] == {
            "bytes": len(files[name]),
            "sha256": webc.digest(files[name]),
        }

    with (ROOT / "docs/sources.toml").open("rb") as stream:
        registry = tomllib.load(stream)
    for approval_field in (
        "archive_sha256",
        "usfx_sha256",
        "snapshot_sha256",
        "factual_scope",
        "format",
    ):
        with pytest.raises(PermissionError):
            native_outlines.require_outline_approval(
                {
                    **registry,
                    "native_outline_approval": [
                        {**native_outlines.APPROVAL, approval_field: "unexpected"},
                    ],
                },
                snapshot,
            )
    with pytest.raises(PermissionError):
        native_outlines.export_candidate(
            out.with_name("denied-" + out.name), replace(snapshot, links=[])
        )
    assert not out.with_name("denied-" + out.name).exists()
    check_outline_projection(files["outline.json"], snapshot)


def check_outline_projection(data: bytes, snapshot: native_outlines.Snapshot) -> None:
    assert all(
        value not in data
        for value in (b".webc", b".usfm", b"wording", b"Navarra", b"FRT")
    )
    doc = json.loads(data)
    assert set(doc) == {
        "schema_version",
        "outline_id",
        "edition_id",
        "source",
        "source_revision",
        "markers",
        "sections",
        "links",
        "passages",
    }
    assert doc["markers"] == [
        dict(book=book, code=code, start_byte=start, end_byte=end)
        for _, _, _, book, start, end, code, _ in snapshot.markers
    ]
    linked = {link["section_id"] for link in doc["links"]}
    assert len(doc["sections"]) == len(snapshot.sections)
    for section, (section_id, position, parent, _) in zip(
        doc["sections"], snapshot.sections, strict=True
    ):
        marker = doc["markers"][section["marker_position"] - 1]
        code = marker["code"]
        assert section_id == f"{marker['book']}:{code}:{marker['start_byte']}"
        assert section == {
            "id": section_id,
            "position": position,
            "parent_position": parent,
            "marker_position": section["marker_position"],
            "kind": {
                "is1": "introduction",
                "d": "structural-anchor",
                "p": "structural-anchor",
            }.get(code, "section-heading"),
        }
        assert (section_id in linked) == (code != "is1")
    assert doc["links"] == [
        dict(
            section_id=section,
            position=position,
            passage_id=passage,
            start_basis=start,
            end_basis=end,
            boundary_origin=(
                "sacra73-inference" if start == "inferred" else "source-anchor"
            ),
        )
        for section, position, passage, start, end in snapshot.links
    ]
    assert [p["id"] for p in doc["passages"]] == [row[0] for row in snapshot.passages]
    spans: list[tuple[object, ...]] = []
    for passage in doc["passages"]:
        assert set(passage) == {"id", "spans"}
        for span in passage["spans"]:
            assert set(span) == {"position", "kind", "locator"}
            assert span["kind"] in {"numbered", "structural"}
            numbered = span["kind"] == "numbered"
            spans.append(
                (
                    passage["id"],
                    span["position"],
                    *webc_load.KEY,
                    span["locator"] if numbered else None,
                    None if numbered else span["locator"],
                )
            )
    assert spans == snapshot.spans


def check_outline_constraints(
    owner: psycopg.Connection[tuple[object, ...]], book: webc.Book
) -> None:
    snapshot = native_outlines.Snapshot([], [], [], [], [])
    marker = book.structural[0]
    native_outlines.recover_book(
        book,
        [native_outlines.Marker(marker.marker, marker.offset, marker.end)],
        snapshot,
    )
    assert native_outlines.load(
        owner,
        [book],
        snapshot,
        reviewer="Synthetic fixture",
        reviewed_on=date(2026, 12, 12),
        dry_run=False,
    )
    with (
        pytest.raises(psycopg.errors.RaiseException, match="immutable"),
        owner.transaction(),
    ):
        owner.execute(
            "INSERT INTO outline.section VALUES (%s, 1, 'another', 2, NULL, "
            "jsonb_build_object('a', 1))",
            (native_outlines.OUTLINE,),
        )
    with pytest.raises(psycopg.errors.CheckViolation), owner.transaction():
        owner.execute(
            "INSERT INTO outline.section VALUES (%s, 2, 'cycle', 1, 1, "
            "jsonb_build_object('a', 1))",
            (native_outlines.OUTLINE,),
        )
    with pytest.raises(psycopg.errors.ForeignKeyViolation), owner.transaction():
        owner.execute(
            "INSERT INTO outline.section VALUES (%s, 2, 'orphan', 2, 1, "
            "jsonb_build_object('a', 1))",
            (native_outlines.OUTLINE,),
        )
    with (
        pytest.raises(psycopg.errors.RaiseException, match="immutable"),
        owner.transaction(),
    ):
        owner.execute(
            "INSERT INTO scripture.native_passage_span "
            "SELECT passage_id, 2, edition_id, source_id, source_version, "
            "numbered_locator, structural_locator FROM scripture.native_passage_span"
        )
    with pytest.raises(psycopg.errors.CheckViolation), owner.transaction():
        owner.execute(
            "INSERT INTO scripture.native_passage VALUES ('bad-bound',%s,%s,%s)",
            webc_load.KEY,
        )
        owner.execute(
            "INSERT INTO scripture.native_passage_span "
            "VALUES ('bad-bound',0,%s,%s,%s,%s,NULL)",
            (*webc_load.KEY, book.units[0].locator),
        )
    with pytest.raises(psycopg.errors.ForeignKeyViolation), owner.transaction():
        owner.execute(
            "INSERT INTO outline.revision VALUES (%s, 3, 2, repeat('a',64),"
            " 'test', 'test', CURRENT_DATE, 'private')",
            (native_outlines.OUTLINE,),
        )
    with (
        pytest.raises(psycopg.errors.RaiseException, match="repeats"),
        owner.transaction(),
    ):
        owner.execute(
            "INSERT INTO outline.revision "
            "SELECT outline_id, 2, 1, content_sha256, 'same', reviewer, "
            "reviewed_on, rights "
            "FROM outline.revision"
        )
    with owner.transaction():
        owner.execute(
            "INSERT INTO outline.section "
            "SELECT outline_id, 2, section_id, position, parent_position, evidence "
            "FROM outline.section"
        )
        owner.execute(
            "INSERT INTO outline.title "
            "SELECT outline_id, revision, section_id, 'es', 'Título' "
            "FROM outline.section WHERE revision = 2"
        )
        owner.execute(
            "INSERT INTO outline.revision "
            "SELECT outline_id, 2, 1, repeat('b', 64), 'add title', reviewer, "
            "reviewed_on, rights FROM outline.revision WHERE revision = 1"
        )
    with pytest.raises(psycopg.errors.ForeignKeyViolation), owner.transaction():
        owner.execute(
            "INSERT INTO scripture.native_passage VALUES ('bad',%s,%s,%s)",
            webc_load.KEY,
        )
        owner.execute(
            "INSERT INTO scripture.native_passage_span"
            " VALUES ('bad',1,%s,%s,%s,'missing',NULL)",
            webc_load.KEY,
        )


@pytest.mark.skipif(
    "S73_REFERENCE_PROPOSAL" not in os.environ,
    reason="provide the private proposal directory and pinned archive for the pilots",
)
def test_reference_outline_full_source(database: Database, tmp_path: Path) -> None:
    folder = Path(os.environ["S73_REFERENCE_PROPOSAL"]).parent
    proposals = [
        ref.Proposal.read(folder / f"{name}-reference-r1.json")
        for name in ("genesis", "john", "psalms", "daniel")
    ]
    proposal = proposals[0]
    archive = Path(os.environ["S73_REFERENCE_USFM"])
    books, _ = webc.parse(archive)
    assert len(books) == 73
    database.run("run", "--rm", "--build", "migrate")
    with database.connect("owner") as owner:
        webc_load.authorize(owner)
    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        webc_load.load(ingest, books)

    check_reference_pilots(database, proposals, books, tmp_path)

    approval = ref.Review(
        "accepted", proposal.digest(), "Disposable integration fixture", "2026-12-12"
    )
    second = replace(
        proposal,
        revision=proposal.revision + 1,
        predecessor_sha256=proposal.digest(),
        sections=(
            replace(proposal.sections[0], es="Génesis · revisión de prueba"),
            *proposal.sections[1:],
        ),
    )
    review_two = replace(approval, content_sha256=second.digest())
    with database.connect("owner") as owner:
        assert ref.load(owner, books, proposal)
        with owner.transaction():
            assert (
                owner.execute(
                    "SELECT 1 FROM outline.identity WHERE outline_id = %s",
                    (ref.OUTLINE,),
                ).fetchone()
                is None
            )
        with pytest.raises(PermissionError):
            ref.load(owner, books, proposal, dry_run=False)
        with pytest.raises(ValueError, match="predecessor"):
            ref.load(owner, books, second, review=review_two, dry_run=False)
        assert ref.load(owner, books, proposal, review=approval, dry_run=False)
        assert not ref.load(owner, books, proposal, review=approval, dry_run=False)
        with pytest.raises(ValueError, match="exact proposal"):
            ref.load(
                owner,
                books,
                proposal,
                review=replace(approval, reviewed_on="2026-12-13"),
            )
        assert ref.load(owner, books, second, review=review_two, dry_run=False)
        assert not ref.load(owner, books, second, review=review_two, dry_run=False)
        assert not ref.load(owner, books, proposal, review=approval, dry_run=False)
        identities = owner.execute(
            """
            SELECT section_id, position, parent_position
            FROM outline.section WHERE outline_id = %s AND revision = %s
            ORDER BY position
            """,
            (ref.OUTLINE, 1),
        ).fetchall()
        assert [row[0] for row in identities] == [item.id for item in proposal.sections]
        assert (
            identities
            == owner.execute(
                """
            SELECT section_id, position, parent_position
            FROM outline.section WHERE outline_id = %s AND revision = %s
            ORDER BY position
            """,
                (ref.OUTLINE, 2),
            ).fetchall()
        )
        assert owner.execute(
            """
            SELECT revision, wording FROM outline.title
            WHERE outline_id = %s AND section_id = %s AND language = 'es'
            ORDER BY revision
            """,
            (ref.OUTLINE, ref.OUTLINE),
        ).fetchall() == [(1, proposal.sections[0].es), (2, second.sections[0].es)]
        with pytest.raises(psycopg.errors.RaiseException), owner.transaction():
            owner.execute(
                "UPDATE outline.title SET wording = 'changed' WHERE outline_id = %s",
                (ref.OUTLINE,),
            )


def check_reference_pilots(
    database: Database, proposals: list[ref.Proposal], books: list[webc.Book], out: Path
) -> None:
    assert [proposal.book for proposal in proposals] == ["GEN", "JHN", "PSA", "DAN"]
    expected = [(1533, 0, 74), (879, 0, 44), (2461, 138, 56), (530, 0, 34)]
    reviews = {
        proposal.outline: ref.Review(
            "accepted",
            proposal.digest(),
            "Disposable integration fixture",
            "2026-12-12",
        )
        for proposal in proposals
    }
    with database.connect("owner") as owner:
        for index, (proposal, (numbered, structural, leaves)) in enumerate(
            zip(proposals, expected, strict=True)
        ):
            book = ref.witness_book(proposal, books)
            tree = ref.resolve(proposal, book)
            covered = [
                unit for section in tree if section.leaf for unit in section.units
            ]
            assert covered == webc_candidate.source_order(book)
            assert len(book.units) == numbered and len(book.structural) == structural
            assert ref.metrics(tree)["leaves"] == leaves
            if proposal.book == "DAN":
                assert book.chapters == tuple(map(str, range(1, 15)))
                assert covered[-1].locator == "DAG.14.42"
            if index:
                assert ref.load(owner, books, proposal)
                with owner.transaction():
                    assert (
                        owner.execute(
                            "SELECT 1 FROM outline.identity WHERE outline_id = %s",
                            (proposal.outline,),
                        ).fetchone()
                        is None
                    )
                review = reviews[proposal.outline]
                assert ref.load(owner, books, proposal, review=review, dry_run=False)
                assert not ref.load(
                    owner, books, proposal, review=review, dry_run=False
                )
    bundle = out / "bundle"
    approval = dict(
        ref.export_scope(),
        revisions=[
            dict(
                outline=proposal.outline,
                revision=proposal.revision,
                content_sha256=proposal.digest(),
            )
            for proposal in proposals
        ],
        approved_by="Test authority",
        decision="Disposable test only",
    )
    with pytest.raises(PermissionError, match="HOLD"):
        ref.stage_collection(bundle, proposals, books, reviews, {})
    with pytest.raises(PermissionError, match="HOLD"):
        ref.stage_collection(bundle, proposals, books, {}, approval)
    assert not bundle.exists()
    ref.stage_collection(bundle, proposals, books, reviews, approval)
    exported = json.loads((bundle / "outline.json").read_bytes())
    assert [row["id"] for row in exported if row["parent"] is None] == list(ref.PILOTS)
    assert all(
        set(row) == {"id", "parent", "titles", "native_locators"} for row in exported
    )
    manifest = json.loads((bundle / "manifest.json").read_bytes())
    assert manifest["revisions"] == approval["revisions"]
    for row in (bundle / "SHA256SUMS").read_text().splitlines():
        digest, name = row.split("  ")
        assert webc.digest((bundle / name).read_bytes()) == digest


@pytest.mark.skipif(
    "S73_ALTERNATIVE_DIR" not in os.environ,
    reason="provide the private alternative proposals and pinned archive",
)
def test_alternative_outline_full_source(database: Database) -> None:
    folder = Path(os.environ["S73_ALTERNATIVE_DIR"])
    genesis, john, psalms = (
        alt.Proposal.read(folder / f"{outline}-r1.json")
        for outline in (
            "s73.alt.gen.narrative-of-promise",
            "s73.alt.jhn.signs",
            "s73.alt.psa.theme-refuge",
        )
    )
    books, _ = webc.parse(Path(os.environ["S73_ALTERNATIVE_USFM"]))
    assert len(books) == 73
    database.run("run", "--rm", "--build", "migrate")
    with database.connect("owner") as owner:
        webc_load.authorize(owner)
    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        webc_load.load(ingest, books)

    secondary_id = "s73.alt.gen.fixture-second"
    secondary = replace(
        genesis,
        outline=secondary_id,
        kind="thematic",
        sections=(replace(genesis.sections[1], id=secondary_id, parent=None),),
    )
    updated = replace(
        genesis,
        revision=2,
        predecessor_sha256=genesis.digest(),
        reason="Test a title revision",
        sections=(
            replace(genesis.sections[0], es="La promesa y sus generaciones"),
            *genesis.sections[1:],
        ),
    )
    with database.connect("owner") as owner:
        with pytest.raises(PermissionError, match="independent"):
            alt.load(owner, books, genesis, dry_run=False)
        assert alt.load(owner, books, genesis)
        with owner.transaction():
            assert owner.execute(
                "SELECT count(*) FROM outline.identity"
            ).fetchone() == (0,)
            assert owner.execute(
                "SELECT count(*) FROM scripture.native_passage"
            ).fetchone() == (0,)
        for proposal in (genesis, john, psalms, secondary, updated):
            review = ref.Review(
                "accepted",
                proposal.digest(),
                "Disposable integration fixture",
                "2026-12-12",
            )
            assert alt.load(owner, books, proposal, review=review, dry_run=False)
            assert not alt.load(owner, books, proposal, review=review, dry_run=False)

        assert owner.execute("SELECT count(*) FROM outline.identity").fetchone() == (4,)
        assert owner.execute(
            "SELECT revision, predecessor, section_id, wording FROM outline.revision"
            " JOIN outline.title USING (outline_id, revision)"
            " WHERE outline_id = %s AND section_id = %s AND language = 'es'"
            " ORDER BY revision",
            (genesis.outline, genesis.outline),
        ).fetchall() == [
            (1, None, genesis.outline, genesis.sections[0].es),
            (2, 1, genesis.outline, updated.sections[0].es),
        ]
        for proposal in (genesis, john, psalms, secondary, updated):
            tree = alt.resolve(proposal, ref.witness_book(proposal, books))
            assert owner.execute(
                "SELECT section_id, section_passage.position,"
                " array_agg(coalesce(numbered_locator, structural_locator)"
                " ORDER BY native_passage_span.position)"
                " FROM outline.section_passage"
                " JOIN outline.section USING (outline_id, revision, section_id)"
                " JOIN scripture.native_passage_span USING (passage_id)"
                " WHERE (outline_id, revision) = (%s, %s)"
                " GROUP BY section.position, section_id, section_passage.position"
                " ORDER BY section.position, section_passage.position",
                (proposal.outline, proposal.revision),
            ).fetchall() == [
                (item.section.id, position, [unit.locator for unit in passage])
                for item in tree
                for position, passage in enumerate(item.passages, 1)
            ]


@pytest.mark.skipif(
    not {"S73_REFERENCE_PROPOSAL", "S73_ALTERNATIVE_DIR", "S73_REFERENCE_USFM"}
    <= os.environ.keys(),
    reason="provide the private reference and alternative proposals and archive",
)
def test_structure_batch_full_source(database: Database) -> None:
    references = Path(os.environ["S73_REFERENCE_PROPOSAL"]).parent
    alternatives = Path(os.environ["S73_ALTERNATIVE_DIR"])
    proposals: list[ref.Proposal] = [
        *(
            ref.Proposal.read(references / f"{name}-reference-r1.json")
            for name in ("genesis", "john", "psalms", "daniel")
        ),
        *(
            alt.Proposal.read(alternatives / f"{outline}-r1.json")
            for outline in structure_bundle.ALTERNATIVES
        ),
    ]
    assert tuple(proposal.outline for proposal in proposals) == (
        structure_bundle.OUTLINES
    )
    books, _ = webc.parse(Path(os.environ["S73_REFERENCE_USFM"]))
    database.run("run", "--rm", "--build", "migrate")
    with database.connect("owner") as owner:
        webc_load.authorize(owner)
    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        webc_load.load(ingest, books)

    reviews = {
        proposal.digest(): ref.Review(
            "accepted",
            proposal.digest(),
            "Disposable integration fixture",
            "2026-12-12",
        )
        for proposal in proposals
    }

    def load_one(
        owner: psycopg.Connection[tuple[object, ...]], proposal: ref.Proposal
    ) -> bool:
        review = reviews[proposal.digest()]
        if isinstance(proposal, alt.Proposal):
            return alt.load(owner, books, proposal, review=review, dry_run=False)
        return ref.load(owner, books, proposal, review=review, dry_run=False)

    def load_all(
        owner: psycopg.Connection[tuple[object, ...]], batch: list[ref.Proposal]
    ) -> list[bool]:
        return [load_one(owner, proposal) for proposal in batch]

    def counts(owner: psycopg.Connection[tuple[object, ...]]) -> tuple[object, ...]:
        row = owner.execute(
            "SELECT (SELECT count(*) FROM outline.revision),"
            " (SELECT count(*) FROM outline.section),"
            " (SELECT count(*) FROM outline.title),"
            " (SELECT count(*) FROM outline.section_passage),"
            " (SELECT count(*) FROM scripture.native_passage),"
            " (SELECT count(*) FROM scripture.native_passage_span)"
        ).fetchone()
        assert row is not None
        return row

    # The final proposal depends on a revision that does not exist.
    broken = replace(proposals[-1], revision=2, predecessor_sha256="0" * 64)
    reviews[broken.digest()] = ref.Review(
        "accepted", broken.digest(), "Disposable integration fixture", "2026-12-12"
    )
    with database.connect("owner") as owner:
        with pytest.raises(ValueError, match="predecessor"), owner.transaction():
            load_all(owner, [*proposals[:-1], broken])
        assert counts(owner) == (0,) * 6

        with owner.transaction():
            assert load_all(owner, proposals) == [True] * 7
        persisted = counts(owner)
        assert persisted == (7, 255, 510, 281, 281, 18813)
        with owner.transaction():
            assert load_all(owner, proposals) == [False] * 7
        assert counts(owner) == persisted


def _torres_fixtures() -> tuple[
    dict[str, Any], dict[str, Any], dict[str, int], dict[str, int]
]:
    aliases = {"EST": "ESG", "DAN": "DAG"}
    books: list[dict[str, Any]] = []
    index_books: list[dict[str, Any]] = []
    for book in catalogue.load_books((ROOT / "src/sacra73/books.tsv").read_bytes()):
        native = aliases.get(book["id"], book["id"])
        books.append(
            {
                "code": book["id"],
                "native": native,
                "title": f"[INVENTED] {native}",
                "chapters": [
                    {"label": "1", "verses": [["1", f"[INVENTED] {native} 1:1"]]}
                ],
            }
        )
        index_books.append(
            {
                "code": book["id"],
                "native": native,
                "volume": "I",
                "printed_title": [f"[INVENTED TITLE] {native}"],
                "paratexts": [],
                "chapters": [
                    {
                        "locator": f"{native}.1",
                        "heading": None if native == "PHM" else f"[INVENTED] {native}",
                        "argument": None if native == "SNG" else "[INVENTED ARG]",
                        "first": f"{native}.1.1",
                        "last": f"{native}.1.1",
                        "parts": [],
                    }
                ],
            }
        )
    corpus = {
        "schema": "s73-torres-public/1",
        "edition": {
            "id": "es-torres-amat-1884",
            "version": "1.0.0",
            "language": "es",
            "licence": "CC0-1.0",
        },
        "source": {"sha256": torres_load.SOURCE_SHA256},
        "books": books,
    }
    index = {
        "schema": "s73.torres.native-index/2",
        "edition": "es-torres-amat-1884",
        "books": index_books,
        "general_paratexts": [
            {
                "id": "general_prophets",
                "before": "ISA",
                "heading": ["[INVENTED]"],
                "paragraphs": ["[INVENTED]"],
            }
        ],
    }
    expected_corpus = {"books": 73, "chapters": 73, "numbered_units": 73}
    expected_index = {
        "books": 73,
        "chapters": 73,
        "parts": 0,
        "book_paratexts": 0,
        "general_paratexts": 1,
        "null_headings": 1,
        "null_arguments": 1,
    }
    return corpus, index, expected_corpus, expected_index


def test_torres_native_storage(database: Database) -> None:
    database.run("run", "--rm", "--build", "migrate")
    corpus, index, expected_corpus, expected_index = _torres_fixtures()
    with database.connect("owner") as owner:
        assert owner.execute(
            "SELECT id FROM databasechangelog ORDER BY orderexecuted DESC LIMIT 1"
        ).fetchone() == ("008-atlas-layers",)
    with database.connect("ingest") as ingest:
        load_catalogue(ingest)
        with pytest.raises(PermissionError):
            torres_load.load(ingest, corpus, expected=expected_corpus)
    with database.connect("owner") as owner:
        torres_load.authorize(owner)
        torres_index_load.authorize(owner)
    with database.connect("ingest") as ingest:
        first = torres_load.load(ingest, corpus, expected=expected_corpus)
        second = torres_load.load(ingest, corpus, expected=expected_corpus)
        assert first.inserted and not second.inserted
        assert first.source_sha256 == first.database_sha256 == second.database_sha256
        changed, _, _, _ = _torres_fixtures()
        books = changed["books"]
        assert isinstance(books, list)
        chapter = cast(list[dict[str, Any]], books[0]["chapters"])[0]
        verses = cast(list[list[str]], chapter["verses"])
        verses[0][1] = "[INVENTED CHANGED]"
        with pytest.raises(ValueError, match="conflicts"):
            torres_load.load(ingest, changed, expected=expected_corpus)
        with pytest.raises(psycopg.errors.InsufficientPrivilege), ingest.transaction():
            ingest.execute(
                "DELETE FROM scripture.native_unit WHERE edition_id = %s",
                (torres_load.KEY[0],),
            )
    with database.connect("owner") as owner:
        owner.execute(
            "DELETE FROM scripture.native_unit WHERE edition_id = %s",
            (torres_load.KEY[0],),
        )
        owner.commit()
    with (
        database.connect("ingest") as ingest,
        pytest.raises(ValueError, match="partial"),
    ):
        torres_load.load(ingest, corpus, expected=expected_corpus)
    with database.connect("owner") as owner:
        owner.execute(
            "DELETE FROM scripture.native_chapter WHERE edition_id = %s",
            (torres_load.KEY[0],),
        )
        owner.execute(
            "DELETE FROM scripture.native_book WHERE edition_id = %s",
            (torres_load.KEY[0],),
        )
        owner.commit()
    with database.connect("ingest") as ingest:
        restored = torres_load.load(ingest, corpus, expected=expected_corpus)
        assert restored.inserted
        indexed = torres_index_load.load(ingest, index, expected=expected_index)
        replay = torres_index_load.load(ingest, index, expected=expected_index)
        assert indexed.inserted and not replay.inserted
        assert indexed.database_sha256 == replay.database_sha256
        assert ingest.execute(
            """
            SELECT count(*), count(*) FILTER (
                WHERE start_byte IS NULL AND end_byte IS NULL
            )
            FROM scripture.native_unit WHERE edition_id = %s
            """,
            (torres_load.KEY[0],),
        ).fetchone() == (73, 73)
        assert ingest.execute(
            "SELECT heading FROM scripture.native_chapter_heading"
            " WHERE native_book = 'PHM'"
        ).fetchone() == (None,)
    with (
        database.connect("reader") as reader,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        reader.transaction(),
    ):
        reader.execute("SELECT wording FROM scripture.native_unit")


def _atlas_native_fixture(owner: psycopg.Connection[tuple[object, ...]]) -> None:
    owner.execute(
        """
        INSERT INTO source.revision VALUES
            ('eng-web-c','2026-12-07',repeat('1',64),'webc-fixture'),
            ('es-torres-amat-1884','1.0.0',repeat('2',64),'torres-fixture');
        INSERT INTO scripture.versification VALUES
            ('webc-usfm','2026-12-07','eng-web-c','2026-12-07'),
            ('torres-amat-vulgate','1.0.0','es-torres-amat-1884','1.0.0');
        INSERT INTO scripture.edition VALUES
            ('webc','eng-web-c','2026-12-07','webc-usfm','2026-12-07'),
            ('es-torres-amat-1884','es-torres-amat-1884','1.0.0',
             'torres-amat-vulgate','1.0.0');
        INSERT INTO source.ingestion_authorization VALUES
            ('webc','eng-web-c','2026-12-07',repeat('3',64),'WEBC','en','fixture'),
            ('es-torres-amat-1884','es-torres-amat-1884','1.0.0',
             repeat('4',64),'Torres','es','1.0.0');
        INSERT INTO scripture.native_book VALUES
            ('webc','eng-web-c','2026-12-07','GEN','GEN',1,'fixture',repeat('5',64)),
            ('es-torres-amat-1884','es-torres-amat-1884','1.0.0',
             'GEN','GEN',1,'fixture',repeat('6',64));
        INSERT INTO scripture.native_chapter VALUES
            ('webc','eng-web-c','2026-12-07','GEN','1',1),
            ('es-torres-amat-1884','es-torres-amat-1884','1.0.0','GEN','1',1);
        INSERT INTO scripture.native_unit (
            edition_id, source_id, source_version, native_book, chapter_label,
            locator, verse_label, first_verse, first_segment, last_verse,
            last_segment, position, start_byte, end_byte, wording
        ) VALUES
            ('webc','eng-web-c','2026-12-07','GEN','1','GEN.1.1','1',1,'',1,'',
             1,0,1,'[INVENTED]'),
            ('es-torres-amat-1884','es-torres-amat-1884','1.0.0','GEN','1',
             'GEN.1.1','1',1,'',1,'',1,NULL,NULL,'[INVENTED]');
        """
    )
    owner.commit()


def test_atlas_layer_storage(database: Database) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "test_atlas_load", ROOT / "tests/test_atlas_load.py"
    )
    assert spec is not None and spec.loader is not None
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)

    database.run("run", "--rm", "--build", "migrate")
    characters = fixtures.characters_fixture()
    events = fixtures.events_fixture()
    places = fixtures.places_fixture()
    expected = fixtures.EXPECTED
    with database.connect("owner") as owner:
        load_catalogue(owner)
        _atlas_native_fixture(owner)
        atlas_load.authorize(owner)
    with database.connect("ingest") as ingest:
        first = atlas_load.load(ingest, characters, events, places, expected=expected)
        second = atlas_load.load(ingest, characters, events, places, expected=expected)
        assert first.inserted and not second.inserted
        assert first.database_sha256 == second.database_sha256
        assert ingest.execute(
            """
            SELECT axis, years, month, day, precision, certainty
            FROM atlas.event_time
            """
        ).fetchone() == (None, None, None, None, "unknown", "unknown")
        assert ingest.execute(
            """
            SELECT ST_X(geometry), ST_Y(geometry)
            FROM atlas.location WHERE place_id = 'nazaret'
            """
        ).fetchone() == (35.300148, 32.701029)
        assert ingest.execute(
            "SELECT geometry IS NULL, status FROM atlas.location"
            " WHERE place_id = 'belen'"
        ).fetchone() == (True, "unlocated")
        assert ingest.execute(
            "SELECT status FROM atlas.event_connection"
        ).fetchone() == ("deferred",)
        with pytest.raises(psycopg.errors.InsufficientPrivilege), ingest.transaction():
            ingest.execute("DELETE FROM atlas.person")
    changed = fixtures.characters_fixture()
    changed["characters"][0]["name"] = "Changed"
    with (
        database.connect("ingest") as ingest,
        pytest.raises(ValueError, match="conflict"),
    ):
        atlas_load.load(ingest, changed, events, places, expected=expected)
    with database.connect("owner") as owner:
        with owner.transaction(force_rollback=True):
            owner.execute("""
                INSERT INTO scripture.native_unit
                SELECT edition_id, source_id, source_version, native_book,
                       chapter_label, 'GEN.1.' || n, n::text, n, '', n, '',
                       n, n, n+1, '[INVENTED]'
                FROM scripture.native_unit CROSS JOIN (VALUES (2),(3),(4)) AS v(n)
                WHERE edition_id='webc' AND locator='GEN.1.1';
                UPDATE atlas.event_range SET last_locator='GEN.1.3'
                WHERE edition_id='webc';
            """)
            ranges = relations.native_ranges(owner)
            assert len(ranges) == 8
            assert [r[-1] for r in ranges if r[0] == "event"] == [
                ["GEN.1.1"],
                ["GEN.1.1", "GEN.1.2", "GEN.1.3"],
            ]
            with pytest.raises(ValueError, match="incomplete"):
                relations.project(owner)
        owner.execute("DELETE FROM atlas.place_role")
        owner.commit()
    with (
        database.connect("ingest") as ingest,
        pytest.raises(ValueError, match="partial"),
    ):
        atlas_load.load(ingest, characters, events, places, expected=expected)
    with (
        database.connect("reader") as reader,
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        reader.transaction(),
    ):
        reader.execute("SELECT name FROM atlas.person")
    _check_geography_append(database)
    _check_chronology_append(database)


def _check_geography_append(database: Database) -> None:
    """Append, replay and conflict with invented shapes and the real identities."""
    shapes: dict[str, Any] = {
        "Point": [35.5, 33.0],
        "MultiLineString": [[[35.5, 32.0], [35.6, 32.1]]],
        # Clockwise on purpose: the native constraint must reject it.
        "Polygon": [[[35.5, 32.7], [35.5, 32.8], [35.6, 32.7], [35.5, 32.7]]],
    }
    observations = [
        {
            **spec.record(),
            "geometry": {
                "type": spec.geometry_type,
                "coordinates": shapes[spec.geometry_type],
            },
        }
        for spec in geography.FEATURES
    ]
    proposal: dict[str, Any] = {"observations": observations}
    approval = {"decision": "TEST", "reviewer": "test", "decided_on": "2026-12-30"}
    with database.connect("owner") as owner:
        with owner.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO atlas.place VALUES (%s, %s, 'Monte')",
                [(spec.place_id, spec.name) for spec in geography.FEATURES],
            )
        owner.commit()
        with pytest.raises(ValueError, match="invalid geometry"), owner.transaction():
            geography.apply(owner, proposal, approval)
        cast(list[Any], observations[1]["geometry"]["coordinates"][0]).reverse()
        with owner.transaction():
            assert geography.apply(owner, proposal, approval)
        with owner.transaction():
            assert not geography.apply(owner, proposal, approval)
            assert not geography.apply(owner, proposal, approval, verify_only=True)
        projected = json.loads(geography.project(owner))["observations"]
        assert [row["place_id"] for row in projected] == [
            spec.place_id for spec in geography.FEATURES
        ]
        assert projected[1]["geometry"] == observations[1]["geometry"]
        owner.commit()
        observations[2]["geometry"]["coordinates"] = [35.7, 33.0]
        with pytest.raises(ValueError, match="conflicts"), owner.transaction():
            geography.apply(owner, proposal, approval)
    with (
        database.connect("ingest") as ingest,
        pytest.raises(PermissionError),
    ):
        geography.run(ingest, proposal, approval, ({}, {}, {}))


def _check_chronology_append(database: Database) -> None:
    """Append, replay and conflict beside an untouched unknown assertion."""
    approval = {"decision": "TEST", "reviewer": "test", "decided_on": "2026-12-30"}
    unknown = "SELECT * FROM atlas.event_time WHERE precision = 'unknown'"
    with database.connect("owner") as owner:
        original = owner.execute(unknown).fetchall()
        owner.commit()
        with pytest.raises(ValueError, match="unknown event"), owner.transaction():
            chronology.apply(owner, approval)
        owner.execute(
            """
            INSERT INTO atlas.event
            SELECT added.id, '[INVENTED]', '[INVENTED]', base.source_id,
                   base.source_version, added.n::int + 100
            FROM atlas.event AS base
            CROSS JOIN unnest(%s::text[]) WITH ORDINALITY AS added(id, n)
            WHERE base.event_id = 'creacion'
            """,
            (sorted({row[0] for row in chronology.ASSERTIONS}),),
        )
        owner.commit()
        with owner.transaction():
            assert chronology.apply(owner, approval)
        with owner.transaction():
            assert not chronology.apply(owner, approval)
            assert not chronology.apply(owner, approval, verify_only=True)
        assert chronology.stored_rows(owner) == chronology.expected_rows()
        assert owner.execute(unknown).fetchall() == original
        owner.commit()
        with owner.transaction(force_rollback=True):
            owner.execute(
                "UPDATE atlas.event_time SET certainty = 'approximate'"
                " WHERE source_id = 'tyndale-bulletin'"
            )
            with pytest.raises(ValueError, match="conflicts"):
                chronology.apply(owner, approval)
    with (
        database.connect("ingest") as ingest,
        pytest.raises(PermissionError),
    ):
        chronology.run(ingest, {}, approval, ({}, {}, {}))
