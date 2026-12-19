# SPDX-License-Identifier: Apache-2.0
"""Validate, rehearse and stage S73 Reference Outline proposals."""

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

import psycopg
from psycopg import Connection, sql
from psycopg.types.json import Jsonb

from sacra73 import webc, webc_load
from sacra73.webc_candidate import source_order

OUTLINE = "s73.ref.gen"
PILOTS = {f"s73.ref.{book.lower()}": book for book in ("GEN", "JHN", "PSA", "DAN")}
SUPPORTED_REFERENCES = {
    **PILOTS,
    **{
        f"s73.ref.{book.lower()}": book
        for book in (
            "EXO",
            "MAT",
            "LEV",
            "NUM",
            "DEU",
            "MRK",
            "LUK",
            "JOS",
            "JDG",
            "RUT",
            "1SA",
            "2SA",
            "1KI",
            "2KI",
            "1CH",
            "2CH",
            "EZR",
            "NEH",
            "TOB",
            "JDT",
            "EST",
            "1MA",
            "2MA",
            "JOB",
            "PRO",
            "ECC",
            "SNG",
            "WIS",
            "SIR",
            "ISA",
            "JER",
            "LAM",
            "BAR",
            "EZK",
            "HOS",
            "JOL",
            "AMO",
            "OBA",
            "JON",
            "MIC",
            "NAM",
            "HAB",
            "ZEP",
            "HAG",
            "ZEC",
            "MAL",
            "ACT",
            "ROM",
            "1CO",
            "2CO",
            "GAL",
            "EPH",
            "PHP",
            "COL",
            "1TH",
            "2TH",
            "1TI",
            "2TI",
            "TIT",
            "PHM",
            "HEB",
            "JAS",
            "1PE",
            "2PE",
            "1JN",
            "2JN",
            "3JN",
            "JUD",
            "REV",
        )
    },
}
NAME = "S73 Reference Outline"
WITNESS = (*webc_load.KEY, webc.DIGEST)
RIGHTS = "Editorial CC-BY-4.0; factual CC0-1.0; export approval separate"
type Row = tuple[object, ...]
type NativeUnit = webc.Unit | webc.StructuralUnit


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("ambiguous JSON document with duplicate fields")
    return obj


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


@dataclass(frozen=True)
class Section:
    id: str
    parent: str | None
    es: str
    en: str
    start: str | None = None
    end: str | None = None
    boundary_note: str = ""


@dataclass(frozen=True)
class Proposal:
    revision: int
    predecessor_sha256: str | None
    reason: str
    proposer: str
    model: str
    methodology: str
    sections: tuple[Section, ...]
    outline: str = OUTLINE

    @property
    def book(self) -> str:
        if self.outline not in SUPPORTED_REFERENCES:
            raise ValueError("unknown reference outline identity")
        return SUPPORTED_REFERENCES[self.outline]

    @classmethod
    def read(cls, path: Path) -> "Proposal":
        data = json.loads(path.read_bytes(), object_pairs_hook=unique_fields)
        if (
            data.pop("status") != "pending"
            or data["outline"] not in SUPPORTED_REFERENCES
            or tuple(data.pop("witness")) != WITNESS
        ):
            raise ValueError(
                "expected a pending proposal for a pinned reference outline witness"
            )
        sections = tuple(Section(**value) for value in data.pop("sections"))
        return cls(sections=sections, **data)

    def digest(self) -> str:
        # Keep audit metadata in the digest and exclude approval from its own target.
        data = dict(witness=WITNESS, **asdict(self))
        return webc.digest(
            json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
        )


@dataclass(frozen=True)
class Review:
    status: str
    content_sha256: str
    reviewer: str
    reviewed_on: str

    def accepted_date(self, proposal: Proposal) -> date:
        if (
            self.status != "accepted"
            or self.content_sha256 != proposal.digest()
            or not self.reviewer.strip()
            or self.reviewer.strip().casefold()
            in {proposal.proposer.strip().casefold(), proposal.model.strip().casefold()}
        ):
            raise PermissionError(
                "independent acceptance of the exact proposal is required"
            )
        return date.fromisoformat(self.reviewed_on)


