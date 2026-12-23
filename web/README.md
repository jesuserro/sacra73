# Sacra73 study web

A static Astro study interface: a Spanish-first home with reference and phrase
search, a 73-book reader for two editions, a selector over three index views
(`/deep/` canonical Sacra73 index, `/deep/webc/` native WEBC outline,
`/deep/torres/` Torres Amat chapter catalogue with fichas) and a descriptive
text comparison (`/explore/`). Sacra73 is an independent Scripture study
project with a traditionalist Roman Catholic editorial perspective. It has no
official Church affiliation or endorsement.

This directory contains **code only**. No Scripture wording, edition corpus,
facsimile, note, private projection, generated page or third-party outline is
stored in Git. Every input is supplied at build time through an environment
variable and is checked against a SHA-256 pinned in [`profiles.json`](profiles.json).

Requirements: Node >=22.12 (validated on 24.22.3), npm, Python 3.13. Astro is
pinned to 7.4.13 by `package-lock.json`.

The v0.7.1 code consolidates navigation, native chapter labels and two-book
comparison. Private preview output remains operator-held. The public WEBC
site is planned for v0.7.2, subject to separate clearance.

## Build profiles

`S73_MODE` selects one of two profiles in `profiles.json`. They have disjoint
input hashes, so an input can never satisfy the other profile.

| Profile | `S73_MODE` | Inputs | Output |
| --- | --- | --- | --- |
| Public synthetic sample | `synthetic` | Invented fixtures written by `scripts/synthetic_fixtures.py` | 160 pages, every page marked |
| Private study build | `private` (default) | Operator-held pinned inputs (below) | 178 pages, or 190 with the optional extension |

A synthetic page always has `data-s73-mode="synthetic"` on `<html>`,
`<meta name="s73-build" content="synthetic">`, a `[MUESTRA SINTÉTICA]` title
prefix and a visible banner, and all its wording starts with `[SINTÉTICO]`.
A private page carries none of these synthetic markers. Every build writes
`/version.json` (see *Preview identity*); the optional identity adds only a
home-page marker and does not change the HTML page count.

## Public synthetic gate

Needs no private data and no corpus download. Fixtures are invented,
deterministic and written outside the repository.

```sh
export S73_SYNTHETIC_DIR=/path/outside/repo/synthetic   # any empty directory
python3 -I web/scripts/synthetic_fixtures.py "$S73_SYNTHETIC_DIR"
cd web
export ASTRO_TELEMETRY_DISABLED=1 S73_MODE=synthetic
export S73_PAYLOAD="$S73_SYNTHETIC_DIR/payload.json"
export S73_CANONICAL_OUTLINE="$S73_SYNTHETIC_DIR/canonical-outline.json"
export S73_WEBC_OUTLINE="$S73_SYNTHETIC_DIR/webc-outline.json"
export S73_WEBC_USFM="$S73_SYNTHETIC_DIR/webc-usfm.zip"
export S73_DEEP_INDEX="$S73_SYNTHETIC_DIR/deep-index.json"
export S73_DEEP_EDITORIAL="$S73_SYNTHETIC_DIR/deep-editorial.json"
npm ci --offline --ignore-scripts --no-audit --no-fund
npm run build -- --outDir "$S73_SYNTHETIC_DIR/site"
S73_TEST_SITE="$S73_SYNTHETIC_DIR/site" npm test
```

What this proves: the code builds every route (home, reader, three index
views, fichas, compatibility redirects, search assets, comparison) from inputs
of the same schema; every local link and fragment resolves; reader units,
search assets, canonical and native trees, ficha layers, printed and editorial
parts and coverage tiers match their inputs exactly; and every page is marked
synthetic. It does not prove anything about private wording, counts or
editorial content. `tests/test_web_public_gate.py` (part of `make unit`)
additionally checks, without Node, that the fixtures are deterministic and
match their pins, that all fixture wording is marked, that the private pins
are unchanged and that `web/` contains only the reviewed files and no private
paths.

For the synthetic browser regression, serve the synthetic site on loopback and
set `S73_PLAYWRIGHT` and `S73_TEST_URL` as in the browser checks below. Build the
recursive fixture and run the consolidation checks:

```sh
npm exec --offline -- astro build --root test/recursive-fixture --outDir "$S73_SYNTHETIC_DIR/fixture-site"
S73_FIXTURE_SITE="$S73_SYNTHETIC_DIR/fixture-site" node test/consolidation-browser.mjs
```

## Preview identity

Opt-in only. Supply **both** values explicitly at build time; nothing is read
from Git, the clock or paths, so the default build stays reproducible.

| Variable | Format |
| --- | --- |
| `S73_PREVIEW_COMMIT` | Full 40-character lowercase hex commit |
| `S73_PREVIEW_BUILD_ID` | 1–64 of `[A-Za-z0-9._-]`, starting alphanumeric (may carry a UTC timestamp, e.g. `20261220T101500Z-1`) |

Setting only one, or a malformed value, fails the build. `src/preview.ts` is
the single parser; `node test/preview.mjs` tests it offline.

- With neither: `/version.json` is
  `{"schema":"s73-preview-identity/1","preview":null}` and no page has a marker.
- With both: `/version.json` carries `{"commit","build_id"}` and the home page
  (only) has `<meta name="s73-preview" content="<commit> <build_id>">`. No
  visible UI changes.

