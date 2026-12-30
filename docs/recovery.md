# Recovery and reproducibility

Several inputs that produced the published structure datasets, and the
canonical database backups, live outside Git. This guide lists what to keep,
how to verify it and how to rebuild from it. It adds no backup tool. It
writes to no remote destination.

## Private inventory

Everything here stays in mode-0700 directories under the operator's home,
with 0600 files (the pinned archives are 0400). Create files with
`umask 077`. Keep them out of Git, worktrees, release assets, issues and PRs.

| Item | Typical location | Verification |
| --- | --- | --- |
| Pinned USFM archive (WEBC witness) | `~/.local/share/sacra73/webc/<sha256>.zip` | File name equals its SHA-256, which [WEBC](webc.md) and [sources.toml](sources.toml) pin. |
| Pinned USFX archive | same directory | Same rule. |
| Seven revision-1 proposals, previews and metrics | `~/.local/share/sacra73/director/<phase>-candidates/` | `sha256sum -c SHA256SUMS.local`. Each proposal's content digest is also pinned in [sources.toml](sources.toml). |
| Review records and the reference export approval | Director's final-gate directory (`reviews.json`, `reference-approval.json`) | The private inventory below. A review binds to a proposal digest. |
| Fingerprint method, result records and SVG | Director's artifact directory | Regenerable with `structure_bundle`, and checked against the reviewed hashes. |
| Canonical database dumps | `~/.local/state/sacra73/backups/` | `sha256sum -c SHA256SUMS` and `pg_restore --list`. |

For example, the dump taken before canonical activation of v0.4.3 is
`sacra73-pre-v0.4.3-20261212T184922Z.dump` with SHA-256
`ce4a1da8298aef5a3fe252e590ac633ee595b8dd9f6f623a60adbfc7d5155327`.
`sacra73-post-v0.4.3-20261212T191204Z.dump` was taken after it.

Keep one combined inventory of the inputs beside them. It holds checksums
only and duplicates no data. Rewrite it after any intended change. Record
dump checksums in a `SHA256SUMS` file in the backup directory, because a dump
has no checksum file unless the operator wrote one.

```sh
umask 077
cd ~/.local/share/sacra73
find director webc -type f ! -name inventory.sha256 -print0 | sort -z |
  xargs -0 sha256sum > director/inventory.sha256
sha256sum -c director/inventory.sha256
(cd ~/.local/state/sacra73/backups && sha256sum -- *.dump > SHA256SUMS &&
  sha256sum -c SHA256SUMS)
```

The inventory paths are relative, so run each check from its own directory.
Treat a changed checksum as a recovery event and compare with the pins above.

## Restore the inputs

1. Put the archives back into `~/.local/share/sacra73/webc/` and make them
   read-only. Confirm that each file's SHA-256 equals its file name.
2. Restore the proposal, review and approval files from the private copy.
   Check them with the inventory. Never regenerate a review or approval record
   to make a check pass, because they are authorization evidence.
3. Restore the database into an empty isolated Compose project as described in
   [PostgreSQL operations](postgresql.md). Enable PostGIS as admin when the
   dump includes those extensions. Check the Liquibase history, row counts
   and role ACLs before any cutover. Keep the previous
   `sacra73-canonical-pg19` volume until the Director accepts the new
   `sacra73-canonical-pg19-postgis` cluster.

## Off-device copy

No off-device copy exists yet. NAS writes remain deferred and need separate
operator activation. When enabled, copy only the files in the inventory,
verify the destination checksums against it, keep restrictive permissions
and store no credentials in the repository. A copy that is not restored and
verified once does not count as a backup.

## Reproduce the v0.4.3 structure bundle

The existing `structure_bundle` command regenerates the published bytes from
the private inputs. Stage into a new directory and compare each file with
the release. The rights record and the reviewed hashes embedded in the
command mean any difference aborts staging.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.structure_bundle \
  "$USFM_ARCHIVE" "$STAGE/bundle" \
  --reference "$GENESIS_REF" "$JOHN_REF" "$PSALMS_REF" "$DANIEL_REF" \
  --alternative "$GENESIS_ALT" "$JOHN_ALT" "$PSALMS_ALT" \
  --review "$REVIEWS" --reference-approval "$REFERENCE_APPROVAL"
(cd "$STAGE/bundle" && sha256sum -c SHA256SUMS)
```

`SHA256SUMS` lists 15 files, including `structure-manifest.json`. The staged
directory holds those 15 and `SHA256SUMS` itself. Compare all 16 with the
digests GitHub records for the v0.4.3 assets. The 17th asset, the technical
manifest `v0.4.3.json`, is `releases/v0.4.3.json`.

```sh
tmp=$(mktemp -d)
gh release view v0.4.3 --json assets \
  --jq '.assets[] | "\(.digest | sub("sha256:"; ""))  \(.name)"' |
  sort -k2 > "$tmp/release"
