# SPDX-License-Identifier: Apache-2.0
"""Prepare or verify a private v0.6.x cumulative reference bundle."""

import argparse
from dataclasses import dataclass
from pathlib import Path

from sacra73 import editorial_bundle as editorial
from sacra73 import expansion_bundle as expansion
from sacra73 import growth_bundle as growth
from sacra73 import growth_iii_bundle as growth_iii
from sacra73 import growth_iv_bundle as growth_iv
from sacra73 import reference_outline as ref
from sacra73 import structure_bundle as old


@dataclass(frozen=True)
class Wave:
    """One release in the v0.6.x growth series, added to its exact prior scope."""

    new_references: tuple[str, ...]
    prior_version: str
    prior_scope_sha256: str
    prior_decision: str
    dataset_version: str
    notice_title: str


# References and decisions fixed by the historic builders, in release order.
HISTORIC_REFERENCES = (
    *ref.PILOTS,
    *expansion.NEW_REFERENCES,
    *growth.NEW_REFERENCES,
    *growth_iii.NEW_REFERENCES,
    *growth_iv.NEW_REFERENCES,
)
HISTORIC_DECISIONS = (
    old.DECISION,
    expansion.V045_DECISION,
    growth.V046_DECISION,
    growth_iii.V047_DECISION,
    growth_iv.V052_DECISION,
)

