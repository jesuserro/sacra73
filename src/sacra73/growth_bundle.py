# SPDX-License-Identifier: Apache-2.0
"""Prepare or verify the private v0.4.7 cumulative reference bundle."""

import argparse
import json
from pathlib import Path
from typing import cast

from sacra73 import alternative_outline as alt
from sacra73 import editorial_bundle as editorial
from sacra73 import expansion_bundle as expansion
from sacra73 import reference_outline as ref
from sacra73 import structure_bundle as old
from sacra73 import webc

NEW_REFERENCES = (
    "s73.ref.lev",
    "s73.ref.num",
    "s73.ref.deu",
    "s73.ref.mrk",
    "s73.ref.luk",
)
OUTLINES = (*ref.PILOTS, *expansion.NEW_REFERENCES, *NEW_REFERENCES, *old.ALTERNATIVES)
V046_SCOPE_SHA256 = "f9684718b9806c51d720f40a4b74ccf2dfb2811aebf942db0d80edee32b8322d"
V046_DECISION = "S73-20261213-EXPANSION-03"
COUNTS = {
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    14: "fourteen",
    17: "seventeen",
    21: "twenty-one",
    25: "twenty-five",
    28: "twenty-eight",
    30: "thirty",
    34: "thirty-four",
    36: "thirty-six",
    37: "thirty-seven",
    40: "forty",
    41: "forty-one",
    47: "forty-seven",
    53: "fifty-three",
    55: "fifty-five",
    56: "fifty-six",
    59: "fifty-nine",
    60: "sixty",
    63: "sixty-three",
    68: "sixty-eight",
    72: "seventy-two",
    73: "seventy-three",
    75: "seventy-five",
    76: "seventy-six",
}


def build(
    archive: Path,
    references: list[Path],
    alternatives: list[Path],
    review_path: Path,
    prior_scope: Path,
) -> tuple[dict[str, bytes], list[dict[str, object]]]:
    return build_cumulative(
        archive,
        references,
        alternatives,
        review_path,
        prior_scope,
        outlines=OUTLINES,
        new_references=NEW_REFERENCES,
        prior_scope_sha256=V046_SCOPE_SHA256,
        prior_version="v0.4.6",
        version="v0.4.7",
        dataset_version="0.4.0",
        notice_title="Pentateuch and Gospels completion candidate",
    )


def build_cumulative(
    archive: Path,
    references: list[Path],
    alternatives: list[Path],
    review_path: Path,
    prior_scope: Path,
    *,
    outlines: tuple[str, ...],
    new_references: tuple[str, ...],
    prior_scope_sha256: str,
    prior_version: str,
    version: str,
    dataset_version: str,
    notice_title: str,
) -> tuple[dict[str, bytes], list[dict[str, object]]]:
    """Add newly reviewed first revisions to the exact prior cumulative scope."""
    proposals = [
        *(ref.Proposal.read(path) for path in references),
        *(alt.Proposal.read(path) for path in alternatives),
    ]
    if tuple(proposal.outline for proposal in proposals) != outlines:
        raise PermissionError(
            f"provide the {COUNTS[len(outlines)]} proposals in {version} order"
        )

    baseline = prior_scope.read_bytes()
    if webc.digest(baseline) != prior_scope_sha256:
        raise PermissionError(f"the exact {prior_version} scope record is required")
    approved = json.loads(baseline, object_pairs_hook=ref.unique_fields)
    prior_revisions = cast(list[dict[str, object]], approved["revisions"])
    prior = {item["outline"]: item for item in prior_revisions}
    reviews = editorial.read_object(review_path)
    if reviews.keys() != set(new_references):
        raise PermissionError(
            "exact independent reviews are required for all "
            f"{COUNTS[len(new_references)]} new references"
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
        if key in new_references:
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
                    "proposal differs from the accepted "
                    f"{prior_version} revision: {key}"
                )
            revision = pinned
        revisions.append(revision)

    files = editorial.project_bundle(
        archive,
        proposals,
        revisions,
        dataset_version=dataset_version,
        notice_title=notice_title,
    )
    for name in ("alternative-outlines.json", "alternative-outlines.md"):
        if webc.digest(files[name]) != approved["sha256"][name]:
            raise PermissionError(
                f"alternative outline bytes differ from {prior_version}"
            )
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
        previous_decisions=(old.DECISION, expansion.V045_DECISION, V046_DECISION),
        version="v0.4.7",
    )
    editorial.verify_files(out, files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reference", type=Path, nargs=11, required=True)
    parser.add_argument("--alternative", type=Path, nargs=3, required=True)
    parser.add_argument(
        "--review",
        type=Path,
        required=True,
        help="exact reviews for the five new references",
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