@dataclass(frozen=True)
class ResolvedSection:
    section: Section
    parent_position: int | None
    depth: int
    passages: tuple[tuple[NativeUnit, ...], ...]
    leaf: bool

    @property
    def units(self) -> tuple[NativeUnit, ...]:
        return tuple(unit for passage in self.passages for unit in passage)


def witness_book(proposal: Proposal, books: list[webc.Book]) -> webc.Book:
    (book,) = (
        book for book in books if book.units and book.units[0].book == proposal.book
    )
    return book


def validate_structure(
    proposal: Proposal, book: webc.Book
) -> tuple[
    list[NativeUnit], dict[str, int], dict[str, list[str]], dict[str, tuple[int, int]]
]:
    if type(proposal.revision) is not int or proposal.revision < 1:
        raise ValueError("revision must be a positive integer")
    previous = proposal.predecessor_sha256
    if (proposal.revision == 1 and previous is not None) or (
        proposal.revision > 1 and not re.fullmatch(r"[a-f0-9]{64}", previous or "")
    ):
        raise ValueError("invalid predecessor dependency")
    if not all(
        value.strip()
        for value in (
            proposal.reason,
            proposal.proposer,
            proposal.model,
            proposal.methodology,
        )
    ):
        raise ValueError("proposal provenance is incomplete")
    units = source_order(book)
    positions = {unit.locator: index for index, unit in enumerate(units)}
    if (
        not positions
        or len(positions) != len(units)
        or len({unit.offset for unit in units}) != len(units)
        or any(unit.book != proposal.book for unit in units)
    ):
        raise ValueError(
            "expected unique witness units for the proposal book in source order"
        )
    sections = proposal.sections
    if (
        not sections
        or sections[0].id != proposal.outline
        or sections[0].parent is not None
    ):
        raise ValueError("expected one book root")

    children: dict[str, list[str]] = {section.id: [] for section in sections}
    locations: dict[str, tuple[int, int]] = {}
    ancestors: list[Section] = []
    for position, section in enumerate(sections, 1):
        if section.id in locations or (
            position > 1
            and not re.fullmatch(
                re.escape(proposal.outline) + r"\.[0-9]{3,}", section.id
            )
        ):
            raise ValueError("invalid or duplicate stable section identity")
        if any(
            not title.strip() or len(title.splitlines()) != 1
            for title in (section.es, section.en)
        ):
            raise ValueError("each section needs two single-line titles")
        while ancestors and ancestors[-1].id != section.parent:
            ancestors.pop()
        if position > 1 and not ancestors:
            raise ValueError("sections must follow a single tree in preorder")
        if ancestors:
            parent = ancestors[-1].id
            children[parent].append(section.id)
        locations[section.id] = (position, len(ancestors))
        ancestors.append(section)

    return units, positions, children, locations


def resolve(proposal: Proposal, book: webc.Book) -> list[ResolvedSection]:
    units, positions, children, locations = validate_structure(proposal, book)
    sections = proposal.sections
    ranges: dict[str, tuple[int, int]] = {}
    cursor = 0
    for section in sections:
        if children[section.id]:
            if (
                section.start is not None
                or section.end is not None
                or section.boundary_note
            ):
                raise ValueError("parent coverage is derived from its children")
            continue
        if locations[section.id][1] < 2:
            raise ValueError("leaves require a book and part ancestor")
        first = positions.get(section.start or "", -1)
        last = positions.get(section.end or "", -1)
        if first != cursor or last < first:
            raise ValueError(f"{section.id}: invalid native locator, gap or overlap")
        if (
            units[first].chapter != units[last].chapter
            and not section.boundary_note.strip()
        ):
            raise ValueError(f"{section.id}: cross-chapter leaf needs a boundary note")
        if proposal.book == "PSA" and (
            (first > 0 and units[first - 1].chapter == units[first].chapter)
            or (
                last + 1 < len(units) and units[last + 1].chapter == units[last].chapter
            )
        ):
            raise ValueError(
                f"{section.id}: leaves must contain each whole psalm with its title"
            )
        ranges[section.id] = (first, last)
        cursor = last + 1
    if cursor != len(units):
        raise ValueError("leaves must cover the entire book")

    for section in reversed(sections):
        direct = children[section.id]
        if direct:
            ranges[section.id] = (ranges[direct[0]][0], ranges[direct[-1]][1])

    return [
        ResolvedSection(
            section,
            None if section.parent is None else locations[section.parent][0],
            locations[section.id][1],
            (tuple(units[ranges[section.id][0] : ranges[section.id][1] + 1]),),
            not children[section.id],
        )
        for section in sections
    ]


