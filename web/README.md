# Sacra73 study web

A static Astro study interface: a Spanish-first home with reference and phrase
search, a 73-book reader for two editions, a selector over index views
(`/deep/` canonical Sacra73 index; private and synthetic builds also expose
`/deep/webc/` native WEBC outline and `/deep/torres/` Torres Amat chapter
catalogue with fichas; the public build exposes `/deep/torres/` as the
historical New Testament native chapter index) and a descriptive
text comparison (`/explore/`). The public build adds a structural atlas (`/atlas/`). Sacra73 is an independent Scripture study
project with a traditionalist Roman Catholic editorial perspective. It has no
official Church affiliation or endorsement.

This directory contains **code only**. No Scripture wording, edition corpus,
facsimile, note, private projection, generated page or third-party outline is
stored in Git. Every input is supplied at build time through an environment
variable and is checked against a SHA-256 pinned in [`profiles.json`](profiles.json).

Requirements: Node >=22.12 (validated on 24.22.3), npm, Python 3.13. Astro is
pinned to 7.4.13 by `package-lock.json`.

The v0.7.1 code consolidates navigation, native chapter labels and two-book
comparison. Private preview output remains operator-held. The v0.7.2 public WEBC
site candidate has scoped web-format clearance and requires Director review.
v0.8.0 adds the CC0 Torres Amat edition to the public profile as the Spanish
default under S73-20261223-TORRES-01. Its publication also requires Director review.
v0.8.2 adds optional Umami statistics on the exact HTTPS production origin.
The build identity identifies the candidate bytes, while preview and localhost
origins cannot activate analytics. Consent is stored locally for 180 days, withdrawal is
available in the footer, and only generic section pageviews and three material
click slugs are sent. Test with `S73_TEST_SITE` pointing to the public build,
`S73_UMAMI_TRACKER` pointing to a locally saved public tracker script and
`S73_PLAYWRIGHT` pointing to the installed Playwright module:

```sh
node test/analytics-browser.mjs
```

In v0.10.3 the two additional section paths
are exactly `/atlas/huellas-lexicas/` and `/atlas/similitud-textual/`.

In v0.10.4 the canonical index `/deep/` replaces the `/read/` book catalogue as
the reader entry. Its 73 root book nodes each link to the whole book in
`/read/torres/{book}/` and `/read/webc/{book}/`, before the recursive
structure. `/read/` is a static meta-refresh alias to `/deep/` without scripts,
so it is not a counted section. The top navigation no longer has *Leer*.

In v0.10.5 the canonical index opens the requested book or node and its
ancestors. The WEBC reader returns to a unique native start or a unique full
chapter match, including structural units. Torres Amat, ambiguous matches
and links without JavaScript use the book anchor.

In v0.10.7 a compact card at the bottom of the viewport offers equal accept
and reject actions. The footer links to the public-only `/privacidad/` page.
Readers can change their choice there or in the footer. The privacy page
reads and saves the same local preference without loading Umami. Existing
choices keep their original expiry.

Since v0.11.0 the public build injects `/deep/torres/` from a public-only
module. Since v0.11.1 it shows the tracked sanitized Torres Amat index for the
complete edition (73 books, 1,334 chapters): printed rubrics, arguments, printed
parts, book paratexts, the two general Advertencias in their own section, and
same-edition reader links. The public selector lists only the canonical index
and this index. Private and synthetic profiles never load
`web/data/torres-native-index.json`. The page uses scoped single-column styles
and does not import the private deep-index grid. Attribution states that the
Public Domain Mark is not a licence or a guarantee.

All test browser network requests are intercepted.

v0.8.1 adds a public-only *Descargas* section below the home search. It links to
the exact published Torres Amat (v0.8.0), WEBC (v0.3.0) and canonical index
(v0.6.19) JSON assets and their manifest, notice, checksum and release pages.
Each download link carries a stable `data-s73-download` slug and no tracking.

v0.9.0 adds the public-only structural atlas `/atlas/`, linked once from the top
navigation. It shows the published structural observatory v1 reference metrics
(v0.6.17, audited in v0.6.18) over WEBC native positions for the 73 books in
canonical order, with per-book anchors and a closed *Ir a un libro* list. It has
no JavaScript. `src/atlas.ts` is the strict typed loader: it validates the
pinned CSV against the catalogue, WEBC counts and published totals and excludes
the three alternative rows. Values are displayed, never recalculated. Scope is
set by [S73-20261223-ATLAS-01](../releases/v0.9.0-atlas-web-approval.json). Its
offline loader test uses invented rows only:

```sh
node --experimental-strip-types test/atlas.mjs
```

## Build profiles

`S73_MODE` selects one of three profiles in `profiles.json`. Public and private input variables are mutually exclusive. The released
canonical reference digest is shared with the private profile.

