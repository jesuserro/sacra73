# Roadmap

Each version needs Director review of its acceptance evidence before the next
dependent wave starts. A reviewed code revision and clearance for publishing
its artifacts are separate gates.

| Version | Scope and acceptance |
| --- | --- |
| v0.1 | Project foundations and governance. Preserve legacy bytes, document rights and architecture, and validate the exact commit. |
| v0.1.1 | Published. Legacy Markdown Recovery & Data Quality established a reproducible audit and released the approved project-authored bilingual catalogue. |
| v0.2 | PostgreSQL foundations. Verify PostgreSQL 19 and Liquibase, establish reproducible migrations, and test with Python, Psycopg, and pytest. |
| v0.2.1 | GitHub-first validation and lightweight main sentinel. Verify full rollout CI and measure eligible reuse on the next substantive PR. |
| v0.3 | Text. Ingest a cleared edition with reproducible checks and verified passage mappings. Publish early complete text distributions once canon coverage and redistribution rights are verified. |
| v0.4.0 | Published. Native Outlines & Versioning. Recover sparse edition-native structure with stable passage links, source evidence, rights and immutable reviewed revisions. |
| v0.4.1 | Published within v0.4.3. [S73 Reference Outline](reference-outline.md). Develop a translation-independent editorial outline in Spanish, then English. Pilot Genesis, John, Psalms and Daniel in that order. Require independent review before expansion. |
| v0.4.2 | Published within v0.4.3. [Alternative Outlines](alternative-outlines.md). Support reviewed literary, narrative and thematic structures with discontinuous or overlapping ranges. |
| v0.4.3 | Published. Cumulative release of v0.4.1 to v0.4.3. [Versioned Structural Fingerprints](fingerprints.md). Deterministically measure tree structure, depth, boundaries, density, coverage, branching, relative lengths and distributions. Version methods and results independently and reuse identical results. Prototype visualizations with real data. |
| v0.4.3.1 | Maintenance. Structural quality and reproducibility. Fix chained outline loads in one transaction, document [recovery and exact reproduction](recovery.md), record [pilot review notes](pilot-review.md) and correct stale status text. Code and documentation only: no new dataset, schema, edition or export. |
| v0.4.4 | Structural Observatory I. Add a private, versioned SVG and comparable summary over existing fingerprint v1 results. |
| v0.4.5 | Editorial Consolidation. Address pilot titles, boundaries and coverage notes through scoped proposals and independent review. |
| v0.4.6 | First expansion. Develop Exodus and Matthew proposals and validate their witness mappings, coverage and editorial decisions. |
| v0.4.7 | Pentateuch and Gospels completion. Complete and review the remaining books in these two groups. |
| v0.4.8 | Maintenance. Canonical authentication stability. Bind the canonical database only to loopback port 49340, keep disposable test ports dynamic, and document the private owner connection profile and connectivity check. Code and documentation only: no new dataset, schema, edition or export. |
| v0.5.0 | [Biblical Connections I](connections.md). Model directed links between witness-scoped native passages and validate source and target locators. Publish an original, partial Matthew dataset based only on cleared WEBC verse wording under a scoped rights decision. |
| v0.5.1 | [Relational Observatory I](connections.md). Project accepted connections as a private, versioned SVG and CSV with traceable inputs, visible unresolved links and stated partial coverage. Publish the v1 outputs under a scoped rights decision. |
| v0.5.2 | Joshua, Judges and Ruth. Original reference outlines, independently reviewed and published in the cumulative 14-reference bundle under a scoped rights decision. |
| v0.5.3 | [Biblical Connections II](connections.md). Add Mark as a second source book under the same evidence and rights gates. Project accepted datasets together in relational observatory display v2, keeping display v1 reproducible. Both are published under scoped rights decisions. |
| v0.5.4 | Published. Samuel and Kings. Original 1 and 2 Samuel and 1 and 2 Kings reference outlines (revision 1), independently reviewed and published in the cumulative 18-reference bundle under a scoped rights decision. |
| v0.6.0 | Published. Chronicles, Ezra and Nehemiah. Original 1 and 2 Chronicles, Ezra and Nehemiah reference outlines (revision 1), independently reviewed and published in the cumulative 22-reference bundle under a scoped rights decision. |
| v0.6.1 | Published. Tobit, Judith and Esther. Original reference outlines, independently reviewed and published in the cumulative 25-reference bundle under a scoped rights decision. |
| v0.6.2 | Published. 1 and 2 Maccabees. Original reference outlines, independently reviewed and published in the cumulative 27-reference bundle under a scoped rights decision. |
| v0.6.3 | Published. Job, Proverbs, Ecclesiastes and Song of Songs. Original reference outlines, independently reviewed and approved in the cumulative 31-reference bundle under a scoped rights decision. |
| v0.6.4 | Published. Wisdom and Sirach. Original reference outlines, independently reviewed and approved in the cumulative 33-reference bundle under a scoped rights decision. |
| v0.6.5 | Published. [Biblical Connections III](connections.md). Luke and John connection pilots and a four-Gospel relational observatory, independently reviewed and approved under scoped rights decisions. |
| v0.6.6 | Approved. Editorial consolidation audit of all 33 reference outlines (26 022 native units, 1 861 leaves), fingerprint v1, structural observatory v1 and four-Gospel connections/relational observatory under scoped decision S73-20261219-AUDIT-01. Audit report only; no new dataset distribution (see [v0.6.6 notes](../releases/v0.6.6.md)). |
| v0.6.7 | Approved (scoped). Isaiah reference outline (revision 1), independently reviewed and approved in the cumulative 34-reference bundle under S73-20261219-GROWTH-12; release rehearsal and GitHub publication are separate gates. |
| v0.6.8 | Approved-scoped. Jeremiah, Lamentations and Baruch (37 references); [GROWTH-13](../releases/v0.6.8-structure-approval.json). |
| v0.6.9 | Approved-scoped. Ezekiel reference outline revision 1 (38 references); [GROWTH-14](../releases/v0.6.9-structure-approval.json). GitHub publication and canonical activation are separate gates. |
| v0.6.10 | Approved-scoped. Hosea, Joel, Amos, Obadiah, Jonah and Micah (44 references); [GROWTH-15](../releases/v0.6.10-structure-approval.json). GitHub publication and canonical activation are separate gates. |
| v0.6.11 | Approved-scoped. Nahum, Habakkuk, Zephaniah, Haggai, Zechariah and Malachi (50 references; all 46 OT books and 4 Gospels); [GROWTH-16](../releases/v0.6.11-structure-approval.json). GitHub publication and canonical activation are separate gates. |
| v0.6.12 | Approved-scoped. Acts and Romans (52 references); [GROWTH-17](../releases/v0.6.12-structure-approval.json). GitHub publication and canonical activation are separate gates. |
| v0.6.13 | Approved-scoped. 1–2 Corinthians, Galatians and Ephesians (56 references); [GROWTH-18](../releases/v0.6.13-structure-approval.json). GitHub publication and canonical activation are separate gates. |
| v0.6.14 | Approved-scoped. Philippians, Colossians and 1–2 Thessalonians (60 references); [GROWTH-19](../releases/v0.6.14-structure-approval.json). GitHub publication and canonical activation are separate gates. |
| v0.6.15 | Approved-scoped. 1–2 Timothy, Titus, Philemon and Hebrews (65 references); [GROWTH-20](../releases/v0.6.15-structure-approval.json). GitHub publication and canonical activation are separate gates. |
| v0.6.16 | Approved-scoped. James, 1–2 Peter, 1–3 John and Jude (72 references); [GROWTH-21](../releases/v0.6.16-structure-approval.json). GitHub publication and canonical activation are separate gates. |
| v0.6.17 | Approved-scoped. Revelation (73 reference outlines); [GROWTH-22](../releases/v0.6.17-structure-approval.json). GitHub publication and canonical activation are separate gates. |
| v0.6.18 | Approved. Full-canon editorial audit (**73** references, **35 547** native positions); [AUDIT-02](../releases/v0.6.18-full-canon-audit.json) and [machine report](../releases/v0.6.18-audit-report.json). Audit-only; no forced revision. GitHub publication is a separate gate. Consider a semantic pilot only after operator decision. |
| v0.6.19 | Approved-scoped. Catholic presentation order for the default whole-Bible `reference-outline.md` and `reference-outline.json`; [PRESENTATION-01](../releases/v0.6.19-presentation-approval.json). Reorder-only; v0.6.17 editorial provenance and v0.6.18 audit pointers retained. GitHub publication is a separate gate. |
| v0.7.0 | [Study web code](../releases/v0.7.0.md). Synthetic checks and private dual-edition preview. Published datasets retain their existing scope. |
| v0.7.1 | [Code-only consolidation](../releases/v0.7.1.md). Edition-specific navigation and reusable study interface improvements. Private preview and synthetic checks remain the two build profiles. |
| v0.7.2 | [Public WEBC study site candidate](../releases/v0.7.2.md). Exact web-format rights cleared under S73-20261223-WEB-01; publication requires Director review. |
| v0.8.0 | [Public first Spanish Bible](../releases/v0.8.0.md). CC0 Torres Amat 1883–1884 (Emendatio 1.0.0) reader and search as the Spanish default beside WEBC, from a reproducible sanitized corpus under S73-20261223-TORRES-01. The canonical index is unchanged. Native, deep, OCR and semantic layers are deferred to later reviewed versions; publication requires Director review. |
| v0.8.1 | [Public download links](../releases/v0.8.1.md). Direct links below the home search to the already published Torres Amat, WEBC and canonical index JSON files, with licence, notice and checksum links. No new content; publication requires Director review. |
| v0.8.2 | [Optional public statistics](../releases/v0.8.2.md). Explicit local consent, generic section visits and three material-click events. Verify blocked collection and exact corpus preservation before Director review. |
| v0.9.0 | [Public structural atlas](../releases/v0.9.0.md). The `/atlas/` page shows the published v0.6.17 observatory v1 reference metrics over WEBC for 73 books under S73-20261223-ATLAS-01. Phase one of three; a heatmap follows in v0.9.1. Publication requires Director review. |
| v0.9.1 | [Structural similarity heatmap](../releases/v0.9.1.md). Phase two, descriptive reference-outline comparison; publication requires Director review. |
| v0.9.2 | [Biblical connections](../releases/v0.9.2.md). Reviewed directed passage links from four Gospels. Publication requires Director review. |
| v0.10.0 | [Lexical fingerprints](../releases/v0.10.0.md). Per-edition descriptive statistics; Dot scope approval pending. |
| v0.10.1 | [Textual similarity](../releases/v0.10.1.md). Same-edition TF-IDF cosine over 73 books per public witness. Dot scope approval pending. |
| v0.10.2 | [Explainable comparison](../releases/v0.10.2.md). Selected-pair word contributions within each edition. Dot scope approval pending. |
| v0.10.3 | [Optional statistics](../releases/v0.10.3.md). Nonmodal consent and generic visits to the two lexical Atlas sections. Dot review pending. |
| v0.10.4 | [Unified index](../releases/v0.10.4.md). Canonical index as the reader entry with whole-book edition links; `/read/` redirects. Dot review pending. |
| v0.10.5 | [Reader continuity](../releases/v0.10.5.md). Open the canonical path for a book or exact node and return from unique WEBC starts and full chapter matches. Dot review pending. |
| v0.10.7 | [Privacy preferences](../releases/v0.10.7.md). Equal choices in a fixed card and a public privacy page. Dot review pending. |
| v0.11.0 | [Public Torres NT native index](../releases/v0.11.0.md). Historical New Testament chapter index, 27 books and 260 chapters, at `/deep/torres/`. Dot review pending. |
| v0.11.1 | [Complete Torres Amat native index](../releases/v0.11.1.md). All 73 books and 1,334 chapters at `/deep/torres/`. Exact scoped Director approval recorded. |
| v0.11.2 | [Similarity exploration](../releases/v0.11.2.md). Ten nearest books per book on the structural and textual maps, using the published scores. Candidate pending Director review. |
| v0.11.3 | [Torres Amat omitted paratexts](../releases/v0.11.3.md). Four printed book Advertencias and three printed titles. Director-approved scope. |
| v0.12.4 | [Places Atlas](../releases/v0.12.4.md). Twelve places, sources and explicit unknowns. Schema 5 adds spatial and temporal assertions. Pending review. |
| v0.12.5 | [Native PostGIS](../releases/v0.12.5.md). Infrastructure only. [Schema 6](atlas-assertions.md) stores native `geometry(Geometry,4326)`. Canonical cutover remains a Director gate. |
| v0.12.6 | [Corpus and native index storage](../releases/v0.12.6.md). Schema 7 stores the approved Torres Amat corpus and printed index. Public web stays 0.12.4. Canonical activation remains a Director gate. |
| v0.12.7 | [Atlas layer storage](../releases/v0.12.7.md). Schema 8 stores the approved characters, events and places. Public web stays 0.12.4. Canonical activation remains a Director gate. |
| v0.13.0 | [Native navigation and Acts reconciliation](../releases/v0.13.0.md). Partial Atlas and directed citations, schema 8. Pending Director review. |
| v0.13.1 | [Individual Atlas pages and thematic landings](../releases/v0.13.1.md). 44 static fichas, compact indexes, local map and narrative event sequence. Pending Director review. |
| v0.13.2 | [Contemporary geography](../releases/v0.13.2.md). Offline Natural Earth basemap, one river course, one lake extent and one summit point. Pending Director review. |
| v0.13.3 | [Source-backed event chronology](../releases/v0.13.3.md). Ten attributed year assertions for six events; eight stay undated. Pending Director review. |
| v0.14.0 | [Four-layer Atlas graph](../releases/v0.14.0.md). Static explorer of people, events, places and native passages. Pending Director review. |
| v0.14.1 | [Childhood Atlas](../releases/v0.14.1.md). Thirteen partial identities from Matthew 1–2 and Luke 1–2. Pending Director review. |
| v0.14.2 | [Early ministry Atlas](../releases/v0.14.2.md). Fourteen partial identities from the start of the public ministry. Pending Director review. |
| v0.14.3 | [Galilee ministry Atlas](../releases/v0.14.3.md). Fourteen partial identities from the ministry in Galilee. Pending Director review. |
| v0.14.4 | [Bethany and Jericho Atlas](../releases/v0.14.4.md). Fourteen partial identities on the way to Jerusalem. Pending Director review. |
| v0.14.5 | [Existing relations](../releases/v0.14.5.md). Ten added passages in four existing places, one home for the Atlas totals and a batched deployment check. Pending Director review. |
| v0.14.6 | [Sicar and Galilee relations](../releases/v0.14.6.md). Eleven added passages in five existing places. Pending Director review. |
| v0.14.7 | [Public ministry encounters](../releases/v0.14.7.md). Five undated events and four linked passages in existing places. Pending Director review. |
| v0.14.8 | [Exodus, Horeb and Sinai](../releases/v0.14.8.md). Aaron, two unlocated mountains and two undated events. Pending Director review. |
| v0.14.9 | [Samuel, Saul and Goliath](../releases/v0.14.9.md). Three people, the unlocated valley of Elah, two undated events and one Bethlehem passage. Pending Director review. |
| v0.14.10 | [Egypt and Horeb](../releases/v0.14.10.md). Eleven passages in two existing places. Pending Director review. |
| v0.14.11 | [Jerusalem and the Temple](../releases/v0.14.11.md). Twelve passages in two existing places. Pending Director review. |
| v0.14.12 | [OpenBible.info geography](../releases/v0.14.12.md). Twenty-four uncertain locations for three existing places. Pending Director review. |
| v0.14.13 | [Judea, Samaria and Horeb](../releases/v0.14.13.md). Twelve passages in three existing places. Pending Director review. |
| v0.14.14 | [Bethlehem, Jericho, Sychar and Cana](../releases/v0.14.14.md). Seven modern points for four existing places. Pending Director review. |
| v0.12.1 | [Character Atlas pilot](../releases/v0.12.1.md). Four partial profiles with independently checked native ranges. Pending review and scoped rights decision. |
| v0.12.0 | [Acts connections pilot](../releases/v0.12.0.md). Eleven explicit quotations in Christological contexts. Director-approved scope. |
| Later | Entities and chronology. Introduce sourced people, places, timelines and related links. |
| Later | Themes and evidence. Record reviewed thematic assertions with passage-level evidence. |
| v0.9 | Metrics. Publish reproducible definitions, coverage, and calculations. |
| v0.10 | Multidimensional Fingerprints. Version and evaluate similarity methods and results. |
| v0.11 | Astro Study. Extend the study interface with reviewed semantic projections. |
| v0.12 | Visual Explorer. Expose traceable relationships in explorable views. |
| v0.13 | Connected experience. Link study and exploration with shared passage identity. |
| v1.0 | Stable release. Document compatibility and verify data integrity, usability, and reproducible delivery. |

