# Rights and provenance

| Material created by this project | Terms | Authoritative text |
| --- | --- | --- |
| New code, schema, and migrations | Apache-2.0 | [Local text](../LICENSES/Apache-2.0.txt) · [Apache Software Foundation](https://www.apache.org/licenses/LICENSE-2.0.txt) |
| Project-owned creative datasets and annotations | CC-BY-4.0 | [Local text](../LICENSES/CC-BY-4.0.txt) · [Creative Commons](https://creativecommons.org/licenses/by/4.0/legalcode.txt) |
| Project-owned basic metadata, where rights permit | CC0-1.0 | [Local text](../LICENSES/CC0-1.0.txt) · [Creative Commons](https://creativecommons.org/publicdomain/zero/1.0/legalcode.txt) |

Retain third-party terms and notices. Preserve the [historical MIT file](../LICENSE)
and inherited content. The historical notice does not establish redistribution
rights for Scripture translations or indexes. Keep private copyrighted material
and secrets outside Git.

## Source review and quarantine

The [source inventory](sources.toml) records candidate and historical sources.
Quarantine is a publication restriction. The historical files stay at their
original Git paths. The previous README attributed the section divisions to
the Navarra Bible. The legacy John extracts still need exact edition and
rights identification.

1. Identify the exact material, edition or dataset revision, publisher,
   provenance, and stable locator. Record the acquisition date and a checksum
   where available.
2. Locate primary license terms or written permission covering that revision.
   Record the evidence, rights holder, redistribution and derivative scope,
   format or territory limits, attribution, and applicable notices. Record
   reviewer, decision date, status, and approval scope. Keep any confidential
   evidence outside Git and record only a non-sensitive reference.
3. Review the edition's canon and versification, and verify any mappings.
   Submit the rights evidence and intended export scope for maintainer approval.
   Re-review on source, terms, or export-scope changes.

Every public artifact must be explicitly permitted for its source revision,
intended format, and use, with the required attribution and notices. Deny
export when provenance, permission, scope, or approval is missing, unknown,
expired, ambiguous, or conflicting. Apply the same rule to every input in
combined or derived material. The Navarra index and unidentified Bible
extracts are quarantined from new release artifacts until cleared.

On 2026-12-09, the Sacra73 Director approved CC0-1.0 and public CSV and JSON
distribution for the pinned revision of Sacra73-authored basic factual book
metadata. The [catalogue registry](catalogue-sources.toml) records that
decision and its scope. The EUNSA rights request is pending a response.
Approval of a code revision and clearance of its underlying content are
separate decisions.

## Content identity and editorial review

Use stable, language-independent canonical book identifiers and explicit
versification identifiers. Record source-native book, chapter, verse, and
segment or range coordinates alongside mappings to canonical passages.
Preserve verse splits, joins, omissions, and uncertain mappings explicitly.
A passage locator carries no implication that its wording is identical across
editions.

Store source text and its provenance separately from editorial structure,
relationships, and interpretation. Editorial assertions carry source or
evidence locators and their own review status. Use pending, accepted, or
rejected review decisions and preserve attribution, reviewer, and revision.
Editorial acceptance and permission to publish are independent decisions.

## WEBC scoped approval

On 2026-12-12 the Sacra73 Director approved the exact `eng-web-c` revision
and digest recorded in the [source registry](sources.toml). The approval
covers numbered verse wording, the 138 Psalm descriptive and acrostic titles,
the Sirach 51 prayer heading, and their native locators for Markdown, TXT, CSV,
JSON, JSONL, SQL and PostgreSQL custom dump, including gzip and ZIP
packaging. The publisher’s Public Domain dedication and trademark
condition apply to the verse wording. The project’s CC0-1.0 dedication
applies separately to factual book mappings and coverage and artifact
metadata for the same scope. The [WEBC source review](webc.md) records
all other retained private material and the evidence for the 139 included structural units. The
default for other revisions, material and formats remains deny.

## WEBC native outline JSON approval

The Sacra73 Director approved the exact native outline snapshot pinned in the
[source registry](sources.toml) for JSON distribution. CC0-1.0 applies to
Sacra73 factual marker codes and positions, section identities and hierarchy,
and native passage locators and their relationships. CC-BY-4.0 applies to
original Sacra73 ranges explicitly labeled `sacra73-inference`.

The export excludes all source wording, notes, front matter, archived material
and Navarra content. It retains eBible.org attribution and terms and links
to the existing WEBC wording distribution. The approval authorizes this
field scope and format. The Director controls publication separately.

## Sacra73 reference, alternative and fingerprint approval

The Sacra73 Director recorded S73-20261212-REF-ALT-FP-01 on 2026-12-12.
The [source registry](sources.toml) pins the seven reviewed revision-1
content digests, the WEBC USFM SHA-256 and the `s73.fp.structure` version 1
method file SHA-256. Codex proposed the AI-assisted content. Claude Sonnet
5.5 (S73 session director, AI) independently reviewed the revisions.

Attribute the original editorial titles, organization, boundaries and
creative visualization to Sacra73 under CC-BY-4.0 to the extent the project
holds rights. CC0-1.0 applies to factual IDs, native locators, coverage and
numerical metrics where rights permit. The format scope covers outline JSON
and Markdown and the exact deterministic fingerprint method and results in
JSON with their generated SVG. Preserve eBible.org attribution and terms and
link to the [v0.3.0 wording](../releases/v0.3.0.md) and
[v0.4.0 native outline](../releases/v0.4.0.md).

Source wording, source notes, raw provenance notes, archives, personal
information, private paths, Navarra and new third-party content remain
excluded. All other revisions and scopes are denied by default. The decision
covers the exact revisions and formats it names. It does not cover new
revisions, other books, other editions or other formats. Canonical activation
requires a successful full-source backup and restore rehearsal. The Director
activated the native outline and the seven approved revisions in the
canonical database on 2026-12-12 after that rehearsal. The independent reviewer
was an AI.

On 2026-12-13 the operator gave human editorial approval to the existing
four reference and three alternative revision-1 indexes and delegated future
editorial acceptance to the active Director. Future proposals still require
independent review and Director acceptance. Exact revision, provenance and
rights gates apply separately. The structural observatory v1 SVG and CSV
remain private pending clearance for those outputs.

The Director independently accepted six revision-2 proposals on 2026-12-13.
Genesis retains revision 1. The Director separately approved the exact v0.4.5 cumulative structure bundle under [S73-20261213-EDITORIAL-02](../releases/v0.4.5-structure-approval.json) on 2026-12-13. This covers only the original Sacra73 editorial fields, factual native coordinates, method v1, measurements, SVG/CSV projections, attribution and checksums enumerated by that record. No new third-party content or source wording is authorized. The candidate labels are retained as generation history; the separate scoped decision controls distribution. See [private staging and verification](recovery.md).

On 2026-12-13 the Director independently accepted the refined Exodus and
Matthew revision-1 outlines and separately approved the exact nine-outline
v0.4.6 distribution under [S73-20261213-EXPANSION-03](../releases/v0.4.6-structure-approval.json).
Only the enumerated project-owned editorial fields, factual coordinates,
method v1, projections, attribution and checksums are covered. The prior
scope and published bytes are unchanged. Navarra remains quarantined.

On 2026-12-13 the Director independently accepted Leviticus, Numbers,
Deuteronomy, Mark and Luke revision 1 and approved only the exact cumulative
fourteen-outline distribution under [S73-20261213-GROWTH-04](../releases/v0.4.7-structure-approval.json).
Historical scope records and release bytes remain unchanged. The decision
covers original editorial fields and factual coordinates and derived metrics,
not new source wording or quarantined Navarra material.

On 2026-12-18 the Director independently accepted Joshua, Judges and Ruth
revision 1 and approved only the exact cumulative 14-reference and
three-alternative v0.5.2 distribution under
[S73-20261218-GROWTH-05](../releases/v0.5.2-structure-approval.json). The
reviewer was an AI in a separate session of the same model family as the
author. The decision covers original editorial fields, factual coordinates
and derived metrics, not new source wording or quarantined Navarra
material. Historical scope records and release bytes remain unchanged.

On 2026-12-18 the Director independently accepted 1 and 2 Samuel and 1 and
2 Kings revision 1 and approved only the exact cumulative 18-reference
and three-alternative v0.5.4 distribution under
[S73-20261218-GROWTH-06](../releases/v0.5.4-structure-approval.json). The
Samuel and Kings authors and their independent AI reviewers are recorded
with the exact review identities and proposal digests. The same limited
editorial and factual rights apply; no new source wording, source notes or
quarantined Navarra material is authorized. Historical scope records and
release bytes remain unchanged.

On 2026-12-19 the Director independently accepted 1 and 2 Chronicles, Ezra
and Nehemiah revision 1 and approved only the exact cumulative 22-reference
and three-alternative v0.6.0 distribution under
[S73-20261219-GROWTH-07](../releases/v0.6.0-structure-approval.json). The
reviewer was an AI in a separate session of the same model family as the
author; the exact review identities and proposal digests are recorded. The
same limited editorial and factual rights apply; no new source wording,
source notes or quarantined Navarra material is authorized. Historical
scope records and release bytes remain unchanged.

On 2026-12-19 the Director independently accepted Tobit, Judith and Esther
revision 1 and approved only the exact cumulative 25-reference and
three-alternative v0.6.1 distribution under
[S73-20261219-GROWTH-08](../releases/v0.6.1-structure-approval.json). The
reviewer was an AI in a separate session of the same model family as the
author; the exact review identities and proposal digests are recorded. The
same limited editorial and factual rights apply; no new source wording,
source notes or quarantined Navarra material is authorized. Historical
scope records and release bytes remain unchanged.

On 2026-12-19 the Director independently accepted 1 and 2 Maccabees
revision 1 and approved only the exact cumulative 27-reference and
three-alternative v0.6.2 distribution under
[S73-20261219-GROWTH-09](../releases/v0.6.2-structure-approval.json). The
reviewer was an AI in a separate session of the same model family as the
author; the exact review identities and proposal digests are recorded. The
same limited editorial and factual rights apply; no new source wording,
source notes or quarantined Navarra material is authorized. Historical
scope records and release bytes remain unchanged.

On 2026-12-19 the Director independently accepted Job, Proverbs,
Ecclesiastes and Song of Songs revision 1 and approved only the exact
cumulative 31-reference and three-alternative v0.6.3 distribution under
[S73-20261219-GROWTH-10](../releases/v0.6.3-structure-approval.json). The
reviewer was ChatGPT in a separate session from the Claude Opus 5.5
author and the Cursor packaging worker; the exact review identities and
proposal digests are recorded. The same limited editorial and factual
rights apply; no new source wording, source notes or quarantined Navarra
material is authorized. Historical scope records and release bytes remain
unchanged.

On 2026-12-19 the Director independently accepted Wisdom and Sirach
revision 1 and approved only the exact cumulative 33-reference and
three-alternative v0.6.4 distribution under
[S73-20261219-GROWTH-11](../releases/v0.6.4-structure-approval.json). The
reviewer was ChatGPT in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The
same limited editorial and factual rights apply; no new source wording,
source notes or quarantined Navarra material is authorized. Historical scope
records and release bytes remain unchanged.

On 2026-12-19 the Director independently accepted Isaiah revision 1 and
approved only the exact cumulative 34-reference and three-alternative v0.6.7
distribution under
[S73-20261219-GROWTH-12](../releases/v0.6.7-structure-approval.json). The
reviewer was ChatGPT in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The
same limited editorial and factual rights apply; no new source wording,
source notes or quarantined Navarra material is authorized. Historical scope
records and release bytes remain unchanged. GitHub release artifacts and
canonical activation follow separate rehearsal and publication gates.

On 2026-12-19 the Director independently accepted Jeremiah, Lamentations and
Baruch revision 1 and approved only the exact cumulative 37-reference and
three-alternative v0.6.8 distribution under
[S73-20261219-GROWTH-13](../releases/v0.6.8-structure-approval.json). The
reviewer was ChatGPT in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The
same limited editorial and factual rights apply; no new source wording,
source notes or quarantined Navarra material is authorized. Historical scope
records and release bytes remain unchanged. GitHub release artifacts and
canonical activation follow separate rehearsal and publication gates.

On 2026-12-19 the Director independently accepted Ezekiel revision 1 and
approved only the exact cumulative 38-reference and three-alternative v0.6.9
distribution under
[S73-20261219-GROWTH-14](../releases/v0.6.9-structure-approval.json). The
reviewer was ChatGPT in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The
same limited editorial and factual rights apply; no new source wording, source
notes or quarantined Navarra material is authorized. Historical scope records
and release bytes remain unchanged. GitHub release artifacts and canonical
activation follow separate rehearsal and publication gates.

On 2026-12-19 the Director independently accepted Hosea, Joel, Amos,
Obadiah, Jonah and Micah revision 1 and approved only the exact cumulative
44-reference and three-alternative v0.6.10 distribution under
[S73-20261219-GROWTH-15](../releases/v0.6.10-structure-approval.json). The
reviewer was ChatGPT in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The
same limited editorial and factual rights apply; no new source wording, source
notes or quarantined Navarra material is authorized. Historical scope records
and release bytes remain unchanged. GitHub release artifacts and canonical
activation follow separate rehearsal and publication gates.

On 2026-12-19 the Director independently accepted Nahum, Habakkuk,
Zephaniah, Haggai, Zechariah and Malachi revision 1 and approved only the exact
cumulative 50-reference and three-alternative v0.6.11 distribution under
[S73-20261219-GROWTH-16](../releases/v0.6.11-structure-approval.json). The
reviewer was ChatGPT in a separate session from the Claude Sonnet 5.5 author;
the exact review identities and proposal digests are recorded. The same limited
editorial and factual rights apply; no new source wording, source notes or
quarantined Navarra material is authorized. Historical scope records and release
bytes remain unchanged. GitHub release artifacts and canonical activation follow
separate rehearsal and publication gates.

On 2026-12-19 the Director independently accepted Acts and Romans revision 1
and approved only the exact cumulative 52-reference and three-alternative
v0.6.12 distribution under
[S73-20261219-GROWTH-17](../releases/v0.6.12-structure-approval.json). The
reviewer was ChatGPT Dot in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The same
limited editorial and factual rights apply; no new source wording, source notes or
quarantined Navarra material is authorized. Historical scope records and release
bytes remain unchanged. GitHub release artifacts and canonical activation follow
separate rehearsal and publication gates.

On 2026-12-19 the Director independently accepted 1 and 2 Corinthians, Galatians
and Ephesians revision 1 and approved only the exact cumulative 56-reference
and three-alternative v0.6.13 distribution under
[S73-20261219-GROWTH-18](../releases/v0.6.13-structure-approval.json). The
reviewer was ChatGPT Dot in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The same
limited editorial and factual rights apply; no new source wording, source notes or
quarantined Navarra material is authorized. Historical scope records and release
bytes remain unchanged. GitHub release artifacts and canonical activation follow
separate rehearsal and publication gates.

On 2026-12-19 the Director independently accepted Philippians, Colossians and
1–2 Thessalonians revision 1 and approved only the exact cumulative 60-reference
and three-alternative v0.6.14 distribution under
[S73-20261219-GROWTH-19](../releases/v0.6.14-structure-approval.json). The
reviewer was ChatGPT Dot in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The same
limited editorial and factual rights apply; no new source wording, source notes or
quarantined Navarra material is authorized. Historical scope records and release
bytes remain unchanged. GitHub release artifacts and canonical activation follow
separate rehearsal and publication gates.

On 2026-12-19 the Director independently accepted 1–2 Timothy, Titus, Philemon
and Hebrews revision 1 and approved only the exact cumulative 65-reference and
three-alternative v0.6.15 distribution under
[S73-20261219-GROWTH-20](../releases/v0.6.15-structure-approval.json). The
reviewer was ChatGPT Dot in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The same
limited editorial and factual rights apply; no new source wording, source notes or
quarantined Navarra material is authorized. Historical scope records and release
bytes remain unchanged. GitHub release artifacts and canonical activation follow
separate rehearsal and publication gates.

On 2026-12-19 the Director independently accepted James, 1–2 Peter, 1–3 John and
Jude revision 1 and approved only the exact cumulative 72-reference and
three-alternative v0.6.16 distribution under
[S73-20261219-GROWTH-21](../releases/v0.6.16-structure-approval.json). The
reviewer was ChatGPT Dot in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The same
limited editorial and factual rights apply; no new source wording, source notes or
quarantined Navarra material is authorized. Historical scope records and release
bytes remain unchanged. GitHub release artifacts and canonical activation follow
separate rehearsal and publication gates.

On 2026-12-19 the Director independently accepted Revelation revision 1 and
approved only the exact cumulative 73-reference and three-alternative v0.6.17
distribution under
[S73-20261219-GROWTH-22](../releases/v0.6.17-structure-approval.json). The
reviewer was ChatGPT Dot in a separate session from the Cursor Composer 2.5
author; the exact review identities and proposal digests are recorded. The same
limited editorial and factual rights apply; no new source wording, source notes or
quarantined Navarra material is authorized. Historical scope records and release
bytes remain unchanged. GitHub release artifacts and canonical activation follow
separate rehearsal and publication gates.

## Biblical connections pilot

The v0.5.0 Matthew connections pilot is an original Sacra73 editorial
dataset. It is based only on the cleared WEBC numbered verse wording. It
excludes WEBC notes and cross-reference markers, external compilations and
Navarra material. The proposed terms are CC-BY-4.0 for original evidence
descriptions and CC0-1.0 for factual identifiers and native locators.

On 2026-12-18 the Director approved only the exact revision-1 digest, its
independent editorial review and the enumerated JSON, CSV and notice hashes
for public distribution under
[S73-20261218-CONNECTIONS-01](../releases/v0.5.0-connections-approval.json).
The decision covers original editorial evidence and factual coordinates,
not source wording beyond the WEBC scope, WEBC notes or Navarra material.
Other revisions, books and formats remain denied by default. See
[biblical connections](connections.md).

The v0.5.1 relational observatory SVG and CSV derive only from the accepted
revision-1 dataset and contain no source wording or evidence text. On
2026-12-18 the Director approved only their exact method v1, display v1,
input and payload hashes for public distribution under
[S73-20261218-OBSERVATORY-01](../releases/v0.5.1-observatory-approval.json):
CC-BY-4.0 for the original visualization design and CC0-1.0 for factual
counts. Other inputs and versions remain denied by default.

On 2026-12-18 the Director independently accepted Mark connections
revision 1 (`s73.xref.mrk`) and approved only its exact JSON, CSV and
notice hashes under
[S73-20261218-CONNECTIONS-02](../releases/v0.5.3-mark-connections-approval.json),
with the same terms and exclusions as the Matthew pilot. The Director also
approved only the exact relational observatory display v2 SVG, CSV and
notice over Matthew and Mark revision 1 under
[S73-20261218-OBSERVATORY-02](../releases/v0.5.3-observatory-approval.json).
The reviewer was an AI in a separate session of the same model family as
the author.

## v0.7.2 public web-format approval

On 2026-12-23 the operator authorized the first public website from already
published materials. The Sacra73 Director recorded
[S73-20261223-WEB-01](../releases/v0.7.2-web-format-approval.json),
including the exact v0.3.0 WEBC corpus and manifest digests, v0.6.19 reference
outline digest and published factual book metadata digest. Scope covers static
HTML reader and canonical index and derived static search JSON only. The
Director checked the publisher terms on that date. WEBC wording and native
locators retain the published text and source sequence, with the eBible.org
trademark and public-domain dedication; original Sacra73 structure is CC-BY-4.0
where rights are held and factual data CC0 where permitted.

The public profile excludes raw USFM, private editions and projections,
unpublished headings, notes, deep fichas, comparisons, legacy and Navarra
content. No new copyrighted content, dataset or schema change is authorized.
Candidate output is subject to Director review before publication.

## v0.8.0 public Torres Amat approval

On 2026-12-23 the operator approved S73 v0.8.0 only: the first public Spanish
Bible with the canonical index unchanged. The Director verified the pinned
publisher bytes, the official
[Emendatio edition page](https://emendatio.reverdin.eu/es/bibles/es-torres-amat-1884/)
and an exact wording match with the earlier private projection.
[S73-20261223-TORRES-01](../releases/v0.8.0-torres-public-approval.json) records
the publisher file digest, the generated corpus, manifest and notice digests
and the coverage: 73 books, 1,334 chapters and 35,807 numbered verses.

The publisher dedicates edition `es-torres-amat-1884` version 1.0.0 to the
public domain under CC0-1.0. The scope covers only its verse wording, native
labels and book titles, reproduced unchanged and in source order, in a
sanitized gzip JSON dataset with manifest, notice and checksums, in the static
HTML reader and in derived static search JSON. Attribution names Félix Torres
Amat, Montaner y Simón (Barcelona, 1883–1884) and the Emendatio transcription
and collation (Reverdin Fides, 2026). Sacra73's factual book mapping (ESG to
EST, DAG to DAN) and metadata are CC0-1.0 where permitted. Native chapter and
verse numbering is retained, and no equivalence with WEBC is asserted.

The raw publisher file, scans and IIIF pointers, transcription notes,
corrections, variants, OCR, Scriptura, deep and native indexes, fichas,
comparisons, Navarra, legacy content, private projections and third-party
content remain excluded. The S73-20261223-WEB-01 scope is unchanged. No schema
or database change is authorized. Publication requires Director review of the
exact files.

## v0.9.0 public structural atlas approval

On 2026-12-23 at 20:10 the operator authorized three atlas phases. This
decision covers only phase one, S73 v0.9.0. The Director verified the v0.6.17
scoped release and its NOTICE and the v0.6.18 full-canon audit.
[S73-20261223-ATLAS-01](../releases/v0.9.0-atlas-web-approval.json) permits a
static HTML display of the already published structural observatory v1 CSV
(`9ef9c0b4…`, 73 reference rows; three alternative rows excluded). It is shown
with native WEBC counts and an original Sacra73 visual design. The page cites
the v0.6.17 release, the v0.6.18 audit, fingerprint method v1 and attribution.

Factual IDs, coverage and metrics are CC0-1.0 where rights permit. Original
Sacra73 editorial structure and design are CC-BY-4.0. The WEBC witness is
public-domain text, and World English Bible is a trademark of eBible.org. No
source wording beyond the existing reader, Torres Amat native metric, textual
similarity or theological inference is added. The CSV is not re-hosted or added
to Git. Private and synthetic profiles do not load it. The S73-20261223-WEB-01
and S73-20261223-TORRES-01 scopes are unchanged. Publication requires Director
review of the exact files.

## v0.9.1 structural similarity

[S73-20261223-ATLAS-02](../releases/v0.9.1-atlas-web-approval.json) covers derived factual scores from the pinned public CC0 observatory CSV (CC0 where rights permit) and original Sacra73 display (CC BY 4.0). The scope is the 73 reference outlines over WEBC and the public similarity page. Director review of exact files precedes publication.

## v0.9.2 biblical connections

[S73-20261223-ATLAS-03](../releases/v0.9.2-atlas-web-approval.json) authorizes narrow public HTML display of the four pinned published connection arrays, original English editorial evidence attributed to Sacra73 (CC BY 4.0), and factual metadata (CC0). WEBC native links only. Director review precedes publication.

## v0.10.0 lexical fingerprints

The [pending scoped record](../releases/v0.10.0-lexical-scope.json) describes compact factual statistics from the two cleared corpora. Dot approval is pending. See [the method](lexical.md).

## v0.10.1 textual similarity

The [pending scope record](../releases/v0.10.1-text-similarity-scope.json)
covers aggregate scores from the same two pinned public corpora. The site
adds a Spanish-first HTML route, same-edition reader links and local controls.
The release archive carries code and documentation only. Dot approval is
pending. See [the method](text-similarity.md).

## v0.10.2 explainable textual comparison

The [pending scope record](../releases/v0.10.2-comparison-scope.json) limits
the two public static JSON assets to computed pair scores, remainders,
bounded ranked forms, counts and contributions. The assets carry no verse
wording, excerpts or complete vocabulary distributions. The two existing
input pins and the source archive scope remain in force. Torres Amat is
CC0-1.0. WEBC wording is public domain and World English Bible is a trademark
of eBible.org. Derived facts are CC0-1.0 where permitted and code is Apache-2.0.
Publication requires Dot approval.

## v0.11.0 public Torres Amat NT native index

On 2026-12-26 the operator authorized publication of the historical native
New Testament chapter index, subject to verified rights. The Director
verified the Universidad de Sevilla holding AI159 of *La Sagrada Biblia,
tomo IV* (Félix Torres Amat, Barcelona, Montaner y Simón, 1884), catalogued
Public Domain Mark 1.0, and Spanish intellectual-property law article 41.
The decision is recorded in
[S73-20261226-TORRES-NT-01](../releases/v0.11.0-torres-nt-approval.json).

The approved artifact is the tracked sanitized JSON
`web/data/torres-nt-index.json` (SHA-256
`38de865ee10e24e084d695a15718ffe3f5fcc61c65845950a5871ab3f9897658`):
260 chapters in 27 books, with exact keys `locator`, `heading`, `argument`,
`first` and `last`. Four printed headings are null. Colossians chapter 4
keeps the printed rubric `CAPITULO VI` while navigation remains chapter 4.

The public static route `/deep/torres/` displays that index only. Historical
text is in the public domain; the Public Domain Mark describes that
catalogued status and is not a licence or a guarantee. Factual coordinates
are CC0-1.0 where permitted; original presentation is CC-BY-4.0 where rights
are held; code is Apache-2.0. Attribution on that route cites
<https://archive.org/details/AI159> and the Public Domain Mark.

The scope excludes facsimile images, IIIF pointers, OCR, Scriptura, notes,
book Advertencias, private fichas, provenance paths, scan coordinates, Old
Testament native headings, database or schema changes, and new tracking.
Private and synthetic profiles do not load the artifact. Prior scopes,
including S73-20261223-TORRES-01, remain unchanged. Publication requires
Director review of the exact candidate.

## v0.11.1 complete Torres Amat native index

On 2026-12-29 the operator asked for a v0.11.1 candidate with the complete
native index. [S73-20261229-TORRES-FULL-01](../releases/v0.11.1-torres-full-approval.json)
records the historical candidate scope. The Director separately accepted the exact
artifact and restricted distribution under [the acceptance record](../releases/v0.11.1-torres-full-director-acceptance.json) on 2026-12-29. Hosted gates and exact deployment verification remain required.

The source is the Universidad de Sevilla holding of *La Sagrada Biblia*,
volumes 1–4 (Félix Torres Amat, Barcelona, Montaner y Simón, 1883–1884), at
<https://archive.org/details/AI156>, <https://archive.org/details/AI157>,
<https://archive.org/details/AI158> and <https://archive.org/details/AI159>.
Each record states Public Domain Mark 1.0 (checked 2026-12-29). Spanish
intellectual-property law article 41 permits use of public-domain works
respecting authorship and integrity. The mark describes a catalogued status
and is not a licence or a guarantee.

The approved artifact is `web/data/torres-native-index.json`: 73 books and
1,334 chapters with printed titles, rubrics, arguments, printed parts, book
paratexts and the two general Advertencias, using only the field lists in the
scope record. It replaces the NT-only artifact at `/deep/torres/`; the v0.11.0
file stays tracked as the record of that release and is not built.

Omitted: book paratext of Song of Songs, John, Acts and Romans and the printed
titles of John, Acts and Romans (no complete transcription), footnotes and
their calls, and editorial annotations. Excluded: facsimile images, IIIF, OCR,
Scriptura, private fichas, provenance paths, scan coordinates, database changes
and new tracking. Rubrics and arguments were checked visually rather than
collated word for word; the Advertencias and the prologue come from a single
reading.

## v0.11.3 Torres Amat omitted book paratexts

[S73-20261229-TORRES-PARATEXT-01](../releases/v0.11.3-torres-paratext-approval.json) records the candidate scope, accepted separately in
[the Director acceptance](../releases/v0.11.3-torres-paratext-director-acceptance.json). It adds the printed Advertencias of Song of Songs,
John, Acts and Romans and the printed titles of John, Acts and Romans to
`web/data/torres-native-index.json`, read from AI158 (scan 106) and AI159
(scans 110, 140 and 185) of the same Universidad de Sevilla holding, under the
same Public Domain Mark 1.0 status and article 41 basis as
S73-20261229-TORRES-FULL-01. Chapter rows are unchanged. Footnotes and their
calls, facsimile images, OCR and editorial annotations stay excluded. Each
addition comes from a single visual reading.

## v0.12.0 Acts connections pilot

The [candidate scope](../releases/v0.12.0-acts-connections-scope.json) binds
the exact proposal digest and proposed payload hashes for `s73.xref.act`
revision 1. The source is numbered WEBC wording only. Sacra73 proposes
CC-BY-4.0 for original English evidence and CC0-1.0 for factual identifiers
and locators. The web display is limited to the existing connections page. Dot independently reviewed all eleven rows and accepted the exact digest and payload under [S73-20261229-CONNECTIONS-05](../releases/v0.12.0-acts-connections-approval.json). The export is limited to the approved original evidence and native coordinates.

## v0.12.1 character Atlas candidate

The [pending scope](../releases/v0.12.1-characters-scope.json) binds the
private proposal to the two pinned public corpora. Sacra73 proposes CC BY 4.0
for original Spanish descriptions and CC0 where permitted for factual data.
Only static HTML display is proposed. The Director independently reviewed all 23 rows and approved the exact digest
for static HTML only under [S73-20261230-CHARACTERS-01](../releases/v0.12.1-characters-approval.json). The raw proposal and evidence remain private; dataset export is denied.

## v0.12.4 places Atlas candidate

The [pending scope](../releases/v0.12.4-places-scope.json) binds the
private proposal to both editions and the approved character and event
inputs. The proposed static HTML uses CC BY 4.0 for original Spanish
descriptions and CC0 where permitted for Sacra73 factual metadata.
The three Pleiades points retain their separate CC BY 3.0 terms and
credits. The [model](atlas-assertions.md) documents the source limits.
Editorial review and rights approval remain pending. Dataset export is denied.

## v0.14.8 Exodus, Horeb and Sinai candidate

The [candidate](../releases/v0.14.8.md) adds one person, two places and two
events. Original Spanish descriptions use CC BY 4.0; factual identifiers and
native locators use CC0 where permitted. It adds no source or geometry, copies
no verse wording and keeps earlier rows unchanged. Dataset export remains
denied. The [scope](../releases/v0.14.8-exodo-scope.json) is a candidate, not
an approval.

## v0.14.14 Bethlehem, Jericho, Sychar and Cana candidate

The [scope](../releases/v0.14.14-openbible-poblaciones-scope.json) covers only
the [settlement points](../releases/v0.14.14.md) at the same pinned
OpenBible.info revision. The candidate uses the factual lonlat values of
seven modern records. Wikidata coordinates remain CC0 factual data cited
through OpenBible. Three DAAHL points are credited with site identifiers
and URLs; DAAHL data, prose and shapes are not copied. OSM geometries,
images, source prose and the generic cross-reference dataset stay excluded.
The private projection is for static HTML only. Dataset export is denied.
A separate Director decision is pending.

## v0.14.13 Judea, Samaria and Horeb candidate

The [candidate](../releases/v0.14.13.md) adds twelve passages in three
existing places. The [scope](../releases/v0.14.13-judea-scope.json)
proposes CC BY 4.0 for original Spanish descriptions and CC0 where
permitted for factual identifiers and native locators. The existing
Torres Amat and WEBC terms apply. The OpenBible geography retains its
separate terms. Distribution is limited to static HTML. Dataset export
is denied. Editorial review and a Director rights decision are pending.

## v0.14.12 OpenBible.info geography candidate

The [scope](../releases/v0.14.12-openbible-scope.json) covers only the
[geography pilot](../releases/v0.14.12.md) at the pinned revision.
Attribution on each ficha links the geometry file, revision and
[CC BY 4.0 terms](https://creativecommons.org/licenses/by/4.0/). The
candidate uses ancient KML boundaries and the verified Wikidata-based
points. It excludes OSM-derived geometries, images and source prose.
The general OpenBible cross-reference quarantine continues. The private
projection is for static HTML only. Dataset export is denied. A separate
Director decision is pending.

## v0.14.11 Jerusalem and Temple candidate

The [candidate](../releases/v0.14.11.md) adds twelve passages to two existing
places. The [scope](../releases/v0.14.11-jerusalen-scope.json) proposes CC BY 4.0
for original Spanish descriptions and CC0 where permitted for factual IDs
and native locators. The existing Torres Amat and WEBC terms apply. Distribution
is limited to static HTML. Dataset export is denied. Editorial review and a
separate Director rights decision are pending.

## v0.14.10 Egypt and Horeb candidate

The [candidate](../releases/v0.14.10.md) adds eleven passages to existing
places. The proposed terms cover original Spanish descriptions under CC BY 4.0
and factual identifiers and locators under CC0 where permitted. The existing
Torres Amat and WEBC inputs retain their terms. The [scope](../releases/v0.14.10-egipto-scope.json)
limits distribution to static HTML and denies dataset export. Editorial review
and a separate Director rights decision are pending.

## v0.14.9 Samuel, Saul and Goliath candidate

The [candidate](../releases/v0.14.9.md) adds three people, one place, two events
and one passage in an existing place. Original Spanish descriptions use CC BY
4.0; factual identifiers and native locators use CC0 where permitted. It adds no
source or geometry, copies no verse wording and keeps earlier rows unchanged.
Dataset export remains denied. The
[scope](../releases/v0.14.9-samuel-scope.json) is a candidate, not an approval.

## v0.14.7 public ministry encounters candidate

The [candidate](../releases/v0.14.7.md) adds five events and four passages in
existing places. Original Spanish descriptions use CC BY 4.0; factual
identifiers and native locators use CC0 where permitted. It adds no source,
copies no verse wording and keeps earlier rows unchanged. Dataset export remains
denied. The [scope](../releases/v0.14.7-encuentros-scope.json) is a candidate,
not an approval.

## v0.14.6 Sicar and Galilee relations candidate

The [candidate](../releases/v0.14.6.md) adds eleven passages to five existing
places. Original Spanish descriptions use CC BY 4.0; factual identifiers and
native locators use CC0 where permitted. It adds no identity or source, copies
no verse wording and keeps earlier rows unchanged. Dataset export remains
denied. The [scope](../releases/v0.14.6-sicar-scope.json) is a candidate,
not an approval.

## v0.14.5 existing Atlas relations candidate

The [candidate](../releases/v0.14.5.md) adds ten passages to four existing
places. Original Spanish descriptions use CC BY 4.0; factual identifiers and
native locators use CC0 where permitted. It adds no identity or source, copies
no verse wording and keeps earlier rows unchanged. Dataset export remains
denied. The [scope](../releases/v0.14.5-relaciones-scope.json) is a candidate,
not an approval.

## v0.14.4 Bethany and Jericho Atlas candidate

The [candidate](../releases/v0.14.4.md) adds fourteen partial Atlas identities.
Original Spanish descriptions use CC BY 4.0; factual identifiers and native
locators use CC0 where permitted. It adds no source, copies no verse wording
and keeps earlier rows unchanged. Dataset export remains denied. A place ficha
shows the Pleiades coordinates credit only when it uses a Pleiades point; the
places map keeps the general credit. The
[scope](../releases/v0.14.4-betania-scope.json) is a candidate, not an
approval.

## v0.14.3 Galilee ministry Atlas candidate

The [candidate](../releases/v0.14.3.md) adds fourteen partial Atlas identities.
Original Spanish descriptions use CC BY 4.0; factual identifiers and native
locators use CC0 where permitted. It adds no source, copies no verse wording
and keeps earlier rows unchanged. Dataset export remains denied. The
[scope](../releases/v0.14.3-galilea-scope.json) is a candidate, not an
approval.

## v0.14.2 early ministry Atlas candidate

The [candidate](../releases/v0.14.2.md) adds fourteen partial Atlas identities.
Original Spanish descriptions use CC BY 4.0; factual identifiers and native
locators use CC0 where permitted. It adds no source, copies no verse wording
and keeps earlier rows unchanged. Dataset export remains denied. The
[scope](../releases/v0.14.2-ministerio-scope.json) is a candidate, not an
approval.

## v0.14.1 childhood Atlas candidate

The [candidate](../releases/v0.14.1.md) adds thirteen partial Atlas identities
from Matthew 1–2 and Luke 1–2. Original Spanish descriptions use CC BY 4.0;
factual identifiers and native locators use CC0 where permitted. The public
build reads merged private inputs whose original rows stay unchanged. Dataset
export remains denied. The [scope](../releases/v0.14.1-infancia-scope.json) is a
candidate, not an approval.

## v0.14.0 graph candidate

The [candidate](../releases/v0.14.0.md) renders the already approved Atlas
relations as static HTML. It adds no dataset, inferred relationship or
downloadable graph. The SQL projection remains a private build input.
Dataset export remains denied. Publication requires a separate Director
decision.

## v0.13.3 chronology candidate

The [candidate](../releases/v0.13.3.md) publishes attributed years, source
links, locators and original Spanish explanations (CC BY 4.0). It copies no
source text and claims no licence over the cited works. Retrieval copies stay
private. The [scope](../releases/v0.13.3-chronology-scope.json) is a candidate,
not an approval.

## v0.13.2 geography candidate

The [candidate](../releases/v0.13.2.md) proposes
[Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) v5.1.2
public-domain data. The tracked `web/src/levant-basemap.json` is a crop of the
1:10m land, lakes and rivers layers; its header records source digests. Three
observations use one river, one lake and one elevation feature. The elevation
layer notes that its value came "From PeakBagger.com, with kind permission";
the Director decides whether to accept it. The
[scope](../releases/v0.13.2-geography-scope.json) is a candidate, not an
approval. OpenStreetMap-derived records and political boundaries are excluded.
The projection stays a private build input and dataset export remains denied.

## v0.13.1 Atlas cards candidate

The [candidate](../releases/v0.13.1.md) renders the same approved character,
event, place and relation evidence as individual static HTML pages and
compact landings. It adds no dataset, date, geometry or inferred
relationship. The SQL projection remains a private build input. Public
output stays limited to rendered links, existing evidence and attribution.
Dataset export remains denied. Publication requires a separate Director
decision.

## v0.13.0 navigation candidate

The [candidate](../releases/v0.13.0.md) uses the approved Acts evidence and
the scoped [characters](../releases/v0.12.2-characters-approval.json),
[events](../releases/v0.12.3-events-approval.json) and
[places](../releases/v0.12.4-places-approval.json) HTML grants. The SQL
projection is a private build input. The public output is limited to
rendered links, existing evidence and attribution. Dataset export remains
denied. Publication requires a separate Director decision.
