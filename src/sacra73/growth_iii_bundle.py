# SPDX-License-Identifier: Apache-2.0
"""Prepare or verify the private v0.5.2 cumulative reference bundle."""

import argparse
from pathlib import Path

from sacra73 import editorial_bundle as editorial
from sacra73 import expansion_bundle as expansion
from sacra73 import growth_bundle as growth
from sacra73 import reference_outline as ref
from sacra73 import structure_bundle as old

NEW_REFERENCES = ("s73.ref.jos", "s73.ref.jdg", "s73.ref.rut")
OUTLINES = (
    *ref.PILOTS,
    *expansion.NEW_REFERENCES,
    *growth.NEW_REFERENCES,
    *NEW_REFERENCES,
    *old.ALTERNATIVES,
)
V047_SCOPE_SHA256 = "4707112a43f525ea6ae6015a40f8d6bf250c2a7c5874eae7f4b8bfee79eeac8a"
V047_DECISION = "S73-20261213-GROWTH-04"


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
        prior_scope_sha256=V047_SCOPE_SHA256,
        prior_version="v0.4.7",
        version="v0.5.2",
        dataset_version="0.5.0",
        notice_title="Reference Outline Growth III candidate",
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
            V047_DECISION,
        ),
        version="v0.5.2",
    )
    editorial.verify_files(out, files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reference", type=Path, nargs=14, required=True)
    parser.add_argument("--alternative", type=Path, nargs=3, required=True)
    parser.add_argument(
        "--review",
        type=Path,
        required=True,
        help="exact reviews for the three new references",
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
