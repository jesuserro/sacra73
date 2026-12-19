# SPDX-License-Identifier: Apache-2.0
"""Project accepted S73 Biblical Connections as a private relational observatory.

The only input is an accepted connections dataset: either the exact published
``connections.json`` verified by hash, or the reviewed proposal validated by
:mod:`sacra73.connections`, which must regenerate those exact bytes. Outputs
are a deterministic SVG and CSV of source-book to target-book link counts by
relation, confidence and resolution. Unresolved links stay visible.

Method ``s73.obs.relational`` and its display are versioned independently of
the data. Display v1 projects one accepted dataset. Display v2 projects
several accepted datasets, one section per source book in canon order, with
each dataset's digests and decision and the incremental source coverage; its
counting rules are those of method v1. Outputs are private until a Director
decision binds their exact hashes; staging fails closed without that approval.
"""

import argparse
import csv
import io
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from html import escape
from pathlib import Path
from typing import Any, cast

from sacra73 import connections as xref
from sacra73 import webc
from sacra73.catalogue import load_books
from sacra73.fingerprint import Algorithm, canonical
from sacra73.reference_outline import json_bytes, require_export_approval, unique_fields

NAME = "S73 Relational Observatory"
METHOD = Algorithm(
    "s73.obs.relational",
    1,
    (
        "Input only an accepted connections dataset whose exact published JSON "
        "bytes match an accepted SHA-256.",
        "Group links by source book and target book. A mapped link counts for "
        "the book of its target range. An unresolved link counts for the book it "
        "names, or for an explicit canon-level unresolved group.",
        "Count links per group by relation, by confidence for mapped links, and "
        "by resolution. Unresolved links carry no confidence.",
        "Count distinct native source and target locators per group and overall.",
        "Order groups by canon position, with the canon-level unresolved group "
        "last, then a total row.",
        "Exclude source wording, evidence text and unresolved claims. Counts "
        "describe a partial selection and are not a measure of importance.",
    ),
)
DISPLAY_VERSION = 1
# Display v2: one section per accepted dataset; the counting rules are method v1.
MULTI_DISPLAY_VERSION = 2
DISPLAYS = (DISPLAY_VERSION, MULTI_DISPLAY_VERSION)
SVG = "relational-observatory.svg"
CSV = "relational-observatory.csv"
PAYLOAD = (SVG, CSV, "NOTICE.txt")
CONFIDENCE = ("high", "medium", "low")
CLASSES = (*CONFIDENCE, "unresolved")
RELATIONS = tuple(sorted(xref.RELATIONS))
RESOLUTIONS = tuple(sorted(xref.RESOLUTIONS))
LINK_FIELDS = {
    "id",
    "direction",
    "relation",
    "source",
    "target",
    "target_key",
    "unresolved",
    "resolution",
    "confidence",
    "evidence",
}
RANGE_FIELDS = {"passage", "range", "native_locators"}
CANON = {
    book["id"]: book["position"]
    for book in load_books(Path(webc.__file__).with_name("books.tsv").read_bytes())
}


@dataclass(frozen=True)
class Accepted:
    """An accepted connections revision and the decision that published it."""

    dataset: str
    revision: int
    content_sha256: str
    coverage: str
    decision: str


# Exact published connections.json bytes of accepted revisions.
ACCEPTED = {
    "11b088088a1983b35cc6efc7d1d50dcbc6f042c9f733e0a5691cc5d9c5ba49d2": Accepted(
        "s73.xref.mat",
        1,
        "50287ec3ef0307f5b890f2b47caa27032ab1ae88e0536d7f817d071515cbf83f",
        "partial",
        "S73-20261218-CONNECTIONS-01",
    ),
    "3669ade0ef8652bf53daa3f59beedef80c4b4415232df9f9df1e5aaeb43e7092": Accepted(
        "s73.xref.mrk",
        1,
        "f5af9cef2acb6c9ea0552222b8e69816282485b237475efc4e3ed95a6afa87fa",
        "partial",
        "S73-20261218-CONNECTIONS-02",
    ),
    "4217839b7868dc9a6b90b16515ae2fe4e91a96819af85b8f71fcfa8e27ab1611": Accepted(
        "s73.xref.luk",
        1,
        "83ec4b5fa3330249b165f59cb206eb12aad7b4786349f18e6b52d5783bea2548",
        "partial",
        "S73-20261219-CONNECTIONS-03",
    ),
    "075d3496a452d503afaf1b2a66ff4fd68f6c0834d9f2e8f70dcd60ebaed2d683": Accepted(
        "s73.xref.jhn",
        1,
        "27b806ef263a4e024b12677ee4d60384a3fac92c4457ea10bf53c2a50a762331",
        "partial",
        "S73-20261219-CONNECTIONS-04",
    ),
}
SHA256 = re.compile(r"[0-9a-f]{64}")


