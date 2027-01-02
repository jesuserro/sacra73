# Atlas assertions · schema 8

Liquibase changeset `005-atlas-assertions` creates the owner-managed
`atlas` schema. Changeset `006-native-geometry` stores each location as
native `geometry(Geometry,4326)`. The static proposal is an independent,
hash-pinned input. The migrations create empty tables. Loading reviewed
assertions requires a separate decision. A source revision records
evidence and does not grant publication rights.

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

Schema 5 stored a two-dimensional [RFC 7946](https://www.rfc-editor.org/rfc/rfc7946.html)
geometry as JSONB. Schema 6 keeps one nullable `geometry(Geometry,4326)`
column. Use WGS84 decimal degrees in [longitude, latitude] order. Insert
with `ST_SetSRID(ST_GeomFromGeoJSON(...),4326)`. The project still
reserves [0,0] as a rejected placeholder. Point, LineString, Polygon and
their multi forms are supported. Split antimeridian crossings before
insertion. Rings must close, follow exterior counterclockwise winding,
enclose nonzero area and avoid self-intersection. Validation uses native
`ST_IsValid`, SRID, dimension and type checks. Collections, extra
dimensions and custom CRS stay excluded. The GeoJSON reader may rewind a
clockwise ring or drop an unclosed empty hole; store WKT or EWKB when
the vertex order itself must be rejected.

Changeset `006-native-geometry` stages the native column, converts
non-null JSONB with `ST_SetSRID(ST_GeomFromGeoJSON(geometry),4326)`,
checks SRID, dimension, shape, coordinate order, null parity and
`ST_IsValid`, then drops the JSONB column and the obsolete JSONB helpers.
A [partial GiST index](https://postgis.net/docs/manual-dev/en/using_postgis_query.html)
covers non-null geometries. Query with native predicates such as
`ST_DWithin` and `ST_Intersects`. Time axes are unchanged.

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
cosmic axis makes no identification with biblical Creation. The fourteen
original pilot assertions are undetermined and stay stored.

## Event chronology append

`sacra73.chronology` appends ten `astronomical_gregorian` year assertions from
one pinned proposal after a scoped approval. Each cites its own source revision
and locator, with `year` precision and `uncertain` certainty. Competing years
stay in separate rows. Attribution and explanations have no column; the
projection takes them from the pinned proposal. The layer loader sets the
append aside only when its readback equals the exact rows. See the
[release note](../releases/v0.13.3.md).

## Contemporary geography append

`sacra73.geography` appends one pinned proposal of Natural Earth observations
after a scoped approval. Each row has its own source revision, a `course`,
`extent` or `modern_representative` role and a contemporary period label, with
no `valid_years`. The layer loader recognises the append only when its readback
matches the pinned digest. Any other added or changed location row fails the
replay. The [release note](../releases/v0.13.2.md) describes the sources.

## Childhood Atlas append

`sacra73.infancia` appends thirteen pinned identities after the approved layers:
six people, five events and two unlocated places, with native ranges, documented
roles and unknown time or geometry. Original rows stay unchanged. See the
[release note](../releases/v0.14.1.md).

## Early ministry Atlas append

`sacra73.ministerio` appends fourteen pinned identities after the childhood
batch: six people, five events and three unlocated places. Both batches share
`sacra73.atlas_append`. The layer loader sets a batch aside only when its
revision, its approval and a digest of all its stored rows are exact. The digest
covers natural keys and values, not generated assertion identifiers. See the
[release note](../releases/v0.14.2.md).

## Galilee ministry Atlas append

`sacra73.galilea` appends fourteen pinned identities after the exact childhood
and early-ministry batches: five people, six events and three unlocated places.
It uses the same loader and checks. The graph drawing shows one node per
neighbor identity; the evidence list keeps every documented role. See the
[release note](../releases/v0.14.3.md).

## Bethany and Jericho Atlas append

`sacra73.betania` appends fourteen pinned identities after the exact childhood,
early-ministry and Galilee batches: six people, five events and three unlocated
places. It uses the same loader and checks. See the
[release note](../releases/v0.14.4.md).

## Added passages of existing places

`sacra73.relaciones` appends ten passages, with their ranges and roles, to four
places of earlier revisions. It adds no identity. The batch pins the exact
`(place, position)` keys after the last approved passage of each place.

Earlier batches and the original layers ignore those keys only while the whole
overlay is exact: its revision, its approval and the digest of its stored rows.
With a missing, changed or additional row nothing is set aside, so the earlier
checks fail. See the [release note](../releases/v0.14.5.md).

`sacra73.sicar` appends eleven more passages to five places in the same way,
after the exact `sacra73.relaciones` revision. Both overlays extend Cafarnaúm
with separate positions. See the [release note](../releases/v0.14.6.md).

`sacra73.encuentros` appends five undated events and, in the same batch, four
passages of existing places that link to them. Each link uses a new passage
position; earlier place rows stay as they were. See the
[release note](../releases/v0.14.7.md).

`sacra73.exodo` appends Aaron, Horeb, Mount Sinai and two undated Exodus
events. Horeb and Mount Sinai are separate unlocated places: no row states that
they are the same mountain. See the [release note](../releases/v0.14.8.md).

`sacra73.samuel` appends Samuel, Saul, Goliath, the unlocated valley of Elah, two
undated events and one passage of the existing Bethlehem profile. The place kind
`valle` is stored in lower case, as `templo` is; the site capitalizes it. See the
[release note](../releases/v0.14.9.md).

`sacra73.egipto` appends positions 2–11 of Egypt and position 2 of Horeb
after the exact Samuel revision. The shared loader verifies both witnesses,
the pinned rows and the navigation projection in one transaction. The default
run rolls back. See the [release note](../releases/v0.14.10.md).

`sacra73.jerusalen` requires the exact Egypt and Horeb batch. It appends
Jerusalem positions 7–12 and Temple positions 5–10. The two witnesses
supply 24 native ranges. Ten person roles and four event links extend
the projection. The [release note](../releases/v0.14.11.md) explains the
distinction between a place mentioned in speech and the setting of an event.


## OpenBible.info geography append

The [pilot](../releases/v0.14.12.md) uses `sacra73.openbible` after the
eleven exact Atlas batches through Jerusalem. It adds 24 uncertain rows,
three geometry revisions, a proposal revision and a separate scoped grant.
The earlier loader checks the complete EWKB and metadata digest, the revision
digest and the grant scope before setting aside these locations. Replay also
compares the supplied grant in full. Earlier null geometries retain their
reasons. The Roman province label has no inferred year bounds. The Samaria
confidence levels and conditional Horeb scores live in the source locators.
The 14 modern points have source accuracy in metres. The Jordan and Sea of
Galilee retain their Natural Earth observations.

## OpenBible.info settlement points

The [v0.14.14 append](../releases/v0.14.14.md) uses `sacra73.poblaciones`
after the exact OpenBible pilot and the Judea batch. It adds seven uncertain
modern points for Bethlehem, Jericho, Sychar and Cana under a separate
source identity and grant. The earlier 24 OpenBible rows and their
projection stay pinned. Scores remain source assessments, not percentages.
The modern precision in metres is not ancient certainty.

## Judea, Samaria and Horeb passages

The [v0.14.13 batch](../releases/v0.14.13.md) uses `sacra73.judea` after
the exact Jerusalem batch. The OpenBible layer has its own grant and
still requires the eleven batches through Jerusalem. Its verification
works before and after the new passage append. The two regional fichas
each link to Acts 1,8 and 8,1. The first describes future testimony and
the second reports dispersion. The three Horeb passages record what
Moses recalls in Deuteronomy.

## Approved layer storage

Changeset `008-atlas-layers` loads the already approved character, event
and place proposals. Person, event and place identities keep their
published slugs. Native ranges keep edition, first and last locators,
including `ESG`/`DAG`. Existing entity links stay evidence rows. A
connection that is not yet stored remains deferred. Public reader roles
still have no grant on these raw tables.
