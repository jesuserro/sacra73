# SPDX-License-Identifier: Apache-2.0
"""Prepare or verify the private v0.4.6 reference expansion bundle."""

import argparse
import json
from pathlib import Path
from typing import cast

from sacra73 import alternative_outline as alt
from sacra73 import editorial_bundle as editorial
from sacra73 import reference_outline as ref
from sacra73 import structure_bundle as old
from sacra73 import webc

NEW_REFERENCES = ("s73.ref.exo", "s73.ref.mat")
OUTLINES = (*ref.PILOTS, *NEW_REFERENCES, *old.ALTERNATIVES)
V045_SCOPE_SHA256 = "4bf29212eb758b9b1411667623e495aad20ac7a76cd545768e10a71ba84d847f"
V045_DECISION = "S73-20261213-EDITORIAL-02"


def build(
    archive: Path,
    references: list[Path],
    alternatives: list[Path],
    review_path: Path,
    prior_scope: Path,
) -> tuple[dict[str, bytes], list[dict[str, object]]]:
    proposals = [
        *(ref.Proposal.read(path) for path in references),
        *(alt.Proposal.read(path) for path in alternatives),
    ]
    if tuple(proposal.outline for proposal in proposals) != OUTLINES:
        raise PermissionError("provide the nine proposals in v0.4.6 order")

    baseline = prior_scope.read_bytes()
    if webc.digest(baseline) != V045_SCOPE_SHA256:
        raise PermissionError("the exact v0.4.5 scope record is required")
    approved = json.loads(baseline, object_pairs_hook=ref.unique_fields)
    prior_revisions = cast(list[dict[str, object]], approved["revisions"])
    prior = {item["outline"]: item for item in prior_revisions}
    reviews = editorial.read_object(review_path)
    if reviews.keys() != set(NEW_REFERENCES):
        raise PermissionError(
            "exact expansion reviews are required for Exodus and Matthew"
        )

    revisions: list[dict[str, object]] = []
    for proposal in proposals:
        key = proposal.outline
        revision: dict[str, object] = {
            "outline": key,
            "revision": proposal.revision,
            "content_sha256": proposal.digest(),
            "predecessor_sha256": proposal.predecessor_sha256,
        }
        if key in NEW_REFERENCES:
            if (proposal.revision, proposal.predecessor_sha256) != (1, None):
                raise PermissionError(f"expected first revision for {key}")
            review_fields = reviews[key]
            if not isinstance(review_fields, dict):
                raise ValueError(f"expected an editorial review object for {key}")
            review = ref.Review(**cast(dict[str, str], review_fields))
            review.accepted_date(proposal)
            revision.update(reviewer=review.reviewer, reviewed_on=review.reviewed_on)
        else:
            pinned = prior[key]
            if any(pinned[field] != value for field, value in revision.items()):
                raise PermissionError(
                    f"proposal differs from the accepted v0.4.5 revision: {key}"
                )
            revision = pinned
        revisions.append(revision)

    files = editorial.project_bundle(
        archive,
        proposals,
        revisions,
        dataset_version="0.3.0",
        notice_title="Reference expansion candidate",
    )
    for name in ("alternative-outlines.json", "alternative-outlines.md"):
        if webc.digest(files[name]) != approved["sha256"][name]:
            raise PermissionError("alternative outline bytes differ from v0.4.5")
    return files, revisions


def verify_scope(
    scope_path: Path,
    out: Path,
    files: dict[str, bytes],
    revisions: list[dict[str, object]],
) -> None:
    editorial.verify_distribution_scope(
        scope_path,
        files,
        revisions,
        previous_decisions=(old.DECISION, V045_DECISION),
        version="v0.4.6",
    )
    editorial.verify_files(out, files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reference", type=Path, nargs=6, required=True)
    parser.add_argument("--alternative", type=Path, nargs=3, required=True)
    parser.add_argument(
        "--review", type=Path, required=True, help="exact Exodus and Matthew reviews"
    )
    parser.add_argument("--prior-scope", type=Path, required=True)
    parser.add_argument("--verify-scope", type=Path)
    args = parser.parse_args()
    files, revisions = build(
        args.archive, args.reference, args.alternative, args.review, args.prior_scope
    )
    if args.verify_scope is None:
        editorial.stage(args.out, files)
    else:
        verify_scope(args.verify_scope, args.out, files, revisions)


if __name__ == "__main__":
    main()
