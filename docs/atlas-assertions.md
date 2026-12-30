# Atlas assertions · schema 5

Liquibase changeset `005-atlas-assertions` creates the owner-managed
`atlas` schema. The static proposal is an independent, hash-pinned input.
The migration creates empty tables. Loading reviewed assertions requires
a separate decision. A source revision records evidence and does not
grant publication rights.

## Identity and evidence

Use one `atlas.place` slug for a place across sources and periods. A name
can recur. The two Bethanies have different slugs. Kind describes the
feature, such as a river, valley, mountain range, sea or administrative
region. A sourced alias identifies a language and spelling. Store each
hypothesis or boundary as its own `atlas.location` row, citing
`source.revision`, the native locator, attribution and applicable licence.
Use the publication review process before exposing any row.

A modern representative point provides orientation. An ancient site,
extent or course requires its own evidence. A period label preserves
the source's wording. Use `valid_years` only for supported calendar
bounds. A new boundary can overlap a competing reconstruction. Keep
both rows and their sources. A null period means unknown. A null
geometry requires a reason. Use `unknown` for missing evidence,
`unlocated` for an unresolved position and `uncertain` for a disputed
claim, with or without a geometry. `located` requires geometry.
Accuracy in metres describes the source's positional estimate.

For the pilot, Pleiades [location records](https://pleiades.stoa.org/help/pleiades-data-model)
supply three [DARMC level A](https://pleiades.stoa.org/features/metadata/darmc-a)
representative points. The scope pins each JSON revision and digest,
location ID, credit and [CC BY 3.0 terms](https://pleiades.stoa.org/home/copyright).
The [Bethlehem](https://whc.unesco.org/en/list/1433) and [Al-Maghtas](https://whc.unesco.org/en/list/1446)
heritage records describe traditions. The pilot leaves their biblical
positions open. The private evidence includes both editions' native
verses for each association.

## Coordinates

The pinned PG19 image lacks PostGIS. `geometry` stores a two-dimensional
[RFC 7946](https://www.rfc-editor.org/rfc/rfc7946.html) geometry as JSONB
with only `type` and `coordinates`. Use WGS84 decimal degrees in
[longitude, latitude] order. Read a point via `geometry->'coordinates'->0`
and `->1`. The project reserves [0,0] as a rejected placeholder.
Point, LineString, Polygon and their multi forms are supported.
Split antimeridian crossings before insertion. Rings must close,
follow exterior counterclockwise and interior clockwise winding,
enclose nonzero area and avoid self-intersection. The portable checks
use planar PostgreSQL primitives for topology and compare edge pairs
quadratically. Use them for modest features. Review intricate boundaries
with a GIS before loading. The subset rejects overlapping component
shells and excludes collections, extra dimensions and custom CRS.

A future reviewed migration on a compatible image can stage a nullable
`geometry(Geometry,4326)` column, populate it with
`ST_SetSRID(ST_GeomFromGeoJSON(geometry),4326)` for non-null rows and
check SRID, dimension, shape, coordinate order, null parity and
`ST_IsValid` before switching readers. Reconcile rejected records with
their sources. Use a [partial GiST index](https://postgis.net/docs/manual-dev/en/using_postgis_query.html)
on the native column where it is non-null and test spatial predicates
with representative data. Keep one authoritative geometry after cutover.

## Time

`atlas.event_time` refers to the stable static event slug. The loader
must validate membership against the reviewed event revision. Multiple
sources can disagree. There is no separate event registry. Missing
bounds, axis and calendar fields with unknown precision and certainty
represent an undetermined date. An open interval keeps one known
endpoint. Use inclusive numeric bounds and the precision supported
by the evidence. A range expresses the possible years, not necessarily
the duration of an episode.

- `astronomical_gregorian` uses signed proleptic Gregorian years. Year
  1 is AD 1, 0 is 1 BC and −1 is 2 BC. Display years at or below zero
  as 1 minus the stored year, followed by BC. Month and day require
  a single known year, with day requiring a known month.
- `years_before_1950` measures geological age in years before the fixed
  1950 epoch. Larger values are older. Bounds are ordered by magnitude.
- `years_after_big_bang` measures elapsed cosmic years from the Big Bang.
  Both relative axes permit nonnegative fractional years and omit calendar fields.

[EDTF](https://www.loc.gov/standards/datetime/) informs uncertainty and
open bounds. This schema stores typed assertions rather than EDTF strings.
[NASA's overview](https://science.nasa.gov/universe/overview/) illustrates
the scale that motivates numeric years. The axes remain independent.
Conversions need evidence and a separately attributed assertion. The
cosmic axis makes no identification with biblical Creation. The only
dated examples are synthetic tests. All fourteen pilot events have
undetermined dates.
