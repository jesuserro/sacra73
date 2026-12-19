# S73 Reference Outline

The Genesis, John, Psalms and Daniel pilots follow the [roadmap](roadmap.md) and
[rights policy](rights.md). Sacra73 editors choose the units and original
titles. Spanish comes first, with one English title for the same stable
section ID. These divisions are a Sacra73 editorial judgment. The pinned
WEBC archive supplies the current native locators. A mapping to another
edition requires separate evidence.

## Proposals and validation

Keep pending proposals, reviewer decisions and rehearsal outputs under the
ignored `.webc/` directory. Read each book in native order. Place narrative
breaks at changes of scene, action, speaker or family line, and preserve
genealogies and transitions in the coverage. Form the Spanish title from
the passage and supply its English equivalent. Use descriptive wording
created for this outline. Record proposer, model, method and revision
reason in the proposal.

### Editorial criteria for the Pentateuch and Gospels

Choose a unit by its role in the book and keep it large enough to retain
the context needed to read it. Use these criteria when drafting boundaries.

| Material | Boundary criterion |
| --- | --- |
| Narrative | Follow a scene or action through its outcome. Consider a break when the setting, participants or action changes, and keep transitions with the scene they introduce or conclude. |
| Law | Group provisions by subject or case. Keep a condition with its rule, exceptions and consequences. |
| Genealogy | Keep a line of descent and its framing together. Use a shift of lineage or a return to narrative as a boundary. |
| Poetry | Use a complete poem as the unit when its extent is identifiable. Follow the sustained pattern of lines, parallelism, refrain or formal opening and close. A poem can recount events. When event sequence and scene changes organize the passage, use the narrative criterion. Preserve a psalm's title unit with its numbered units. |
| Speech | Keep the occasion and audience identifiable. Divide a long speech at a clear change of topic or addressee, preserving the relationship to its narrative frame. |
| Prophecy | Keep a distinct oracle or vision with its framing and interpretation. Consider a break at a new oracle, vision or addressee. |
| Argument | Follow the question or claim through its reasoning and response. Break at a new problem or sustained turn in the argument. |

When forms are embedded, describe the role of the passage in its immediate
context and record the reason for the boundary. Use translation-independent
section IDs and record exact native endpoints for each witness. Treat a
numbering correspondence across editions as a separate mapping that needs
its own evidence.

Genesis uses an intermediate level because each broad story cycle contains
several connected movements. For example, the Joseph cycle groups the move
from the cistern to responsibility for the grain, the journeys that lead
to Joseph revealing his identity, and the family's settlement and farewells.
The intermediate groups keep these movements navigable while the leaves
identify individual scenes. Depth reflects the editorial structure of each
outline.

### Proposal format

The proposal identifies one of `s73.ref.gen`, `s73.ref.jhn`, `s73.ref.psa`,
`s73.ref.dan`, `s73.ref.exo`, `s73.ref.mat`, `s73.ref.lev`, `s73.ref.num`,
`s73.ref.deu`, `s73.ref.mrk`, `s73.ref.luk`, `s73.ref.jos`, `s73.ref.jdg`,
`s73.ref.rut`, `s73.ref.1sa`, `s73.ref.2sa`, `s73.ref.1ki`, `s73.ref.2ki`,
`s73.ref.1ch`, `s73.ref.2ch`, `s73.ref.ezr`, `s73.ref.neh`, `s73.ref.tob`,
`s73.ref.jdt`, `s73.ref.est`, `s73.ref.1ma` or `s73.ref.2ma`, status
`pending`, the WEBC witness tuple
`[edition, source, source revision, USFM SHA-256]`, a positive
revision number and a `predecessor_sha256` of the preceding accepted proposal
(`null` for revision 1). The `sections` array is in preorder. Each section
has `id`, `parent` (null at the root), `es` and `en`. Allocate a new
language-independent ID for a new section. Carry forward IDs when the
same sections get revised titles.

Release builders use the reference identities specified for their respective
releases.