`npm test` checks both against the same variables (or their absence).

### Private loopback verification (fail closed)

Serve the built site on `127.0.0.1` only, then compare against the expected
commit **and** build ID (two builds of one commit differ only by build ID):

```sh
python3 - "$PORT" "$EXPECTED_COMMIT" "$EXPECTED_BUILD_ID" <<'PY'
import json, re, sys, urllib.request
port, commit, build = sys.argv[1:]
get = lambda p: urllib.request.urlopen(f"http://127.0.0.1:{port}{p}", timeout=5).read().decode()
served = json.loads(get("/version.json"))["preview"] or {}
marker = re.findall(r'<meta name="s73-preview" content="([^"]*)"', get("/"))
ok = served == {"commit": commit, "build_id": build} and marker == [f"{commit} {build}"]
print("FRESH" if ok else "HOLD"); sys.exit(0 if ok else 1)
PY
```

Anything other than `FRESH` (missing or unmarked `/version.json`, wrong commit,
wrong build ID, missing home marker, or a home marker that disagrees with
`/version.json` because files are mixed) is **HOLD**: do not claim a fresh
preview link.

## Private reproduction

The operator already holds every input. Paths are given by variables only.

| Variable | Input | SHA-256 |
| --- | --- | --- |
| `S73_PAYLOAD` | Phase-4 dual reader payload (Torres Amat 1883–1884, Emendatio 1.0.0; WEBC 2026-12-07) | `ccbd2900…d0bc397b` |
| `S73_CANONICAL_OUTLINE` | Published v0.6.19 `reference-outline.json` | `94bd7d1b…4202615b` |
| `S73_WEBC_OUTLINE` | Approved v0.4.0 native WEBC `outline.json` | `a65b3859…f7bebdd3` |
| `S73_WEBC_USFM` | Pinned WEBC USFM archive | `69d34bc4…1b7c019b` |
| `S73_DEEP_INDEX` | Private P2 deep-index projection (`scripts/project_deep.py`) | `cc9dc84e…26254a48` |
| `S73_DEEP_EDITORIAL` | Private Juan 1 editorial sidecar (`scripts/project_editorial.py`) | `698cfe87…16206a46` |
| `S73_DEEP_EXTENSION` | Optional cumulative Juan 2–4 / Cantar 2, 3, 7 batch | `80c7a270…5b03b621` |

Full digests are in `profiles.json`. Regenerate the two projections when needed,
always to paths outside the repository (both helpers refuse paths inside it):

```sh
umask 077
python3 web/scripts/project_deep.py "$S73_P2_WORKTREE" "$S73_P2_COVERAGE" "$S73_DEEP_INDEX"
python3 web/scripts/project_editorial.py "$S73_PILOT_CLONE" "$S73_DEEP_EDITORIAL"
```

`S73_P2_WORKTREE` is a clone containing P2 commit `cb5fa557…` and
`S73_P2_COVERAGE` its verified `coverage-catalog.json`. `S73_PILOT_CLONE` is a
clone containing the validated private preview commit `e4455fd6…`; the helper
reads two committed blobs (checksum-pinned) and writes the Juan 1 range titles
and notes, which follow the printed chapter argument and therefore stay
private. Then, with all variables exported and `S73_MODE` unset or `private`:

```sh
cd web
export ASTRO_TELEMETRY_DISABLED=1
npm ci --offline --ignore-scripts --no-audit --no-fund
npm run build -- --outDir "$S73_PRIVATE_OUT/site"
S73_TEST_SITE="$S73_PRIVATE_OUT/site" npm test
```

`S73_PRIVATE_OUT` is a private directory outside Git. With the extension the
site has 198 files (190 HTML pages); omit `S73_DEEP_EXTENSION` for the
13-ficha build (178 pages). The verifier checks all pages, local links,
verbatim units, search assets, the 3,401 canonical nodes, 151 native entries,
1,334 chapter rows, coverage tiers and fichas against the pinned inputs, and
compares one approved WEBC heading by hash. Keep the output private and serve
it only on loopback, for example
`python3 -m http.server "$PORT" --bind 127.0.0.1 --directory "$S73_PRIVATE_OUT/site"`.

## Browser checks (private site)

Use an existing Playwright installation (not a project dependency) and a
loopback server for the private site. Phrase queries are derived at run time
from the served search assets, so no edition wording is stored in the tests.

```sh
export S73_PLAYWRIGHT=/path/to/playwright/index.mjs S73_TEST_URL=http://127.0.0.1:$PORT
node test/browser.mjs
node test/index-selector-browser.mjs
node test/juan-one-browser.mjs
node test/juan-extension-browser.mjs      # with the extension
node test/cantar-extension-browser.mjs    # with the extension
npm exec --offline -- astro build --root test/recursive-fixture --outDir "$S73_PRIVATE_OUT/fixture-site"
S73_FIXTURE_SITE="$S73_PRIVATE_OUT/fixture-site" node test/deep-browser.mjs
```

## Limits

- The synthetic profile exercises code paths, not content. Private counts,
  wording and editorial decisions are verified only by the private build.
- Web distribution of either edition, combined-edition distribution and any
  generated page remain outside this release and need separate clearance; see
  the [rights policy](../docs/rights.md).
- Canonical database activation is out of scope.
