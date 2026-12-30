#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -eu

psql -X --set ON_ERROR_STOP=1 --username postgres --dbname sacra73 <<'SQL'
BEGIN;
CREATE ROLE s73_owner LOGIN;
CREATE ROLE s73_ingest LOGIN;
CREATE ROLE s73_reader LOGIN;

ALTER DATABASE sacra73 OWNER TO s73_owner;
REVOKE ALL ON DATABASE sacra73 FROM PUBLIC;
GRANT CONNECT ON DATABASE sacra73 TO s73_ingest, s73_reader;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
-- PostGIS image init runs first and may grant PUBLIC usage on topology.
REVOKE ALL ON SCHEMA topology FROM PUBLIC;
GRANT USAGE ON SCHEMA topology TO s73_owner;
GRANT SELECT ON ALL TABLES IN SCHEMA topology TO s73_owner;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA topology TO s73_owner;
COMMIT;
SQL

# psql encrypts the password client-side before emitting ALTER ROLE.
set_password() {
    printf '%s\n%s\n' "$2" "$2" |
        psql -X --set ON_ERROR_STOP=1 --username postgres --dbname sacra73 -c "\\password $1"
}
set_password s73_owner "$S73_OWNER_PASSWORD"
set_password s73_ingest "$S73_INGEST_PASSWORD"
set_password s73_reader "$S73_READER_PASSWORD"
