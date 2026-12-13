# SPDX-License-Identifier: Apache-2.0
"""Prepare or verify the private v0.4.5 editorial bundle."""

import argparse
import json
import re
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast

from sacra73 import alternative_outline as alt
from sacra73 import fingerprint as fp
from sacra73 import reference_outline as ref
from sacra73 import structure_bundle as old
from sacra73 import webc

REVIEWER = "ChatGPT Director (AI)"
REVIEW_DATE = "2026-12-13"
DATASET_VERSION = "0.2.0"
FORMATS = ["JSON", "Markdown", "SVG", "CSV", "TXT", "SHA256SUMS"]
FIELDS = [
    "outline IDs, hierarchy, original editorial titles and native locators",
    "outline kinds and revision identities",
    "fingerprint method, coverage and structural metrics",
    "fingerprint and observatory projections",
    "review identities, attribution, manifest metadata and checksums",
]
RIGHTS = {
    "editorial": "CC-BY-4.0 where Sacra73 holds rights",
    "factual": "CC0-1.0 where rights permit",
    "publisher_terms": webc.RIGHTS_URL,
}


def read_object(path: Path) -> dict[str, object]:
    value = json.loads(path.read_bytes(), object_pairs_hook=ref.unique_fields)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return cast(dict[str, object], value)


def hashes(files: dict[str, bytes]) -> dict[str, str]:
    return {name: webc.digest(data) for name, data in files.items()}


def build(
    archive: Path,
    references: list[Path],
    alternatives: list[Path],
    review_path: Path,
) -> tuple[dict[str, bytes], list[dict[str, object]]]:
    proposals = [
        *(ref.Proposal.read(path) for path in references),
        *(alt.Proposal.read(path) for path in alternatives),
    ]
    if tuple(item.outline for item in proposals) != old.OUTLINES:
        raise PermissionError("provide the seven editorial proposals in pilot order")
    baseline = old.approved_digests()
    reviews = read_object(review_path)
    if reviews.keys() != baseline.keys():
        raise PermissionError("exact editorial reviews are required for all pilots")
    revisions: list[dict[str, object]] = []
    for proposal in proposals:
        genesis = proposal.outline == "s73.ref.gen"
        digest = proposal.digest()
        revision, predecessor = (
            (1, None) if genesis else (2, baseline[proposal.outline])
        )
        if (proposal.revision, proposal.predecessor_sha256) != (revision, predecessor):
            raise PermissionError("incorrect editorial revision or predecessor")
        if genesis and digest != baseline[proposal.outline]:
            raise PermissionError("Genesis must match the approved revision")
        reviewer = old.REVIEWER if genesis else REVIEWER
        reviewed_on = old.REVIEW_DATE.isoformat() if genesis else REVIEW_DATE
        review = ref.Review("accepted", digest, reviewer, reviewed_on)
        if reviews[proposal.outline] != asdict(review):
            raise PermissionError(f"unexpected editorial review for {proposal.outline}")
        review.accepted_date(proposal)
        revisions.append(
            {
                "outline": proposal.outline,
                "revision": revision,
                "content_sha256": digest,
                "predecessor_sha256": predecessor,
                "reviewer": reviewer,
                "reviewed_on": reviewed_on,
            }
        )
    return project_bundle(archive, proposals, revisions), revisions