(cd "$STAGE/bundle" && sha256sum -- * | sort -k2) > "$tmp/staged"
grep -v '  v0.4.3.json$' "$tmp/release" | diff - "$tmp/staged"
grep '  v0.4.3.json$' "$tmp/release" | cut -d' ' -f1 |
  diff - <(sha256sum releases/v0.4.3.json | cut -d' ' -f1)
```

An empty diff shows byte equality. The comparison downloads and publishes
nothing. Never replace or re-upload an existing release asset.

## Batch loading and replay

`reference_outline.load` and `alternative_outline.load` each run in their own
transaction and may be called repeatedly inside one outer transaction. A
failure anywhere rolls back every earlier proposal in the batch. An exact
replay verifies the stored records and inserts nothing. See
"Loading several proposals" in the [reference outline guide](reference-outline.md).
To rehearse the seven approved proposals, restore a dump into an isolated
project, run them in one transaction, repeat the run, then dump and restore
again before comparing counts and ACLs.

## Prepare the private v0.4.5 editorial bundle

Use the approved Genesis revision 1 and the six Director-reviewed revision 2
proposals. Supply a JSON object keyed by outline ID with exact editorial
review records for all seven proposals. The Genesis record is the original
v0.4.3 acceptance. The other six bind the reviewed digests to the Director's
2026-12-13 editorial decision. Use the private inputs and a new directory
under the ignored `.webc/` path.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.editorial_bundle \
  "$USFM_ARCHIVE" .webc/v045-release/bundle \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$EDITORIAL_REVIEWS"
(cd .webc/v045-release/bundle && sha256sum -c SHA256SUMS)
```

The manifest marks the bundle as a private candidate and lists payload hashes.
The checksum file also covers the manifest. The two hashes named in the
[technical manifest](../releases/v0.4.5.json) identify this packet.
Only projected outline fields, measurements, review identities and
attribution enter the bundle. Proposed terms appear in the notice.

For an exact rights check after the Director issues a trusted scope record,
rerun the same command with `--verify-scope "$DIRECTOR_SCOPE"`. Verification
regenerates the files in memory, compares the trusted scope, and compares
the existing bundle byte for byte. It leaves the bundle in place. The
record must specify `status: "approved-scoped"`, `use: "public-distribution"`,
`approved_by: "Sacra73 Director"`, and the new S73 decision ID. It must copy
the exact witness tuple, ordered revisions with reviewer identities and
dates, fingerprint method digest, format and field allowlists, rights terms,
and the SHA-256 map of every file including the manifest and `SHA256SUMS`.
The allowlists and terms are defined in the
[editorial bundle command](../src/sacra73/editorial_bundle.py). The verified
record is a local authority input. Publication is a separate Director action.

## Reproduce the v0.4.6 expansion bundle

Use the exact seven prior proposals and two independently reviewed new
reference proposals, with the original v0.4.5 approval record. The two new
reviews are keyed by outline ID. This private build preserves the alternative
outline payloads byte for byte.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.expansion_bundle \
  "$USFM_ARCHIVE" .webc/v046-release/bundle \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" "$EXODUS_REF" "$MATTHEW_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$EXPANSION_REVIEWS" --prior-scope releases/v0.4.5-structure-approval.json
