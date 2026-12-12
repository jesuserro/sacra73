# SPDX-License-Identifier: Apache-2.0
"""Stage the seven revision-1 outlines and their approved fingerprints."""

import argparse
import json
import re
import tomllib
from dataclasses import asdict
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast

from sacra73 import alternative_outline as alt
from sacra73 import fingerprint as fp
from sacra73 import reference_outline as ref
from sacra73 import webc
from sacra73.native_outlines import ROOT, WEBC_MANIFEST, WEBC_MANIFEST_SHA256

ALTERNATIVES = (
    "s73.alt.gen.narrative-of-promise",
    "s73.alt.jhn.signs",
    "s73.alt.psa.theme-refuge",
)
OUTLINES = (*ref.PILOTS, *ALTERNATIVES)
DECISION = "S73-20261212-REF-ALT-FP-01"
AUTHORITY = "Sacra73 Director"
REVIEWER = "Claude Sonnet 5.5 (S73 session director, AI)"
REVIEW_DATE = date(2026, 12, 12)
METHOD_SHA256 = "e8ab25907a582e828853d3cd2efb4f28470f169658d545ba45eee21fb9982c93"
SVG_SHA256 = "b1ca7b7e6e2473eb79f967c9a1bae926e3e39ec7b66d7293a3b8f76b6db1014b"
# File identities from the Director's corrected fingerprint checksum evidence.
FINGERPRINT_JSON_SHA256 = {
    "145152cd9c22413a2670f3d83680f0f36ed2334a14d9f2cb2c3ac1be8808f5d0.json": (
        "be83b98f4c6a27f635e2910c8eb02d11f40f10fe239eeaedc0e25e58a435d264"
    ),
    "1949afde69e9e13ad795a13afc5b26973a3295e25e5094d771ed0dba7df8a6c7.json": (
        "4f9a8569493de85cfafaf7746ab4beca0b4143cd5d6919335e2fecc20f266249"
    ),
    "5f8066b3ec71ab7f543ec021c5cfdf0dceffb34139866d84b686180afcae31ee.json": (
        "48a2ec601c79290b1443a2ed5ae678a58f98cef5328d1d68ca847d8dc0d987df"
    ),
    "83cb784f8450d3d17bdc8a36459543e630ff36ba05530be6622f778272e5709a.json": (
        "5b290f7eb5e02a416cdd979edd5d43ce2a92cc3f83aa7f57914a2ae235fef103"
    ),
    "ba7346c885424c3076d3f670930a1e047fac3fefd2574aa766bf661362d51742.json": (
        "54e2b5ea7e94e1e8690438f72bae2ebb311e4125fe3233c6b74f0f3771b92d0d"
    ),
    "bf48b9fc6b5aa48f3c0cd0b1579233ca653664acd9d302cabf590534ef00aee4.json": (
        "b3d2c7c6ccf3cdc0b3bffbd9d3bddf25b5be4e37c834121a3931541b5a138923"
    ),
    "e008d2d421f8ef8ddb3633a81ac3b06cdcaa9ff886a9b897701e790f4d80bf94.json": (
        "c468c11be23b8dc0875bf4ea7d4be7383880af8c891659f2172105e1cee37922"
    ),
    "s73.fp.structure-v1.json": (
        "e8ab25907a582e828853d3cd2efb4f28470f169658d545ba45eee21fb9982c93"
    ),
}
DATASET_VERSION = "0.1.0"


