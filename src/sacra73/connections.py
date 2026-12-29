# SPDX-License-Identifier: Apache-2.0
"""Validate, rehearse and stage S73 Biblical Connections proposals.

A proposal is a private, pending set of directed links from one source book to
passages of the 73-book canon. Locators are native WEBC numbered-verse
locators. Each link keeps its source-native range, its evidence and either a
mapped target range or an explicit unresolved claim, so nothing is dropped.

Endpoint passages are witness-scoped: an exact native range has one stable
passage ID that every connection revision and dataset reuses. A link ID is a
digest of its dataset, source range, target identity and relation, so an
unchanged link keeps its ID across revisions regardless of its position.
"""

import argparse
import csv
import io
import json
import os
import re
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

import psycopg
from psycopg import Connection, sql
from psycopg.types.json import Jsonb

from sacra73 import webc, webc_load
from sacra73.reference_outline import (
    json_bytes,
    require_export_approval,
    unique_fields,
)

NAME = "S73 Biblical Connections"
# Each dataset has one source book; its links start in that book only.
SOURCE_BOOKS = {
    "s73.xref.mat": "MAT",
    "s73.xref.mrk": "MRK",
    "s73.xref.luk": "LUK",
    "s73.xref.jhn": "JHN",
    "s73.xref.act": "ACT",
}
WITNESS = (*webc_load.KEY, webc.DIGEST)
VERSIFICATION = webc_load.VERSIFICATION
ENDPOINT_PREFIX = f"s73.range/{webc.SOURCE}/{webc.REVISION}/"
BASIS = "s73-editorial-reading-of-webc-numbered-verse-wording"
DIRECTION = "source-to-target"
RELATIONS = {"explicit-quotation", "explicit-reference"}
CONFIDENCE = {"high", "medium", "low"}
RESOLUTIONS = {"mapped", "unresolved"}
COVERAGE = {"partial", "complete"}
EVIDENCE_FIELDS = {"formula_locator", "formula", "correspondence", "uncertainty"}
CLAIM = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
RIGHTS = (
    "Editorial evidence CC-BY-4.0; factual locators CC0-1.0; export approval separate"
)
type Row = tuple[object, ...]


@dataclass(frozen=True)
class Range:
    start: str
    end: str

    def endpoint(self) -> str:
        return f"{ENDPOINT_PREFIX}{self.start}..{self.end}"


@dataclass(frozen=True)
class Unresolved:
    """A target the source names but no native range in the witness carries."""

    book: str | None
    claim: str

    def key(self) -> str:
        return f"unresolved:{self.book or 'canon'}:{self.claim}"


@dataclass(frozen=True)
class Link:
    relation: str
    source: Range
    target: Range | None
    unresolved: Unresolved | None
    resolution: str
    confidence: str | None
    evidence: dict[str, str]

    def target_key(self) -> str:
        if self.target is not None:
            return self.target.endpoint()
        if self.unresolved is None:
            raise ValueError("missing target identity")
        return self.unresolved.key()

    def link_id(self, dataset: str) -> str:
        identity = [dataset, self.source.start, self.source.end]
        identity += [self.target_key(), self.relation]
        return f"{dataset}.{webc.digest(json.dumps(identity).encode())[:16]}"


@dataclass(frozen=True)
class Proposal:
    dataset: str
    revision: int
    predecessor_sha256: str | None
    reason: str
    proposer: str
    model: str
    methodology: str
    coverage: str
    links: tuple[Link, ...]

    @property
    def book(self) -> str:
        if self.dataset not in SOURCE_BOOKS:
            raise ValueError("unknown connection dataset identity")
        return SOURCE_BOOKS[self.dataset]

    @classmethod
    def read(cls, path: Path) -> "Proposal":
        return cls.parse(path.read_bytes())

    @classmethod
    def parse(cls, raw: bytes) -> "Proposal":
        data = json.loads(raw, object_pairs_hook=unique_fields)
        if (
            data.pop("status") != "pending"
            or tuple(data.pop("witness")) != WITNESS
            or tuple(data.pop("versification")) != VERSIFICATION
            or data.pop("basis") != BASIS
            or data.pop("direction") != DIRECTION
        ):
            raise ValueError(
                "expected a pending proposal on the pinned witness, versification,"
                " basis and direction"
            )
        links: list[Link] = []
        items = cast(list[dict[str, Any]], data.pop("links"))
        for value in items:
            target = value.pop("target")
            unresolved = value.pop("unresolved")
            links.append(
                Link(
                    source=Range(**value.pop("source")),
                    target=None if target is None else Range(**target),
                    unresolved=None if unresolved is None else Unresolved(**unresolved),
                    **value,
                )
            )
        return cls(links=tuple(links), **data)

    def document(self) -> dict[str, object]:
        return dict(
            status="pending",
            witness=list(WITNESS),
            versification=list(VERSIFICATION),
            basis=BASIS,
            direction=DIRECTION,
            **asdict(self),
        )

    def digest(self) -> str:
        data = dict(
            witness=WITNESS,
            versification=VERSIFICATION,
            basis=BASIS,
            direction=DIRECTION,
            **asdict(self),
        )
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
class ResolvedLink:
    id: str
    link: Link
    source: tuple[webc.Unit, ...]
    target: tuple[webc.Unit, ...]