def project_bundle(
    archive: Path,
    proposals: list[ref.Proposal],
    revisions: list[dict[str, object]],
    *,
    dataset_version: str = DATASET_VERSION,
    notice_title: str = "Editorial consolidation candidate",
) -> dict[str, bytes]:
    if webc.digest(fp.canonical(asdict(fp.ALGORITHM))) != old.METHOD_SHA256:
        raise PermissionError("fingerprint method differs from the pinned method")

    books, _ = webc.parse(archive)
    ref_sections: list[dict[str, object]] = []
    alt_sections: list[dict[str, object]] = []
    ref_trees: list[str] = []
    alt_trees: list[str] = []
    rows: list[tuple[str, fp.Fingerprint]] = []
    with TemporaryDirectory(prefix="s73-editorial-") as temp:
        records = Path(temp)
        for proposal in proposals:
            book = ref.witness_book(proposal, books)
            if isinstance(proposal, alt.Proposal):
                tree = alt.resolve(proposal, book)
                alt_sections.append(
                    {
                        "outline": proposal.outline,
                        "kind": proposal.kind,
                        "sections": ref.project(tree),
                    }
                )
                alt_trees.append(ref.render(tree, heading=False))
                kind = "alternative"
            else:
                tree = ref.resolve(proposal, book)
                ref_sections.extend(ref.project(tree))
                ref_trees.append(ref.render(tree, heading=False))
                kind = "reference"
            rows.append((kind, fp.record(records, proposal, book)))
        files = {path.name: path.read_bytes() for path in sorted(records.iterdir())}
    fingerprint_names = [*files, "fingerprints.svg"]
    measurements = [measurement for _, measurement in rows]
    files.update(
        {
            "reference-outline.json": ref.json_bytes(ref_sections),
            "reference-outline.md": (
                f"# {ref.NAME}\n\n" + "\n".join(ref_trees)
            ).encode(),
            "alternative-outlines.json": ref.json_bytes(alt_sections),
            "alternative-outlines.md": (
                f"# {alt.NAME}\n\n" + "\n".join(alt_trees)
            ).encode(),
            "fingerprints.svg": fp.render(measurements),
            "observatory-v1.svg": fp.render_observatory_v1(measurements),
            "observatory-v1.csv": fp.observatory_summary_v1(rows),
            "NOTICE.txt": (
                f"Sacra73 · {notice_title}\n"
                "Distribution requires a separate exact-scope rights decision.\n"
                "Proposed terms for original editorial titles, structure, boundaries "
                "and visualization: CC-BY-4.0 where Sacra73 holds rights. "
                "Attribute to Sacra73.\n"
                "Proposed terms for factual IDs, native locators, coverage and "
                "metrics: "
                "CC0-1.0 where rights permit.\n"
                "Witness: World English Bible Catholic Edition (eBible.org). "
                "World English Bible is a trademark of eBible.org. "
                f"Publisher terms: {webc.RIGHTS_URL}\n"
            ).encode(),
        }
    )
    alternatives = tuple(p.outline for p in proposals if isinstance(p, alt.Proposal))
    references = tuple(p.outline for p in proposals if not isinstance(p, alt.Proposal))
    outlines = tuple(p.outline for p in proposals)
    datasets = [
        old.dataset(
            "s73-reference-outlines",
            ["reference-outline.json", "reference-outline.md"],
            references,
        ),
        old.dataset(
            "s73-alternative-outlines",
            ["alternative-outlines.json", "alternative-outlines.md"],
            alternatives,
        ),
        old.dataset("s73-structural-fingerprints", fingerprint_names, outlines),
        old.dataset(
            "s73-structural-observatory",
            ["observatory-v1.svg", "observatory-v1.csv"],
            outlines,
        ),
    ]
    files["structure-manifest.json"] = ref.json_bytes(
        {
            "schema_version": 1,
            "status": "private-candidate",
            "witness": ref.WITNESS,
            "revisions": revisions,
            "fingerprint_method_sha256": old.METHOD_SHA256,
            "proposed_rights": RIGHTS,
            "wording_manifest": {
                "url": old.WEBC_MANIFEST,
                "sha256": old.WEBC_MANIFEST_SHA256,
            },
            "native_outline_manifest": {
                "url": "https://github.com/jesuserro/sacra73/releases/download/"
                "v0.4.0/outline-manifest.json",
                "sha256": (
                    "e28abb5bdc68b41ee67892c55c812fbe0003a8064825f2fb7c1dc24c6ef74195"
                ),
            },
            "datasets": [
                dict(
                    dataset,
                    dataset_version=DATASET_VERSION
                    if dataset["dataset_id"] == "s73-alternative-outlines"
                    else dataset_version,
                )
                for dataset in datasets
            ],
            "sha256": hashes(files),
        }
    )
    files["SHA256SUMS"] = "".join(
        f"{digest}  {name}\n" for name, digest in sorted(hashes(files).items())
    ).encode()
    return files


def verify_scope(
    scope_path: Path, files: dict[str, bytes], revisions: list[dict[str, object]]
) -> None:
    verify_distribution_scope(scope_path, files, revisions)


def verify_distribution_scope(
    scope_path: Path,
    files: dict[str, bytes],
    revisions: list[dict[str, object]],
    *,
    previous_decisions: tuple[str, ...] = (old.DECISION,),
    version: str = "v0.4.5",
) -> None:
    scope = read_object(scope_path)
    decision = scope.get("decision")
    expected = {
        "status": "approved-scoped",
        "use": "public-distribution",
        "approved_by": old.AUTHORITY,
        "decision": decision,
        "witness": list(ref.WITNESS),
        "revisions": revisions,
        "fingerprint_method_sha256": old.METHOD_SHA256,
        "formats": FORMATS,
        "fields": FIELDS,
        "rights": RIGHTS,
        "sha256": hashes(files),
    }
    if (
        not isinstance(decision, str)
        or not re.fullmatch(r"S73-[0-9]{8}-[A-Z0-9-]+", decision)
        or decision in previous_decisions
        or fp.canonical(scope) != fp.canonical(expected)
    ):
        raise PermissionError(f"exact {version} distribution scope is required")


def stage(out: Path, files: dict[str, bytes]) -> None:
    with TemporaryDirectory(prefix=".editorial-bundle-", dir=out.parent) as temp:
        bundle = Path(temp)
        payload = bundle / "bundle"
        payload.mkdir(mode=0o700)
        for name, data in files.items():
            (payload / name).write_bytes(data)
        out.mkdir(mode=0o700)
        try:
            payload.replace(out)
        except OSError:
            out.rmdir()
            raise


def verify_files(out: Path, files: dict[str, bytes]) -> None:
    entries = {path.name: path for path in out.iterdir()}
    if entries.keys() != files.keys() or any(
        path.is_symlink() or not path.is_file() or path.read_bytes() != files[name]
        for name, path in entries.items()
    ):
        raise ValueError("existing private bundle differs from the verified bytes")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reference", type=Path, nargs=4, required=True)
    parser.add_argument("--alternative", type=Path, nargs=3, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument(
        "--verify-scope",
        type=Path,
        help="verify an existing private bundle against a trusted rights decision",
    )
    args = parser.parse_args()
    files, revisions = build(
        args.archive, args.reference, args.alternative, args.review
    )
    if args.verify_scope is None:
        stage(args.out, files)
    else:
        verify_scope(args.verify_scope, files, revisions)
        verify_files(args.out, files)


if __name__ == "__main__":
    main()