def load_registry(raw: bytes) -> dict[str, Accepted]:
    """Parse an explicit trusted registry of accepted revisions.

    The Director supplies it to stage a revision accepted after this code was
    pinned. It maps exact ``connections.json`` SHA-256 values to accepted
    revisions and adds to :data:`ACCEPTED`; it can never change a pinned entry.
    """
    data = json.loads(raw, object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or not data:
        raise ValueError("expected a non-empty registry object")
    found: dict[str, Accepted] = {}
    fields = {"dataset", "revision", "content_sha256", "coverage", "decision"}
    for sha, value in cast(dict[str, object], data).items():
        if not SHA256.fullmatch(sha) or not isinstance(value, dict):
            raise ValueError("registry keys are connections SHA-256 values")
        item = cast(dict[str, object], value)
        if item.keys() != fields:
            raise ValueError(f"{sha}: unexpected registry fields")
        meta = Accepted(**cast(dict[str, Any], item))
        if (
            meta.dataset not in xref.SOURCE_BOOKS
            or type(meta.revision) is not int
            or meta.revision < 1
            or not isinstance(cast(object, meta.content_sha256), str)
            or not SHA256.fullmatch(meta.content_sha256)
            or meta.coverage not in xref.COVERAGE
            or not isinstance(cast(object, meta.decision), str)
            or not meta.decision.strip()
        ):
            raise ValueError(f"{sha}: malformed registry entry")
        found[sha] = meta
    return trusted(found)


def trusted(extra: dict[str, Accepted]) -> dict[str, Accepted]:
    """Merge extra accepted revisions with the pinned ones, failing closed."""
    merged = dict(ACCEPTED)
    for sha, meta in extra.items():
        if merged.setdefault(sha, meta) != meta:
            raise PermissionError("HOLD: registry conflicts with a pinned revision")
    revisions = [(meta.dataset, meta.revision) for meta in merged.values()]
    if len(set(revisions)) != len(revisions):
        raise PermissionError("HOLD: one accepted payload per dataset revision")
    return merged


@dataclass(frozen=True)
class Observation:
    id: str
    relation: str
    resolution: str
    confidence: str | None
    source: tuple[str, ...]
    target: tuple[str, ...]
    group: str


@dataclass(frozen=True)
class Input:
    accepted: Accepted
    connections_sha256: str
    source_book: str
    links: tuple[Observation, ...]


def book_of(locator: str) -> str:
    return locator.split(".", 1)[0]


def locators(value: object, what: str) -> tuple[str, ...]:
    if not isinstance(value, dict):
        raise ValueError(f"{what}: malformed range")
    item = cast(dict[str, object], value)
    found = item.get("native_locators")
    if (
        item.keys() != RANGE_FIELDS
        or not isinstance(found, list)
        or not found
        or not all(isinstance(x, str) for x in cast(list[object], found))
    ):
        raise ValueError(f"{what}: malformed range")
    result = tuple(cast(list[str], found))
    if len({book_of(x) for x in result}) != 1 or book_of(result[0]) not in CANON:
        raise ValueError(f"{what}: range must lie in one canon book")
    return result


def read_published(raw: bytes, accepted: dict[str, Accepted] = ACCEPTED) -> Input:
    """Parse exact accepted ``connections.json`` bytes; anything else fails."""
    sha = webc.digest(raw)
    if sha not in accepted:
        raise PermissionError("HOLD: input is not an accepted connections dataset")
    meta = accepted[sha]
    book = xref.SOURCE_BOOKS[meta.dataset]
    items = json.loads(raw, object_pairs_hook=unique_fields)
    if not isinstance(items, list) or not items:
        raise ValueError("expected a non-empty list of links")
    links: list[Observation] = []
    for number, value in enumerate(cast(list[Any], items), 1):
        what = f"link {number}"
        if not isinstance(value, dict) or value.keys() != LINK_FIELDS:
            raise ValueError(f"{what}: unexpected fields")
        link = cast(dict[str, Any], value)
        if (
            not isinstance(link["id"], str)
            or not link["id"].startswith(f"{meta.dataset}.")
            or link["direction"] != xref.DIRECTION
            or link["relation"] not in xref.RELATIONS
            or link["resolution"] not in xref.RESOLUTIONS
        ):
            raise ValueError(f"{what}: unexpected identity, direction or class")
        source = locators(link["source"], f"{what} source")
        if book_of(source[0]) != book:
            raise ValueError(f"{what}: source must lie in {book}")
        if link["resolution"] == "mapped":
            if link["unresolved"] is not None or link["confidence"] not in CONFIDENCE:
                raise ValueError(f"{what}: a mapped link needs a confidence")
            target = locators(link["target"], f"{what} target")
            group = book_of(target[0])
        else:
            claim = link["unresolved"]
            if (
                link["target"] is not None
                or link["confidence"] is not None
                or not isinstance(claim, dict)
                or cast(dict[str, object], claim).keys() != {"book", "claim"}
            ):
                raise ValueError(f"{what}: malformed unresolved link")
            named = cast(dict[str, object], claim)["book"]
            if named is not None and named not in CANON:
                raise ValueError(f"{what}: unknown unresolved book")
            target = ()
            group = "" if named is None else cast(str, named)
        links.append(
            Observation(
                link["id"],
                link["relation"],
                link["resolution"],
                link["confidence"],
                source,
                target,
                group,
            )
        )
    if len({link.id for link in links}) != len(links):
        raise ValueError("duplicate link IDs")
    return Input(meta, sha, book, tuple(links))


def from_proposal(
    proposal: xref.Proposal,
    books: list[webc.Book],
    review: xref.Review,
    accepted: dict[str, Accepted] = ACCEPTED,
) -> Input:
    """Validate a reviewed proposal and require its exact accepted JSON bytes."""
    review.accepted_date(proposal)
    tree = xref.validate(proposal, books)
    raw = xref.payload(tree)["connections.json"]
    meta = accepted.get(webc.digest(raw))
    if meta is None or (
        meta.dataset,
        meta.revision,
        meta.content_sha256,
        meta.coverage,
    ) != (proposal.dataset, proposal.revision, proposal.digest(), proposal.coverage):
        raise PermissionError("HOLD: proposal is not an accepted connections revision")
    return read_published(raw, accepted)


@dataclass(frozen=True)
class View:
    """Accepted inputs in source-book canon order and the display projecting them."""

    inputs: tuple[Input, ...]
    display: int

    def __post_init__(self) -> None:
        if self.display not in DISPLAYS or not self.inputs:
            raise ValueError("unknown display version or no input")
        if self.display == DISPLAY_VERSION and len(self.inputs) != 1:
            raise ValueError("display v1 projects exactly one dataset")
        datasets = {data.accepted.dataset for data in self.inputs}
        books = [data.source_book for data in self.inputs]
        if len(datasets) != len(self.inputs) or len(set(books)) != len(books):
            raise ValueError("one accepted revision per dataset and source book")
        if books != sorted(books, key=CANON.__getitem__):
            raise ValueError("inputs must follow source-book canon order")

    @property
    def links(self) -> tuple[Observation, ...]:
        return tuple(link for data in self.inputs for link in data.links)


def multi(inputs: Sequence[Input]) -> View:
    """Project several accepted datasets with display v2."""
    order = sorted(inputs, key=lambda data: CANON[data.source_book])
    return View(tuple(order), MULTI_DISPLAY_VERSION)


def as_view(data: "Input | View") -> View:
    return data if isinstance(data, View) else View((data,), DISPLAY_VERSION)


@dataclass(frozen=True)
class Row:
    kind: str
    target_book: str
    links: tuple[Observation, ...]

    def count(self, field: str, value: str) -> int:
        return sum(getattr(link, field) == value for link in self.links)

    def units(self, field: str) -> int:
        return len({x for link in self.links for x in getattr(link, field)})


def rows(data: Input, total: str = "total") -> list[Row]:
    groups = sorted(
        {link.group for link in data.links},
        key=lambda group: (group == "", CANON.get(group, 0)),
    )
    result = [
        Row(
            "target-book" if group else "unresolved-canon",
            group,
            tuple(link for link in data.links if link.group == group),
        )
        for group in groups
    ]
    return [*result, Row(total, "", data.links)]


def summary(data: Input) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        (
            "method",
            "method_version",
            "display_version",
            "dataset",
            "revision",
            "content_sha256",
            "connections_sha256",
            "witness",
            "witness_revision",
            "coverage",
            "source_book",
            "row",
            "target_book",
            "links",
            *(f"relation_{x.replace('-', '_')}" for x in RELATIONS),
            *(f"confidence_{x}" for x in CONFIDENCE),
            *(f"resolution_{x}" for x in RESOLUTIONS),
            "source_units",
            "target_units",
        )
    )
    meta = data.accepted
    for row in rows(data):
        writer.writerow(
            (
                METHOD.id,
                METHOD.version,
                DISPLAY_VERSION,
                meta.dataset,
                meta.revision,
                meta.content_sha256,
                data.connections_sha256,
                webc.SOURCE,
                webc.REVISION,
                meta.coverage,
                data.source_book,
                row.kind,
                row.target_book,
                len(row.links),
                *(row.count("relation", x) for x in RELATIONS),
                *(row.count("confidence", x) for x in CONFIDENCE),
                *(row.count("resolution", x) for x in RESOLUTIONS),
                row.units("source"),
                row.units("target"),
            )
        )
    return out.getvalue().encode()