def approved_digests() -> dict[str, str]:
    with (ROOT / "docs/sources.toml").open("rb") as stream:
        approval = tomllib.load(stream).get("structure_approval")
    if not isinstance(approval, dict):
        raise PermissionError("missing structure approval")
    record = cast(dict[str, object], approval)
    digests = record.get("content_sha256")
    expected = {
        "decision": DECISION,
        "approved_by": AUTHORITY,
        "reviewer": REVIEWER,
        "proposer": "Codex",
        "decided_on": REVIEW_DATE,
        "status": "approved-scoped",
        "source": webc.SOURCE,
        "revision": webc.REVISION,
        "witness_sha256": webc.DIGEST,
        "proposal_revision": 1,
        "outline_formats": ["JSON", "Markdown"],
        "editorial_terms": "CC-BY-4.0",
        "editorial_scope": ["original Sacra73 titles", "organization and boundaries"],
        "factual_terms": "CC0-1.0",
        "factual_scope": ["IDs", "native locators", "coverage", "numerical metrics"],
        "fingerprint_formats": ["JSON", "SVG"],
        "fingerprint_method": fp.ALGORITHM.id,
        "fingerprint_method_version": 1,
        "fingerprint_method_sha256": METHOD_SHA256,
        "excluded": [
            "source wording",
            "source notes",
            "raw provenance notes",
            "archives",
            "personal information",
            "private paths",
            "Navarra",
            "new third-party content",
        ],
        "publisher_terms": webc.RIGHTS_URL,
        "content_sha256": digests,
    }
    if record != expected or not isinstance(digests, dict):
        raise PermissionError("unexpected structure approval scope")
    approved = cast(dict[str, object], digests)
    if approved.keys() != set(OUTLINES) or any(
        not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value)
        for value in approved.values()
    ):
        raise PermissionError("expected the seven approved proposal digests")
    return {key: str(value) for key, value in approved.items()}


def dataset(
    identity: str, artifacts: list[str], outlines: tuple[str, ...]
) -> dict[str, object]:
    return {
        "dataset_id": identity,
        "dataset_version": DATASET_VERSION,
        "artifacts": artifacts,
        "outlines": list(outlines),
    }