| Profile | `S73_MODE` | Inputs | Output |
| --- | --- | --- | --- |
| Public site | `public` | Exact published WEBC JSON, manifest and reference JSON, the Torres Amat public corpus and manifest, the structural observatory v1 CSV, five connection arrays, the merged private character, event and place proposals (original rows unchanged) and the tracked Torres native index JSON | HTML pages (total pinned in `profiles.json`), including `/privacidad/`, `/deep/torres/`, the `/read/` compatibility page, one ficha per Atlas identity and `/atlas/grafo/` |
| Public synthetic sample | `synthetic` | Invented fixtures written by `scripts/synthetic_fixtures.py` | 160 pages, every page marked |
| Private study build | `private` (default) | Operator-held pinned inputs (below) | 178 pages, or 190 with the optional extension |

A synthetic page always has `data-s73-mode="synthetic"` on `<html>`,
`<meta name="s73-build" content="synthetic">`, a `[MUESTRA SINTÉTICA]` title
prefix and a visible banner, and all its wording starts with `[SINTÉTICO]`.
A private page carries none of these synthetic markers. A public page carries
`data-s73-mode="public"` and `s73-build=public`. Private and synthetic pages
retain `noindex, nofollow, noarchive`. Every build writes
`/version.json` (see *Preview identity*); the optional identity adds only a
home-page marker and does not change the HTML page count.

## Public offline build

Use a new empty directory outside Git for downloads and output. The six
released files are the only external build inputs. The tracked factual book
names are the exact published v0.1.1 revision. Download and verify before the
build (a previously verified copy works offline).

```sh
export S73_PUBLIC_DIR=/path/outside/repo/published-inputs
mkdir -p "$S73_PUBLIC_DIR"
curl --fail --location --output "$S73_PUBLIC_DIR/webc.json.gz" https://github.com/jesuserro/sacra73/releases/download/v0.3.0/webc.json.gz
curl --fail --location --output "$S73_PUBLIC_DIR/manifest.json" https://github.com/jesuserro/sacra73/releases/download/v0.3.0/manifest.json
curl --fail --location --output "$S73_PUBLIC_DIR/reference-outline.json" https://github.com/jesuserro/sacra73/releases/download/v0.6.19/reference-outline.json
curl --fail --location --output "$S73_PUBLIC_DIR/observatory-v1.csv" https://github.com/jesuserro/sacra73/releases/download/v0.6.17/observatory-v1.csv
(cd "$S73_PUBLIC_DIR" && sha256sum -c <<'SUMS'
6cf50e89acea4a906d62476877e90aede4fea828fcc57a2942f37ea4cedbcda6  webc.json.gz
03f2848fa9cbe7f1dc03d6457cafe97986752359e3be764caa8fd4b41f1e64f2  manifest.json
94bd7d1b6ef34fb23679d37b2b16df07859ef0b4dc8d964946d409b94202615b  reference-outline.json
9ef9c0b4d79c6ba30c7f7461a9482f39bb003126dc5c75b49a16a2d09151d04f  observatory-v1.csv
SUMS
)
```

The Torres Amat corpus is generated from the publisher file. Run this from the
repository root after `uv sync --locked`:

```sh
curl --fail --location --output "$S73_PUBLIC_DIR/es-torres-amat-1884.json" https://emendatio.reverdin.eu/scarica/es-torres-amat-1884.json
echo "b4ec5390bdb35378ca79c343876f22b81022942ee98bcca56e59bd9e74d8f78a  $S73_PUBLIC_DIR/es-torres-amat-1884.json" | sha256sum -c
PYTHONPATH=src uv run --no-sync python -m sacra73.torres_public "$S73_PUBLIC_DIR/es-torres-amat-1884.json" "$S73_PUBLIC_DIR/torres"
```

After publication, you can also download `torres-amat-public.json.gz`,
`torres-amat-public-manifest.json`, `NOTICE.txt` and `SHA256SUMS` from
`https://github.com/jesuserro/sacra73/releases/download/v0.8.0/`. Either way,
the files must match:

```sh
(cd "$S73_PUBLIC_DIR/torres" && sha256sum -c <<'SUMS'
9eee3175e3ceb54e4dd7d0dcfd66934f6b5ceefb49c76cbc71afd2625516adf1  torres-amat-public.json.gz
27b589f7f9268b00ae0ae0bf3d52dda0e22a9e70300f193677c47b297da73546  torres-amat-public-manifest.json
SUMS
)
```

Obtain the four published connection arrays from the releases and decisions listed in [the v0.9.2 approval](../releases/v0.9.2-atlas-web-approval.json). Keep them under the distinct local names below; their exact SHA-256 pins are in profiles.json.

In a clean shell without private/synthetic input variables, run the following
from the repository root with the locked npm packages already cached. The
build checks all pinned hashes again and rejects conflicting inputs.