def link_class(link: Observation) -> str:
    return (
        "unresolved" if link.resolution == "unresolved" else cast(str, link.confidence)
    )


def plural(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"


def cell(link: Observation, x: int, y: int, width: int) -> str:
    kind = link_class(link)
    span = f"{link.source[0]}..{link.source[-1]}"
    if link.target:
        about = f"{span} to {link.target[0]}..{link.target[-1]}, {kind} confidence"
        fill = "#3e4c59" if kind == "high" else f"url(#{kind})"
        style = f'fill="{fill}" stroke="#1f2933"'
    else:
        about = f"{span}, unresolved: no target range"
        style = 'fill="#ffffff" stroke="#1f2933" stroke-dasharray="3 2"'
    return (
        f'<rect x="{x}" y="{y}" width="{width}" height="16" {style}>'
        f"<title>{escape(link.id)} · {link.relation} · {escape(about)}</title></rect>"
    )


DEFS = (
    "<defs>",
    '<pattern id="medium" width="6" height="6" patternUnits="userSpaceOnUse">'
    '<rect width="6" height="6" fill="#ffffff"/>'
    '<path d="M0 6L6 0M-1 1L1 -1M5 7L7 5" stroke="#3e4c59" stroke-width="1.5"/>'
    "</pattern>",
    '<pattern id="low" width="6" height="6" patternUnits="userSpaceOnUse">'
    '<rect width="6" height="6" fill="#ffffff"/>'
    '<circle cx="3" cy="3" r="1.6" fill="#3e4c59"/></pattern>',
    "</defs>",
    '<rect width="100%" height="100%" fill="#ffffff"/>',
    '<g fill="#1f2933" font-family="sans-serif" font-size="14">',
    '<text x="24" y="32" font-size="22">Sacra73 relational observatory</text>',
)
LEGEND = (
    ('fill="#3e4c59" stroke="#1f2933"', "High confidence"),
    ('fill="url(#medium)" stroke="#1f2933"', "Medium confidence"),
    ('fill="url(#low)" stroke="#1f2933"', "Low confidence"),
    (
        'fill="#ffffff" stroke="#1f2933" stroke-dasharray="3 2"',
        "Unresolved (no target range)",
    ),
)


def svg_open(height: int, display: int) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" '
        f'viewBox="0 0 1000 {height}" role="img" aria-labelledby="heading" '
        f'aria-describedby="description" data-method="{METHOD.id}" '
        f'data-method-version="{METHOD.version}" '
        f'data-display-version="{display}">'
    )