```

Repeat with `--verify-scope releases/v0.4.6-structure-approval.json` to verify
all exact generated bytes before distribution. The v0.4.3 and v0.4.5
reproduction commands remain unchanged.

## Prepare the private v0.4.7 cumulative bundle

After independent acceptance of all five new revision-1 references, provide
their exact review records in one JSON object keyed by outline ID. Use the
six v0.4.6 reference inputs and the three original v0.4.6 alternatives,
with the exact v0.4.6 scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_bundle \
  "$USFM_ARCHIVE" .webc/v047-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_REVIEWS" --prior-scope releases/v0.4.6-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.4.0.
The alternatives retain version 0.2.0 and the exact v0.4.6 payload bytes.
With a separate trusted v0.4.7 rights record, repeat the command with
`--verify-scope "$DIRECTOR_SCOPE"` to verify the approved scope and the
exact staged bytes.

## Prepare the private v0.5.2 cumulative bundle

After independent acceptance of the Joshua, Judges and Ruth revision-1
references, provide their exact review records in one JSON object keyed by
outline ID. Use the 11 v0.4.7 reference inputs and the three original
alternatives with the exact v0.4.7 scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_iii_bundle \
  "$USFM_ARCHIVE" .webc/v052-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_III_REVIEWS" --prior-scope releases/v0.4.7-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.5.0.
The alternatives keep version 0.2.0 and the exact v0.4.7 payload bytes.
With a separate trusted v0.5.2 rights record, repeat the command with
`--verify-scope "$DIRECTOR_SCOPE"`. The v0.4.7 command above still
reproduces its published bundle byte for byte.

## Prepare the private v0.5.4 cumulative bundle

After independent acceptance of the 1 Samuel, 2 Samuel, 1 Kings and 2 Kings
revision-1 references, provide their exact review records in one JSON object
keyed by outline ID. Use the 14 v0.5.2 reference inputs and the three
original alternatives with the exact v0.5.2 scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_iv_bundle \
  "$USFM_ARCHIVE" .webc/v054-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_IV_REVIEWS" --prior-scope releases/v0.5.2-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.6.0.
The alternatives keep version 0.2.0 and the exact v0.5.2 payload bytes.
With a separate trusted v0.5.4 rights record, repeat the command with
`--verify-scope "$DIRECTOR_SCOPE"`. The v0.4.7 and v0.5.2 commands above
still reproduce their published bundles byte for byte.

## Prepare the private v0.6.0 cumulative bundle

After independent acceptance of the 1 Chronicles, 2 Chronicles, Ezra and
Nehemiah revision-1 references, provide their exact review records in one
JSON object keyed by outline ID. Use the 18 v0.5.4 reference inputs and the
three original alternatives with the exact v0.5.4 scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.0 "$USFM_ARCHIVE" .webc/v060-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_V_REVIEWS" --prior-scope releases/v0.5.4-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.7.0.
The alternatives keep version 0.2.0 and the exact v0.5.4 payload bytes.
`growth_v_bundle` is one table-driven builder for the v0.6.x growth
releases. `--version` selects the release and defaults to the latest entry,
and the number of `--reference` paths follows from that release's
cumulative outline order.
With a separate trusted v0.6.0 rights record, repeat the command with
`--verify-scope "$DIRECTOR_SCOPE"`. The v0.4.7, v0.5.2 and v0.5.4 commands
above still reproduce their published bundles byte for byte.

## Prepare the private v0.6.1 cumulative bundle

After independent acceptance of the Tobit, Judith and Esther revision-1
references, provide their exact review records in one JSON object keyed by
outline ID. Use the 22 v0.6.0 reference inputs and the three original
alternatives with the exact v0.6.0 scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.1 "$USFM_ARCHIVE" .webc/v061-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_VI_REVIEWS" --prior-scope releases/v0.6.0-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.8.0.
The alternatives keep version 0.2.0 and the exact v0.6.0 payload bytes.
With a separate trusted v0.6.1 rights record, repeat the command with
`--verify-scope "$DIRECTOR_SCOPE"`. The v0.4.7, v0.5.2, v0.5.4 and v0.6.0
commands above still reproduce their published bundles byte for byte.

## Prepare the private v0.6.2 cumulative bundle

After independent acceptance of the 1 and 2 Maccabees revision-1
references, provide their exact review records in one JSON object keyed by
outline ID. Use the 25 v0.6.1 reference inputs and the three original
alternatives with the exact v0.6.1 scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.2 "$USFM_ARCHIVE" .webc/v062-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_VII_REVIEWS" --prior-scope releases/v0.6.1-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.9.0.
The alternatives keep version 0.2.0 and the exact v0.6.1 payload bytes.
With a separate trusted v0.6.2 rights record, repeat the command with
`--verify-scope "$DIRECTOR_SCOPE"`. The v0.4.7, v0.5.2, v0.5.4, v0.6.0 and
v0.6.1 commands above still reproduce their published bundles byte for
byte.

## Prepare the private v0.6.3 cumulative bundle

After independent acceptance of the Job, Proverbs, Ecclesiastes and Song of
Songs revision-1 references, provide their exact review records in one JSON
object keyed by outline ID. Use the 27 v0.6.2 reference inputs and the
three original alternatives with the exact v0.6.2 scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.3 "$USFM_ARCHIVE" .webc/v063-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_VIII_REVIEWS" --prior-scope releases/v0.6.2-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.10.0.
The alternatives keep version 0.2.0 and the exact v0.6.2 payload bytes.
With a separate trusted v0.6.3 rights record, repeat the command with
`--verify-scope "$DIRECTOR_SCOPE"`. The v0.4.7, v0.5.2, v0.5.4, v0.6.0,
v0.6.1 and v0.6.2 commands above still reproduce their published bundles
byte for byte.

## Prepare the private v0.6.4 cumulative bundle

After independent acceptance of the Wisdom and Sirach revision-1 references,
provide their exact review records in one JSON object keyed by outline ID.
Use the 31 v0.6.3 reference inputs and the three original alternatives with
the exact v0.6.3 scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.4 "$USFM_ARCHIVE" .webc/v064-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  "$WISDOM_REF" "$SIRACH_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_IX_REVIEWS" --prior-scope releases/v0.6.3-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.11.0.
The alternatives keep version 0.2.0 and the exact v0.6.3 payload bytes.
With a separate trusted v0.6.4 rights record, repeat the command with
`--verify-scope "$DIRECTOR_SCOPE"`. The v0.4.7 through v0.6.3 commands above
still reproduce their published bundles byte for byte.

After approval, the exact scope record is
`releases/v0.6.4-structure-approval.json` (SHA-256
`7248aafe205785b0e42ffea5d1390ebaa777b8d247dd21be4b71da4592bfff09`). The
Director build manifest for this release pins SHA-256
`dcdb3a333abc386259835c0684ce514c7b4767eb22e7d927cb41428ff5734d01` for
`structure-manifest.json` and `7dd914e91232eee61b64d9c064c3964ba40a97028401c69859225ac2f9fc7317`
for `SHA256SUMS` (47 files).

## v0.6.7 Reference Outline Growth X (Isaiah)

After independent acceptance of the Isaiah revision-1 reference, provide its
exact review record in one JSON object keyed by outline ID together with the
33 v0.6.4 reference inputs and the three original alternatives on the exact
v0.6.4 structure scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.7 "$USFM_ARCHIVE" .webc/v067-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  "$WISDOM_REF" "$SIRACH_REF" "$ISAIAH_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_X_REVIEWS" --prior-scope releases/v0.6.4-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.12.0.
The alternatives keep version 0.2.0 and the exact v0.6.4 alternative
payload bytes. With a separate trusted v0.6.7 rights record, repeat the
command with `--verify-scope "$DIRECTOR_SCOPE"`. The v0.4.7 through v0.6.4
commands above still reproduce their published bundles byte for byte.

After approval, the exact scope record is
`releases/v0.6.7-structure-approval.json` (SHA-256
`974b4c08d9b1c7357a77904bd042534e11954e3f63ef1ddb9faa73f6774c6678`). The
Director build manifest for this release pins SHA-256
`bac45a9ea5d155ab26453ebf7499e6a8f81ac63414d9bf6fbb21b22508e2484a` for
`structure-manifest.json` and `03e4700bf322d3f357f44ec06f82bc024aa502ded69528040080d2de384c6b6d`
for `SHA256SUMS` (48 files). GitHub release artifacts and canonical activation
follow separate rehearsal and publication gates.

## v0.6.8 Reference Outline Growth XI (Jeremiah, Lamentations and Baruch)

Provide the three private revision-1 reference inputs together with the
34 v0.6.7 reference inputs and the three original alternatives on the exact
v0.6.7 structure scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.8 "$USFM_ARCHIVE" .webc/v068-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  "$WISDOM_REF" "$SIRACH_REF" "$ISAIAH_REF" \
  "$JEREMIAH_REF" "$LAMENTATIONS_REF" "$BARUCH_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_XI_REVIEWS" --prior-scope releases/v0.6.7-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.13.0.
The alternatives keep version 0.2.0 and the exact v0.6.7 alternative
payload bytes. Scoped distribution is recorded in
`releases/v0.6.8.json` and
[../releases/v0.6.8-structure-approval.json](../releases/v0.6.8-structure-approval.json)
under
[S73-20261219-GROWTH-13](../releases/v0.6.8-structure-approval.json).
Director build
manifest for this release pins SHA-256
`74c4eaf795c5216e9b4eddb2cbfbc359c4c8f93fa166d15ffe676f02918871aa` for
`structure-manifest.json` and
`f21ba5dbc04bc220519758a43580db27b31a94c0ff3e881f6d3c852e33ca3a69` for
`SHA256SUMS` (51 files). GitHub release artifacts and canonical activation
follow separate rehearsal and publication gates. The v0.6.7 Director build
under `director-v06/v067-review/build2` must still reproduce byte for byte
with the published reviews and prior scope.

## v0.6.9 Reference Outline Growth XII (Ezekiel)

Provide the revision-1 Ezekiel reference input together with the 37 v0.6.8
reference inputs and the three original alternatives on the exact v0.6.8
structure scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.9 "$USFM_ARCHIVE" .webc/v069-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  "$WISDOM_REF" "$SIRACH_REF" "$ISAIAH_REF" \
  "$JEREMIAH_REF" "$LAMENTATIONS_REF" "$BARUCH_REF" "$EZEKIEL_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_XII_REVIEWS" --prior-scope releases/v0.6.8-structure-approval.json
```