def metrics(tree: list[ResolvedSection]) -> dict[str, object]:
    counts = [len(item.units) for item in tree if item.leaf]
    return {
        "leaves": len(counts),
        "units": len(tree[0].units),
        "depth_distribution": dict(
            sorted(Counter(item.depth for item in tree).items())
        ),
        "parent_coverage": {
            item.section.id: len(item.units) for item in tree if not item.leaf
        },
        "units_per_leaf": {
            "min": min(counts),
            "median": median(counts),
            "max": max(counts),
        },
    }


def render(
    tree: list[ResolvedSection], *, heading: bool = True, name: str = NAME
) -> str:
    lines = [f"# {name}", ""] if heading else []
    for item in tree:
        section = item.section
        title = " / ".join(
            re.sub(r"([\\`*_\[\]<>~&#])", r"\\\1", value)
            for value in (section.es, section.en)
        )
        # The title begins a list item's content, where a second list can start.
        title = re.sub(r"^(\d{1,9})?([.+)-])(?=\s)", r"\1\\\2", title)
        ranges = ", ".join(
            f"`{passage[0].locator}` - `{passage[-1].locator}`"
            for passage in item.passages
        )
        lines.append(f"{'  ' * item.depth}- {title} · `{section.id}` · {ranges}")
    return "\n".join(lines) + "\n"


def load(
    conn: Connection[Row],
    books: list[webc.Book],
    proposal: Proposal,
    *,
    review: Review | None = None,
    dry_run: bool = True,
) -> bool:
    """Return whether the transaction inserted a revision."""
    tree = resolve(proposal, witness_book(proposal, books))
    return store(conn, books, proposal, tree, review=review, dry_run=dry_run)


