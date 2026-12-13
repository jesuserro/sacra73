# Versioned structural fingerprints

Sacra73 computes `s73.fp.structure` version 1 for a validated reference or
alternative outline proposal over the pinned WEBC witness. The metrics use
the resolved hierarchy and native units. Both numbered and structural units
count once per native position. A verse bridge counts as one unit. Editorial
titles affect the proposal content digest and leave the metric payload
identical. The preview also stays identical after a title-only revision.

## Metrics

| Field | Definition |
| --- | --- |
| Depth and branching | Root depth is zero. Branching is a histogram of immediate child counts for parents with children. Per-depth entries report section and leaf counts, branching, and length statistics. |
| Coverage and gaps | Covered units are the root's unit union, including explicit parent ranges. Coverage divides that count by witness units in the book. Gaps are maximal uncovered ranges. |
| Section length | A section counts each selected native unit once. Relative length divides that count by root units. Overlap between sections contributes to each section independently. |
| Boundaries | Ranges use zero-based half-open witness offsets. Each maximal contiguous leaf range has two normalized edges, each offset divided by the book's witness unit count. Discontinuous leaves retain all edges. |
| Density | Count non-root sections once overall and once per chapter they intersect. Divide by the book or chapter's native unit count and multiply by 100. A section spanning chapters contributes to each of those chapters. |
| Length distribution | Include all sections, including the root. Min and max are integers. Quartiles and median use linear interpolation at `p × (n − 1)` on ascending lengths. |

Calculations use integer or exact rational arithmetic. Ratios, density,
normalized edges, and interpolated quantiles are decimal strings with six
fractional places, rounded to nearest with ties to even. Positions in gaps and
ranges remain integers so two nearby edges remain distinguishable even if
their normalized strings coincide.

## Identity and storage

Method records use the algorithm ID and version as their file key. SHA-256
of the canonical method record identifies its definition. A result revision
is the SHA-256 of a canonical identity object with `algorithm`,
`algorithm_version`, `outline`, `outline_sha256` and `witness`. The
result record carries that identity, the method record digest, and the
fingerprint payload. The outline content digest comes from its proposal
format. A changed proposal digest or method version yields a distinct result
revision.

Canonical bytes are UTF-8 compact JSON with sorted keys, no ASCII escaping,
and one terminal LF. Histogram counts use integer keys before serialization
and JSON string keys on disk. Existing files are compared byte for byte.
An exact rerun creates no revision. A different payload at an existing key
aborts. Files are staged in the destination directory and installed using an
exclusive hard link. The local filesystem must support hard links.

## Private prototype

From the repository worktree, pass the pinned USFM archive and repeat each
proposal flag in the order you want in the preview.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.fingerprint \
  "$USFM_ARCHIVE" --reference "$GENESIS_PROPOSAL" \
  --alternative "$JOHN_ALTERNATIVE"
```

Open the resulting `.webc/fingerprints-<sha256>.svg` locally. Each outline
has a witness-width strip for each depth. Colored segments show exact unit
ranges, background shows gaps, and translucent marks expose overlap.
Section IDs and integer offsets appear in SVG tooltips. Method and result
records are under `.webc/fingerprints/`.

The [rights policy](rights.md) permits staging the exact version-1 method,
seven result records and generated SVG under S73-20261212-REF-ALT-FP-01.
The prototype compares positions
within each outline's own witness book. Cross-edition mapping and similarity
search belong to later roadmap versions.

## Structural observatory display v1

Add `--observatory v1` to the private prototype command to also write
`.webc/observatory-v1-<sha256>.svg` and
`.webc/observatory-v1-<sha256>.csv`. These projections use existing fingerprint
v1 measurements and have their own display version. Keep both outputs
private until the exact outputs and distribution scope receive rights clearance.

Each SVG strip spans the full native witness for its book. Gray bands mark
units outside root coverage. Blank space within covered units means there is
no section at that depth. Dark underlines show where two or more sections
overlap in the same row. Section colors distinguish ranges and carry no
editorial meaning.

The CSV labels each row as a reference or alternative outline and reports
witness units, covered units, leaf count, leaves per 100 witness units, max
depth, and minimum, quartiles, median and maximum native units per leaf.
Leaf lengths count a shared unit separately in each leaf that includes it.
Density uses the full witness as its denominator even for partial
alternatives. Reference and alternative outlines serve different editorial
purposes. Compare coverage and scope before comparing density, depth or leaf
size. Values are descriptive and depend on witness unitization, selection and
editorial hierarchy.

## Stage the reviewed structure bundle

Use the exact seven proposals and trusted local records issued under the
decision. The review JSON is an object keyed by outline ID, with each
value in the [reference review format](reference-outline.md). The reference
approval uses the cumulative scope described in the same document. Keep
both files and the proposal inputs in private storage.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.structure_bundle \
  "$USFM_ARCHIVE" .webc/structure-bundle \
  --reference "$GENESIS_REF" "$JOHN_REF" "$PSALMS_REF" "$DANIEL_REF" \
  --alternative "$GENESIS_ALT" "$JOHN_ALT" "$PSALMS_ALT" \
  --review "$REVIEWS" --reference-approval "$REFERENCE_APPROVAL"
```

The output directory must be new. It holds the two outline datasets in JSON
and Markdown, the eight fingerprint JSON records, the SVG, the structure
manifest, the NOTICE and SHA256SUMS. The command checks the regenerated JSON
and SVG against the reviewed hashes. The SVG retains the prototype's
`Private · HOLD` label to preserve the exact reviewed bytes. That label
dates from the private prototype and does not state the artifact's present
status. v0.4.3 published this exact SVG under the scoped rights decision.
The [rights policy](rights.md) and [source registry](sources.toml) record
rights and publication status, and the [review notes](pilot-review.md)
explain the label. Reproduce the published bytes with the
[recovery guide](recovery.md). Run
`sha256sum -c SHA256SUMS` from the staged directory.