class Index:
    """Numbered native units of the witness in canon and source order."""

    def __init__(self, books: list[webc.Book]) -> None:
        self.units: dict[str, tuple[webc.Unit, ...]] = {}
        self.positions: dict[str, tuple[str, int]] = {}
        for book in sorted(books, key=lambda book: book.canon_position):
            if not book.units:
                continue
            key = book.units[0].book
            if key in self.units:
                raise ValueError("duplicate witness book")
            self.units[key] = book.units
            for index, unit in enumerate(book.units):
                if unit.locator in self.positions or unit.book != key:
                    raise ValueError("duplicate or misplaced witness locator")
                self.positions[unit.locator] = (key, index)
        self.order = {key: index for index, key in enumerate(self.units)}

    def span(self, value: Range, what: str) -> tuple[webc.Unit, ...]:
        first = self.positions.get(value.start)
        last = self.positions.get(value.end)
        if first is None or last is None:
            raise ValueError(
                f"{what}: missing native locator {value.start}..{value.end}"
            )
        if first[0] != last[0] or last[1] < first[1]:
            raise ValueError(f"{what}: invalid native range {value.start}..{value.end}")
        return self.units[first[0]][first[1] : last[1] + 1]

    def sort_key(self, item: ResolvedLink) -> tuple[object, ...]:
        source = self.positions[item.source[0].locator][1]
        end = self.positions[item.source[-1].locator][1]
        if item.target:
            book, first = self.positions[item.target[0].locator]
            last = self.positions[item.target[-1].locator][1]
            target: tuple[object, ...] = (0, self.order[book], first, last, "")
        else:
            claim = item.link.unresolved
            assert claim is not None
            book = -1 if claim.book is None else self.order[claim.book]
            target = (1, book, 0, 0, claim.claim)
        return (source, end, *target, item.link.relation)


def validate_link(
    proposal: Proposal, index: Index, link: Link, number: int
) -> ResolvedLink:
    what = f"link {number}"
    if link.relation not in RELATIONS:
        raise ValueError(f"{what}: unknown relation")
    if link.resolution not in RESOLUTIONS:
        raise ValueError(f"{what}: unknown resolution")
    source = index.span(link.source, f"{what} source")
    if source[0].book != proposal.book:
        raise ValueError(f"{what}: source must lie in {proposal.book}")
    if link.resolution == "mapped":
        if (
            link.target is None
            or link.unresolved is not None
            or link.confidence not in CONFIDENCE
        ):
            raise ValueError(f"{what}: a mapped link needs a target and confidence")
        target = index.span(link.target, f"{what} target")
        if link.target == link.source:
            raise ValueError(f"{what}: a link cannot target its own source")
    else:
        claim = link.unresolved
        if (
            link.target is not None
            or link.confidence is not None
            or claim is None
            or not isinstance(cast(object, claim.claim), str)
            or not CLAIM.fullmatch(claim.claim)
            or (claim.book is not None and claim.book not in index.units)
        ):
            raise ValueError(
                f"{what}: an unresolved link needs an explicit claim in the canon"
                " and no target range or confidence"
            )
        target = ()
    evidence = link.evidence
    if (
        not isinstance(cast(object, evidence), dict)
        or evidence.keys() != EVIDENCE_FIELDS
        or not all(isinstance(cast(object, v), str) for v in evidence.values())
        or not all(
            evidence[key].strip()
            for key in ("formula_locator", "formula", "correspondence")
        )
        or any(len(value.splitlines()) > 1 for value in evidence.values())
    ):
        raise ValueError(f"{what}: incomplete or malformed evidence")
    if evidence["formula_locator"] not in {unit.locator for unit in source}:
        raise ValueError(f"{what}: evidence locator lies outside the source")
    if (link.resolution == "unresolved" or link.confidence != "high") and not (
        evidence["uncertainty"].strip()
    ):
        raise ValueError(f"{what}: uncertain or unresolved links need a note")
    return ResolvedLink(link.link_id(proposal.dataset), link, source, target)


