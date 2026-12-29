# Sacra73

**Sacred Scripture. Living Tradition.**

Sacra73 (S73), formerly CatholicBible, is an independent, open Scripture
study project with a traditionalist Roman Catholic editorial perspective.
It has no official Church affiliation or endorsement. Its scope is the 73
books of the Catholic canon. It will
represent existing Scripture editions and structured relationships in
PostgreSQL 19 and publish reviewed releases for static delivery. The project
does not produce a new Bible translation.

Planned open projections include PostgreSQL databases, SQL, Markdown, plain
text, CSV, JSON, and Obsidian vaults. Each projection will carry its source,
version, and rights information. See the [roadmap](docs/roadmap.md).

## Current status

At [sacra73.com](https://sacra73.com/), the [canonical index](https://sacra73.com/deep/)
is the default starting point for reading all 73 books in Spanish (Torres Amat)
and English (WEBC).

The latest published release, [v0.11.0](releases/v0.11.0.md), adds the
[Spanish Torres Amat native index](https://sacra73.com/deep/torres/) for all
27 New Testament books and 260 chapters. The
[v0.11.1 candidate](releases/v0.11.1.md) extends it to all 73 books and 1,334
chapters and is pending Director approval.

## Earlier releases

[v0.1.1](https://github.com/jesuserro/sacra73/releases/tag/v0.1.1) published the
English and Spanish [book catalogue](docs/catalogue.md) under CC0-1.0.
Run `uv sync --locked` and use `make audit` for JSON audit findings or
`make catalogue` to build the catalogue locally under `dist/catalogue/`.

The [v0.2.0 release](releases/v0.2.0.md) adds PostgreSQL migrations,
an isolated database test and an approved catalogue loader. The
[operations guide](docs/postgresql.md) covers Director activation and
private backups. The [v0.2.1 release](releases/v0.2.1.md) adopts GitHub-first CI.
The [v0.3.0 release notes](releases/v0.3.0.md) describe WEBC dataset 0.2.0:
73 books, 1,328 chapters, 35,408 numbered units and 139 unnumbered native units.
See the [download and query guide](docs/webc-downloads.md) for the approved
formats, rights, integrity checks and restoration instructions.

v0.4.0 to v0.4.3 added native outlines, four reference outlines, three
alternative outlines and seven structural fingerprints, published under a
scoped rights decision (see the [rights policy](docs/rights.md)). The
[recovery guide](docs/recovery.md) explains how to restore the private inputs
and reproduce the v0.4.3 bundle exactly. The [pilot review notes](docs/pilot-review.md)
record caveats and the operator's 2026-12-13 editorial approval of all seven
revision-1 outlines. Future proposals require independent review and Director
editorial acceptance. The [structural observatory](docs/fingerprints.md)
offers an opt-in private SVG and CSV preview.
The [v0.7.0 study web](releases/v0.7.0.md) and [v0.7.1 consolidation](releases/v0.7.1.md)
are code-only. The dual-edition study preview uses pinned operator-held inputs
in private mode. The synthetic profile uses invented fixtures for reproducible
checks. Published dataset releases retain their existing rights and formats.
The [v0.7.2 public WEBC study site](releases/v0.7.2.md) builds from exact published
assets under scoped web-format clearance. See [offline reproduction](web/README.md).
The [v0.8.0 public Spanish study site](releases/v0.8.0.md) adds the CC0 Torres
Amat 1883–1884 edition (Emendatio 1.0.0) as the default Spanish reader and
search, built from a sanitized, checksum-pinned corpus that
`python -m sacra73.torres_public` reproduces from the publisher file. The
canonical index retained its WEBC links.

The [v0.8.1 release](releases/v0.8.1.md) adds direct links from the public
home page to those already published Torres Amat, WEBC and canonical index
files, with their licences, notices and checksums.
The [v0.8.2 release](releases/v0.8.2.md) adds optional public statistics
with explicit consent and section-level pageviews and material-click counts.

The [v0.9.0 release](releases/v0.9.0.md) adds a public structural atlas of
the canonical index from the published structural observatory v1 values.
The [v0.9.1 release](releases/v0.9.1.md) adds a public structural similarity
heatmap over the 73 reference outlines. The [v0.9.2 release](releases/v0.9.2.md)
adds reviewed biblical connections from the four Gospels.

The [v0.10.0 release](releases/v0.10.0.md) adds [lexical fingerprints](docs/lexical.md)
for both public editions. [v0.10.2](releases/v0.10.2.md) explains selected
pairs in the [textual similarity heatmap](docs/text-similarity.md) within each
edition. [v0.10.3](releases/v0.10.3.md) adds a nonmodal consent strip and
optional section statistics for both lexical Atlas pages.

[v0.10.4](releases/v0.10.4.md) makes the canonical index the single entry
to the readers and redirects `/read/` to it. [v0.10.5](releases/v0.10.5.md)
opens the reader’s book in the canonical index and restores exact WEBC
unit and chapter matches.

## Historical indexes and rights

- English paths: [general index](en/index.md), [book list](en/books.md),
  [Genesis](en/Gn/index.md), [John](en/Jn/Jn-index.md)
- Spanish paths: [general index](es/index.md), [book list](es/books.md),
  [Genesis](es/Gn/Gn-index.md), [John](es/Jn/Jn-index.md)

Source archives omit the historical `en/` and `es/` trees. These links require
the repository, where the files remain tracked and accessible in Git history.

Official whole-Bible S73 Reference Outline index (Catholic presentation order,
[v0.6.19](releases/v0.6.19.md)):

- [reference-outline.md](https://github.com/jesuserro/sacra73/releases/download/v0.6.19/reference-outline.md)
- [reference-outline.json](https://github.com/jesuserro/sacra73/releases/download/v0.6.19/reference-outline.json)

The [legacy inventory](docs/legacy.md) explains the contents and their limits.
The [rights policy](docs/rights.md) defines the terms for new work and the
clearance required before inherited content can enter a release. The
[historical MIT notice](LICENSE) is preserved.

See [Contributing](CONTRIBUTING.md) to work on the project.