The four approved fronts are editorial growth, structural observation,
biblical connections and relational observation, and semantic knowledge.
The semantic pilot and semantic observatory, previously planned as v0.6.0
and v0.6.1, are deferred beyond v0.6.6.
The later study and exploration experience remains outside this scope. Other new editions are deferred, including the Clementine Vulgate. Torres
Amat enters the public reader in v0.8.0 without native or deep layers. Multiedition structural consensus is also deferred. It requires
verified mappings, explicit missing data and review of source dependencies.
Later work includes red-letter presentation, tradition sources, and an API or
MCP interface.

## Status after v0.4.3

Every version through v0.4.3 is published. v0.4.1 and v0.4.2 were
integrated into the cumulative v0.4.3 release and have no tags of their own.
The Director activated the canonical database on 2026-12-12, after a
full-source backup and restore rehearsal, with the v0.4.0 native outline and
the seven revision-1 outlines. The published datasets are the
[reference outlines](reference-outline.md), the
[alternative outlines](alternative-outlines.md) and the
[structural fingerprints](fingerprints.md), under the scoped
[rights decision](rights.md). An AI reviewer independently reviewed the
pilots. On 2026-12-13 the operator approved all seven revision-1 indexes
editorially and delegated future editorial acceptance to the active Director
after independent proposal review. The [pilot review notes](pilot-review.md)
record the scope. New revisions and outputs require their own provenance and
rights decisions.

