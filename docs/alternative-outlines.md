# S73 Alternative Outlines

An alternative outline groups selected passages from one book of the pinned
WEBC witness. Literary, narrative and thematic outlines can coexist for the
same book, alongside the [reference outline](reference-outline.md). Each
has its own stable identity, section IDs and revision history. Decisions
about wording, coverage and grouping follow the [rights policy](rights.md)
and [roadmap](roadmap.md). Locators refer to WEBC native units.

## Pending proposals

Keep candidates, independent review records and previews in the ignored
`.webc/` directory. Use the same `status: "pending"`, `witness`, `revision`,
`predecessor_sha256`, `reason`, `proposer`, `model` and `methodology` fields
as the reference outline. Set `outline` to `s73.alt.<book>.<slug>`, where
`<book>` is the lowercase canonical book code and `<slug>` is a lowercase
alphanumeric label with optional hyphens. Set `kind` to `literary`,
`narrative` or `thematic`. Set `overlap` to a JSON boolean.

List sections in tree preorder. Give the root the outline ID and
`parent: null`. Use the outline ID followed by a numeric suffix of at least
three digits for other sections. Supply original single-line titles under
`es` and `en`, with Spanish first, and carry the same section ID forward
when revising its title.

A `ranges` array contains pairs of inclusive native endpoint strings. List
the ranges in witness order. Exact locators include bridge labels, segment
suffixes and opaque structural locators. A leaf must specify at least one
range. A parent can specify its own ranges or omit them to inherit the union
of its children, which groups adjacent witness units. Each child must fit
within the parent's covered units, including when the parent has gaps.
Validation rejects unknown endpoints, reversed ranges, and repeated or
overlapping ranges within a section. Overlap between sections on separate
branches requires `"overlap": true`. Ancestor and descendant coverage is
shared by design. Use `boundary_note` to explain editorial choices such as
intentional overlap. Psalm ranges include the whole psalm and its native
title unit when the witness has one.

The private examples follow a thread of promise and descendants in Genesis,
pair signs with interpreting speech in John, and group whole psalms around
images of refuge. All three are partial. The Genesis sections use separated
ranges, and the John raising narrative and belief section share passages
around Lazarus's tomb.

## Preview and database rehearsal

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.alternative_outline \
  "$USFM_ARCHIVE" .webc/s73.alt.jhn.signs-r1.json \
  > .webc/s73.alt.jhn.signs-preview.md \
  2> .webc/s73.alt.jhn.signs-coverage.json
```

The Markdown tree shows each passage range. Coverage JSON reports the
proposal content digest, covered and total witness units, the coverage
fraction, and each uncovered interval with its inclusive endpoints and
unit count. Coverage counts the union of selected units, including explicit
parent coverage. Each unit counts once, including verse bridges and
unnumbered title units.

Use `--port "$TEST_PORT"` to rehearse through migration 003 on an isolated
database containing the pinned catalogue and WEBC, with owner credentials
from the local operator session. With a port, stderr also reports the database
result. Migration 003 stores one ordered passage link per range and retains
the literary, narrative or thematic kind in the section evidence for the
editorial outline. The database rehearsal verifies the pinned witness and
all stored rows, then rolls back. An authorized apply requires
`--apply --review .webc/review.json` with independent acceptance of the
exact proposal digest. Use the [reference outline review format](reference-outline.md).
An exact apply rerun verifies the accepted rows. For a rehearsal of an
already accepted revision, pass its original review record.

The database integration test uses its own Compose project, named volume
and automatically assigned loopback port. Its temporary review records
authorize test rows only.

```sh
S73_ALTERNATIVE_DIR="$PWD/.webc" S73_ALTERNATIVE_USFM="$USFM_ARCHIVE" \
  uv run --no-sync pytest \
  tests/integration/test_database.py::test_alternative_outline_full_source
```

The operator gave human editorial approval to these revision-1 outlines on
2026-12-13. See the [pilot review notes](pilot-review.md) for the scope
and delegation of future editorial decisions.

The three revision-1 alternatives received independent editorial acceptance
and scoped Director rights clearance under S73-20261212-REF-ALT-FP-01. The
approved set contains 17 sections across Genesis (5), John (9) and Psalms (3).
