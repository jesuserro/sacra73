# Biblical connections

S73 Biblical Connections records directed links between native passages of
the pinned WEBC witness. Version 0.5.0 pilots the model with Matthew as the
only source book. The Director accepted the exact revision-1 digest after
independent editorial review and approved its JSON and CSV distribution
under [S73-20261218-CONNECTIONS-01](../releases/v0.5.0-connections-approval.json).

## Source gate decision

The Director recorded the source decision for this pilot on 2026-12-18.

- The pinned WEBC archive contains cross-reference note markers, but the
  [scoped WEBC approval](rights.md) covers numbered verse
  wording and excludes notes. The pilot neither copies nor derives anything
  from those markers.
- External compilations such as OpenBible combine sources that need their own
  clearance. They remain candidates in the [source registry](sources.toml).
- Navarra material remains quarantined.

The pilot is an original Sacra73 editorial dataset. Its only basis is a
reading of the cleared WEBC numbered verse wording. It is not an exhaustive
cross-reference dataset, and its coverage is recorded as `partial`.

## Selection

A link is proposed only when Matthew's own wording supports it:

- `explicit-quotation`: Matthew introduces words with a formula such as
  "it is written", "spoken through the prophet", "fulfilled" or "did you never
  read", and the target verse wording in the same witness corresponds.
- `explicit-reference`: Matthew names a specific person and event without a
  quotation formula, and a target passage narrates it.

No other relation types are asserted. Evidence is described in original words
and does not quote other editions. A link that is not `high` confidence, or
that is unresolved, must explain its uncertainty.

## Model

Changeset `004-connections` adds the `connection` schema. It is additive:
earlier changesets are unchanged, and accepted outline records stay
immutable.

- `connection.identity` and `connection.revision` follow the outline revision
  pattern: append-only revisions with a content digest, predecessor chain,
  basis, coverage, reviewer and rights.
- `connection.link` stores one directed link. `direction` is always
  `source-to-target`: the source passage cites the target.
- Endpoints are `scripture.native_passage` rows with witness-scoped IDs such
  as `s73.range/eng-web-c/2026-12-07/MAT.1.22..MAT.1.23`. An exact native range
  has one ID that every revision and dataset reuses. A later load adds only
  missing endpoints and verifies existing ones exactly. Spans of a passage
  linked by a connection are immutable.
- A link ID is the dataset ID and a 16-hex digest of the source range, target
  identity and relation. An unchanged link keeps its ID across revisions,
  independent of its position.
- `target_key` is the target passage ID for a mapped link. For an unresolved
  link it is `unresolved:<book|canon>:<claim>`, where `target_book` optionally
  names the canon book the source identifies. Distinct unresolved targets of
  one source therefore stay distinct, and uniqueness covers
  `(source_passage, relation, target_key)` per revision.
- `evidence` keeps the formula locator inside the source range, the formula
  and correspondence descriptions, the uncertainty note, the source-native
  ranges, witness, versification and proposal provenance.

Validation fails closed on missing locators, reversed or cross-book ranges,
sources outside Matthew, self-links, unknown relations, malformed evidence,
duplicates, unordered links, a redirected direction or basis, and an
unpinned witness or versification. Links follow source order, then canon
target order.

## Versification

Locators are native to `webc-usfm` revision `2026-12-07`. Where other
traditions number a target differently, the link records it as an
uncertainty, for example Isaiah 9:1-2 and Jonah 1:17.

## Commands

```bash
uv run --no-sync python -m sacra73.connections ARCHIVE PROPOSAL
uv run --no-sync python -m sacra73.connections ARCHIVE PROPOSAL --port PORT
uv run --no-sync python -m sacra73.connections ARCHIVE PROPOSAL --candidate DIR
```

The first command validates and prints counts. `--port` rehearses the load
in a rolled-back transaction. `--apply` also requires an independent review
of the exact digest. `--candidate` writes a private pending bundle with JSON,
CSV, a manifest and checksums, and refuses a path inside the repository. Its
manifest denies public export. `--export` additionally requires a Director
approval that matches the exact scope.