The reference, fingerprint and observatory datasets use version 0.14.0. The
alternatives keep version 0.2.0 and the exact v0.6.8 alternative payload
bytes. Scoped distribution is recorded in `releases/v0.6.9.json` and
[../releases/v0.6.9-structure-approval.json](../releases/v0.6.9-structure-approval.json)
under
[S73-20261219-GROWTH-14](../releases/v0.6.9-structure-approval.json).
Director build manifest for this release pins SHA-256
`08e03e6181135c0f0416725a9a641dc9a23bc325f1088b0f40355c85c5567c67` for
`structure-manifest.json` and
`f586324010b5638bbadcaf01ca23fd27a2a5a83e4dc2cd560ab05b1e0c6bd141` for
`SHA256SUMS` (52 files). GitHub release artifacts and canonical activation
follow separate rehearsal and publication gates. The v0.6.8 Director build
under `director-v06/v068-review/build2` (51 files) must still reproduce byte
for byte with the published reviews and prior scope.

## v0.6.10 Reference Outline Growth XIII (Hosea through Micah)

After approval, the cumulative 44-reference and three-alternative bundle is
scoped in [../releases/v0.6.10-structure-approval.json](../releases/v0.6.10-structure-approval.json).
The technical manifest [../releases/v0.6.10.json](../releases/v0.6.10.json)
maps prefixed release asset names to bundle SHA-256 values. Reference,
fingerprint and observatory datasets use version 0.15.0. Alternatives keep
version 0.2.0 and the exact v0.6.9 alternative payload bytes. Expected manifest
`efa6978bd7ae0466bed8ae55255dff8643bdf03cbb7044ca2e219c2ae6536432` and
checksums `f9f86898cfc57e1832282cbb54a03c525ba7ecf6a61177d9aa7891a3cc56d3c3`
(58 files). Payloads are distributed on the GitHub v0.6.10 release, not under the
`releases/` source tree. GitHub release artifacts and canonical activation
follow separate rehearsal and publication gates. The Director build under
`director-v06/v0610-review/build2` (58 files) must reproduce byte for byte with
the published reviews and prior scope.