def legend_lines(text_x: int) -> list[str]:
    lines = ['<g aria-label="Legend">']
    for index, (style, label) in enumerate(LEGEND):
        x = 24 + 220 * index
        lines.append(f'<rect x="{x}" y="120" width="16" height="16" {style}/>')
        lines.append(f'<text x="{x + 24}" y="133">{label}</text>')
    lines.append("</g>")
    lines.append(
        f'<text x="24" y="172" font-size="12">Direction</text>'
        f'<text x="180" y="172" font-size="12">Links</text>'
        f'<text x="{text_x}" y="172" font-size="12">Counts</text>'
    )
    return lines


def group_lines(source: str, row: Row, y: int, step: int, text_x: int) -> list[str]:
    """Draw one source-to-target row: a square per link and every count."""
    label = row.target_book or "unresolved"
    about = row.target_book or "unresolved targets, no book named"
    lines = [
        f'<g aria-label="{source} to {escape(about)}">',
        f'<text x="24" y="{y + 13}">{source} → {escape(label)}</text>',
    ]
    ordered = sorted(row.links, key=lambda link: CLASSES.index(link_class(link)))
    for index, link in enumerate(ordered):
        lines.append(cell(link, 180 + step * index, y, step - 2))
    lines.append(
        f'<text x="{text_x}" y="{y + 13}">{plural(len(row.links), "link")} · '
        + " · ".join(f"{row.count('confidence', x)} {x}" for x in CONFIDENCE)
        + f" · {row.count('resolution', 'unresolved')} unresolved</text>"
    )
    lines.append(
        f'<text x="{text_x}" y="{y + 29}" font-size="12">'
        + " · ".join(f"{row.count('relation', x)} {x}" for x in RELATIONS)
        + f" · {row.units('source')} source units · "
        f"{row.units('target')} target units</text>"
    )
    lines.append("</g>")
    return lines


