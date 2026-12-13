# SPDX-License-Identifier: Apache-2.0
"""Compute private structural fingerprint records and render a static preview."""

import argparse
import csv
import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from fractions import Fraction
from html import escape
from io import StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from sacra73 import alternative_outline as alt
from sacra73 import reference_outline as ref
from sacra73 import webc
from sacra73.webc_candidate import source_order


@dataclass(frozen=True)
class Algorithm:
    id: str
    version: int
    definition: tuple[str, ...]


ALGORITHM = Algorithm(
    "s73.fp.structure",
    1,
    (
        "Use resolved preorder, depth zero for root, and pinned witness native order.",
        "Track immediate child counts for parents with children, globally and "
        "by depth.",
        "Use root unit union for outline length and witness complement for "
        "coverage gaps.",
        "Count unique units per section and divide by root units for relative length.",
        "Use maximal contiguous unit runs with zero-based half-open witness offsets.",
        "Divide each leaf run edge by witness units for its normalized boundary.",
        "Count non-root sections once per chapter they intersect and once overall.",
        "Divide chapter counts by chapter witness units and overall count by book "
        "witness units, then multiply by 100.",
        "Include root in global and per-depth length distributions. Use linear "
        "interpolation at p*(n-1) for quartiles and median.",
        "Use exact rational arithmetic and six-place decimal strings, ties to even.",
        "Encode canonical JSON as UTF-8, sorted keys, compact separators, LF suffix, "
        "without NaN or ASCII escaping. Hash with SHA-256.",
    ),
)