def validate(proposal: Proposal, books: list[webc.Book]) -> list[ResolvedLink]:
    if type(proposal.revision) is not int or proposal.revision < 1:
        raise ValueError("revision must be a positive integer")
    previous = proposal.predecessor_sha256
    if (proposal.revision == 1 and previous is not None) or (
        proposal.revision > 1 and not re.fullmatch(r"[a-f0-9]{64}", previous or "")
    ):
        raise ValueError("invalid predecessor dependency")
    if not all(
        isinstance(cast(object, value), str) and value.strip()
        for value in (
            proposal.reason,
            proposal.proposer,
            proposal.model,
            proposal.methodology,
        )
    ):
        raise ValueError("proposal provenance is incomplete")
    if proposal.coverage not in COVERAGE:
        raise ValueError("coverage must be partial or complete")
    if not proposal.links:
        raise ValueError("a proposal needs at least one link")
    index = Index(books)
    if proposal.book not in index.units:
        raise ValueError("source book is missing from the witness")
    resolved = [
        validate_link(proposal, index, link, number)
        for number, link in enumerate(proposal.links, 1)
    ]
    seen: set[str] = set()
    for item in resolved:
        if item.id in seen:
            raise ValueError(f"{item.id}: duplicate connection")
        seen.add(item.id)
    if resolved != sorted(resolved, key=index.sort_key):
        raise ValueError("links must follow source order, then canon target order")
    return resolved


def metrics(proposal: Proposal, tree: list[ResolvedLink]) -> dict[str, object]:
    return {
        "dataset": proposal.dataset,
        "revision": proposal.revision,
        "content_sha256": proposal.digest(),
        "coverage": proposal.coverage,
        "links": len(tree),
        "resolution": dict(sorted(Counter(i.link.resolution for i in tree).items())),
        "relation": dict(sorted(Counter(i.link.relation for i in tree).items())),
        "confidence": dict(
            sorted(Counter(i.link.confidence or "none" for i in tree).items())
        ),
        "target_books": dict(
            sorted(Counter(i.target[0].book for i in tree if i.target).items())
        ),
        "endpoints": len(endpoints(tree)),
        "source_units": len({u.locator for i in tree for u in i.source}),
        "target_units": len({u.locator for i in tree for u in i.target}),
    }


def project(tree: list[ResolvedLink]) -> list[dict[str, object]]:
    return [
        {
            "id": item.id,
            "direction": DIRECTION,
            "relation": item.link.relation,
            "source": {
                "passage": item.link.source.endpoint(),
                "range": [item.link.source.start, item.link.source.end],
                "native_locators": [unit.locator for unit in item.source],
            },
            "target": None
            if item.link.target is None
            else {
                "passage": item.link.target.endpoint(),
                "range": [item.link.target.start, item.link.target.end],
                "native_locators": [unit.locator for unit in item.target],
            },
            "target_key": item.link.target_key(),
            "unresolved": None
            if item.link.unresolved is None
            else asdict(item.link.unresolved),
            "resolution": item.link.resolution,
            "confidence": item.link.confidence,
            "evidence": item.link.evidence,
        }
        for item in tree
    ]


def table(tree: list[ResolvedLink]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        (
            "id",
            "direction",
            "relation",
            "source_start",
            "source_end",
            "target_start",
            "target_end",
            "target_key",
            "target_book",
            "resolution",
            "confidence",
            *sorted(EVIDENCE_FIELDS),
        )
    )
    for item in tree:
        link = item.link
        writer.writerow(
            (
                item.id,
                DIRECTION,
                link.relation,
                link.source.start,
                link.source.end,
                link.target.start if link.target else "",
                link.target.end if link.target else "",
                link.target_key(),
                (link.unresolved.book or "") if link.unresolved else "",
                link.resolution,
                link.confidence or "",
                *(link.evidence[key] for key in sorted(EVIDENCE_FIELDS)),
            )
        )
    return out.getvalue().encode()