def total_text(row: Row) -> str:
    return (
        f"{plural(len(row.links), 'link')} · "
        f"{row.count('resolution', 'mapped')} mapped · "
        f"{row.count('resolution', 'unresolved')} unresolved · "
        f"{row.units('source')} source units · "
        f"{row.units('target')} target units"
    )


def render(data: Input) -> bytes:
    """Render the display v1 SVG; every value is also stated in text."""
    meta = data.accepted
    table = rows(data)
    groups, total = table[:-1], table[-1]
    widest = max(len(row.links) for row in groups)
    step = max(4, min(24, 300 // widest))
    text_x = 180 + step * widest + 16
    height = 186 + 40 * len(groups) + 60
    source = escape(data.source_book)
    scope = escape(
        f"Scope: one source book ({data.source_book}) · dataset {meta.dataset} "
        f"revision {meta.revision} · coverage {meta.coverage}"
    )
    witness = escape(
        f"Witness {webc.SOURCE} revision {webc.REVISION} (one witness revision) · "
        f"content sha256 {meta.content_sha256}"
    )
    lines = [
        svg_open(height, DISPLAY_VERSION),
        '<title id="heading">Sacra73 relational observatory</title>',
        '<desc id="description">Directed links from one source book to each '
        "target book, counted per link. Each square is one link. Solid squares "
        "are high confidence, hatched squares medium, dotted squares low. "
        "Dashed empty squares are unresolved links without a target range; "
        "they are never dropped. Text beside each row states every count. "
        f"{scope}. {witness}. Counts describe a partial "
        "editorial selection and are not a measure of importance. Colors carry "
        "no editorial meaning.</desc>",
        *DEFS,
        f'<text x="24" y="58">{scope}</text>',
        f'<text x="24" y="80" font-size="12">{witness}</text>',
        f'<text x="24" y="102">Direction: source {source} → target book · '
        "One square per link · Counts are not importance</text>",
        *legend_lines(text_x),
    ]
    y = 186
    for row in groups:
        lines.extend(group_lines(source, row, y, step, text_x))
        y += 40
    lines.extend(
        [
            f'<text x="24" y="{y + 18}">Total: {total_text(total)}</text>',
            f'<text x="24" y="{y + 40}" font-size="12">Partial coverage: only '
            f"{source} as source, one witness revision. Method {METHOD.id} "
            f"v{METHOD.version} · display v{DISPLAY_VERSION}. Colors carry no "
            "editorial meaning.</text>",
            "</g>",
            "</svg>",
        ]
    )
    return ("\n".join(lines) + "\n").encode()


def summary_v2(view: View) -> bytes:
    """Summarize display v2: per-dataset sections, then a total over all inputs."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        (
            "method",
            "method_version",
            "display_version",
            "dataset",
            "revision",
            "content_sha256",
            "connections_sha256",
            "decision",
            "witness",
            "witness_revision",
            "coverage",
            "source_book",
            "row",
            "target_book",
            "links",
            *(f"relation_{x.replace('-', '_')}" for x in RELATIONS),
            *(f"confidence_{x}" for x in CONFIDENCE),
            *(f"resolution_{x}" for x in RESOLUTIONS),
            "source_units",
            "target_units",
        )
    )

    def write(identity: tuple[object, ...], row: Row) -> None:
        writer.writerow(
            (
                METHOD.id,
                METHOD.version,
                view.display,
                *identity,
                row.kind,
                row.target_book,
                len(row.links),
                *(row.count("relation", x) for x in RELATIONS),
                *(row.count("confidence", x) for x in CONFIDENCE),
                *(row.count("resolution", x) for x in RESOLUTIONS),
                row.units("source"),
                row.units("target"),
            )
        )

    for data in view.inputs:
        meta = data.accepted
        identity = (
            meta.dataset,
            meta.revision,
            meta.content_sha256,
            data.connections_sha256,
            meta.decision,
            webc.SOURCE,
            webc.REVISION,
            meta.coverage,
            data.source_book,
        )
        for row in rows(data, "source-total"):
            write(identity, row)
    blank = ("", "", "", "", "", webc.SOURCE, webc.REVISION, "", "")
    write(blank, Row("total", "", view.links))
    return out.getvalue().encode()


def render_v2(view: View) -> bytes:
    """Render display v2: one section per source book; every value is in text."""
    tables = [rows(data, "source-total") for data in view.inputs]
    widest = max(len(row.links) for table in tables for row in table[:-1])
    step = max(4, min(24, 300 // widest))
    text_x = 180 + step * widest + 16
    books = [data.source_book for data in view.inputs]
    scope = escape(
        f"Scope: {len(books)} of {len(CANON)} canon books as source "
        f"({', '.join(books)}) · one accepted revision per book · "
        "coverage per section"
    )
    witness = escape(
        f"Witness {webc.SOURCE} revision {webc.REVISION} (one witness revision)"
    )
    body = legend_lines(text_x)
    y = 186
    for data, table in zip(view.inputs, tables, strict=True):
        meta = data.accepted
        source = escape(data.source_book)
        body.extend(
            [
                f'<g aria-label="Source book {source}">',
                f'<text x="24" y="{y + 13}">Source {source} · dataset '
                f"{escape(meta.dataset)} revision {meta.revision} · coverage "
                f"{escape(meta.coverage)} · decision {escape(meta.decision)}</text>",
                f'<text x="24" y="{y + 29}" font-size="12">content sha256 '
                f"{meta.content_sha256}</text>",
                f'<text x="24" y="{y + 45}" font-size="12">connections sha256 '
                f"{data.connections_sha256}</text>",
            ]
        )
        y += 56
        for row in table[:-1]:
            body.extend(group_lines(source, row, y, step, text_x))
            y += 40
        body.append(
            f'<text x="24" y="{y + 13}">{source} total: {total_text(table[-1])}</text>'
        )
        body.append("</g>")
        y += 40
    body.extend(
        [
            f'<text x="24" y="{y + 18}">Total: '
            f"{total_text(Row('total', '', view.links))}</text>",
            f'<text x="24" y="{y + 40}" font-size="12">Partial coverage: only '
            f"{escape(', '.join(books))} as source, one witness revision. A book "
            "without a section has no accepted dataset yet.</text>",
            f'<text x="24" y="{y + 56}" font-size="12">Method {METHOD.id} '
            f"v{METHOD.version} · display v{view.display}. Colors carry no "
            "editorial meaning.</text>",
            "</g>",
            "</svg>",
        ]
    )
    head = [
        svg_open(y + 76, view.display),
        '<title id="heading">Sacra73 relational observatory</title>',
        '<desc id="description">Directed links from each source book to each '
        "target book, counted per link, with one section per accepted dataset "
        "in canon order of its source book. Each square is one link. Solid "
        "squares are high confidence, hatched squares medium, dotted squares "
        "low. Dashed empty squares are unresolved links without a target "
        "range; they are never dropped. Text beside each row states every "
        "count, and each section states its dataset, digests and decision. "
        f"{scope}. {witness}. Counts describe partial editorial selections and "
        "are not a measure of importance. Colors carry no editorial "
        "meaning.</desc>",
        *DEFS,
        f'<text x="24" y="58">{scope}</text>',
        f'<text x="24" y="80" font-size="12">{witness}</text>',
        '<text x="24" y="102">Direction: source book → target book · '
        "One square per link · Counts are not importance</text>",
    ]
    return ("\n".join(head + body) + "\n").encode()


def method_bytes() -> bytes:
    return canonical(asdict(METHOD))


def notice(data: "Input | View", cleared: bool) -> str:
    inputs = as_view(data).inputs
    head = (
        [
            f"{NAME} · Sacra73",
            "Original visualization design: CC-BY-4.0.",
            "Factual counts, identifiers and native locators: CC0-1.0.",
        ]
        if cleared
        else [
            f"{NAME} · Sacra73 · PRIVATE PENDING CANDIDATE",
            "Not cleared. No license is granted and public distribution is",
            "denied pending a Director rights decision on the exact hashes.",
        ]
    )
    return "\n".join(
        [
            *head,
            *(
                f"Input: S73 Biblical Connections {x.accepted.dataset} revision"
                f" {x.accepted.revision} ({x.accepted.coverage} coverage),"
                f" {x.accepted.decision}."
                for x in inputs
            ),
            "No source wording or evidence text. Counts are not importance.",
            "Witness: World English Bible Catholic Edition (eBible.org; eng-web-c).",
            "World English Bible is a trademark of eBible.org.",
            "",
        ]
    )


def payload(data: "Input | View", cleared: bool = True) -> dict[str, bytes]:
    view = as_view(data)
    if view.display == DISPLAY_VERSION:
        svg, table = render(view.inputs[0]), summary(view.inputs[0])
    else:
        svg, table = render_v2(view), summary_v2(view)
    return {SVG: svg, CSV: table, "NOTICE.txt": notice(view, cleared).encode()}


def input_record(data: Input) -> dict[str, object]:
    meta = data.accepted
    return {
        "dataset": meta.dataset,
        "revision": meta.revision,
        "content_sha256": meta.content_sha256,
        "connections_sha256": data.connections_sha256,
        "coverage": meta.coverage,
        "decision": meta.decision,
        "source_book": data.source_book,
    }


def export_scope(data: "Input | View") -> dict[str, object]:
    """Return the exact scope a Director decision must approve."""
    view = as_view(data)
    if view.display != DISPLAY_VERSION:
        return {
            "status": "approved",
            "method": METHOD.id,
            "method_version": METHOD.version,
            "method_sha256": webc.digest(method_bytes()),
            "display_version": view.display,
            "inputs": [input_record(x) for x in view.inputs],
            "witness_sha256": webc.DIGEST,
            "formats": ["svg", "csv"],
            "fields": [
                "source-book-sections",
                "target-book-link-counts",
                "relation-counts",
                "confidence-counts",
                "resolution-counts",
                "unit-counts",
                "link-ids",
                "native-locators",
                "input-digests-and-decisions",
            ],
            "payload_sha256": {
                name: webc.digest(b) for name, b in payload(view).items()
            },
            "use": "public-distribution",
            "design_license": "CC-BY-4.0",
            "factual_license": "CC0-1.0",
        }
    data = view.inputs[0]
    meta = data.accepted
    return {
        "status": "approved",
        "method": METHOD.id,
        "method_version": METHOD.version,
        "method_sha256": webc.digest(method_bytes()),
        "display_version": DISPLAY_VERSION,
        "dataset": meta.dataset,
        "revision": meta.revision,
        "content_sha256": meta.content_sha256,
        "connections_sha256": data.connections_sha256,
        "input_decision": meta.decision,
        "witness_sha256": webc.DIGEST,
        "formats": ["svg", "csv"],
        "fields": [
            "target-book-link-counts",
            "relation-counts",
            "confidence-counts",
            "resolution-counts",
            "unit-counts",
            "link-ids",
            "native-locators",
        ],
        "payload_sha256": {name: webc.digest(b) for name, b in payload(data).items()},
        "use": "public-distribution",
        "design_license": "CC-BY-4.0",
        "factual_license": "CC0-1.0",
    }


def totals(data: "Input | View") -> dict[str, object]:
    view = as_view(data)
    total = Row("total", "", view.links)
    return {
        "links": len(total.links),
        "relation": {x: total.count("relation", x) for x in RELATIONS},
        "confidence": {x: total.count("confidence", x) for x in CONFIDENCE},
        "resolution": {x: total.count("resolution", x) for x in RESOLUTIONS},
        "target_groups": sum(len(rows(x)) - 1 for x in view.inputs),
        "source_units": total.units("source"),
        "target_units": total.units("target"),
    }


def bundle_files(
    data: "Input | View", files: dict[str, bytes], rights: dict[str, object]
) -> dict[str, bytes]:
    if tuple(files) != PAYLOAD:
        raise ValueError("unexpected bundle payload")
    view = as_view(data)
    files = dict(files)
    if view.display != DISPLAY_VERSION:
        files["manifest.json"] = json_bytes(
            {
                "name": NAME,
                "method": asdict(METHOD),
                "method_sha256": webc.digest(method_bytes()),
                "display_version": view.display,
                "inputs": [
                    input_record(x) | {"witness": list(xref.WITNESS)}
                    for x in view.inputs
                ],
                "source_coverage": {
                    "source_books": [x.source_book for x in view.inputs],
                    "canon_books": len(CANON),
                },
                "totals": totals(view),
                "rights": rights,
                "sha256": {name: webc.digest(b) for name, b in files.items()},
            }
        )
        return checksums(files)
    data = view.inputs[0]
    meta = data.accepted
    files["manifest.json"] = json_bytes(
        {
            "name": NAME,
            "method": asdict(METHOD),
            "method_sha256": webc.digest(method_bytes()),
            "display_version": DISPLAY_VERSION,
            "input": {
                "dataset": meta.dataset,
                "revision": meta.revision,
                "content_sha256": meta.content_sha256,
                "connections_sha256": data.connections_sha256,
                "coverage": meta.coverage,
                "decision": meta.decision,
                "source_book": data.source_book,
                "witness": list(xref.WITNESS),
            },
            "totals": totals(data),
            "rights": rights,
            "sha256": {name: webc.digest(b) for name, b in files.items()},
        }
    )
    return checksums(files)


def checksums(files: dict[str, bytes]) -> dict[str, bytes]:
    files["SHA256SUMS"] = "".join(
        f"{webc.digest(b)}  {name}\n" for name, b in sorted(files.items())
    ).encode()
    return files


def candidate(out: Path, data: "Input | View", repository: Path) -> dict[str, bytes]:
    """Stage a private pending candidate; it carries no export permission."""
    rights: dict[str, object] = {
        "status": "pending",
        "public_export": "denied",
        "proposed_scope": export_scope(data) | {"status": "proposed"},
    }
    files = bundle_files(data, payload(data, cleared=False), rights)
    xref.write_private(out, files, repository)
    return files


def stage(
    out: Path, data: "Input | View", approval: dict[str, object], repository: Path
) -> dict[str, bytes]:
    """Stage the outputs only under a Director decision on their exact hashes."""
    require_export_approval(approval, export_scope(data))
    files = payload(data)
    if {name: webc.digest(b) for name, b in files.items()} != approval[
        "payload_sha256"
    ]:
        raise PermissionError("HOLD: payload differs from the approved hashes")
    files = bundle_files(data, files, approval)
    xref.write_private(out, files, repository)
    return files


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--connections",
        type=Path,
        action="append",
        help="published connections.json; repeat for several datasets",
    )
    source.add_argument("--proposal", type=Path, help="reviewed proposal")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument(
        "--accepted", type=Path, help="trusted registry of later accepted revisions"
    )
    parser.add_argument("--display", type=int, choices=DISPLAYS)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--export", type=Path)
    parser.add_argument("--approval", type=Path)
    args = parser.parse_args(argv)
    if args.proposal and not (args.archive and args.review):
        parser.error("--proposal requires --archive and --review")
    if args.export and not args.approval:
        parser.error("HOLD: --export requires --approval")
    repository = Path(__file__).resolve().parents[2]
    accepted = load_registry(args.accepted.read_bytes()) if args.accepted else ACCEPTED
    if args.connections:
        inputs = [
            read_published(path.read_bytes(), accepted) for path in args.connections
        ]
    else:
        books, _ = webc.parse(args.archive)
        review = xref.Review(
            **json.loads(args.review.read_bytes(), object_pairs_hook=unique_fields)
        )
        inputs = [
            from_proposal(xref.Proposal.read(args.proposal), books, review, accepted)
        ]
    display = args.display or (
        DISPLAY_VERSION if len(inputs) == 1 else MULTI_DISPLAY_VERSION
    )
    view = View(tuple(inputs), display) if display == DISPLAY_VERSION else multi(inputs)
    print(json_bytes(totals(view)).decode(), end="", file=sys.stderr)
    if args.candidate:
        candidate(args.candidate, view, repository)
    if args.export:
        stage(
            args.export,
            view,
            json.loads(args.approval.read_bytes(), object_pairs_hook=unique_fields),
            repository,
        )


if __name__ == "__main__":
    main()