# Release order matters: each wave builds on every earlier entry.
WAVES = {
    "v0.6.0": Wave(
        new_references=("s73.ref.1ch", "s73.ref.2ch", "s73.ref.ezr", "s73.ref.neh"),
        prior_version="v0.5.4",
        prior_scope_sha256=(
            "76f2c4dc61687d942c30961a6cfab40c5aa7790ad523765fd5eb954965667a3b"
        ),
        prior_decision="S73-20261218-GROWTH-06",
        dataset_version="0.7.0",
        notice_title="Reference Outline Growth V candidate",
    ),
    "v0.6.1": Wave(
        new_references=("s73.ref.tob", "s73.ref.jdt", "s73.ref.est"),
        prior_version="v0.6.0",
        prior_scope_sha256=(
            "c2f8b85949a1c14e94230af8b3a75fb48a850d16c0da5a998eb509f698e6b92a"
        ),
        prior_decision="S73-20261219-GROWTH-07",
        dataset_version="0.8.0",
        notice_title="Reference Outline Growth VI candidate",
    ),
    "v0.6.2": Wave(
        new_references=("s73.ref.1ma", "s73.ref.2ma"),
        prior_version="v0.6.1",
        prior_scope_sha256=(
            "00bf35f1eec90db7e0cb2cc144e707ba4240bf4e8527889c3323722021cf944d"
        ),
        prior_decision="S73-20261219-GROWTH-08",
        dataset_version="0.9.0",
        notice_title="Reference Outline Growth VII candidate",
    ),
    "v0.6.3": Wave(
        new_references=("s73.ref.job", "s73.ref.pro", "s73.ref.ecc", "s73.ref.sng"),
        prior_version="v0.6.2",
        prior_scope_sha256=(
            "d3fbb1c5a5432360622d7896876ac040ebc56a91c159ecd12e15db703f2a4974"
        ),
        prior_decision="S73-20261219-GROWTH-09",
        dataset_version="0.10.0",
        notice_title="Reference Outline Growth VIII candidate",
    ),
    "v0.6.4": Wave(
        new_references=("s73.ref.wis", "s73.ref.sir"),
        prior_version="v0.6.3",
        prior_scope_sha256=(
            "d5cac85e059202d8311cc0ef8326efaf5d3f6135fcfb8de356e96e7c91011d41"
        ),
        prior_decision="S73-20261219-GROWTH-10",
        dataset_version="0.11.0",
        notice_title="Reference Outline Growth IX candidate",
    ),
    "v0.6.7": Wave(
        new_references=("s73.ref.isa",),
        prior_version="v0.6.4",
        prior_scope_sha256=(
            "7248aafe205785b0e42ffea5d1390ebaa777b8d247dd21be4b71da4592bfff09"
        ),
        prior_decision="S73-20261219-GROWTH-11",
        dataset_version="0.12.0",
        notice_title="Reference Outline Growth X candidate",
    ),
    "v0.6.8": Wave(
        new_references=("s73.ref.jer", "s73.ref.lam", "s73.ref.bar"),
        prior_version="v0.6.7",
        prior_scope_sha256=(
            "974b4c08d9b1c7357a77904bd042534e11954e3f63ef1ddb9faa73f6774c6678"
        ),
        prior_decision="S73-20261219-GROWTH-12",
        dataset_version="0.13.0",
        notice_title="Reference Outline Growth XI candidate",
    ),
    "v0.6.9": Wave(
        new_references=("s73.ref.ezk",),
        prior_version="v0.6.8",
        prior_scope_sha256=(
            "dbed262b53dcfd6318a6807585da1e1302668e17d7bcc8aad695579834db9dcf"
        ),
        prior_decision="S73-20261219-GROWTH-13",
        dataset_version="0.14.0",
        notice_title="Reference Outline Growth XII candidate",
    ),
    "v0.6.10": Wave(
        new_references=(
            "s73.ref.hos",
            "s73.ref.jol",
            "s73.ref.amo",
            "s73.ref.oba",
            "s73.ref.jon",
            "s73.ref.mic",
        ),
        prior_version="v0.6.9",
        prior_scope_sha256=(
            "100f9f02b57820bc03a0f8d78812cd8166c023c9f979d398d4ed5c4de93d7ce3"
        ),
        prior_decision="S73-20261219-GROWTH-14",
        dataset_version="0.15.0",
        notice_title="Reference Outline Growth XIII candidate",
    ),
    "v0.6.11": Wave(
        new_references=(
            "s73.ref.nam",
            "s73.ref.hab",
            "s73.ref.zep",
            "s73.ref.hag",
            "s73.ref.zec",
            "s73.ref.mal",
        ),
        prior_version="v0.6.10",
        prior_scope_sha256=(
            "59726f85bce6ac09afd4db0f6a4b9c7b92ccb90b9392aeff1724af2ea9391b86"
        ),
        prior_decision="S73-20261219-GROWTH-15",
        dataset_version="0.16.0",
        notice_title="Reference Outline Growth XIV candidate",
    ),
    "v0.6.12": Wave(
        new_references=("s73.ref.act", "s73.ref.rom"),
        prior_version="v0.6.11",
        prior_scope_sha256=(
            "4bfa65791b9809fbf41fce77e1abbc1a75efb68fe302610479f848860325775c"
        ),
        prior_decision="S73-20261219-GROWTH-16",
        dataset_version="0.17.0",
        notice_title="Reference Outline Growth XV candidate",
    ),
    "v0.6.13": Wave(
        new_references=("s73.ref.1co", "s73.ref.2co", "s73.ref.gal", "s73.ref.eph"),
        prior_version="v0.6.12",
        prior_scope_sha256=(
            "c244ef58e704bafb36eb8a9e94d04a6d086dfed02ab0b458bd7dc57cc87e089f"
        ),
        prior_decision="S73-20261219-GROWTH-17",
        dataset_version="0.18.0",
        notice_title="Reference Outline Growth XVI candidate",
    ),
    "v0.6.14": Wave(
        new_references=("s73.ref.php", "s73.ref.col", "s73.ref.1th", "s73.ref.2th"),
        prior_version="v0.6.13",
        prior_scope_sha256=(
            "4ffad9e215dc8061adff592ed96a50a042138ceafc2c350a8abd3ced5074c201"
        ),
        prior_decision="S73-20261219-GROWTH-18",
        dataset_version="0.19.0",
        notice_title="Reference Outline Growth XVII candidate",
    ),
    "v0.6.15": Wave(
        new_references=(
            "s73.ref.1ti",
            "s73.ref.2ti",
            "s73.ref.tit",
            "s73.ref.phm",
            "s73.ref.heb",
        ),
        prior_version="v0.6.14",
        prior_scope_sha256=(
            "1f1eb52f8cd8f3ab3c204b7170909cc4c3fa73f991c2001d46c2753d84398467"
        ),
        prior_decision="S73-20261219-GROWTH-19",
        dataset_version="0.20.0",
        notice_title="Reference Outline Growth XVIII candidate",
    ),
    "v0.6.16": Wave(
        new_references=(
            "s73.ref.jas",
            "s73.ref.1pe",
            "s73.ref.2pe",
            "s73.ref.1jn",
            "s73.ref.2jn",
            "s73.ref.3jn",
            "s73.ref.jud",
        ),
        prior_version="v0.6.15",
        prior_scope_sha256=(
            "fd6dbb6714632a5f9f972631ee13978a76f5fb7b509d0b491cc4b84a827494f9"
        ),
        prior_decision="S73-20261219-GROWTH-20",
        dataset_version="0.21.0",
        notice_title="Reference Outline Growth XIX candidate",
    ),
    "v0.6.17": Wave(
        new_references=("s73.ref.rev",),
        prior_version="v0.6.16",
        prior_scope_sha256=(
            "7232f68afd9c6e3f23d7b2396eeba6cc2ec9c12e9726b3ef9fc62ca269989f3b"
        ),
        prior_decision="S73-20261219-GROWTH-21",
        dataset_version="0.22.0",
        notice_title="Reference Outline Growth XX candidate",
    ),
}
LATEST = list(WAVES)[-1]


