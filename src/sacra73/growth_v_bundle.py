# SPDX-License-Identifier: Apache-2.0
"""Prepare or verify the private v0.6.0 cumulative reference bundle."""

import argparse
from pathlib import Path

from sacra73 import editorial_bundle as editorial
from sacra73 import expansion_bundle as expansion
from sacra73 import growth_bundle as growth
from sacra73 import growth_iii_bundle as growth_iii
from sacra73 import growth_iv_bundle as growth_iv
from sacra73 import reference_outline as ref
from sacra73 import structure_bundle as old

NEW_REFERENCES = ("s73.ref.1ch", "s73.ref.2ch", "s73.ref.ezr", "s73.ref.neh")
OUTLINES = (
    *ref.PILOTS,
    *expansion.NEW_REFERENCES,
    *growth.NEW_REFERENCES,
    *growth_iii.NEW_REFERENCES,
    *growth_iv.NEW_REFERENCES,
    *NEW_REFERENCES,
    *old.ALTERNATIVES,
)
V054_SCOPE_SHA256 = "76f2c4dc61687d942c30961a6cfab40c5aa7790ad523765fd5eb954965667a3b"
V054_DECISION = "S73-20261218-GROWTH-06"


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
        prior_scope_sha256=V054_SCOPE_SHA256,
        prior_version="v0.5.4",
        version="v0.6.0",
        dataset_version="0.7.0",
        notice_title="Reference Outline Growth V candidate",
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
            growth_iv.V052_DECISION,
            V054_DECISION,
        ),
        version="v0.6.0",
    )
    editorial.verify_files(out, files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reference", type=Path, nargs=22, required=True)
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