## v0.6.17 Reference Outline Growth XX (Revelation)

Provide the revision-1 Revelation reference input together with the 72 v0.6.16
reference inputs and the three original alternatives on the exact v0.6.16
structure scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.17 "$USFM_ARCHIVE" .webc/v0617-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  "$WISDOM_REF" "$SIRACH_REF" "$ISAIAH_REF" \
  "$JEREMIAH_REF" "$LAMENTATIONS_REF" "$BARUCH_REF" "$EZEKIEL_REF" \
  "$HOSEA_REF" "$JOEL_REF" "$AMOS_REF" "$OBADIAH_REF" "$JONAH_REF" "$MICAH_REF" \
  "$NAHUM_REF" "$HABAKKUK_REF" "$ZEPHANIAH_REF" "$HAGGAI_REF" "$ZECHARIAH_REF" \
  "$MALACHI_REF" "$ACTS_REF" "$ROMANS_REF" \
  "$CORINTHIANS1_REF" "$CORINTHIANS2_REF" "$GALATIANS_REF" "$EPHESIANS_REF" \
  "$PHILIPPIANS_REF" "$COLOSSIANS_REF" "$THESSALONIANS1_REF" "$THESSALONIANS2_REF" \
  "$TIMOTHY1_REF" "$TIMOTHY2_REF" "$TITUS_REF" "$PHILEMON_REF" "$HEBREWS_REF" \
  "$JAMES_REF" "$PETER1_REF" "$PETER2_REF" "$JOHN1_REF" "$JOHN2_REF" "$JOHN3_REF" \
  "$JUDE_REF" "$REVELATION_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_XX_REVIEWS" --prior-scope releases/v0.6.16-structure-approval.json
```

After approval, the cumulative 73-reference and three-alternative bundle is
scoped in [../releases/v0.6.17-structure-approval.json](../releases/v0.6.17-structure-approval.json).
The technical manifest [../releases/v0.6.17.json](../releases/v0.6.17.json)
maps prefixed release asset names to bundle SHA-256 values. Reference,
fingerprint and observatory datasets use version 0.22.0. Alternatives keep
version 0.2.0 and the exact v0.6.16 alternative payload bytes. Expected manifest
`e2531d61376cebc6eebeb49c67b3eafe5c88be7845fd05fe7004eea1cf2749ac` and checksums
`ac9c8b05ffdfd941ac669ef918dbbe7b0260baa73de85a8769338374a932f4bc`
(87 files). Payloads are distributed on the GitHub v0.6.17 release, not under the
`releases/` source tree. GitHub release artifacts and canonical activation
follow separate rehearsal and publication gates. The Director build under
`director-v06/v0617-review/build1` and `build2` (87 files each) must reproduce
byte for byte with the published reviews and prior scope.

## v0.6.16 Reference Outline Growth XIX (James, 1–2 Peter, 1–3 John and Jude)

Provide the revision-1 James, 1–2 Peter, 1–3 John and Jude reference inputs
together with the 65 v0.6.15 reference inputs and the three original
alternatives on the exact v0.6.15 structure scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.16 "$USFM_ARCHIVE" .webc/v0616-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  "$WISDOM_REF" "$SIRACH_REF" "$ISAIAH_REF" \
  "$JEREMIAH_REF" "$LAMENTATIONS_REF" "$BARUCH_REF" "$EZEKIEL_REF" \
  "$HOSEA_REF" "$JOEL_REF" "$AMOS_REF" "$OBADIAH_REF" "$JONAH_REF" "$MICAH_REF" \
  "$NAHUM_REF" "$HABAKKUK_REF" "$ZEPHANIAH_REF" "$HAGGAI_REF" "$ZECHARIAH_REF" \
  "$MALACHI_REF" "$ACTS_REF" "$ROMANS_REF" \
  "$CORINTHIANS1_REF" "$CORINTHIANS2_REF" "$GALATIANS_REF" "$EPHESIANS_REF" \
  "$PHILIPPIANS_REF" "$COLOSSIANS_REF" "$THESSALONIANS1_REF" "$THESSALONIANS2_REF" \
  "$TIMOTHY1_REF" "$TIMOTHY2_REF" "$TITUS_REF" "$PHILEMON_REF" "$HEBREWS_REF" \
  "$JAMES_REF" "$PETER1_REF" "$PETER2_REF" "$JOHN1_REF" "$JOHN2_REF" "$JOHN3_REF" \
  "$JUDE_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_XIX_REVIEWS" --prior-scope releases/v0.6.15-structure-approval.json
```

