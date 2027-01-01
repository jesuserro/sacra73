# PostgreSQL operations

The Director activates the canonical database after reviewing the exact
candidate and the isolated restore evidence. Use the canonical checkout on
the registered WSL Docker host. Keep one canonical Compose project named
`sacra73-canonical`. The v0.12.5 candidate records volume
`sacra73-canonical-pg19-postgis` for a controlled cutover. The previous
volume `sacra73-canonical-pg19` stays unmodified as rollback. PostgreSQL 19
stores its cluster in `/var/lib/postgresql/19/docker` under the mounted
`/var/lib/postgresql` parent. Never run `down -v` against the canonical
project or delete either canonical volume during routine maintenance.

## Start, migrate, and stop

Set the four independent, randomly generated passwords in a local
`.env.database` file with mode 0600. The keys are `S73_ADMIN_PASSWORD`,
`S73_OWNER_PASSWORD`, `S73_INGEST_PASSWORD`, and `S73_READER_PASSWORD`.
Use single-line random values, for example hex strings from
`openssl rand -hex 32`. Keep the file in local operator storage and off Git.
Avoid `docker compose config` with expanded secrets and keep container
inspection access restricted to trusted Docker operators.

Run these commands from the canonical checkout after activation approval.

```sh
s73() { docker compose -p sacra73-canonical --env-file .env.database -f compose.yml "$@"; }
s73 up -d --wait db
s73 ps db
s73 exec -T db pg_isready -h 127.0.0.1 -U postgres -d sacra73
s73 run --rm --build migrate
s73 port db 5432
s73 stop db
```

`postgres` bootstraps the database and roles. `s73_owner` owns the
database and runs Liquibase, `s73_ingest` can select and insert approved
catalogue records, and `s73_reader` can select catalogue tables. Only the
migration role manages the schema. The admin role remains available to the
trusted operator. Bootstrap runs once on an empty volume. Changing the env
file does not change existing role passwords. Rotate them with an authenticated
`psql` session and `\password ROLE`, then update the corresponding local
configuration. If bootstrap fails, check logs and verify all roles before
continuing. A later start can skip initialization on an already-created cluster.

## Canonical port and owner connection

The canonical project publishes only `127.0.0.1:49340`, declared in
`compose.yml`. The disposable `compose.test.yml` publishes a dynamic loopback
port and never 49340. `db/services.yml` declares no port, because Compose
appends a port list inherited through `extends` instead of replacing it.
`s73 port db 5432` must print `127.0.0.1:49340`. Changing the published port
recreates the container but keeps the named volume and the existing roles.

The operator provisions the private libpq owner profile at
`~/.local/share/sacra73/auth/owner.pgpass`, in a mode-0700 directory with
file mode 0600. libpq ignores a password file that the group or others can
read. Its single line has the form
`127.0.0.1:49340:sacra73:s73_owner:<password>`. Do not print, copy, commit
or regenerate it, and do not pass its value on a command line. Check
canonical connectivity with the existing file through `PGPASSFILE`. `-w`
fails instead of prompting when no matching entry exists.

```sh
export PGPASSFILE="$HOME/.local/share/sacra73/auth/owner.pgpass"
test "$(stat -c %a "$PGPASSFILE")" = 600
psql -X -w -At "host=127.0.0.1 port=49340 dbname=sacra73 user=s73_owner" \
  -c 'select current_user, current_database()'
```

It prints `s73_owner|sacra73`. A failure means the port binding, the file
mode or the stored entry needs operator attention; it never calls for a new
password or a new cluster.

## Load the catalogue

After migration and specific Director approval to load the catalogue,
configure a separate owner-readable libpq password file with the loopback
host, port 49340, `sacra73` database and `s73_ingest` user. Use `PGPASSFILE`
for its path and pass only the port to the loader.

```sh
uv sync --locked
port=$(s73 port db 5432)
PGPASSFILE="$PWD/.env.pgpass" PYTHONPATH=src uv run --no-sync \
  python -m sacra73.ingest --port "${port##*:}"
```

The loader checks the committed TSV and rights policy through the catalogue
exporter, then compares the CSV and JSON digests with v0.1.1. It inserts
and compares provenance, approvals, membership and names inside one
transaction. Conflicts abort the transaction. An advisory lock serializes
concurrent loader runs. The supported loader runs under `s73_ingest` and
holds its lock through transaction commit.

## Back up and restore

Before a release-gate backup, inspect the existing canonical `db` container
with `s73 ps -a db` and confirm its Compose project/service, expected named
volume and loopback port. If it is stopped after a reboot, start only that
verified existing container (`docker start <container-id>`), then wait for
readiness and verify owner connectivity. Do not recreate it or change its
restart policy as part of a gate. Stop on missing/mismatched identity or
failed readiness; never accept an empty or unverified dump as a backup.