v0.4.3.1 acquires no source. "Candidate" in the
older release notes and changelog entries is historical wording from before
publication. The v0.4.3.1 technical manifest links the unchanged dataset
manifests and publishes no new dataset.

## v0.1.1 acceptance and rights gate

Preserve the historical Markdown byte-for-byte. Produce a reproducible
inventory and classify anomalies with path and line evidence. The 373
double-prefix matches and six nonconsecutive numeral matches are heuristic
observations. Confirm each proposed correction against evidence before
applying it to a derived representation. Keep unresolved cases visible.
Validate the catalogue against all 73 canonical books and verify stable,
unique identifiers, metadata provenance, and clearance before public export.
The Director approved the [legacy audit](legacy.md) and cleared the pinned
[bilingual catalogue](catalogue.md) metadata for CC0-1.0 and public CSV and JSON
distribution on 2026-12-09. The [v0.1.1 release](https://github.com/jesuserro/sacra73/releases/tag/v0.1.1)
publishes catalogue dataset 0.1.0. The EUNSA rights request is pending.
Exclude Navarra-derived text, unidentified John extracts, and legacy
copyrighted editorial content from packages and releases.

## Data and technical releases

Data releases are cumulative snapshots of cleared material, starting with the
book catalogue and adding complete text distributions in v0.3 once cleared.
Keep distinct versions for technical and data releases. Each technical
release manifest links to compatible data release manifests with artifact
versions and checksums. Data manifests record coverage, source revisions,
attributions, and rights. GitHub Releases is the primary distribution channel.
GHCR is optional for container artifacts.

## v0.2 foundation

The [PostgreSQL operations guide](postgresql.md) records the verified pins,
isolation, migration and restore commands. The [v0.2.0 technical
manifest](../releases/v0.2.0.json) references the published catalogue.
The Director activates the single canonical WSL Docker instance after review.
NAS copies are deferred pending recovery, as [recovery](recovery.md) notes. CI uses its own disposable
Compose project and volume. Neon remains an optional later deployment choice.
