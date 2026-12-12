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
   [PostgreSQL operations](postgresql.md). Check the
   Liquibase history, row counts and role ACLs before any cutover.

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