def store(
    conn: Connection[Row],
    books: list[webc.Book],
    proposal: Proposal,
    tree: list[ResolvedSection],
    *,
    review: Review | None,
    dry_run: bool,
    alternative_evidence: dict[str, object] | None = None,
) -> bool:
    outline = proposal.outline
    if review is None and not dry_run:
        raise PermissionError("independent editorial acceptance is required")
    reviewer = review.reviewer if review else "Pending review (rollback rehearsal)"
    reviewed_on = review.accepted_date(proposal) if review else date(1970, 1, 1)
    key = (outline, proposal.revision)
    dependency = proposal.predecessor_sha256
    revision = (
        *key,
        proposal.revision - 1 if dependency is not None else None,
        proposal.digest(),
        proposal.reason,
        reviewer,
        reviewed_on,
        RIGHTS,
    )
    prefix = f"{outline}/{proposal.revision}/"
    tables: dict[tuple[str, str], list[Row]] = {
        ("outline", "section"): [],
        ("outline", "title"): [],
        ("scripture", "native_passage"): [],
        ("scripture", "native_passage_span"): [],
        ("outline", "section_passage"): [],
        ("outline", "revision"): [revision],
    }
    for position, item in enumerate(tree, 1):
        section = item.section
        tables["outline", "section"].append(
            (
                *key,
                section.id,
                position,
                item.parent_position,
                {
                    "origin": "sacra73-editorial",
                    "outline": NAME,
                    "witness": list(WITNESS),
                    "proposer": proposal.proposer,
                    "model": proposal.model,
                    "methodology": proposal.methodology,
                    "predecessor_sha256": dependency,
                    "boundary_note": section.boundary_note,
                    **(alternative_evidence or {}),
                },
            )
        )
        tables["outline", "title"].extend(
            [(*key, section.id, "es", section.es), (*key, section.id, "en", section.en)]
        )
        for link_position, units in enumerate(item.passages, 1):
            passage = prefix + section.id
            if alternative_evidence is not None:
                passage += f"/{link_position}"
            tables["scripture", "native_passage"].append((passage, *webc_load.KEY))
            tables["scripture", "native_passage_span"].extend(
                (
                    passage,
                    index,
                    *webc_load.KEY,
                    unit.locator if isinstance(unit, webc.Unit) else None,
                    unit.locator if isinstance(unit, webc.StructuralUnit) else None,
                )
                for index, unit in enumerate(units, 1)
            )
            tables["outline", "section_passage"].append(
                (*key, section.id, link_position, passage, "explicit", "explicit")
            )

    with conn.transaction(force_rollback=dry_run):
        conn.execute("SET LOCAL statement_timeout = '45s'")
        # The section-to-revision key is the only deferrable constraint. A prior
        # load in the same outer transaction leaves it immediate, so defer it again
        # before sections precede their revision row; it is checked again below.
        conn.execute("SET CONSTRAINTS ALL DEFERRED")
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (outline,)
        )
        webc_load.load(conn, books, verify_only=True)
        existing = conn.execute(
            "SELECT kind FROM outline.identity WHERE outline_id = %s", (outline,)
        ).fetchone()
        if existing not in (None, ("editorial",)):
            raise ValueError("outline identity conflicts")
        if dependency is not None and conn.execute(
            "SELECT content_sha256 FROM outline.revision"
            " WHERE (outline_id, revision) = (%s,%s)",
            (outline, proposal.revision - 1),
        ).fetchone() != (dependency,):
            raise ValueError("accepted predecessor digest does not match")
        inserted = (
            conn.execute(
                "SELECT 1 FROM outline.revision WHERE (outline_id, revision) = (%s,%s)",
                key,
            ).fetchone()
            is None
        )
        if inserted and existing is None:
            conn.execute(
                "INSERT INTO outline.identity VALUES (%s, 'editorial')", (outline,)
            )
        with conn.cursor() as cursor:
            for (schema, table), rows in tables.items():
                identifier = sql.Identifier(schema, table)
                if inserted:
                    with cursor.copy(
                        sql.SQL("COPY {} FROM STDIN").format(identifier)
                    ) as copy:
                        for row in rows:
                            copy.write_row(
                                tuple(
                                    Jsonb(value) if isinstance(value, dict) else value
                                    for value in row
                                )
                            )
                if schema == "outline":
                    query = sql.SQL(
                        "SELECT * FROM {} WHERE (outline_id, revision) = (%s,%s)"
                    )
                    params = key
                else:
                    query = sql.SQL(
                        "SELECT * FROM {} WHERE left(passage_id, length(%s)) = %s"
                    )
                    params = (prefix, prefix)
                actual = cursor.execute(query.format(identifier), params).fetchall()
                key_size = {
                    "section": 3,
                    "title": 4,
                    "native_passage": 1,
                    "native_passage_span": 2,
                    "section_passage": 4,
                    "revision": 2,
                }[table]
                if sorted(actual, key=lambda row: repr(row[:key_size])) != sorted(
                    rows, key=lambda row: repr(row[:key_size])
                ):
                    raise ValueError(
                        f"stored {schema}.{table} differs from exact proposal records"
                    )
        conn.execute("SET CONSTRAINTS ALL IMMEDIATE")
    return inserted


def stage(
    out: Path,
    proposal: Proposal,
    book: webc.Book,
    review: Review,
    approval: dict[str, object],
) -> None:
    review.accepted_date(proposal)
    scope = dict(
        export_scope(), outline=proposal.outline, content_sha256=proposal.digest()
    )
    require_export_approval(approval, scope)
    tree = resolve(proposal, book)
    write_bundle(
        out, project(tree), render(tree), {"revision": proposal.revision}, scope
    )


def export_scope() -> dict[str, object]:
    return {
        "status": "approved",
        "witness_sha256": webc.DIGEST,
        "formats": ["json", "markdown"],
        "fields": ["ids", "hierarchy", "editorial-titles", "native-locators"],
        "use": "public-distribution",
        "editorial_license": "CC-BY-4.0",
        "factual_license": "CC0-1.0",
    }


def require_export_approval(
    approval: dict[str, object], scope: dict[str, object]
) -> None:
    authority = approval.get("approved_by")
    decision = approval.get("decision")
    if (
        not isinstance(authority, str)
        or not authority.strip()
        or not isinstance(decision, str)
        or not decision.strip()
        or approval != dict(scope, approved_by=authority, decision=decision)
    ):
        raise PermissionError(
            "HOLD: rights approval for this revision and field scope is required"
        )