The default public whole-Bible index uses Catholic presentation order per
[Catechism §120](https://www.vatican.va/archive/catechism_sp/p1s1c2a3_sp.html) in
[v0.6.19](../releases/v0.6.19.md): reorder complete book blocks only, with
**1–2 Maccabees** immediately after **Esther** and the **Malachi → Matthew →
Mark → Luke → John → Acts** transition. Editorial content retains v0.6.17
provenance. Reproduce with `sacra73.reference_presentation` from a source
directory containing the historical v0.6.17 outline bytes.

Each leaf needs inclusive `start` and `end` native locators such as
`GEN.1.1` and `GEN.1.31`. Resolve labels exactly, including any bridge,
segment suffix or structural locator. A cross-chapter leaf needs a
`boundary_note` explaining its editorial reason. Parents inherit the
ordered union of their children. Validation compares every leaf in
preorder against the next slice of the witness in raw byte order, including
empty and unnumbered units. An unknown endpoint, gap, overlap or incomplete
book aborts validation.

The approved Genesis proposal keeps its original identity and digest. John
keeps the accusation scene across JHN 7:53 and 8:1–11 in one leaf, with
the transition recorded in its boundary note. Psalms uses five editorial
parts and groups consecutive complete psalms. The resolver rejects any
leaf boundary within a psalm, including a cut between its title and first
numbered unit. The 138 native title units retain their opaque `u…` locators.
Daniel has canonical identity `DAN` and WEBC native book prefix `DAG`.
Its 14 chapters include the prayer and song in the furnace, Susanna, and
Bel and the dragon. The loader uses the native `DAG` locators throughout.

The Director independently accepted the v0.5.2 Joshua, Judges and Ruth
revision-1 proposals on 2026-12-18. Together they cover 1,361 native units: Joshua has 658 units in 51
leaves, Judges 618 in 50 and Ruth 85 in 7. All three books contain only
numbered units in the pinned witness. Joshua groups the allotment and
boundary lists by tribe. Judges names each judge the text identifies. Its
only cross-chapter leaf, JDG 7:16–8:3, keeps Ephraim's complaint with the
capture of Oreb and Zeeb that prompts it.

The Director independently accepted the v0.5.4 Samuel and Kings revision-1
proposals on 2026-12-18. They cover 3,040 native units in 241 terminal
sections: 1 Samuel 810 units in 50 leaves, 2 Samuel 695 in 49, 1 Kings 816
in 72 and 2 Kings 719 in 70. All four preserve the pinned native order
without gaps or overlaps. Samuel follows the literary movements of the
narrative; Kings retains the interleaved regnal order and identifies the
Elijah and Elisha cycles.

The Director independently accepted the v0.6.0 1 and 2 Chronicles, Ezra and
Nehemiah revision-1 proposals on 2026-12-19. They cover 2,450 native units in
190 terminal sections: 1 Chronicles 942 units in 70 leaves, 2 Chronicles
822 in 65, Ezra 280 in 25 and Nehemiah 406 in 30. All four books contain
only numbered units in the pinned witness and preserve its native order
without gaps or overlaps. The Chronicles genealogies are grouped by lineage
and tribe without dividing a list, and 2 Chronicles follows only the kings
of Judah in its own order. Ezra keeps the correspondence of chapter 4 in
its native position, and Nehemiah keeps its list of returnees separate
from the parallel list in Ezra 2.

The Director independently accepted the v0.6.1 Tobit, Judith and Esther
revision-1 proposals on 2026-12-19. They cover 788 native units in 78 terminal
sections: Tobit 244 units in 26 leaves, Judith 339 in 28 and Esther 205
in 24. All three books contain only numbered units in the pinned witness
and preserve its native order without gaps or overlaps. Tobit follows the
trials, journey, marriage, return and Raphael's revelation to Tobit's hymn
and testament. Judith keeps the campaign and siege in two navigable halves
before Judith's own action. Esther has canonical identity `EST` and WEBC
native book prefix `ESG`, like Daniel. Its Greek additions stay inside the
native units that contain them, such as Mordecai's dream in ESG 1:1, the
edicts in ESG 3:13 and 8:13, the prayers in ESG 4:18–47 and the
interpretation in ESG 10:4–14. Their titles identify them where the text
makes them distinct. The witness skips ESG 4:6, 9:5 and 9:30, and the
outline does not renumber them.

The Director independently accepted the v0.6.2 1 and 2 Maccabees
revision-1 proposals on 2026-12-19. They cover 1,479 native units in 133
terminal sections: 1 Maccabees 924 units in 79 leaves and 2 Maccabees 555
in 54. Both books contain only numbered units in the pinned witness, with
no native gaps, and preserve its native order without gaps or overlaps.
The two narratives are outlined independently. 1 Maccabees follows the
persecution under Antiochus Epiphanes, Mattathias's revolt and the
leadership of Judas, Jonathan and Simon. Titles name its letters,
treaties and poems in their native position, and leaves split them from
their narrative frame only where the text sets them apart. Its only
cross-chapter leaf, 1MA 15:37–16:10, keeps Cendebaeus's raids with their
defeat. 2 Maccabees keeps its two prefatory letters and the epitomist's
preface and epilogue in native position. Its narrative runs from
Heliodorus and the high-priestly crisis through the martyrdoms and
Judas's victories under Antiochus Epiphanes, the campaigns under
Antiochus Eupator, and Nicanor.

The Director independently accepted the v0.6.3 Job, Proverbs, Ecclesiastes
and Song of Songs revision-1 proposals on 2026-12-19. They
cover 2,324 native units in 159 terminal sections: Job 1,070 units in 63
leaves, Proverbs 915 in 52, Ecclesiastes 222 in 28 and Song of Songs 117
in 16. All four books contain only numbered units in the pinned witness
and preserve its native order without gaps or overlaps. Job keeps its
prose frame, the three dialogue cycles with Eliphaz, Bildad and Zophar in
the shape the witness presents, the wisdom poem, Job's final defence,
Elihu and the LORD's speeches. Proverbs follows the collections the text
marks (instructions 1–9, Solomon's proverbs, words of the wise, Hezekiah's
collection, Agur, Lemuel and the capable wife). Ecclesiastes keeps the
title, motto, the Teacher's reflections and the epilogue without an
imposed scheme. Song of Songs groups the lovers' poems by speaker changes
and refrains as the text marks them, without allegorical titles.

The Director independently accepted the v0.6.4 Wisdom and Sirach
revision-1 proposals on 2026-12-19. They cover 1,820 native units in 99
terminal sections: Wisdom 436 units in 33 leaves and Sirach 1,384 units in
66 leaves (including one structural unit in Sirach 51), without gaps or
overlaps in the pinned witness. Wisdom keeps its argument on justice and
immortality, royal exhortation, historical retrospectives and Exodus
contrasts as the text presents them. Sirach follows its instruction
collections, wisdom hymn, ancestor praise and closing prayer in native
order without imposing a single scheme across registers.

The Director independently accepted the v0.6.7 Isaiah revision-1 proposal on
2026-12-19. It covers 1,292 native units in 84 terminal sections without gaps
or overlaps in the pinned witness, following six broad literary movements the
text presents (Judah and Jerusalem; oracles against nations; woes before
Assyria's end; Hezekiah narratives; comfort and servant speeches; worship and
final vision) without speculative authorship labels. Scoped distribution is
approved under [S73-20261219-GROWTH-12](../releases/v0.6.7-structure-approval.json);
see [v0.6.7.md](../releases/v0.6.7.md). Release builders recognize
`s73.ref.isa` for this wave.

The Director independently accepted the v0.6.8 Jeremiah, Lamentations and
Baruch revision-1 proposals on 2026-12-19. They cover 1,364, 154 and 213
native units in 102, 11 and 12 terminal sections respectively without gaps or
overlaps in the pinned witness. Jeremiah respects discourse and narrative
transitions; Lamentations keeps distinct poems and acrostic stanzas in chapter
3; Baruch includes the Letter against idols within `BAR` chapter 6. Scoped
distribution is approved under
[S73-20261219-GROWTH-13](../releases/v0.6.8-structure-approval.json); see
[v0.6.8.md](../releases/v0.6.8.md). Release builders recognize `s73.ref.jer`,
`s73.ref.lam` and `s73.ref.bar` for this wave.

The Director independently accepted the v0.6.9 Ezekiel revision-1 proposal on
2026-12-19. It covers 1,273 native units in 90 terminal sections without gaps
or overlaps in the pinned witness, following vision, sign-act, oracle and
restoration movements the book presents without external outline sources.
Scoped distribution is approved under
[S73-20261219-GROWTH-14](../releases/v0.6.9-structure-approval.json); see
[v0.6.9.md](../releases/v0.6.9.md). Release builders recognize `s73.ref.ezk`
for this wave.

The Director independently accepted the v0.6.10 Hosea, Joel, Amos, Obadiah,
Jonah and Micah revision-1 proposals on 2026-12-19. They cover 590 native units
in 87 terminal sections without gaps or overlaps in the pinned witness. Hosea
honours symbolic marriage and cross-chapter promises; Joel includes
repentance, divine answer and the Spirit outpouring (2:28–32); Amos keeps
national oracles, Israel speeches and visions distinct; Obadiah stays a single
short indictment; Jonah follows narrative scenes; Micah respects
judgment–restoration transitions including Bethlehem and the covenant lawsuit.
Scoped distribution is approved under
[S73-20261219-GROWTH-15](../releases/v0.6.10-structure-approval.json); see
[v0.6.10.md](../releases/v0.6.10.md). Release builders recognize `s73.ref.hos`,
`s73.ref.jol`, `s73.ref.amo`, `s73.ref.oba`, `s73.ref.jon` and `s73.ref.mic`
for this wave.

The Director independently accepted the v0.6.11 Nahum, Habakkuk, Zephaniah,
Haggai, Zechariah and Malachi revision-1 proposals on 2026-12-19. They cover 460
native units in 79 terminal sections (106 new sections) without gaps or overlaps
in the pinned witness; none of these books has structural units. Zechariah
distinguishes the call to return, the night visions, the crowning of Joshua, the
fasting question and the two oracles; Malachi keeps native 4:1–6. Four
cross-chapter leaves are used (Habakkuk 1:12–2:1, Zechariah 12:10–13:1,
Malachi 2:17–3:5 and 3:13–4:3). Scoped distribution is approved under
[S73-20261219-GROWTH-16](../releases/v0.6.11-structure-approval.json); see
[v0.6.11.md](../releases/v0.6.11.md). Release builders recognize `s73.ref.nam`,
`s73.ref.hab`, `s73.ref.zep`, `s73.ref.hag`, `s73.ref.zec` and `s73.ref.mal`
for this wave.

The Director independently accepted the v0.6.12 Acts and Romans revision-1
proposals on 2026-12-19. They cover 1007 and 434 native units in 75 and 38
terminal sections (82 and 46 new sections) without gaps or overlaps in the
pinned witness; neither book has structural units. Acts preserves the narrative
movement from Jerusalem through Judea and Samaria, the Gentile missions, the
Jerusalem council, Paul's journeys, his trials and the preaching in Rome.
Romans preserves the argument in blocks 5–8, 9–11 and 12–15, with the WEBC
doxology at Romans 14:24–14:26 and an empty witness marker at 16:25 without
relabelling verses. Five cross-chapter leaves are used (four in Acts and one in
Romans). Scoped distribution is approved under
[S73-20261219-GROWTH-17](../releases/v0.6.12-structure-approval.json); see
[v0.6.12.md](../releases/v0.6.12.md). Release builders recognize `s73.ref.act`
and `s73.ref.rom` for this wave.

The Director independently accepted the v0.6.13 1 and 2 Corinthians, Galatians
and Ephesians revision-1 proposals on 2026-12-19. They cover 437, 257, 149 and
155 native numbered units in 34, 22, 14 and 14 terminal sections (111 sections
in all; 998 units) without gaps or overlaps in the pinned witness; none of the
four books has structural units. 1 Corinthians follows unity and issues in
communal life, resurrection and collection; 2 Corinthians follows
reconciliation, collection and defense of the apostolate; Galatians follows
justification, promise, freedom and life in the Spirit; Ephesians follows
blessing, reconciliation and unity, conduct and final exhortation. Three
cross-chapter leaves are used (two in 2 Corinthians and one in Ephesians).
Scoped distribution is approved under
[S73-20261219-GROWTH-18](../releases/v0.6.13-structure-approval.json); see
[v0.6.13.md](../releases/v0.6.13.md). Release builders recognize `s73.ref.1co`,
`s73.ref.2co`, `s73.ref.gal` and `s73.ref.eph` for this wave.

The Director independently accepted the v0.6.14 Philippians, Colossians and
1–2 Thessalonians revision-1 proposals on 2026-12-19. They cover 104, 95, 89 and
47 native numbered units in 18, 15, 10 and 8 terminal sections (80 sections in
all; 335 units) without gaps or overlaps in the pinned witness; none of the four
books has structural units. Philippians follows partnership in the gospel,
Christ's humility and final exhortations; Colossians follows the Christ-hymn,
fullness in Christ and new life; 1 Thessalonians follows thanksgiving, holiness
and hope amid grief; 2 Thessalonians follows consolation in suffering, the day of
the Lord and communal conduct. Three cross-chapter leaves are used (one in
Colossians and two in 1 Thessalonians). Scoped distribution is approved under
[S73-20261219-GROWTH-19](../releases/v0.6.14-structure-approval.json); see
[v0.6.14.md](../releases/v0.6.14.md). Release builders recognize `s73.ref.php`,
`s73.ref.col`, `s73.ref.1th` and `s73.ref.2th` for this wave.

The Director independently accepted the v0.6.15 1–2 Timothy, Titus, Philemon and
Hebrews revision-1 proposals on 2026-12-19. They cover 113, 83, 46, 25 and 303
native numbered units in 21, 16, 9, 6 and 41 terminal sections (119 sections in
all; 570 units) without gaps or overlaps in the pinned witness; none of the five
books has structural units. 1 Timothy follows instruction against false teaching
and church order; 2 Timothy exhorts faithfulness and God-breathed Scripture;
Titus addresses elders and sound conduct in Crete; Philemon pleads for
Onesimus; Hebrews follows the Son above the angels, the faithful high priest,
covenant and sacrifice, perseverance and final exhortations without assuming
Pauline authorship. No cross-chapter leaves are used. Scoped distribution is
approved under [S73-20261219-GROWTH-20](../releases/v0.6.15-structure-approval.json);
see [v0.6.15.md](../releases/v0.6.15.md). Release builders recognize
`s73.ref.1ti`, `s73.ref.2ti`, `s73.ref.tit`, `s73.ref.phm` and `s73.ref.heb`
for this wave.

The Director independently accepted the v0.6.16 James, 1–2 Peter, 1–3 John and
Jude revision-1 proposals on 2026-12-19. They cover 108, 105, 61, 105, 13, 14 and
25 native numbered units in 12, 14, 7, 14, 4, 4 and 5 terminal leaves (96
sections in all; 431 units) without gaps or overlaps in the pinned witness; none of
the seven books has structural units. James follows trials, lived faith and
communal conduct; 1 Peter follows living hope and conduct amid suffering; 2 Peter
follows exhortation, false teachers and the day of the Lord; 1 John follows
fellowship, love and confession; 2 and 3 John give distinct hospitality counsel;
Jude follows warning and closing exhortation. No cross-chapter leaves are used.
Scoped distribution is approved under
[S73-20261219-GROWTH-21](../releases/v0.6.16-structure-approval.json); see
[v0.6.16.md](../releases/v0.6.16.md). Release builders recognize `s73.ref.jas`,
`s73.ref.1pe`, `s73.ref.2pe`, `s73.ref.1jn`, `s73.ref.2jn`, `s73.ref.3jn` and
`s73.ref.jud` for this wave.

The Director independently accepted the v0.6.17 Revelation revision-1 proposal on
2026-12-19. It covers 404 native numbered units in 41 terminal leaves (51 sections
in all) without gaps or overlaps in the pinned witness; Revelation has zero
structural units. The outline distinguishes the inaugural vision, seven messages to
the churches, the throne and seals, trumpets, signs and conflict, bowls, judgment on
Babylon and final defeat, and new heavens with epilogue, without imposing a
denominational chronology; one cross-chapter leaf joins the little scroll and two
witnesses (`REV.10.1`–`REV.11.14`). Scoped distribution is approved under
[S73-20261219-GROWTH-22](../releases/v0.6.17-structure-approval.json); see
[v0.6.17.md](../releases/v0.6.17.md). Release builders recognize `s73.ref.rev` for
this wave.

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

Place all four proposal files beside the Genesis proposal to run the
full-witness integration check. It uses the isolated Compose fixture with
its own project, volume and loopback port. Its temporary review records
exercise the loader in the test cluster.

```sh
S73_REFERENCE_PROPOSAL="$PWD/.webc/genesis-reference-r1.json" \
S73_REFERENCE_USFM="$USFM_ARCHIVE" \
  uv run --no-sync pytest \
  tests/integration/test_database.py::test_reference_outline_full_source
```

## Loading several proposals

`reference_outline.load`, `alternative_outline.load` and
`native_outlines.load` each open their own transaction, so a caller can run
several of them inside one outer `conn.transaction()`. Every load defers the
section-to-revision key at its start, inserts the sections before their
revision row, then checks the key before it returns. A previous load in the
same outer transaction therefore cannot leave the key immediate and make the
next load fail. A failing proposal rolls back all earlier proposals in the
batch. Repeating the same batch verifies the stored records and inserts
nothing. Dry runs still roll back only their own savepoint.

```python
with conn.transaction():
    for proposal in proposals:
        loader = alt.load if isinstance(proposal, alt.Proposal) else ref.load
        loader(conn, books, proposal, review=reviews[proposal.digest()], dry_run=False)
```

`test_chained_outline_loads_are_atomic` covers this with synthetic books.
The private full-source `test_structure_batch_full_source` loads the seven
approved proposals in one transaction when `S73_REFERENCE_PROPOSAL`,
`S73_ALTERNATIVE_DIR` and `S73_REFERENCE_USFM` are set.

## Export gate

The operator gave human editorial approval to these revision-1 outlines on
2026-12-13. See the [pilot review notes](pilot-review.md) for the scope
and delegation of future editorial decisions.

The four revision-1 pilots received independent editorial acceptance and
scoped Director rights clearance under S73-20261212-REF-ALT-FP-01. Together
they contain 238 sections, including 208 leaves, and cover 5,541 native units.
For a single-pilot export, add `--review .webc/review.json --approval
.webc/rights.json --export .webc/new-bundle` to the preview command. Obtain
the rights file from the approving authority and keep it in trusted local
storage. Its required fields are:

| Field | Required value |
| --- | --- |
| `status` | `approved` |
| `outline` | The approved pilot outline ID |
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


## Cumulative bundle

The cumulative export stages one JSON section array and one Markdown tree
with four roots in pilot order (GEN, JHN, PSA, DAN). Stable section IDs
identify both each book and its descendants. JSON has the same field
allowlist as individual exports. The manifest binds the ordered list of
`{outline, revision, content_sha256}` entries to the pinned witness and
file digests. The NOTICE and checksum rules apply to the entire bundle.

The `stage_collection` Python API takes proposals in pilot order, books
parsed from the pinned archive, an independent review record keyed by
each outline ID, and a distinct authority-supplied approval record. For
this approval replace the single-pilot `outline` and `content_sha256`
fields with the exact ordered `revisions` array from the manifest design.
The remaining scope fields match the single-pilot approval. Any missing
pilot, clashing order, changed digest, missing review or incomplete
rights scope prevents staging. The exact four approved revisions may be staged under the [rights policy](rights.md).

### Exceptional bibliographic consultation

The pinned witness is the primary basis for original editorial divisions and
bilingual titles. Apply Sacra73's criteria and independent review first.
For a specific unresolved boundary or hierarchy, the Director may consult
legitimately accessible scholarly references, including the Navarra Bible
index, only as a punctual bibliographic aid. Do not copy or reconstruct its
titles, hierarchy or sequence, or use it as an input to automated generation.
Record the source, specific question and independent textual justification
when consulted. The historical Navarra index remains quarantined pending
rights clearance; this policy does not authorize use of that quarantined
material or distribution of third-party expression. No Navarra consultation
was needed for Exodus and Matthew in v0.4.6.