Set `S73_BACKUP_DIR` to an existing private local directory. NAS writes
require separate operator activation. Write a custom-format dump to a
temporary file in that directory, verify its table of contents, then rename
it. This preserves PostgreSQL object ownership and grants. Cluster-level
roles and database-level privileges are established separately by bootstrap.

```sh
(
  set -eu
  umask 077
  backup=$(mktemp "${S73_BACKUP_DIR:?Set a private backup directory}/sacra73.XXXXXXXX")
  trap 'rm -f -- "$backup"' EXIT
  s73 exec -T db pg_dump -U s73_owner -Fc sacra73 > "$backup"
  s73 exec -T db pg_restore --list < "$backup" > /dev/null
  mv -- "$backup" "$backup.dump"
)
```

Restore into a separately provisioned isolated cluster using the same
bootstrap roles and an empty `sacra73` database. Let `restore` denote
the explicit Compose command for that isolated project. Validate the
database and its ACLs before considering a recovery cutover. A restore
includes the Liquibase history, so start with bootstrap only. Use
`--single-transaction` to avoid leaving partially restored objects.
A dump taken after PostGIS is enabled includes extension objects owned
by `postgres`. Create `postgis` as admin, restore as `postgres`, then
reapply the topology grants. An older dump without PostGIS restores onto
the initialized cluster; enable any missing extension as admin before
changeset 006.

```sh
restore exec -T db psql -X -U postgres -d sacra73 -v ON_ERROR_STOP=1 \
  -c "CREATE EXTENSION IF NOT EXISTS postgis;"
restore exec -T db pg_restore -U postgres --exit-on-error \
  --single-transaction -d sacra73 < "$dump"
restore exec -T db psql -X -U postgres -d sacra73 -v ON_ERROR_STOP=1 \
  -c "REVOKE ALL ON SCHEMA topology FROM PUBLIC;
      GRANT USAGE ON SCHEMA topology TO s73_owner;
      GRANT SELECT ON ALL TABLES IN SCHEMA topology TO s73_owner;
      GRANT SELECT ON ALL SEQUENCES IN SCHEMA topology TO s73_owner;"
```

`make db-check` runs the automated local restore drill. It uses
`compose.test.yml` with a uniquely named `sacra73-db-test-…` project, a
project-scoped volume and Docker network, a dynamic loopback port, and
generated credentials. It verifies those boundaries before starting Docker
services. The fixture bypasses local env files and connects only to its
resolved port. Teardown runs against that exact test project, including
when a check fails. The test restores the dump into an empty second
database within that disposable cluster and checks catalogue equality,
approval and migration records, and the reader's restricted grants.

## Pinned upstream components

