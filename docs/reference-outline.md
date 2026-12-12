# S73 Reference Outline

The Genesis pilot follows the [roadmap](roadmap.md) and
[rights policy](rights.md). Sacra73 editors choose the units and original
titles. Spanish comes first, with one English title for the same stable
section ID. These divisions are a Sacra73 editorial judgment. The pinned
WEBC archive supplies the current native locators. A mapping to another
edition requires separate evidence.

## Proposals and validation

Keep pending proposals, reviewer decisions and rehearsal outputs under the
ignored `.webc/` directory. Read Genesis in native order. Place narrative
breaks at changes of scene, action, speaker or family line, and preserve
genealogies and transitions in the coverage. Form the Spanish title from
the passage and supply its English equivalent. Use descriptive wording
created for this outline. Record proposer, model, method and revision
reason in the proposal.

The proposal identifies the outline `s73.ref.gen`, status `pending`, the
WEBC witness tuple `[edition, source, source revision, USFM SHA-256]`, a positive
revision number and a `predecessor_sha256` of the preceding accepted proposal
(`null` for revision 1). The `sections` array is in preorder. Each section
has `id`, `parent` (null at the root), `es` and `en`. Allocate a new
language-independent ID for a new section. Carry forward IDs when the
same sections get revised titles.

Each leaf needs inclusive `start` and `end` native locators such as
`GEN.1.1` and `GEN.1.31`. Resolve labels exactly, including any bridge,
segment suffix or structural locator. A cross-chapter leaf needs a
`boundary_note` explaining its editorial reason. Parents inherit the
ordered union of their children. Validation compares every leaf in
preorder against the next slice of the witness in raw byte order, including
empty and unnumbered units. An unknown endpoint, gap, overlap or incomplete
book aborts validation.

The preview writes a Markdown tree to stdout and coverage metrics and the
content digest to stderr.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.reference_outline \
  "$USFM_ARCHIVE" .webc/genesis-reference-r1.json \
  > .webc/genesis-reference-preview.md
```

Add `--port "$TEST_PORT"` to rehearse through migration 003 on an isolated
database containing the approved catalogue and exact WEBC witness. Use
`s73_owner` credentials from a private libpq password file. The loader
verifies the entire stored WEBC snapshot against the pinned archive before
loading ordered native passage spans, sections and bilingual titles. The
rehearsal rolls back after readback and constraint checks. It can use
pending review metadata within the rollback transaction.

For a separate authorized apply, supply `--apply --review
.webc/review.json`. The review file comes from the Director or designated
independent reviewer. Its exact fields are `status` (accepted),
`content_sha256`, `reviewer` and `reviewed_on` (ISO date). Treat this file
as a trusted local authorization record. The outline content digest covers
the proposal, including its provenance and preceding revision dependency.
Migration 003 seals the accepted row and its section, title and passage
records. An exact apply rerun verifies the stored records and creates no
new revision. A different review or proposal for the same revision fails.
For rehearsals of an already accepted revision, pass its original review
record.

The full-witness integration check uses the isolated Compose fixture with
its own project, volume and loopback port. Its temporary review records
exercise the loader in the test cluster.

```sh
S73_REFERENCE_PROPOSAL="$PWD/.webc/genesis-reference-r1.json" \
S73_REFERENCE_USFM="$USFM_ARCHIVE" \
  uv run --no-sync pytest \
  tests/integration/test_database.py::test_reference_outline_full_source
```

## Export gate

Genesis is on **HOLD** pending independent editorial acceptance and a
separate Director rights decision for the exact revision and formats.
After both decisions, add `--review .webc/review.json --approval
.webc/rights.json --export .webc/new-bundle` to the preview command. Obtain
the rights file from the approving authority and keep it in trusted local
storage. Its required fields are:

| Field | Required value |
| --- | --- |
| `status` | `approved` |
| `outline` | `s73.ref.gen` |
| `content_sha256` | Exact proposal digest reported in the preview |
| `witness_sha256` | Exact pinned USFM archive SHA-256 |
| `formats` | `["json", "markdown"]` |
| `fields` | `["ids", "hierarchy", "editorial-titles", "native-locators"]` |
| `use` | `public-distribution` |
| `editorial_license` | `CC-BY-4.0` |
| `factual_license` | `CC0-1.0` |
| `approved_by` | Approving authority |
| `decision` | Reference to the exact rights decision |

The bundle contains `outline.json`, `outline.md`, `manifest.json`,
`NOTICE.txt` and `SHA256SUMS`. The outline payload consists of IDs,
hierarchy, original bilingual titles and native locators. Verify it by
running `sha256sum -c SHA256SUMS` inside the bundle. Publishing requires
a separate Director decision.