def endpoints(tree: list[ResolvedLink]) -> dict[str, tuple[webc.Unit, ...]]:
    found: dict[str, tuple[webc.Unit, ...]] = {}
    for item in tree:
        found[item.link.source.endpoint()] = item.source
        if item.link.target is not None:
            found[item.link.target.endpoint()] = item.target
    return dict(sorted(found.items()))


def records(proposal: Proposal, tree: list[ResolvedLink]) -> dict[str, list[Row]]:
    passages = endpoints(tree)
    return {
        "native_passage": [(passage, *webc_load.KEY) for passage in passages],
        "native_passage_span": [
            (passage, index, *webc_load.KEY, unit.locator, None)
            for passage, units in passages.items()
            for index, unit in enumerate(units, 1)
        ],
        "link": [
            (
                proposal.dataset,
                proposal.revision,
                item.id,
                position,
                DIRECTION,
                item.link.relation,
                item.link.source.endpoint(),
                None if item.link.target is None else item.link.target.endpoint(),
                item.link.target_key(),
                item.link.unresolved.book if item.link.unresolved else None,
                item.link.resolution,
                item.link.confidence,
                {
                    "origin": "sacra73-editorial",
                    "witness": list(WITNESS),
                    "versification": list(VERSIFICATION),
                    "basis": BASIS,
                    "proposer": proposal.proposer,
                    "model": proposal.model,
                    "methodology": proposal.methodology,
                    "predecessor_sha256": proposal.predecessor_sha256,
                    "source_range": [item.link.source.start, item.link.source.end],
                    "target_range": None
                    if item.link.target is None
                    else [item.link.target.start, item.link.target.end],
                    "unresolved": None
                    if item.link.unresolved is None
                    else asdict(item.link.unresolved),
                    **item.link.evidence,
                },
            )
            for position, item in enumerate(tree, 1)
        ],
    }


def copy_rows(conn: Connection[Row], schema: str, name: str, rows: list[Row]) -> None:
    with (
        conn.cursor() as cursor,
        cursor.copy(
            sql.SQL("COPY {} FROM STDIN").format(sql.Identifier(schema, name))
        ) as copy,
    ):
        for row in rows:
            copy.write_row(tuple(Jsonb(v) if isinstance(v, dict) else v for v in row))


def same(actual: Sequence[Row], expected: Sequence[Row], size: int) -> bool:
    def order(row: Row) -> str:
        return repr(row[:size])

    return sorted(actual, key=order) == sorted(expected, key=order)