def stage(
    out: Path,
    archive: Path,
    reference_paths: list[Path],
    alternative_paths: list[Path],
    review_path: Path,
    reference_approval_path: Path,
) -> None:
    approved = approved_digests()
    references = [ref.Proposal.read(path) for path in reference_paths]
    alternatives = [alt.Proposal.read(path) for path in alternative_paths]
    proposals = [*references, *alternatives]
    if tuple(item.outline for item in proposals) != OUTLINES:
        raise PermissionError("provide all seven approved proposals in pilot order")
    reviews = {
        key: ref.Review(**value)
        for key, value in json.loads(
            review_path.read_bytes(), object_pairs_hook=ref.unique_fields
        ).items()
    }
    if reviews.keys() != approved.keys():
        raise PermissionError("trusted reviews for all seven proposals are required")
    revisions: list[dict[str, object]] = []
    for proposal in proposals:
        digest = approved[proposal.outline]
        if proposal.revision != 1 or proposal.digest() != digest:
            raise PermissionError(
                f"unapproved proposal revision for {proposal.outline}"
            )
        review = reviews[proposal.outline]
        if review != ref.Review("accepted", digest, REVIEWER, REVIEW_DATE.isoformat()):
            raise PermissionError(f"unexpected review for {proposal.outline}")
        review.accepted_date(proposal)
        revisions.append(
            dict(outline=proposal.outline, revision=1, content_sha256=digest)
        )

    reference_approval = json.loads(
        reference_approval_path.read_bytes(), object_pairs_hook=ref.unique_fields
    )
    ref.require_export_approval(
        reference_approval,
        dict(ref.export_scope(), revisions=revisions[: len(references)]),
    )
    if (
        reference_approval["decision"] != DECISION
        or reference_approval["approved_by"] != AUTHORITY
    ):
        raise PermissionError("unexpected reference decision or authority")
    if webc.digest(fp.canonical(asdict(fp.ALGORITHM))) != METHOD_SHA256:
        raise PermissionError("unapproved fingerprint method")

    books, _ = webc.parse(archive)
    with TemporaryDirectory(prefix=".structure-bundle-", dir=out.parent) as temp:
        scratch = Path(temp)
        reference_dir = scratch / "reference"
        ref.stage_collection(
            reference_dir,
            references,
            books,
            {key: reviews[key] for key in ref.PILOTS},
            reference_approval,
        )
        trees = [
            alt.resolve(proposal, ref.witness_book(proposal, books))
            for proposal in alternatives
        ]
        files = {
            "reference-outline.json": (reference_dir / "outline.json").read_bytes(),
            "reference-outline.md": (reference_dir / "outline.md").read_bytes(),
            "alternative-outlines.json": ref.json_bytes(
                [
                    {
                        "outline": proposal.outline,
                        "kind": proposal.kind,
                        "sections": ref.project(tree),
                    }
                    for proposal, tree in zip(alternatives, trees, strict=True)
                ]
            ),
            "alternative-outlines.md": (
                f"# {alt.NAME}\n\n"
                + "\n".join(ref.render(tree, heading=False) for tree in trees)
            ).encode(),
        }

        records = scratch / "fingerprints"
        measurements = [
            fp.record(records, proposal, ref.witness_book(proposal, books))
            for proposal in proposals
        ]
        svg = fp.render(measurements)
        if webc.digest(svg) != SVG_SHA256:
            raise PermissionError("fingerprint SVG differs from the reviewed bytes")
        fingerprint_files = {
            path.name: path.read_bytes() for path in sorted(records.iterdir())
        }
        if {
            name: webc.digest(data) for name, data in fingerprint_files.items()
        } != FINGERPRINT_JSON_SHA256:
            raise PermissionError("fingerprint JSON differs from the reviewed bytes")
        files.update(fingerprint_files)
        files["fingerprints.svg"] = svg
        files["NOTICE.txt"] = (
            "Sacra73 · Decision S73-20261212-REF-ALT-FP-01\n"
            "Original titles, structure, boundaries and visualization: CC-BY-4.0 "
            "where Sacra73 holds rights. Attribute to Sacra73.\n"
            "Factual IDs, native locators, coverage and metrics: CC0-1.0 "
            "where rights permit.\n"
            "Witness: World English Bible Catholic Edition (eBible.org). "
            "World English Bible is a trademark of eBible.org. "
            f"Publisher terms: {webc.RIGHTS_URL}\n"
        ).encode()
        files["structure-manifest.json"] = ref.json_bytes(
            {
                "schema_version": 1,
                "decision": DECISION,
                "approved_by": AUTHORITY,
                "proposer": "Codex",
                "reviewer": REVIEWER,
                "reviewed_on": REVIEW_DATE.isoformat(),
                "witness": ref.WITNESS,
                "revisions": revisions,
                "datasets": [
                    dataset(
                        "s73-reference-outlines",
                        ["reference-outline.json", "reference-outline.md"],
                        tuple(ref.PILOTS),
                    ),
                    dataset(
                        "s73-alternative-outlines",
                        ["alternative-outlines.json", "alternative-outlines.md"],
                        ALTERNATIVES,
                    ),
                    dataset(
                        "s73-structural-fingerprints",
                        [*fingerprint_files, "fingerprints.svg"],
                        OUTLINES,
                    ),
                ],
                "wording_manifest": {
                    "url": WEBC_MANIFEST,
                    "sha256": WEBC_MANIFEST_SHA256,
                },
                "native_outline_manifest": {
                    "url": "https://github.com/jesuserro/sacra73/releases/download/"
                    "v0.4.0/outline-manifest.json",
                    "sha256": (
                        "e28abb5bdc68b41ee67892c55c812fbe0003a8064825f2fb7c1dc24c6ef74195"
                    ),
                },
                "sha256": {name: webc.digest(data) for name, data in files.items()},
            }
        )
        files["SHA256SUMS"] = "".join(
            f"{webc.digest(data)}  {name}\n" for name, data in sorted(files.items())
        ).encode()

        bundle = scratch / "bundle"
        bundle.mkdir(mode=0o700)
        for name, data in files.items():
            (bundle / name).write_bytes(data)
        out.mkdir(mode=0o700)
        try:
            bundle.replace(out)
        except OSError:
            out.rmdir()
            raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reference", type=Path, nargs=4, required=True)
    parser.add_argument("--alternative", type=Path, nargs=3, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--reference-approval", type=Path, required=True)
    args = parser.parse_args()
    stage(
        args.out,
        args.archive,
        args.reference,
        args.alternative,
        args.review,
        args.reference_approval,
    )


if __name__ == "__main__":
    main()