def canonical(value: object) -> bytes:
    return (
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode()


def fixed(value: Fraction) -> str:
    scaled = round(value * 1_000_000)
    whole, fraction = divmod(scaled, 1_000_000)
    return f"{whole}.{fraction:06}"


def distribution(lengths: list[int]) -> dict[str, int | str]:
    ordered = sorted(lengths)

    def quartile(numerator: int) -> str:
        index, rest = divmod((len(ordered) - 1) * numerator, 4)
        lower = ordered[index]
        upper = ordered[min(index + 1, len(ordered) - 1)]
        return fixed(Fraction(lower * (4 - rest) + upper * rest, 4))

    return {
        "min": ordered[0],
        "q1": quartile(1),
        "median": quartile(2),
        "q3": quartile(3),
        "max": ordered[-1],
    }


def runs(positions: set[int]) -> list[tuple[int, int]]:
    return [(first, last + 1) for first, last in alt.intervals(positions)]


@dataclass(frozen=True)
class Section:
    id: str
    parent: str | None
    depth: int
    leaf: bool
    units: int
    relative_length: str
    ranges: list[tuple[int, int]]
    boundaries: list[tuple[str, str]]


@dataclass(frozen=True)
class Fingerprint:
    witness_units: int
    covered_units: int
    coverage_fraction: str
    gaps: list[tuple[int, int]]
    max_depth: int
    leaf_count: int
    branching: dict[int, int]
    lengths: dict[str, int | str]
    by_depth: list[dict[str, object]]
    sections_per_100_units: str
    by_chapter: list[dict[str, object]]
    sections: list[Section]


def measure(proposal: ref.Proposal, book: webc.Book) -> Fingerprint:
    tree = (
        alt.resolve(proposal, book)
        if isinstance(proposal, alt.Proposal)
        else ref.resolve(proposal, book)
    )
    units = source_order(book)
    total = len(units)
    positions = {unit.locator: index for index, unit in enumerate(units)}
    coverage = {positions[unit.locator] for unit in tree[0].units}
    children = Counter(item.section.parent for item in tree[1:])
    chapter_units = Counter(unit.chapter for unit in units)
    chapter_sections: Counter[str] = Counter()
    sections: list[Section] = []
    for item in tree:
        selected = {positions[unit.locator] for unit in item.units}
        ranges = runs(selected)
        if item.section.parent is not None:
            chapter_sections.update({units[index].chapter for index in selected})
        sections.append(
            Section(
                item.section.id,
                item.section.parent,
                item.depth,
                item.leaf,
                len(selected),
                fixed(Fraction(len(selected), len(coverage))),
                ranges,
                [
                    (fixed(Fraction(start, total)), fixed(Fraction(end, total)))
                    for start, end in ranges
                ]
                if item.leaf
                else [],
            )
        )

    by_depth: list[dict[str, object]] = []
    max_depth = max(section.depth for section in sections)
    for depth in range(max_depth + 1):
        level = [section for section in sections if section.depth == depth]
        by_depth.append(
            dict(
                depth=depth,
                sections=len(level),
                leaves=sum(section.leaf for section in level),
                branching=dict(
                    Counter(
                        children[section.id] for section in level if not section.leaf
                    )
                ),
                lengths=distribution([section.units for section in level]),
            )
        )
    return Fingerprint(
        total,
        len(coverage),
        fixed(Fraction(len(coverage), total)),
        runs(set(range(total)) - coverage),
        max_depth,
        sum(section.leaf for section in sections),
        dict(Counter(children.values())),
        distribution([section.units for section in sections]),
        by_depth,
        fixed(Fraction(100 * (len(sections) - 1), total)),
        [
            dict(
                chapter=chapter,
                witness_units=count,
                sections=chapter_sections[chapter],
                sections_per_100_units=fixed(
                    Fraction(100 * chapter_sections[chapter], count)
                ),
            )
            for chapter, count in chapter_units.items()
        ],
        sections,
    )


def store_exact(path: Path, payload: bytes) -> None:
    """Install complete bytes once, comparing exactly even after a concurrent write."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent) as staged:
        staged.write(payload)
        staged.flush()
        try:
            path.hardlink_to(Path(staged.name))
        except FileExistsError:
            if path.is_symlink() or path.read_bytes() != payload:
                raise ValueError(f"stored record mismatch at {path}") from None


def record(
    directory: Path,
    proposal: ref.Proposal,
    book: webc.Book,
    algorithm: Algorithm = ALGORITHM,
) -> Fingerprint:
    if (algorithm.id, algorithm.definition) != (ALGORITHM.id, ALGORITHM.definition):
        raise ValueError("unsupported algorithm definition")
    if type(algorithm.version) is not int or algorithm.version < 1:
        raise ValueError("expected a positive integer algorithm version")
    fingerprint = measure(proposal, book)
    method = canonical(asdict(algorithm))
    identity = dict(
        algorithm=algorithm.id,
        algorithm_version=algorithm.version,
        outline=proposal.outline,
        outline_sha256=proposal.digest(),
        witness=ref.WITNESS,
    )
    revision = webc.digest(canonical(identity))
    store_exact(directory / f"{algorithm.id}-v{algorithm.version}.json", method)
    store_exact(
        directory / f"{revision}.json",
        canonical(
            dict(
                **identity,
                revision=revision,
                algorithm_sha256=webc.digest(method),
                fingerprint=asdict(fingerprint),
            )
        ),
    )
    return fingerprint


def render(fingerprints: Sequence[Fingerprint]) -> bytes:
    palette = ("#45c2b1", "#679ce4", "#b698e9", "#f0ac62")
    height = 80 + sum(42 + 19 * (value.max_depth + 1) for value in fingerprints)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" '
        f'viewBox="0 0 1000 {height}" role="img" aria-labelledby="heading">',
        '<title id="heading">Sacra73 structural fingerprints</title>',
        '<rect width="100%" height="100%" fill="#111922"/>',
        '<g fill="#e1e9f1" font-family="monospace" font-size="13">',
        '<text x="24" y="30" font-size="20">Sacra73 structural fingerprints</text>',
        '<text x="24" y="54">Private · HOLD | Native unit axis · Rows by depth · '
        "Translucent segments</text>",
    ]
    y = 81
    for value in fingerprints:
        label = escape(value.sections[0].id)
        lines.append(
            f'<text x="24" y="{y}">{label} · '
            f"{value.covered_units}/{value.witness_units}"
            f" units · {value.leaf_count} leaves</text>"
        )
        y += 11
        for depth in range(value.max_depth + 1):
            top = y + depth * 19
            lines.append(f'<text x="24" y="{top + 11}">{depth}</text>')
            lines.append(
                f'<rect x="60" y="{top}" width="916" height="13" fill="#263544"/>'
            )
        for index, section in enumerate(value.sections):
            fill = palette[index % len(palette)]
            for start, end in section.ranges:
                x = fixed(60 + Fraction(916 * start, value.witness_units))
                width = fixed(Fraction(916 * (end - start), value.witness_units))
                top = y + 19 * section.depth
                label = escape(section.id)
                lines.append(
                    f'<rect x="{x}" y="{top}" width="{width}" height="13" '
                    f'fill="{fill}" fill-opacity="0.72">'
                    f"<title>{label} [{start}, {end})</title></rect>"
                )
        y += 19 * (value.max_depth + 1) + 31
    return ("\n".join([*lines, "</g>", "</svg>"]) + "\n").encode()


def overlap_ranges(sections: Sequence[Section]) -> list[tuple[int, int]]:
    edges: Counter[int] = Counter()
    for section in sections:
        for start, end in section.ranges:
            edges[start] += 1
            edges[end] -= 1

    overlaps: list[tuple[int, int]] = []
    active = start = 0
    for edge, change in sorted(edges.items()):
        previous = active
        active += change
        if previous < 2 <= active:
            start = edge
        elif active < 2 <= previous:
            overlaps.append((start, edge))
    return overlaps


def render_observatory_v1(fingerprints: Sequence[Fingerprint]) -> bytes:
    """Project v1 sections on their native witness axes."""
    height = 88 + sum(37 + 22 * (value.max_depth + 1) for value in fingerprints)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" '
        f'viewBox="0 0 1000 {height}" role="img" aria-labelledby="heading" '
        'aria-describedby="description" data-display-version="1">',
        '<title id="heading">Sacra73 structural observatory</title>',
        '<desc id="description">Each outline spans its own witness book, in native '
        "unit order. Rows show depth, starting at zero for the root. Gray bands "
        "mark witness units outside root coverage. Colored bands show section ranges. "
        "Dark underlines mark overlapping sections at the same depth. "
        "Colors encode display roles only. See the accompanying CSV for "
        "outline-level counts and leaf sizes.</desc>",
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<g fill="#182739" font-family="sans-serif" font-size="14">',
        '<text x="24" y="30" font-size="22">Sacra73 structural observatory</text>',
        '<text x="24" y="55">Rows by depth (0 = root) · Full witness axis · '
        "Colors carry no editorial meaning</text>",
        '<rect x="24" y="67" width="10" height="10" fill="#287998"/>',
        '<rect x="34" y="67" width="10" height="10" fill="#6854a3"/>',
        '<text x="51" y="77">Section range</text>',
        '<rect x="170" y="67" width="20" height="10" fill="#d2dbe4"/>',
        '<text x="197" y="77">Witness gap</text>',
        '<rect x="310" y="74" width="20" height="3" fill="#182739"/>',
        '<text x="337" y="77">Same-depth overlap</text>',
    ]
    y = 88
    for value in fingerprints:
        label = escape(value.sections[0].id)
        lines.append(
            f'<text x="24" y="{y + 16}">{label} · '
            f"{value.covered_units}/{value.witness_units} witness units</text>"
        )
        y += 24
        for depth in range(value.max_depth + 1):
            sections = [section for section in value.sections if section.depth == depth]
            lines.append(f'<text x="24" y="{y + 12}">{depth}</text>')
            lines.append(
                f'<rect x="60" y="{y}" width="916" height="16" '
                'fill="none" stroke="#d2dbe4"/>'
            )
            for start, end in value.gaps:
                lines.append(
                    observatory_band(value, start, end, y, 16, "#d2dbe4", "Witness gap")
                )
            for index, section in enumerate(sections):
                fill = ("#287998", "#6854a3")[index % 2]
                for start, end in section.ranges:
                    lines.append(
                        observatory_band(value, start, end, y, 12, fill, section.id)
                    )
            for start, end in overlap_ranges(sections):
                lines.append(
                    observatory_band(value, start, end, y + 13, 3, "#182739", "Overlap")
                )
            y += 22
        y += 13
    return ("\n".join([*lines, "</g>", "</svg>"]) + "\n").encode()


def observatory_band(
    value: Fingerprint, start: int, end: int, y: int, height: int, fill: str, label: str
) -> str:
    x = fixed(60 + Fraction(916 * start, value.witness_units))
    width = fixed(Fraction(916 * (end - start), value.witness_units))
    return (
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{fill}">'
        f"<title>{escape(label)} [{start}, {end})</title></rect>"
    )


def observatory_summary_v1(rows: Sequence[tuple[str, Fingerprint]]) -> bytes:
    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    statistics = ("min", "q1", "median", "q3", "max")
    writer.writerow(
        [
            "outline",
            "outline_type",
            "witness_units",
            "covered_units",
            "leaf_count",
            "leaves_per_100_witness_units",
            "max_depth",
            *(f"leaf_units_{statistic}" for statistic in statistics),
        ]
    )
    for kind, value in rows:
        sizes = distribution(
            [section.units for section in value.sections if section.leaf]
        )
        writer.writerow(
            [
                value.sections[0].id,
                kind,
                value.witness_units,
                value.covered_units,
                value.leaf_count,
                fixed(Fraction(100 * value.leaf_count, value.witness_units)),
                value.max_depth,
                *(sizes[statistic] for statistic in statistics),
            ]
        )
    return output.getvalue().encode()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--reference", type=Path, action="append", default=[])
    parser.add_argument("--alternative", type=Path, action="append", default=[])
    parser.add_argument(
        "--observatory",
        choices=["v1"],
        help="also write private observatory SVG and CSV",
    )
    args = parser.parse_args()
    proposals: list[ref.Proposal] = [ref.Proposal.read(path) for path in args.reference]
    proposals.extend(alt.Proposal.read(path) for path in args.alternative)
    if not proposals:
        parser.error("provide at least one --reference or --alternative proposal")
    books, _ = webc.parse(args.archive)
    directory = Path(".webc")
    directory.mkdir(mode=0o700, exist_ok=True)
    fingerprints = [
        record(directory / "fingerprints", proposal, ref.witness_book(proposal, books))
        for proposal in proposals
    ]
    preview = render(fingerprints)
    store_exact(directory / f"fingerprints-{webc.digest(preview)}.svg", preview)
    if args.observatory == "v1":
        rows = [
            (
                "alternative" if isinstance(proposal, alt.Proposal) else "reference",
                value,
            )
            for proposal, value in zip(proposals, fingerprints, strict=True)
        ]
        for extension, payload in (
            ("svg", render_observatory_v1(fingerprints)),
            ("csv", observatory_summary_v1(rows)),
        ):
            store_exact(
                directory / f"observatory-v1-{webc.digest(payload)}.{extension}",
                payload,
            )


if __name__ == "__main__":
    main()