def load(
    conn: Connection[Row],
    books: list[webc.Book],
    proposal: Proposal,
    *,
    review: Review | None = None,
    dry_run: bool = True,
) -> bool:
    """Return whether the transaction inserted a revision."""
    tree = validate(proposal, books)
    if review is None and not dry_run:
        raise PermissionError("independent editorial acceptance is required")
    reviewer = review.reviewer if review else "Pending review (rollback rehearsal)"
    reviewed_on = review.accepted_date(proposal) if review else date(1970, 1, 1)
    key = (proposal.dataset, proposal.revision)
    dependency = proposal.predecessor_sha256
    rows = records(proposal, tree)
    revision: Row = (
        *key,
        proposal.revision - 1 if dependency is not None else None,
        proposal.digest(),
        BASIS,
        proposal.coverage,
        proposal.reason,
        reviewer,
        reviewed_on,
        RIGHTS,
    )
    passages = [row[0] for row in rows["native_passage"]]

    with conn.transaction(force_rollback=dry_run):
        conn.execute("SET LOCAL statement_timeout = '45s'")
        conn.execute("SET CONSTRAINTS ALL DEFERRED")
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            (ENDPOINT_PREFIX,),
        )
        webc_load.load(conn, books, verify_only=True)
        if dependency is not None and conn.execute(
            "SELECT content_sha256 FROM connection.revision"
            " WHERE (dataset_id, revision) = (%s,%s)",
            (proposal.dataset, proposal.revision - 1),
        ).fetchone() != (dependency,):
            raise ValueError("accepted predecessor digest does not match")
        inserted = (
            conn.execute(
                "SELECT 1 FROM connection.revision"
                " WHERE (dataset_id, revision) = (%s,%s)",
                key,
            ).fetchone()
            is None
        )
        # Reuse exact witness-scoped endpoints and add only the missing ones.
        present = {
            row[0]
            for row in conn.execute(
                "SELECT passage_id FROM scripture.native_passage"
                " WHERE passage_id = ANY(%s)",
                (passages,),
            )
        }
        missing = set(passages) - present
        copy_rows(
            conn,
            "scripture",
            "native_passage",
            [row for row in rows["native_passage"] if row[0] in missing],
        )
        copy_rows(
            conn,
            "scripture",
            "native_passage_span",
            [row for row in rows["native_passage_span"] if row[0] in missing],
        )
        for name, size in (("native_passage", 1), ("native_passage_span", 2)):
            actual = conn.execute(
                sql.SQL("SELECT * FROM {} WHERE passage_id = ANY(%s)").format(
                    sql.Identifier("scripture", name)
                ),
                (passages,),
            ).fetchall()
            if not same(actual, rows[name], size):
                raise ValueError(
                    f"stored scripture.{name} differs from exact endpoints"
                )
        if inserted:
            conn.execute(
                "INSERT INTO connection.identity VALUES (%s) ON CONFLICT DO NOTHING",
                (proposal.dataset,),
            )
            copy_rows(conn, "connection", "link", rows["link"])
            copy_rows(conn, "connection", "revision", [revision])
        for name, expected, size in (
            ("link", rows["link"], 3),
            ("revision", [revision], 2),
        ):
            actual = conn.execute(
                sql.SQL(
                    "SELECT * FROM {} WHERE (dataset_id, revision) = (%s,%s)"
                ).format(sql.Identifier("connection", name)),
                key,
            ).fetchall()
            if not same(actual, expected, size):
                raise ValueError(
                    f"stored connection.{name} differs from exact proposal records"
                )
        conn.execute("SET CONSTRAINTS ALL IMMEDIATE")
    return inserted


PAYLOAD = ("connections.json", "connections.csv", "NOTICE.txt")
CLEARED_NOTICE = (
    "S73 Biblical Connections · Sacra73\n"
    "Original editorial evidence descriptions: CC-BY-4.0.\n"
    "Factual identifiers and native locators: CC0-1.0.\n"
    "Basis: Sacra73 reading of numbered verse wording only; no third-party\n"
    "cross-reference notes, compilations or Navarra material.\n"
    "Witness: World English Bible Catholic Edition (eBible.org; eng-web-c).\n"
    "World English Bible is a trademark of eBible.org.\n"
    "Witness information: https://ebible.org/eng-web-c/\n"
)
CANDIDATE_NOTICE = (
    "S73 Biblical Connections · Sacra73 · PRIVATE PENDING CANDIDATE\n"
    "Not reviewed and not cleared. No license is granted and public\n"
    "distribution is denied pending independent review and a Director\n"
    "rights decision.\n"
    "Basis: Sacra73 reading of numbered verse wording only; no third-party\n"
    "cross-reference notes, compilations or Navarra material.\n"
    "Witness: World English Bible Catholic Edition (eBible.org; eng-web-c).\n"
    "World English Bible is a trademark of eBible.org.\n"
)


def payload(tree: list[ResolvedLink], notice: str = CLEARED_NOTICE) -> dict[str, bytes]:
    return {
        "connections.json": json_bytes(project(tree)),
        "connections.csv": table(tree),
        "NOTICE.txt": notice.encode(),
    }


def export_scope(
    proposal: Proposal, tree: list[ResolvedLink], review: Review | None
) -> dict[str, object]:
    """Return the exact scope a Director decision must approve."""
    return {
        "status": "approved",
        "dataset": proposal.dataset,
        "revision": proposal.revision,
        "content_sha256": proposal.digest(),
        "review": None
        if review is None
        else {
            "status": review.status,
            "content_sha256": review.content_sha256,
            "reviewer": review.reviewer,
            "reviewed_on": review.reviewed_on,
        },
        "witness_sha256": webc.DIGEST,
        "formats": ["json", "csv"],
        "fields": [
            "ids",
            "direction",
            "relation",
            "native-locators",
            "resolution",
            "confidence",
            "editorial-evidence",
        ],
        "payload_sha256": {
            name: webc.digest(data) for name, data in payload(tree).items()
        },
        "use": "public-distribution",
        "editorial_license": "CC-BY-4.0",
        "factual_license": "CC0-1.0",
    }


