# SPDX-License-Identifier: Apache-2.0
"""Preview and load reviewed alternative outlines over the pinned WEBC witness."""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import cast, override

import psycopg
from psycopg import Connection

from sacra73 import reference_outline as ref
from sacra73 import webc
from sacra73.webc_candidate import source_order

NAME = "S73 Alternative Outline"
KINDS = {"literary", "narrative", "thematic"}
type Interval = tuple[int, int]


@dataclass(frozen=True)
class Section(ref.Section):
    ranges: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, kw_only=True)
class Proposal(ref.Proposal):
    sections: tuple[Section, ...]
    kind: str
    overlap: bool

    @property
    @override
    def book(self) -> str:
        match = re.fullmatch(
            r"s73\.alt\.([a-z0-9]{3})\.[a-z0-9]+(?:-[a-z0-9]+)*", self.outline
        )
        if match is None:
            raise ValueError("invalid alternative outline identity")
        return self.outline.split(".")[2].upper()

    @classmethod
    @override
    def read(cls, path: Path) -> "Proposal":
        data = json.loads(path.read_bytes(), object_pairs_hook=ref.unique_fields)
        if data.pop("status", None) != "pending" or data.pop("witness", None) != list(
            ref.WITNESS
        ):
            raise ValueError("expected a pending proposal for the pinned WEBC witness")
        sections: list[Section] = []
        for fields in data.pop("sections"):
            if not fields.keys() <= {
                "id",
                "parent",
                "es",
                "en",
                "ranges",
                "boundary_note",
            }:
                raise ValueError("unexpected alternative section field")
            ranges = fields.pop("ranges", [])
            if not isinstance(ranges, list):
                raise ValueError("ranges must be an array")
            endpoints: list[tuple[str, str]] = []
            for pair in cast(list[object], ranges):
                if not isinstance(pair, list) or len(cast(list[object], pair)) != 2:
                    raise ValueError("each range needs a start and end locator")
                start, end = cast(list[object], pair)
                if not isinstance(start, str) or not isinstance(end, str):
                    raise ValueError(
                        "range endpoints must be exact native locator strings"
                    )
                endpoints.append((start, end))
            sections.append(Section(**fields, ranges=tuple(endpoints)))
        return cls(sections=tuple(sections), **data)


def intervals(positions: set[int]) -> list[Interval]:
    result: list[Interval] = []
    for position in sorted(positions):
        if result and result[-1][1] == position - 1:
            result[-1] = (result[-1][0], position)
        else:
            result.append((position, position))
    return result


def resolve(proposal: Proposal, book: webc.Book) -> list[ref.ResolvedSection]:
    if proposal.kind not in KINDS or type(proposal.overlap) is not bool:
        raise ValueError(
            "expected a literary, narrative or thematic kind and boolean overlap"
        )
    units, positions, children, locations = ref.validate_structure(proposal, book)
    coverage: dict[str, set[int]] = {}
    ranges: dict[str, list[Interval]] = {}
    for section in reversed(proposal.sections):
        child_units: set[int] = set()
        for child in children[section.id]:
            if not proposal.overlap and child_units.intersection(coverage[child]):
                raise ValueError(
                    f"{section.id}: sections overlap without overlap: true"
                )
            child_units.update(coverage[child])

        if section.start is not None or section.end is not None:
            raise ValueError("alternative sections use ranges")
        if not section.ranges:
            if not child_units:
                raise ValueError(f"{section.id}: leaf needs at least one range")
            ranges[section.id] = intervals(child_units)
            coverage[section.id] = child_units
            continue

        selected: list[Interval] = []
        seen: set[Interval] = set()
        for start, end in section.ranges:
            if start not in positions or end not in positions:
                raise ValueError(f"{section.id}: unknown native endpoint")
            first, last = positions[start], positions[end]
            if last < first:
                raise ValueError(f"{section.id}: reversed range")
            interval = (first, last)
            if interval in seen:
                raise ValueError(f"{section.id}: duplicate range")
            if selected and first <= selected[-1][1]:
                raise ValueError(
                    f"{section.id}: ranges must be disjoint and in witness order"
                )
            if proposal.book == "PSA" and (
                (first > 0 and units[first - 1].chapter == units[first].chapter)
                or (
                    last + 1 < len(units)
                    and units[last + 1].chapter == units[last].chapter
                )
            ):
                raise ValueError(
                    f"{section.id}: ranges must include each whole psalm with its title"
                )
            selected.append(interval)
            seen.add(interval)

        chosen = {index for first, last in selected for index in range(first, last + 1)}
        if not child_units <= chosen:
            raise ValueError(
                f"{section.id}: child coverage falls outside parent ranges"
            )
        ranges[section.id] = selected
        coverage[section.id] = chosen

    return [
        ref.ResolvedSection(
            section,
            None if section.parent is None else locations[section.parent][0],
            locations[section.id][1],
            tuple(tuple(units[first : last + 1]) for first, last in ranges[section.id]),
            not children[section.id],
        )
        for section in proposal.sections
    ]


def metrics(tree: list[ref.ResolvedSection], book: webc.Book) -> dict[str, object]:
    selected = {unit.locator for unit in tree[0].units}
    units = source_order(book)
    gaps = intervals(
        {index for index, unit in enumerate(units) if unit.locator not in selected}
    )
    return {
        "covered_units": len(selected),
        "witness_units": len(units),
        "coverage_fraction": len(selected) / len(units),
        "gaps": [
            {
                "start": units[first].locator,
                "end": units[last].locator,
                "units": last - first + 1,
            }
            for first, last in gaps
        ],
    }


def load(
    conn: Connection[ref.Row],
    books: list[webc.Book],
    proposal: Proposal,
    *,
    review: ref.Review | None = None,
    dry_run: bool = True,
) -> bool:
    return ref.store(
        conn,
        books,
        proposal,
        resolve(proposal, ref.witness_book(proposal, books)),
        review=review,
        dry_run=dry_run,
        alternative_evidence={
            "outline": NAME,
            "alternative_kind": proposal.kind,
            "overlap": proposal.overlap,
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("proposal", type=Path)
    parser.add_argument("--port", type=int)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    if args.apply and (args.port is None or args.review is None):
        parser.error("--apply requires --port and --review")
    if args.review and args.port is None:
        parser.error("--review requires --port")
    proposal = Proposal.read(args.proposal)
    books, _ = webc.parse(args.archive)
    book = ref.witness_book(proposal, books)
    tree = resolve(proposal, book)
    print(
        ref.json_bytes(
            dict(content_sha256=proposal.digest(), **metrics(tree, book))
        ).decode(),
        end="",
        file=sys.stderr,
    )
    print(ref.render(tree, name=NAME), end="")
    if args.port is not None:
        review = (
            ref.Review(
                **json.loads(
                    args.review.read_bytes(), object_pairs_hook=ref.unique_fields
                )
            )
            if args.review
            else None
        )
        with psycopg.connect(
            host="127.0.0.1",
            hostaddr="127.0.0.1",
            port=args.port,
            dbname="sacra73",
            user="s73_owner",
            connect_timeout=5,
        ) as conn:
            inserted = load(
                conn, books, proposal, review=review, dry_run=not args.apply
            )
        print(
            f"{'apply' if args.apply else 'rollback'}: "
            f"{'inserted' if inserted else 'verified'}",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