After approval, the cumulative 72-reference and three-alternative bundle is
scoped in [../releases/v0.6.16-structure-approval.json](../releases/v0.6.16-structure-approval.json).
The technical manifest [../releases/v0.6.16.json](../releases/v0.6.16.json)
maps prefixed release asset names to bundle SHA-256 values. Reference,
fingerprint and observatory datasets use version 0.21.0. Alternatives keep
version 0.2.0 and the exact v0.6.15 alternative payload bytes. Expected manifest
`a7d215578865e10a4ab1fedc66f8ef3fced72cd08a44cc133ae9411a9bcc3e80` and checksums
`a6d84735dc17dc386ba324707b4feff6de0861ed892741a38d092e215534aefd`
(86 files). Payloads are distributed on the GitHub v0.6.16 release, not under the
`releases/` source tree. GitHub release artifacts and canonical activation
follow separate rehearsal and publication gates. The Director build under
`director-v06/v0616-review/build1` and `build2` (86 files each) must reproduce
byte for byte with the published reviews and prior scope.

## v0.6.15 Reference Outline Growth XVIII (1–2 Timothy, Titus, Philemon and Hebrews)

Provide the revision-1 1–2 Timothy, Titus, Philemon and Hebrews reference
inputs together with the 60 v0.6.14 reference inputs and the three original
alternatives on the exact v0.6.14 structure scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.15 "$USFM_ARCHIVE" .webc/v0615-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  "$WISDOM_REF" "$SIRACH_REF" "$ISAIAH_REF" \
  "$JEREMIAH_REF" "$LAMENTATIONS_REF" "$BARUCH_REF" "$EZEKIEL_REF" \
  "$HOSEA_REF" "$JOEL_REF" "$AMOS_REF" "$OBADIAH_REF" "$JONAH_REF" "$MICAH_REF" \
  "$NAHUM_REF" "$HABAKKUK_REF" "$ZEPHANIAH_REF" "$HAGGAI_REF" "$ZECHARIAH_REF" \
  "$MALACHI_REF" "$ACTS_REF" "$ROMANS_REF" \
  "$CORINTHIANS1_REF" "$CORINTHIANS2_REF" "$GALATIANS_REF" "$EPHESIANS_REF" \
  "$PHILIPPIANS_REF" "$COLOSSIANS_REF" "$THESSALONIANS1_REF" "$THESSALONIANS2_REF" \
  "$TIMOTHY1_REF" "$TIMOTHY2_REF" "$TITUS_REF" "$PHILEMON_REF" "$HEBREWS_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_XVIII_REVIEWS" --prior-scope releases/v0.6.14-structure-approval.json
```

After approval, the cumulative 65-reference and three-alternative bundle is
scoped in [../releases/v0.6.15-structure-approval.json](../releases/v0.6.15-structure-approval.json).
The technical manifest [../releases/v0.6.15.json](../releases/v0.6.15.json)
maps prefixed release asset names to bundle SHA-256 values. Reference,
fingerprint and observatory datasets use version 0.20.0. Alternatives keep
version 0.2.0 and the exact v0.6.14 alternative payload bytes. Expected manifest
`249fc8a1774e4b5d573ea42579f9cc1be361c26274ab81c78255ba6f67b4cbea` and checksums
`86962eb8588a921632698716ba8d035ce1860e8feacab25d23b94c0b155d761c`
(79 files). Payloads are distributed on the GitHub v0.6.15 release, not under the
`releases/` source tree. GitHub release artifacts and canonical activation
follow separate rehearsal and publication gates. The Director build under
`director-v06/v0615-review/build1` and `build2` (79 files each) must reproduce
byte for byte with the published reviews and prior scope.

## v0.6.14 Reference Outline Growth XVII (Philippians, Colossians and 1–2 Thessalonians)

Provide the revision-1 Philippians, Colossians and 1–2 Thessalonians reference
inputs together with the 56 v0.6.13 reference inputs and the three original
alternatives on the exact v0.6.13 structure scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.14 "$USFM_ARCHIVE" .webc/v0614-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  "$WISDOM_REF" "$SIRACH_REF" "$ISAIAH_REF" \
  "$JEREMIAH_REF" "$LAMENTATIONS_REF" "$BARUCH_REF" "$EZEKIEL_REF" \
  "$HOSEA_REF" "$JOEL_REF" "$AMOS_REF" "$OBADIAH_REF" "$JONAH_REF" "$MICAH_REF" \
  "$NAHUM_REF" "$HABAKKUK_REF" "$ZEPHANIAH_REF" "$HAGGAI_REF" "$ZECHARIAH_REF" \
  "$MALACHI_REF" "$ACTS_REF" "$ROMANS_REF" \
  "$CORINTHIANS1_REF" "$CORINTHIANS2_REF" "$GALATIANS_REF" "$EPHESIANS_REF" \
  "$PHILIPPIANS_REF" "$COLOSSIANS_REF" "$THESSALONIANS1_REF" "$THESSALONIANS2_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_XVII_REVIEWS" --prior-scope releases/v0.6.13-structure-approval.json
```