- PostGIS `19-3.7` index `sha256:be7283bbe397ca1462e9706e9d667be18792332f9e14bac07f7562f7731a5201`
  (linux/amd64 manifest `sha256:841244e10267550cd3b24f21ddac990f8012d69e2ba38159ca2900fea41ed0a5`).
  The image reports PostgreSQL 19.0, PostGIS 3.7.0, GEOS 3.15.1 and
  PROJ 9.9.0. Upstream still recommends `18-3.7` for new production
  until PostgreSQL 19 matures; this project stays on 19 and does not
  downgrade. [docker-postgis](https://github.com/postgis/docker-postgis)
- Previous rollback image: PostgreSQL `19.0-trixie` index
  `sha256:4ea94de574c17f0372722806c949757050fbb1cd7648410fe45d6bba275cc00e`.
  [PostgreSQL versioning policy](https://www.postgresql.org/support/versioning/)
- Liquibase Community `5.0.5` index `sha256:215960c6d9530618ebd13d89fdd350df624b99c6f553d91a8ca4656baea2df1f`.
  The upstream image runs as UID 1001. The local Dockerfile adds pgJDBC
  42.7.15 with a pinned SHA-256. [Liquibase release](https://github.com/liquibase/liquibase/releases/tag/v5.0.5) · [pgJDBC artifact](https://repo.maven.apache.org/maven2/org/postgresql/postgresql/42.7.15/)

The image initializes `postgis` and `postgis_topology` as `postgres`.
`s73_owner` can use native geometry. Application roles keep no public or
topology usage. Bind-mounted `db/bootstrap.sh` must be readable by the
container user.

## Canonical PostGIS cutover rehearsal

The worker rehearses on an isolated Compose project and never starts the
canonical cutover. After Director approval, keep project name
`sacra73-canonical` and port `127.0.0.1:49340`, restore a fresh dump into
`sacra73-canonical-pg19-postgis`, migrate through schema 6, then verify
counts, digests and grants. Roll back by stopping that project and
starting the previous Compose revision against `sacra73-canonical-pg19`
and `postgres:19.0-trixie`. Do not rename or delete either volume.

## WEBC ingestion

Use the [WEBC review procedure](webc.md) for isolated end-to-end testing.
The full-source smoke uses the same disposability checks as the foundation
test, plus a separate projection-only database and two restore databases.
It reads the pinned archives from the ignored private directory and uses
the generated test project’s port and passwords.

After separate Director approval for canonical activation and a verified
backup, apply migration 002 and load the approved catalogue. The unpublished 002 now
includes `scripture.native_structural_unit`. Recreate disposable clusters
that used the earlier development checksum before running this revision. Using the
verified canonical port 49340 and the appropriate owner connection in a private
`PGPASSFILE`, register the approved source archive, edition and native
versification. Run the same command with the ingest connection to load it.

```sh
archive="$HOME/.local/share/sacra73/webc/69d34bc4ecbc086aa966abc71ee1513ffe95dbfd5a3a410eddd7896b1b7c019b.zip"
PYTHONPATH=src uv run --no-sync python -m sacra73.webc_load "$archive" \
  --port "${port##*:}" --authorize
PYTHONPATH=src uv run --no-sync python -m sacra73.webc_load "$archive" \
  --port "${port##*:}"
```

Register one exact authorization per edition and source revision as
`s73_owner`. The loader uses `s73_ingest`, a transaction-scoped lock, a
pinned Silver digest, COPY and exact readback. A repeat with identical
records performs no writes. A conflicting or partial revision aborts.
The ingest role cannot change wording or create WEBC ingestion
authorizations. It retains its existing catalogue permissions.

Before cleaning up the task worktree, the Director copies the pinned
archives and private evidence to a mode-0700 directory at
`~/.local/share/sacra73/webc/`, outside either checkout. Verify SHA-256
after copying and keep the digest-named archives read-only. Use that
private USFM pin for any later canonical activation.

Canonical WEBC access remains under the migration owner’s control.
The existing reader role receives no native table grants in this wave.
After separate review of the canonical data and access scope, the owner
can expose only the approved edition, revision and columns through a
dedicated read surface with explicit grants to intended readers. Avoid
granting reader access to the underlying native tables, which can later
contain additional editions or revisions.

## Torres Amat corpus and native index

Changeset `007-torres-native-storage` keeps WEBC raw offsets mandatory and
allows a null offset pair for the approved JSON projection. The corpus
loader reads the pinned public gzip. `source.revision` records the publisher
file digest; `ingestion_authorization.archive_sha256` records the approved
public artifact. Native `ESG`/`DAG` stay distinct from canonical `EST`/`DAN`.
The native-index loader stores printed titles, chapter headings, arguments,
parts and paratexts against existing native locators. Verse wording is not
duplicated. Both loaders validate before write, take a transaction advisory
lock, replay identical rows as a no-op, and reject a changed hash or a
partial revision. The worker rehearses on a disposable restore. Canonical
activation remains a Director gate.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.torres_load \
  "$S73_PUBLIC_TORRES" --manifest "$S73_PUBLIC_TORRES_MANIFEST" \
  --port "$TEST_PORT" --authorize
PYTHONPATH=src uv run --no-sync python -m sacra73.torres_load \
  "$S73_PUBLIC_TORRES" --manifest "$S73_PUBLIC_TORRES_MANIFEST" \
  --port "$TEST_PORT"
PYTHONPATH=src uv run --no-sync python -m sacra73.torres_index_load \
  web/data/torres-native-index.json --port "$TEST_PORT" --authorize
PYTHONPATH=src uv run --no-sync python -m sacra73.torres_index_load \
  web/data/torres-native-index.json --port "$TEST_PORT"
```

## Atlas characters, events and places

Changeset `008-atlas-layers` keeps schema 7 bytes and reuses
`atlas.place`, `atlas.location` and `atlas.event_time`. It stores the
approved character, event and place proposals as relational rows with
edition-native locator foreign keys. Verse wording is not copied. Event
dates stay null with unknown precision. Only the three approved Pleiades
points receive `geometry(Point,4326)`. A published Acts connection that
is not yet loaded remains deferred evidence. The loader validates pins,
approvals and licences before any write, takes a transaction advisory
lock, replays identical rows as a no-op, and rejects a changed hash or a
partial revision. Reader roles receive no raw Atlas grants. The worker
rehearses on a disposable restore. Canonical activation remains a
Director gate.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.atlas_load \
  --characters "$S73_PUBLIC_CHARACTERS" --events "$S73_PUBLIC_EVENTS" \
  --places "$S73_PUBLIC_PLACES" --port "$TEST_PORT" --authorize
PYTHONPATH=src uv run --no-sync python -m sacra73.atlas_load \
  --characters "$S73_PUBLIC_CHARACTERS" --events "$S73_PUBLIC_EVENTS" \
  --places "$S73_PUBLIC_PLACES" --port "$TEST_PORT"
```
