# SPDX-License-Identifier: Apache-2.0
"""Prepare or verify the private v0.5.4 cumulative reference bundle."""

import argparse
from pathlib import Path

from sacra73 import editorial_bundle as editorial
from sacra73 import expansion_bundle as expansion
from sacra73 import growth_bundle as growth
from sacra73 import growth_iii_bundle as growth_iii
from sacra73 import reference_outline as ref
from sacra73 import structure_bundle as old

NEW_REFERENCES = ("s73.ref.1sa", "s73.ref.2sa", "s73.ref.1ki", "s73.ref.2ki")
OUTLINES = (
    *ref.PILOTS,
    *expansion.NEW_REFERENCES,
    *growth.NEW_REFERENCES,
    *growth_iii.NEW_REFERENCES,
    *NEW_REFERENCES,
    *old.ALTERNATIVES,
)
V052_SCOPE_SHA256 = "5c6becd13fe931a17d933f92ed00a1060e0a1551fdd79832cfe27f4e17858438"
V052_DECISION = "S73-20261218-GROWTH-05"


def build(
    archive: Path,
    references: list[Path],
    alternatives: list[Path],
    review_path: Path,
    prior_scope: Path,
) -> tuple[dict[str, bytes], list[dict[str, object]]]:
    return growth.build_cumulative(
        archive,
        references,
        alternatives,
        review_path,
        prior_scope,
        outlines=OUTLINES,
        new_references=NEW_REFERENCES,
        prior_scope_sha256=V052_SCOPE_SHA256,
        prior_version="v0.5.2",
        version="v0.5.4",
        dataset_version="0.6.0",
        notice_title="Reference Outline Growth IV candidate",
    )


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
        previous_decisions=(
            old.DECISION,
            expansion.V045_DECISION,
            growth.V046_DECISION,
            growth_iii.V047_DECISION,
            V052_DECISION,
        ),
        version="v0.5.4",
    )
    editorial.verify_files(out, files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reference", type=Path, nargs=18, required=True)
    parser.add_argument("--alternative", type=Path, nargs=3, required=True)
    parser.add_argument(
        "--review",
        type=Path,
        required=True,
        help="exact reviews for the four new references",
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