After approval, the cumulative 60-reference and three-alternative bundle is
scoped in [../releases/v0.6.14-structure-approval.json](../releases/v0.6.14-structure-approval.json).
The technical manifest [../releases/v0.6.14.json](../releases/v0.6.14.json)
maps prefixed release asset names to bundle SHA-256 values. Reference,
fingerprint and observatory datasets use version 0.19.0. Alternatives keep
version 0.2.0 and the exact v0.6.13 alternative payload bytes. Expected manifest
`854ad3c02104f6ed1042a22f3017f8dff27630ee76a00d8b9d3177e336f0aab5` and checksums
`9e42d7eb8512574e285b0b6bad374d81cfb87a8e7cbe271d31815a694af807b1`
(74 files). Payloads are distributed on the GitHub v0.6.14 release, not under the
`releases/` source tree. GitHub release artifacts and canonical activation
follow separate rehearsal and publication gates. The Director build under
`director-v06/v0614-review/build1` and `build2` (74 files each) must reproduce
byte for byte with the published reviews and prior scope.

## v0.6.13 Reference Outline Growth XVI (1–2 Corinthians, Galatians and Ephesians)

Provide the revision-1 1 Corinthians, 2 Corinthians, Galatians and Ephesians
reference inputs together with the 52 v0.6.12 reference inputs and the three
original alternatives on the exact v0.6.12 structure scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.13 "$USFM_ARCHIVE" .webc/v0613-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  "$WISDOM_REF" "$SIRACH_REF" "$ISAIAH_REF" \
  "$JEREMIAH_REF" "$LAMENTATIONS_REF" "$BARUCH_REF" "$EZEKIEL_REF" \
  "$HOSEA_REF" "$JOEL_REF" "$AMOS_REF" "$OBADIAH_REF" "$JONAH_REF" "$MICAH_REF" \
  "$NAHUM_REF" "$HABAKKUK_REF" "$ZEPHANIAH_REF" "$HAGGAI_REF" "$ZECHARIAH_REF" \
  "$MALACHI_REF" "$ACTS_REF" "$ROMANS_REF" \
  "$CORINTHIANS1_REF" "$CORINTHIANS2_REF" "$GALATIANS_REF" "$EPHESIANS_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_XVI_REVIEWS" --prior-scope releases/v0.6.12-structure-approval.json