def _through(version: str) -> list[Wave]:
    if version not in WAVES:
        raise ValueError(f"unknown v0.6.x growth release: {version}")
    keys = list(WAVES)
    return [WAVES[key] for key in keys[: keys.index(version) + 1]]


def outlines(version: str = LATEST) -> tuple[str, ...]:
    """Return the cumulative reference and alternative order for a release."""
    added = (key for wave in _through(version) for key in wave.new_references)
    return (*HISTORIC_REFERENCES, *added, *old.ALTERNATIVES)


def previous_decisions(version: str = LATEST) -> tuple[str, ...]:
    """Return every decision a new scope for this release must not reuse."""
    waves = _through(version)
    return (*HISTORIC_DECISIONS, *(wave.prior_decision for wave in waves))


def build(
    archive: Path,
    references: list[Path],
    alternatives: list[Path],
    review_path: Path,
    prior_scope: Path,
    version: str = LATEST,
) -> tuple[dict[str, bytes], list[dict[str, object]]]:
    wave = _through(version)[-1]
    return growth.build_cumulative(
        archive,
        references,
        alternatives,
        review_path,
        prior_scope,
        outlines=outlines(version),
        new_references=wave.new_references,
        prior_scope_sha256=wave.prior_scope_sha256,
        prior_version=wave.prior_version,
        version=version,
        dataset_version=wave.dataset_version,
        notice_title=wave.notice_title,
    )


def verify_scope(
    scope_path: Path,
    out: Path,
    files: dict[str, bytes],
    revisions: list[dict[str, object]],
    version: str = LATEST,
) -> None:
    editorial.verify_distribution_scope(
        scope_path,
        files,
        revisions,
        previous_decisions=previous_decisions(version),
        version=version,
    )
    editorial.verify_files(out, files)


def main(argv: list[str] | None = None) -> None:
    versions = argparse.ArgumentParser(add_help=False)
    versions.add_argument("--version", choices=list(WAVES), default=LATEST)
    known, _ = versions.parse_known_args(argv)
    version = str(known.version)
    order = outlines(version)
    alternatives = len(old.ALTERNATIVES)

    parser = argparse.ArgumentParser(description=__doc__, parents=[versions])
    parser.add_argument("archive", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--reference", type=Path, nargs=len(order) - alternatives, required=True
    )
    parser.add_argument("--alternative", type=Path, nargs=alternatives, required=True)
    parser.add_argument(
        "--review",
        type=Path,
        required=True,
        help="exact reviews for the new references of the selected release",
    )
    parser.add_argument("--prior-scope", type=Path, required=True)
    parser.add_argument("--verify-scope", type=Path)
    args = parser.parse_args(argv)
    files, revisions = build(
        args.archive,
        args.reference,
        args.alternative,
        args.review,
        args.prior_scope,
        version,
    )
    if args.verify_scope is None:
        editorial.stage(args.out, files)
    else:
        verify_scope(args.verify_scope, args.out, files, revisions, version)


if __name__ == "__main__":
    main()
