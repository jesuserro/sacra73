# Biblical connections

S73 Biblical Connections records directed links between native passages of
the pinned WEBC witness. Version 0.5.0 pilots the model with Matthew as the
only source book. The Director accepted the exact revision-1 digest after
independent editorial review and approved its JSON and CSV distribution
under [S73-20261218-CONNECTIONS-01](../releases/v0.5.0-connections-approval.json).

Version 0.5.3 adds Mark as a second source book: dataset `s73.xref.mrk`
revision 1, with the same basis, model and gates. The Director accepted the
exact revision-1 digest after independent editorial review and approved its
JSON and CSV distribution under
[S73-20261218-CONNECTIONS-02](../releases/v0.5.3-mark-connections-approval.json).

Version 0.6.5 adds Luke and John: datasets `s73.xref.luk` and `s73.xref.jhn`
revision 1, with the same basis, model and gates. The Director accepted the
exact revision-1 digests after independent editorial review and approved their
JSON and CSV distribution under
[S73-20261219-CONNECTIONS-03](../releases/v0.6.5-luke-connections-approval.json)
and
[S73-20261219-CONNECTIONS-04](../releases/v0.6.5-john-connections-approval.json).
The four-Gospel relational observatory display is approved under
[S73-20261219-OBSERVATORY-03](../releases/v0.6.5-observatory-approval.json).

## Acts pilot for v0.12.0

The approved dataset `s73.xref.act` revision 1 selects eleven quotations in
Acts 2, 3, 4, 8 and 13. The evidence describes how the speaker or narrator
introduces each citation and how the surrounding passage relates it to Jesus.
Confidence concerns the identification of the WEBC target. Acts 3.22–23
maps only the opening to Deuteronomy 18.15. Acts 3.25 leaves the Abrahamic
blessing unresolved because the wording and addressee point to different
passages. The [candidate scope](../releases/v0.12.0-acts-connections-scope.json) was independently reviewed and accepted under [S73-20261229-CONNECTIONS-05](../releases/v0.12.0-acts-connections-approval.json).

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

A link is proposed only when the source book's own wording supports it:

- `explicit-quotation`: the source introduces words with a formula such as
  "it is written", "spoken through the prophet", "fulfilled" or "did you never
  read", and the target verse wording in the same witness corresponds.
- `explicit-reference`: the source names a specific person and event without a
  quotation formula, and a target passage narrates it. In Mark, an appeal to
  what is written that gives no words, such as "as it is written about him",
  is also recorded as a reference. Its target stays unresolved when no
  passage can be singled out.

`relation` records how the source book's own wording introduces the link
(quotation formula or named event). `resolution` and `confidence` record
target certainty: a source may quote words (`explicit-quotation`) while the
target stays `unresolved` with no confidence when no single native range is
identified.

Each dataset is read on its own. Mark's links are justified from Mark's
wording and are not copied from the Matthew dataset.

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

Each dataset has exactly one registered source book: `s73.xref.mat` for
Matthew, `s73.xref.mrk` for Mark, `s73.xref.luk` for Luke and
`s73.xref.jhn` for John and `s73.xref.act` for Acts. Registration is the only model change for a new
source book. The `004-connections` schema already accepts any
`s73.xref.<book>` dataset, and an isolated database test loads a second
dataset beside the first and reuses their shared endpoints.

Validation fails closed on missing locators, reversed or cross-book ranges,
sources outside the dataset's source book, self-links, unknown relations, malformed evidence,
duplicates, unordered links, a redirected direction or basis, and an
unpinned witness or versification. Links follow source order, then canon
target order.

## Versification

Locators are native to `webc-usfm` revision `2026-12-07`. Where other
traditions number a target differently, the link records it as an
uncertainty, for example Isaiah 9:1-2 and Jonah 1:17.

The witness uses native book codes `DAG` and `ESG` for the Greek forms of
Daniel and Esther. Their locators differ from the canon IDs `DAN` and
`EST`. Mark's reference to Daniel names the book as an unresolved target
`DAN` rather than mapping a `DAG` range. The observatory groups a mapped
link by the book code of its target locator. A mapped Daniel or Esther
target needs a reviewed change first.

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

## Relational observatory v1