```

After approval, the cumulative 56-reference and three-alternative bundle is
scoped in [../releases/v0.6.13-structure-approval.json](../releases/v0.6.13-structure-approval.json).
The technical manifest [../releases/v0.6.13.json](../releases/v0.6.13.json)
maps prefixed release asset names to bundle SHA-256 values. Reference,
fingerprint and observatory datasets use version 0.18.0. Alternatives keep
version 0.2.0 and the exact v0.6.12 alternative payload bytes. Expected manifest
`715872e7b9ac33f7ca8ea67ff56fcb874efd43cc726bdea02b3cec77b13d85c2` and checksums
`5f6c13a41d94e1c1ab3fe18774025ddf6886e93724a2dd97b7597451fbfab271`
(70 files). Payloads are distributed on the GitHub v0.6.13 release, not under the
`releases/` source tree. GitHub release artifacts and canonical activation
follow separate rehearsal and publication gates. The Director build under
`director-v06/v0613-review/build2` (70 files) must reproduce byte for byte with
the published reviews and prior scope.

## v0.6.12 Reference Outline Growth XV (Acts and Romans)

Provide the revision-1 Acts and Romans reference inputs together with the 50
v0.6.11 reference inputs and the three original alternatives on the exact v0.6.11
structure scope record.

```sh
PYTHONPATH=src uv run --no-sync python -m sacra73.growth_v_bundle \
  --version v0.6.12 "$USFM_ARCHIVE" .webc/v0612-release \
  --reference "$GENESIS_REF" "$JOHN_REF_R2" "$PSALMS_REF_R2" "$DANIEL_REF_R2" \
  "$EXODUS_REF" "$MATTHEW_REF" "$LEVITICUS_REF" "$NUMBERS_REF" "$DEUTERONOMY_REF" \
  "$MARK_REF" "$LUKE_REF" "$JOSHUA_REF" "$JUDGES_REF" "$RUTH_REF" \
  "$SAMUEL1_REF" "$SAMUEL2_REF" "$KINGS1_REF" "$KINGS2_REF" \
  "$CHRONICLES1_REF" "$CHRONICLES2_REF" "$EZRA_REF" "$NEHEMIAH_REF" \
  "$TOBIT_REF" "$JUDITH_REF" "$ESTHER_REF" \
  "$MACCABEES1_REF" "$MACCABEES2_REF" \
  "$JOB_REF" "$PROVERBS_REF" "$ECCLESIASTES_REF" "$SONG_OF_SONGS_REF" \
  "$WISDOM_REF" "$SIRACH_REF" "$ISAIAH_REF" \
  "$JEREMIAH_REF" "$LAMENTATIONS_REF" "$BARUCH_REF" "$EZEKIEL_REF" \
  "$HOSEA_REF" "$JOEL_REF" "$AMOS_REF" "$OBADIAH_REF" "$JONAH_REF" "$MICAH_REF" \
  "$NAHUM_REF" "$HABAKKUK_REF" "$ZEPHANIAH_REF" "$HAGGAI_REF" "$ZECHARIAH_REF" \
  "$MALACHI_REF" "$ACTS_REF" "$ROMANS_REF" \
  --alternative "$GENESIS_ALT_R2" "$JOHN_ALT_R2" "$PSALMS_ALT_R2" \
  --review "$GROWTH_XV_REVIEWS" --prior-scope releases/v0.6.11-structure-approval.json
```

After approval, the cumulative 52-reference and three-alternative bundle is
scoped in [../releases/v0.6.12-structure-approval.json](../releases/v0.6.12-structure-approval.json).
The technical manifest [../releases/v0.6.12.json](../releases/v0.6.12.json)
maps prefixed release asset names to bundle SHA-256 values. Reference,
fingerprint and observatory datasets use version 0.17.0. Alternatives keep
version 0.2.0 and the exact v0.6.11 alternative payload bytes. Expected manifest
`fd8d319f374e02ecdfc23fc2b3773766766121c2ccf8a75a781ca35756be2126` and checksums
`7c38931365070b7d44e8aac98649c199c2921d08d44a958a485976c1ca973912`
(66 files). Payloads are distributed on the GitHub v0.6.12 release, not under the
`releases/` source tree. GitHub release artifacts and canonical activation
follow separate rehearsal and publication gates. The Director build under
`director-v06/v0612-review/build2` (66 files) must reproduce byte for byte with
the published reviews and prior scope.

## v0.6.11 Reference Outline Growth XIV (Nahum through Malachi)

After approval, the cumulative 50-reference and three-alternative bundle is
scoped in [../releases/v0.6.11-structure-approval.json](../releases/v0.6.11-structure-approval.json).
The technical manifest [../releases/v0.6.11.json](../releases/v0.6.11.json)
maps prefixed release asset names to bundle SHA-256 values. Reference,
fingerprint and observatory datasets use version 0.16.0. Alternatives keep
version 0.2.0 and the exact v0.6.10 alternative payload bytes. Expected manifest
`70e7af75f6c87dbbaf9abde39c987b03395661a012962bd5764bfc15361612f3` and checksums
`792c28ba3d678c068de9614af58bc574884f369b81fcff378836641f90caf14e` (64 files). Payloads are distributed on
the GitHub v0.6.11 release, not under the `releases/` source tree. GitHub release
artifacts and canonical activation follow separate rehearsal and publication
gates. The Director build under `director-v06/v0611-review/build2` (64 files)
must reproduce byte for byte with the published reviews and prior scope.

## v0.6.5 Biblical Connections III (Luke and John)

After approval, Luke and John revision 1 and the four-Gospel observatory are
scoped in `releases/v0.6.5-luke-connections-approval.json`,
`releases/v0.6.5-john-connections-approval.json` and
`releases/v0.6.5-observatory-approval.json`. The technical manifest
`releases/v0.6.5.json` maps prefixed release asset names to bundle SHA-256
values. Payloads are distributed on the GitHub v0.6.5 release, not under the
`releases/` source tree.

Regeneration uses the pinned `ACCEPTED` registry in
`sacra73.relational_observatory` plus the published Matthew and Mark connection
bytes. Display v1 (Matthew alone) and display v2 (Matthew and Mark) must still
match the v0.5.1 and v0.5.3 approved hashes recorded in `growth_bundles`.
Database activation and export follow the same rollback-first rehearsal policy
as prior connection waves; canonical apply remains Director-owned.