```sh
cd web
export S73_MODE=public ASTRO_TELEMETRY_DISABLED=1
export S73_PUBLIC_WEBC="$S73_PUBLIC_DIR/webc.json.gz"
export S73_PUBLIC_MANIFEST="$S73_PUBLIC_DIR/manifest.json"
export S73_PUBLIC_REFERENCE="$S73_PUBLIC_DIR/reference-outline.json"
export S73_PUBLIC_TORRES="$S73_PUBLIC_DIR/torres/torres-amat-public.json.gz"
export S73_PUBLIC_TORRES_MANIFEST="$S73_PUBLIC_DIR/torres/torres-amat-public-manifest.json"
export S73_PUBLIC_OBSERVATORY="$S73_PUBLIC_DIR/observatory-v1.csv"
export S73_PUBLIC_CONNECTIONS_MAT="$S73_PUBLIC_DIR/matthew-connections.json"
export S73_PUBLIC_CONNECTIONS_MRK="$S73_PUBLIC_DIR/mark-connections.json"
export S73_PUBLIC_CONNECTIONS_LUK="$S73_PUBLIC_DIR/luke-connections.json"
export S73_PUBLIC_CONNECTIONS_JHN="$S73_PUBLIC_DIR/john-connections.json"
export S73_PUBLIC_PLACES="$S73_PUBLIC_DIR/places.json"
export S73_PUBLIC_EVENTS="$S73_PUBLIC_DIR/events.json"
export S73_PUBLIC_CHARACTERS="$S73_PUBLIC_DIR/characters.json"
export S73_PUBLIC_CONNECTIONS_ACT="$S73_PUBLIC_DIR/acts-connections.json"
export S73_PUBLIC_RELATIONS="$S73_PUBLIC_DIR/relations.json"
export S73_PUBLIC_GEOGRAPHY="$S73_PUBLIC_DIR/geography-projection.json"
export S73_PUBLIC_OPENBIBLE="$S73_PUBLIC_DIR/openbible-projection.json"
export S73_PUBLIC_POBLACIONES="$S73_PUBLIC_DIR/poblaciones-projection.json"
export S73_TEST_SITE=/path/outside/repo/public-site
npm ci --offline --ignore-scripts --no-audit --no-fund
npm run build -- --outDir "$S73_TEST_SITE"
python3 test/verify_public.py
node test/public-profile.mjs
```

Generate the private relations input using the [schema 8 procedure](../releases/v0.13.0.md). The public build checks its SHA-256 and matches native ranges, roles and directed citations against the approved inputs. Keep the file outside the site. v0.13.1 adds individual fichas under the three Atlas landings; see [the candidate notes](../releases/v0.13.1.md). v0.13.2 also reads the private geography projection produced by `sacra73.geography`; see [its notes](../releases/v0.13.2.md). v0.13.3 reads the private chronology projection produced by `sacra73.chronology` as `S73_PUBLIC_CHRONOLOGY`; see [its notes](../releases/v0.13.3.md). v0.14.0 adds `/atlas/grafo/` and a focused `#grafo` section on each ficha from the same relations projection; see [its notes](../releases/v0.14.0.md). v0.14.1 appends thirteen childhood identities and regenerates the private relations projection; see [its notes](../releases/v0.14.1.md). v0.14.2 appends fourteen early-ministry identities the same way; see [its notes](../releases/v0.14.2.md). v0.14.3 appends fourteen Galilee identities and draws each graph neighbor once; see [its notes](../releases/v0.14.3.md). v0.14.4 appends fourteen Bethany and Jericho identities the same way; see [its notes](../releases/v0.14.4.md). Run `node test/relations-browser.mjs` and `node test/graph-browser.mjs` with the same local server and Playwright variables as the public browser check.

For candidate identity, set both preview variables before the build and test.
Generate the output checksum manifest beside the site directory, so it covers
all deployed files without adding a route:

```sh
(cd "$S73_TEST_SITE" && find . -type f -print0 | sort -z | xargs -0 sha256sum) > "$S73_TEST_SITE.sha256"
```

The site has a home page, a privacy page, the reader redirect, 73 Torres Amat and 73 WEBC reader
pages, the canonical index, the structural atlas, structural similarity, biblical connections,
lexical fingerprints and textual similarity, two edition-local explanation JSON files,
four numbered-verse search JSON files, the home
script, the stylesheet and the version marker. The verifier checks all reader
wording, labels, locators and structural positions against the exact pinned
sources. Torres Amat is the default edition. Phrase search covers numbered
verse wording in Spanish (Torres Amat) or English (WEBC). Reference aliases
resolve to the native numbering of the selected edition. Switching editions
keeps the book only. Each book page links to the same book in the other
edition, with no implied chapter or verse equivalence. The canonical index
keeps all published Spanish titles and WEBC links. The public build never loads
private route modules, raw USFM or publisher files, unpublished headings, notes,
facsimiles, deep or native indexes, or the database. The rights scope is set by
[S73-20261223-WEB-01](../releases/v0.7.2-web-format-approval.json) and
[S73-20261223-TORRES-01](../releases/v0.8.0-torres-public-approval.json) and
[S73-20261223-ATLAS-01](../releases/v0.9.0-atlas-web-approval.json). The atlas
verifier checks every card value against the pinned CSV and the WEBC witness
and reproduces each reference row from the published reference outline.