def stage_collection(
    out: Path,
    proposals: list[Proposal],
    books: list[webc.Book],
    reviews: dict[str, Review],
    approval: dict[str, object],
) -> None:
    """Stage an independently reviewed, separately approved four-pilot bundle."""
    if [proposal.outline for proposal in proposals] != list(PILOTS):
        raise ValueError("the cumulative bundle requires all four pilots in order")
    revisions = [
        dict(
            outline=proposal.outline,
            revision=proposal.revision,
            content_sha256=proposal.digest(),
        )
        for proposal in proposals
    ]
    scope = dict(export_scope(), revisions=revisions)
    require_export_approval(approval, scope)
    if reviews.keys() != PILOTS.keys():
        raise PermissionError("HOLD: independent reviews are required for every pilot")
    for proposal in proposals:
        reviews[proposal.outline].accepted_date(proposal)
    trees = [resolve(proposal, witness_book(proposal, books)) for proposal in proposals]
    write_bundle(
        out,
        [section for tree in trees for section in project(tree)],
        f"# {NAME}\n\n" + "\n".join(render(tree, heading=False) for tree in trees),
        {"revisions": revisions},
        scope,
    )


def project(tree: list[ResolvedSection]) -> list[dict[str, object]]:
    return [
        {
            "id": item.section.id,
            "parent": item.section.parent,
            "titles": {"es": item.section.es, "en": item.section.en},
            "native_locators": [unit.locator for unit in item.units],
        }
        for item in tree
    ]


def write_bundle(
    out: Path,
    projection: list[dict[str, object]],
    markdown: str,
    revision_metadata: dict[str, object],
    scope: dict[str, object],
) -> None:
    files = {
        "outline.json": json_bytes(projection),
        "outline.md": markdown.encode(),
        "NOTICE.txt": (
            "S73 Reference Outline · Sacra73\n"
            "Original titles, structure and editorial boundaries: CC-BY-4.0.\n"
            "Factual identifiers and native locators: CC0-1.0.\n"
            "Witness: World English Bible Catholic Edition (eBible.org; eng-web-c).\n"
            "World English Bible is a trademark of eBible.org.\n"
            "Witness information: https://ebible.org/eng-web-c/\n"
        ).encode(),
    }
    files["manifest.json"] = json_bytes(
        {
            "name": NAME,
            **revision_metadata,
            "witness": WITNESS,
            "rights": scope,
            "sha256": {name: webc.digest(data) for name, data in files.items()},
        }
    )
    files["SHA256SUMS"] = "".join(
        f"{webc.digest(data)}  {name}\n" for name, data in sorted(files.items())
    ).encode()
    with TemporaryDirectory(prefix=".reference-outline-", dir=out.parent) as temp:
        bundle = Path(temp) / "bundle"
        bundle.mkdir(mode=0o700)
        for name, data in files.items():
            (bundle / name).write_bytes(data)
        # Reserve the exact destination before replacing it with the complete bundle.
        out.mkdir(mode=0o700)
        try:
            bundle.replace(out)
        except OSError:
            out.rmdir()
            raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("proposal", type=Path)
    parser.add_argument("--port", type=int)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--review", type=Path)
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    if args.apply and (args.port is None or args.review is None):
        parser.error("--apply requires --port and --review")
    if args.export and not (args.review and args.approval):
        parser.error("HOLD: --export requires --review and --approval")
    books, _ = webc.parse(args.archive)
    proposal = Proposal.read(args.proposal)
    book = witness_book(proposal, books)
    review = (
        Review(**json.loads(args.review.read_bytes(), object_pairs_hook=unique_fields))
        if args.review
        else None
    )
    tree = resolve(proposal, book)
    print(
        json_bytes(
            dict(
                content_sha256=proposal.digest(),
                numbered=len(book.units),
                structural=len(book.structural),
                **metrics(tree),
            )
        ).decode(),
        end="",
        file=sys.stderr,
    )
    print(render(tree), end="")
    if args.port is not None:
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
    if args.export and review:
        stage(
            args.export,
            proposal,
            book,
            review,
            json.loads(args.approval.read_bytes(), object_pairs_hook=unique_fields),
        )


if __name__ == "__main__":
    main()