Method `s73.obs.relational` version 1 with display version 1 projects an
accepted connections dataset as a private SVG and CSV. The method and
display are versioned independently of the data. The only accepted input
is `s73.xref.mat` revision 1: either the exact published `connections.json`,
verified by its SHA-256, or the reviewed proposal, which must regenerate
those exact bytes after validation and independent acceptance. Any other
input fails closed.

```bash
uv run --no-sync python -m sacra73.relational_observatory \
  --connections CONNECTIONS_JSON --candidate DIR
uv run --no-sync python -m sacra73.relational_observatory \
  --proposal PROPOSAL --archive ARCHIVE --review REVIEW --candidate DIR
```

Links are grouped from the source book to each target book. A mapped link
counts for the book of its target range. An unresolved link counts for the
book it names, or in a separate canon-level unresolved row. Unresolved
links are never dropped.

- The SVG shows one square per link, with solid, hatched, dotted and
  dashed empty squares for high, medium, low confidence and unresolved
  links. The squares carry the direction, the link ID and the native
  ranges. Text beside each row states every count, so color is never
  needed. The figure states its scope: one source book, one witness
  revision and partial coverage. Colors carry no editorial meaning.
- The CSV has one row per target book, the canon-level unresolved row and
  a total row. Each row counts links by relation, confidence and
  resolution, with distinct source and target units. It also records the
  method, display version, dataset, revision, content digest, input SHA-256,
  witness and coverage.

The outputs contain no source wording, evidence text or unresolved claims.
Identical input gives identical bytes; they carry no timestamps or local
paths.

Limitations: coverage is partial and Matthew is the only accepted source book.
A missing book means no link has been reviewed yet, not that no connection
exists. Counts describe an editorial selection of explicit quotations and
references. They are not a measure of importance, influence or frequency.
A range counts once per link, whatever its length.

On 2026-12-18 the Director approved the exact v1 SVG, CSV and notice
hashes for public distribution under
[S73-20261218-OBSERVATORY-01](../releases/v0.5.1-observatory-approval.json):
CC-BY-4.0 for the original visualization design and CC0-1.0 for the factual
counts, identifiers and native locators. Other inputs, methods and display
versions need their own decision.

`--candidate` writes a private pending bundle with the SVG, CSV, a
candidate notice, a manifest and `SHA256SUMS`. It refuses a path inside
the repository. The manifest denies public export and proposes the exact
scope: CC-BY-4.0 for the original visualization design and CC0-1.0 for the
factual counts, identifiers and native locators, bound to the exact payload
hashes. `--export DIR --approval FILE` stages the bundle only when a
Director decision matches that scope exactly. The SVG and CSV bytes are the
same in the candidate and the staged bundle.

## Relational observatory display v2

Display version 2 projects several accepted datasets in one SVG and CSV.
The counting rules are those of method `s73.obs.relational` version 1, so
the method version and its SHA-256 are unchanged. Display v1 still
produces the published v0.5.1 bytes from the Matthew input. A test checks
this when the published `connections.json` is provided as
`S73_PUBLISHED_CONNECTIONS`.

- The figure has one section per accepted dataset, in canon order of its
  source book. Each section states the dataset, revision, coverage,
  content and input SHA-256 and the decision. Rows from the source book to
  each target book, a canon-level unresolved row and a per-source total
  follow, then a total over every dataset. The scope line states how many
  of the 73 books have an accepted dataset as source. A book without a
  section has no accepted dataset yet.
- The CSV adds a `decision` column. It has `target-book`,
  `unresolved-canon` and `source-total` rows per dataset, then one `total`
  row with empty dataset fields.
- The manifest and the proposed scope list every input with its digests
  and decision. An approval binds that exact list of inputs.

Accepted inputs stay hash-pinned in the code. A revision accepted later is
supplied as an explicit trusted registry with `--accepted FILE`. The file
is a JSON object that maps each exact `connections.json` SHA-256 to its
dataset, revision, content digest, coverage and decision. It can add
entries but cannot change a pinned one. Without it, an unpinned input
fails closed.

```bash
uv run --no-sync python -m sacra73.relational_observatory \
  --connections MATTHEW_JSON --connections MARK_JSON \
  --accepted REGISTRY --candidate DIR
```

Several `--connections` inputs select display v2. `--display 2` selects it
for a single input. The Director approved the exact display v2 SVG, CSV and
notice over Matthew and Mark revision 1 under
[S73-20261218-OBSERVATORY-02](../releases/v0.5.3-observatory-approval.json).
Other inputs and display versions need their own decision.
