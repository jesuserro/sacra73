# Pilot structure review notes

These notes record factual observations from reading the four reference
previews, the three alternative previews and the structural fingerprint SVG
published in v0.4.3. An AI implementation worker wrote them on 2026-12-12.
Human editorial acceptance was pending when the notes were written on
2026-12-12. On 2026-12-13 the operator gave human editorial approval to all
four reference and three alternative revision-1 indexes. The operator
delegated future editorial acceptance to the active Director after
independent proposal review. Exact provenance and rights decisions remain
separate.

Nothing here changes an accepted revision. The seven revision-1 proposals,
their digests and the published bytes stay as approved. Each suggestion is
for a possible later revision, which would need its own proposal, independent
review and rights decision. The notes do not support expanding to all 73
books.

## Reference pilots

| Pilot | Native units | Leaves | Tree depth | Units per leaf (min / median / max) |
| --- | --- | --- | --- | --- |
| Genesis | 1,533 | 74 | 3 | 3 / 20.5 / 43 |
| John | 879 | 44 | 2 | 5 / 17 / 52 |
| Psalms | 2,599 (2,461 numbered, 138 titles) | 56 | 2 | 17 / 43 / 198 |
| Daniel (`DAG`) | 530 | 34 | 2 | 4 / 14.5 / 40 |

Observations:

- Every section has a Spanish and an English title for one stable ID. The
  titles are descriptive and original. They read as plain phrases, not source
  headings. The English forms follow WEB spellings (Beersheba, Mamre) and the
  Spanish forms follow Catholic spellings (Berseba, Mamré, Abrahán), so each
  language is internally consistent while the two differ.
- Leaves are scene-sized in Genesis, John and Daniel, but uneven. Genesis has
  a three-unit leaf for the seventh day and John a five-unit leaf for the
  burial, next to 40-unit leaves. These sizes follow the text and are not
  errors.
- Genesis has one more level than the other pilots, so depth is not
  comparable across books. A later method should document this or normalize it.

### Psalms grouping

The five parts match the five traditional books of the Psalter, ending at
Psalms 41, 72, 89, 106 and 150. The 56 leaves group the 150 psalms in
consecutive runs: four leaves hold one psalm, the median holds three and the
largest holds five. Psalm 119 stands alone as a 176-verse leaf.

- A group title describes the run, so one stable section ID covers several
  psalms (for example, the leaf for Psalms 22 to 24). A reader cannot address
  Psalm 23 alone through the reference outline.
- Titles combine the themes of unlike psalms (Psalms 3 to 5, 6 to 7,
  8 to 10). The grouping is a defensible editorial judgment. It is thematic
  and not a form-critical classification.
- Each psalm's native title unit (`u…` locator) stays in the same leaf as its
  verses, as the resolver requires.
- The pinned witness numbers psalms by the Hebrew system. Some Spanish
  editions use the Greek and Latin numbering, so Spanish readers would see
  different numbers for many psalms. No mapping exists in this dataset.

### Daniel and John

- The Daniel root title is `Daniel / Daniel` and uses the `DAG` locators of
  the 14-chapter Greek form. It includes the prayer of Azariah and the song of
  the three (3:24 to 3:90), Susanna (13) and Bel and the dragon (14). The
  third part groups Susanna with Bel and the dragon. The root title does not
  tell a reader that the witness contains these additions.
- John's root title is `Juan / John`. One leaf title says that John
  "declares his mission", where the English says that he "describes" it. Two
  leaves are about John the Baptist (1:19 to 1:34 and 3:22 to 3:36), and both
  titles say only "Juan" or "John" beneath a root of the same name.
- The accusation scene at 7:53 to 8:11 forms one leaf across a chapter
  boundary, with a boundary note, as the proposal records.

## Alternative outlines

| Outline | Kind | Declared overlap | Covered units | Coverage |
| --- | --- | --- | --- | --- |
| `s73.alt.gen.narrative-of-promise` | narrative | no | 98 of 1,533 | 6.4% |
| `s73.alt.jhn.signs` | literary | yes | 169 of 879 | 19.2% |
| `s73.alt.psa.theme-refuge` | thematic | no | 55 of 2,599 | 2.1% |

- The alternatives are samples. Their method notes describe selection, but their root titles
  ("Promise and descendants in Genesis", "Refuge in the Psalms") read as if
  they were complete treatments. The Psalms outline selects four psalms (27,
  46, 57, 91), so it omits many psalms that deal with refuge.
- The John outline declares its overlap and has an actual one. John 11:20 to
  11:27 and 11:38 to 11:42 belong to both the raising narrative and the
  speech about belief. Sections 006 and 007 overlap. The other two outlines
  declare no overlap and have none.
- Selections are discontinuous, and the native locators keep each range
  explicit.

## Fingerprint SVG

I could not render the SVG, because the host has no rasterizer or browser
and I installed none. I parsed its geometry and text instead, and I did not
look at the picture. The Director should confirm the visual appearance in a
browser.

Parsed from the exact published `fingerprints.svg`:

- The canvas is 1000 by 735 pixels on a dark background, with 300
  rectangles. 281 carry a section tooltip and 19 are background strips for
  gaps.
- There are seven blocks, in order: Genesis, John, Psalms, Daniel, then the
  three alternatives. Each has one row per tree depth, four for Genesis, three
  for John, Psalms and Daniel, and two for each alternative.
- Segments cycle through four hues at 0.72 opacity. Overlap appears as a
  blend where two translucent segments share a row, which occurs only for the
  John alternative.
- Each block spans the witness book, so the alternatives show their gaps as
  background. The narrowest segment is 1.79 pixels wide (three of 1,533
  units).
- Section IDs and offsets appear only in hover tooltips. The picture has no
  printed section labels, no legend and no long description beyond its title.

### The `Private · HOLD` label

The header reads `Private · HOLD | Native unit axis · Rows by depth ·
Translucent segments`. That text is a leftover of the private prototype
stage. It does not describe the artifact's current status. The approved
SVG, with SHA-256
`b1ca7b7e6e2473eb79f967c9a1bae926e3e39ec7b66d7293a3b8f76b6db1014b`, was
cleared and published in v0.4.3 with the label inside it. Rights status
lives in the [rights policy](rights.md) and the
[source registry](sources.toml), not in the picture. Editing the label
would change the pinned bytes, so the label stays. The separate observatory
display v1 uses a neutral heading with fingerprint method v1. Its SVG and CSV
remain private pending exact rights clearance.

## Suggested later revisions

These are optional, none is applied, and each needs its own review.

1. Psalms: split the multi-psalm leaves so each psalm has an ID, or add a
   psalm-level index. Plan a Greek and Latin numbering map with the
   Spanish and Latin editions.
2. Alternatives: add a selectivity note to the metadata or the titles, and
   report coverage next to each title.
3. John: name John the Baptist in the two leaf titles and align the Spanish
   and English verbs.
4. Daniel: note the Greek additions in the root metadata.
5. Genesis: record why it has an extra level, or normalize the depth.
6. Consider printed section labels after reviewing the separate display v1,
   which provides a legend, accessible description and neutral heading.