For desktop and mobile browser verification, serve the public candidate on
loopback and use the existing Playwright installation as described below:

```sh
node test/public-browser.mjs
node test/text-explanation-browser.mjs
```

Set `S73_SCREENSHOTS` to a directory outside Git to also save desktop and mobile
atlas screenshots.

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

## Atlas totals

The active Atlas totals live only in `public.atlas_counts` of `profiles.json`,
beside the input digests. The relations projection, the build and
`test/verify_public.py` recount the data and refuse any difference. The page
text shows the recounted totals. Run `node --experimental-strip-types
test/atlas-counts.mjs` for the refusal cases.

## Deployment check

`scripts/verify_deployment.py` compares every HTML page, stylesheet and
`version.json` of a deployment with the local build by SHA-256, and checks the
`/read/` redirect. It only reads. A protected deployment needs `--scope`, which
uses the native `vercel curl` with the operator's own session; run it from the
linked project directory. Requests travel in batches with four simultaneous
transfers (at most eight).

```sh
python3 scripts/verify_deployment.py "$SITE" "https://DEPLOYMENT.vercel.app" \
  --commit "$MERGED_SHA" --scope "$VERCEL_SCOPE" --output "$PRIVATE/staged.json"
python3 scripts/verify_deployment.py "$SITE" https://sacra73.com \
  --commit "$MERGED_SHA" --output "$PRIVATE/production.json"
```

`--sample N` times a repeatable subset and records `SAMPLE`, never `PASS`.

## Limits

- The synthetic profile exercises code paths, not content. Private counts,
  wording and editorial decisions are verified only by the private build.
- Public scope covers only the approved Torres Amat and WEBC readers, the
  canonical index, the Torres Amat New Testament native chapter index, the
  structural atlas and the derived static search assets. Private and combined-edition
  distribution remain outside the scope; see the [rights policy](../docs/rights.md).
- Canonical database activation is out of scope.

## Structural similarity

Public-only `/atlas/similitud/` uses the same pinned observatory CSV and Atlas provider. See [method and scope](../releases/v0.9.1.md). Generic visits are consent-gated; selected pairs stay in the page.

Since v0.11.2 both similarity pages rank the ten nearest books from the scores already in the page (`similarity-ranking.js`); no new input or payload. A `#par=GEN:EXO` fragment carries a pair between the two views and is removed on load. Run `node test/similarity-ranking.mjs`; `test/public-browser.mjs` includes the browser checks. See [release notes](../releases/v0.11.2.md).

The public-only /atlas/lugares/ candidate reads the private places.json pinned in profiles.json. The [pending scope](../releases/v0.12.4-places-scope.json) covers static HTML only. Keep the proposal and evidence private. Run `node --experimental-strip-types test/places.mjs` with the public environment.

The public-only /atlas/acontecimientos/ candidate requires the operator-held events.json pinned in profiles.json. The [pending scope](../releases/v0.12.3-events-scope.json) covers static HTML only. Keep the proposal and evidence private. Run `node --experimental-strip-types test/events.mjs` with the public environment to validate the proposal and rejection cases.

Public-only /atlas/conexiones/ requires the four Gospel arrays documented in [the approval](../releases/v0.9.2-atlas-web-approval.json) plus the pinned Acts array. Use the exact approved exported payload from the [release](../releases/v0.12.0.md) as acts-connections.json. The public profile emits 203 pages and excludes raw connection assets.

Public-only `/deep/torres/` loads the tracked `web/data/torres-native-index.json` after an independent SHA-256 pin in `src/public-torres-index.ts`. The candidate scope is [S73-20261229-TORRES-FULL-01](../releases/v0.11.1-torres-full-approval.json), approved by the [separate Director acceptance](../releases/v0.11.1-torres-full-director-acceptance.json). The v0.11.3 candidate adds the omitted book paratexts under [S73-20261229-TORRES-PARATEXT-01](../releases/v0.11.3-torres-paratext-approval.json), accepted in the [Director record](../releases/v0.11.3-torres-paratext-director-acceptance.json).

The public-only `/atlas/huellas-lexicas/` uses the existing pinned corpora. See [lexical method](../docs/lexical.md); run `node --experimental-strip-types test/lexical.mjs` and the public verifier.