def bundle_files(
    proposal: Proposal,
    tree: list[ResolvedLink],
    files: dict[str, bytes],
    rights: dict[str, object],
) -> dict[str, bytes]:
    if tuple(files) != PAYLOAD:
        raise ValueError("unexpected bundle payload")
    files = dict(files)
    files["manifest.json"] = json_bytes(
        {
            "name": NAME,
            "dataset": proposal.dataset,
            "revision": proposal.revision,
            "content_sha256": proposal.digest(),
            "witness": list(WITNESS),
            "versification": list(VERSIFICATION),
            "basis": BASIS,
            "direction": DIRECTION,
            "metrics": metrics(proposal, tree),
            "rights": rights,
            "sha256": {name: webc.digest(data) for name, data in files.items()},
        }
    )
    files["SHA256SUMS"] = "".join(
        f"{webc.digest(data)}  {name}\n" for name, data in sorted(files.items())
    ).encode()
    return files


def write_private(out: Path, files: dict[str, bytes], repository: Path) -> None:
    """Write a complete bundle to a new private directory outside Git."""
    target = out.resolve()
    if target == repository or repository in target.parents:
        raise PermissionError("HOLD: private candidates stay outside the repository")
    with TemporaryDirectory(prefix=".connections-", dir=out.parent) as temp:
        bundle = Path(temp) / "bundle"
        bundle.mkdir(mode=0o700)
        for name, data in files.items():
            path = bundle / name
            path.write_bytes(data)
            os.chmod(path, 0o600)
        out.mkdir(mode=0o700)
        try:
            bundle.replace(out)
        except OSError:
            out.rmdir()
            raise


def candidate(
    out: Path, proposal: Proposal, books: list[webc.Book], repository: Path
) -> dict[str, bytes]:
    """Stage a private pending candidate; it carries no export permission.

    The proposed scope lists the exact cleared payload hashes a Director
    decision would bind, with the review still to be recorded.
    """
    tree = validate(proposal, books)
    rights: dict[str, object] = {
        "status": "pending",
        "public_export": "denied",
        "proposed_scope": export_scope(proposal, tree, None) | {"status": "proposed"},
    }
    files = bundle_files(proposal, tree, payload(tree, CANDIDATE_NOTICE), rights)
    write_private(out, files, repository)
    return files


def stage(
    out: Path,
    proposal: Proposal,
    books: list[webc.Book],
    review: Review,
    approval: dict[str, object],
    repository: Path,
) -> dict[str, bytes]:
    """Stage an independently accepted bundle under an exact rights decision."""
    review.accepted_date(proposal)
    tree = validate(proposal, books)
    require_export_approval(approval, export_scope(proposal, tree, review))
    files = payload(tree)
    if {name: webc.digest(data) for name, data in files.items()} != approval[
        "payload_sha256"
    ]:
        raise PermissionError("HOLD: payload differs from the approved hashes")
    files = bundle_files(proposal, tree, files, approval)
    write_private(out, files, repository)
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("proposal", type=Path)
    parser.add_argument("--port", type=int)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--review", type=Path)
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    if args.apply and (args.port is None or args.review is None):
        parser.error("--apply requires --port and --review")
    if args.export and not (args.review and args.approval):
        parser.error("HOLD: --export requires --review and --approval")
    repository = Path(__file__).resolve().parents[2]
    books, _ = webc.parse(args.archive)
    proposal = Proposal.read(args.proposal)
    review = (
        Review(**json.loads(args.review.read_bytes(), object_pairs_hook=unique_fields))
        if args.review
        else None
    )
    tree = validate(proposal, books)
    print(json_bytes(metrics(proposal, tree)).decode(), end="", file=sys.stderr)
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
    if args.candidate:
        candidate(args.candidate, proposal, books, repository)
    if args.export and review:
        stage(
            args.export,
            proposal,
            books,
            review,
            json.loads(args.approval.read_bytes(), object_pairs_hook=unique_fields),
            repository,
        )


if __name__ == "__main__":
    main()
