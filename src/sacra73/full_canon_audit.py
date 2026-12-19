# SPDX-License-Identifier: Apache-2.0
"""Reproducible full-canon editorial consistency and coverage audit."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal, TypedDict, cast

from sacra73 import alternative_outline as alt
from sacra73 import editorial_bundle as editorial
from sacra73 import fingerprint as fp
from sacra73 import growth_v_bundle as growth_v
from sacra73 import reference_outline as ref
from sacra73 import structure_bundle as bundle
from sacra73 import webc

REFERENCE_SET = "cumulative v0.6.17 structure bundle"
BASELINE_VERSION = "v0.6.17"
AUDIT_USE = "audit-report"
PINNED_MANIFEST_SHA256 = (
    "e2531d61376cebc6eebeb49c67b3eafe5c88be7845fd05fe7004eea1cf2749ac"
)
BUNDLE_SCOPE_REVISIONS = 76
BUNDLE_REFERENCE_ROOTS = 73
BUNDLE_ALTERNATIVES = 3
# Documented canonical activation history; audit does not query PostgreSQL.
CANONICAL_DATABASE_REVISION_ROWS_DOCUMENTED = 83

MachineStatus = Literal["pass", "fail", "incomplete"]


class PerBookRow(TypedDict, total=False):
    outline: str
    book: str
    outline_kind: Literal["reference", "alternative"]
    units: int
    leaves: int
    sections: int
    structural: int
    empty_numbered: int
    content_sha256: str
    manifest_digest_match: bool
    native_sequence_match: bool
    structural_resolution: Literal["pass", "fail"]
    machine_status: Literal["pass", "fail"]
    cross_chapter_leaves: int


@dataclass(frozen=True)
class AuditInputs:
    archive: Path
    reference_paths: tuple[Path, ...]
    alternative_paths: tuple[Path, ...]
    published_manifest: dict[str, object]
    published_manifest_sha256: str
    published_observatory_csv: bytes
    published_bundle_dir: Path
    reviews: Path
    prior_scope: Path


def expected_outline_order() -> tuple[str, ...]:
    return growth_v.outlines(BASELINE_VERSION)


def reproduction_supplied(inputs: AuditInputs) -> bool:
    return bool(
        inputs.published_observatory_csv
        and inputs.published_bundle_dir.is_dir()
        and inputs.reviews.is_file()
        and inputs.prior_scope.is_file()
    )


def witness_totals(books: list[webc.Book]) -> dict[str, int]:
    numbered = sum(len(book.units) for book in books)
    structural = sum(len(book.structural) for book in books)
    empty_numbered = sum(
        1 for book in books for unit in book.units if not unit.wording.strip()
    )
    return {
        "numbered": numbered,
        "structural": structural,
        "units": numbered + structural,
        "empty_numbered": empty_numbered,
    }


def native_sequence(book: webc.Book) -> tuple[webc.Unit | webc.StructuralUnit, ...]:
    return tuple(sorted((*book.units, *book.structural), key=lambda unit: unit.offset))


def manifest_digest_map(manifest: dict[str, object]) -> dict[str, str]:
    revisions = manifest.get("revisions")
    if not isinstance(revisions, list):
        raise ValueError("structure manifest revisions must be a list")
    digests: dict[str, str] = {}
    revision_list = cast(list[object], revisions)
    for raw in revision_list:
        if not isinstance(raw, dict):
            raise ValueError("each manifest revision must be an object")
        item = cast(dict[str, object], raw)
        outline = item.get("outline")
        digest = item.get("content_sha256")
        if not isinstance(outline, str) or not isinstance(digest, str):
            raise ValueError("manifest revision requires outline and content_sha256")
        if outline in digests:
            raise ValueError(f"duplicate manifest revision for {outline}")
        digests[outline] = digest
    return digests


def validate_audit_scope(
    reference_paths: tuple[Path, ...],
    alternative_paths: tuple[Path, ...],
    manifest_digests: dict[str, str],
    manifest_sha256: str,
) -> tuple[list[dict[str, object]], dict[str, Path]]:
    material: list[dict[str, object]] = []
    expected = expected_outline_order()
    if manifest_sha256 != PINNED_MANIFEST_SHA256:
        material.append(
            {
                "severity": "material",
                "issue": "structure manifest file digest differs from pinned v0.6.17",
                "expected": PINNED_MANIFEST_SHA256,
                "actual": manifest_sha256,
            }
        )
    if len(reference_paths) != BUNDLE_REFERENCE_ROOTS:
        material.append(
            {
                "severity": "material",
                "issue": "reference proposal count must be 73",
                "actual": len(reference_paths),
            }
        )
    if len(alternative_paths) != BUNDLE_ALTERNATIVES:
        material.append(
            {
                "severity": "material",
                "issue": "alternative proposal count must be 3",
                "actual": len(alternative_paths),
            }
        )

    by_outline: dict[str, Path] = {}
    seen: set[str] = set()
    for path in reference_paths:
        outline = ref.Proposal.read(path).outline
        if outline in seen:
            material.append(
                {
                    "severity": "material",
                    "issue": "duplicate proposal outline identity",
                    "outline": outline,
                }
            )
        seen.add(outline)
        by_outline[outline] = path
    for path in alternative_paths:
        outline = alt.Proposal.read(path).outline
        if outline in seen:
            material.append(
                {
                    "severity": "material",
                    "issue": "duplicate proposal outline identity",
                    "outline": outline,
                }
            )
        seen.add(outline)
        by_outline[outline] = path

    missing = [outline for outline in expected if outline not in by_outline]
    if missing:
        material.append(
            {
                "severity": "material",
                "issue": "missing proposal for audited outline identity",
                "outlines": missing[:8],
            }
        )
    extra = sorted(set(by_outline) - set(expected))
    if extra:
        material.append(
            {
                "severity": "material",
                "issue": "unexpected outline identities outside v0.6.17 scope",
                "outlines": extra,
            }
        )

    scope_set = set(expected)
    manifest_scope = {
        key: manifest_digests[key] for key in manifest_digests if key in scope_set
    }
    if len(manifest_scope) != BUNDLE_SCOPE_REVISIONS:
        material.append(
            {
                "severity": "material",
                "issue": "manifest must expose exactly 76 scoped revision digests",
                "actual": len(manifest_scope),
            }
        )
    for outline in expected:
        if outline not in manifest_digests:
            material.append(
                {
                    "severity": "material",
                    "issue": "manifest missing revision digest for scoped outline",
                    "outline": outline,
                }
            )
    return material, by_outline


def _row_fail(
    row: PerBookRow,
    material: list[dict[str, object]],
    issue: str,
    **extra: object,
) -> None:
    row["machine_status"] = "fail"
    if row.get("outline_kind") == "reference":
        row["native_sequence_match"] = False
    material.append(
        {
            "severity": "material",
            "outline": row.get("outline", "unknown"),
            "issue": issue,
            **extra,
        }
    )


def audit_reference(
    proposal: ref.Proposal,
    book: webc.Book,
    manifest_digest: str | None,
) -> tuple[PerBookRow, list[dict[str, object]]]:
    material: list[dict[str, object]] = []
    digest = proposal.digest()
    row: PerBookRow = {
        "outline": proposal.outline,
        "book": proposal.book,
        "outline_kind": "reference",
        "content_sha256": digest,
        "machine_status": "pass",
    }
    try:
        tree = ref.resolve(proposal, book)
        leaves = [node for node in tree if node.leaf]
        native = native_sequence(book)
        projected = [unit for node in leaves for unit in node.units]
        sequence_match = projected == list(native)
        row.update(
            units=len(native),
            leaves=len(leaves),
            sections=len(tree),
            structural=len(book.structural),
            empty_numbered=sum(1 for unit in book.units if not unit.wording.strip()),
            native_sequence_match=sequence_match,
            cross_chapter_leaves=sum(
                1 for node in leaves if node.units[0].chapter != node.units[-1].chapter
            ),
        )
        if manifest_digest is None:
            row["manifest_digest_match"] = False
            _row_fail(row, material, "manifest revision digest missing for outline")
        else:
            row["manifest_digest_match"] = manifest_digest == digest
            if manifest_digest != digest:
                _row_fail(
                    row,
                    material,
                    "proposal digest differs from published structure manifest",
                    expected=manifest_digest,
                    actual=digest,
                )
        if not sequence_match:
            _row_fail(
                row,
                material,
                "terminal leaf sequence differs from pinned native order",
            )
        for node in leaves:
            if (
                node.units[0].chapter != node.units[-1].chapter
                and not node.section.boundary_note.strip()
            ):
                _row_fail(
                    row,
                    material,
                    "cross-chapter leaf without boundary_note",
                    section=node.section.id,
                )
    except Exception as exc:
        row["machine_status"] = "fail"
        row["native_sequence_match"] = False
        row["manifest_digest_match"] = False
        material.append(
            {
                "severity": "material",
                "outline": proposal.outline,
                "issue": "reference outline validation failed",
                "detail": repr(exc),
            }
        )
    return row, material


def audit_alternative(
    proposal: alt.Proposal,
    book: webc.Book,
    manifest_digest: str | None,
) -> tuple[PerBookRow, list[dict[str, object]]]:
    material: list[dict[str, object]] = []
    digest = proposal.digest()
    row: PerBookRow = {
        "outline": proposal.outline,
        "book": proposal.book,
        "outline_kind": "alternative",
        "content_sha256": digest,
        "structural_resolution": "pass",
        "machine_status": "pass",
    }
    try:
        tree = alt.resolve(proposal, book)
        native = native_sequence(book)
        row.update(
            units=len(native),
            leaves=sum(1 for node in tree if node.leaf),
            sections=len(tree),
            structural=len(book.structural),
            empty_numbered=sum(1 for unit in book.units if not unit.wording.strip()),
            cross_chapter_leaves=0,
        )
        if manifest_digest is None:
            row["manifest_digest_match"] = False
            _row_fail(row, material, "manifest revision digest missing for outline")
        else:
            row["manifest_digest_match"] = manifest_digest == digest
            if manifest_digest != digest:
                _row_fail(
                    row,
                    material,
                    "alternative digest differs from published structure manifest",
                    expected=manifest_digest,
                    actual=digest,
                )
    except Exception as exc:
        row["machine_status"] = "fail"
        row["structural_resolution"] = "fail"
        row["manifest_digest_match"] = False
        material.append(
            {
                "severity": "material",
                "outline": proposal.outline,
                "issue": "alternative outline validation failed",
                "detail": repr(exc),
            }
        )
    return row, material


def observatory_rows(
    archive: Path,
    reference_paths: tuple[Path, ...],
    alternative_paths: tuple[Path, ...],
) -> list[tuple[str, fp.Fingerprint]]:
    books, _ = webc.parse(archive)
    rows: list[tuple[str, fp.Fingerprint]] = []
    with TemporaryDirectory(prefix="s73-audit-fp-") as temp:
        directory = Path(temp)
        for path in reference_paths:
            proposal = ref.Proposal.read(path)
            book = ref.witness_book(proposal, books)
            rows.append(("reference", fp.record(directory, proposal, book)))
        for path in alternative_paths:
            proposal = alt.Proposal.read(path)
            book = ref.witness_book(proposal, books)
            rows.append(("alternative", fp.record(directory, proposal, book)))
    return rows


def alternative_observatory_count(csv_bytes: bytes) -> int:
    reader = csv.DictReader(StringIO(csv_bytes.decode()))
    return sum(1 for row in reader if row.get("outline_type") == "alternative")


def bundle_file_digests(directory: Path) -> dict[str, str]:
    return {
        path.name: webc.digest(path.read_bytes())
        for path in sorted(directory.iterdir())
        if path.is_file()
    }


def witness_anchor_sampling(
    books: list[webc.Book],
    reference_paths: tuple[Path, ...],
) -> dict[str, object]:
    """Locator-level sampling notes; never copies private editorial titles."""

    by_id = {
        book.units[0].book if book.units else book.structural[0].book: book
        for book in books
    }
    psa = by_id.get("PSA")
    rom_book = by_id.get("ROM")
    rev_path = next(
        (path for path in reference_paths if ref.Proposal.read(path).book == "REV"),
        None,
    )

    psa_note: dict[str, object] = {}
    if psa is not None:
        psa_note = {
            "structural_units_retained": len(psa.structural),
            "numbered_units": len(psa.units),
            "criterion": (
                "WEBC structural positions remain in native order for coverage"
            ),
        }

    rom_note: dict[str, object] = {}
    rom_path = next(
        (path for path in reference_paths if ref.Proposal.read(path).book == "ROM"),
        None,
    )
    if rom_book is not None and rom_path is not None:
        proposal = ref.Proposal.read(rom_path)
        tree = ref.resolve(proposal, rom_book)
        leaves = [node for node in tree if node.leaf]
        by_start = {
            node.section.start: node
            for node in leaves
            if node.section.start is not None
        }
        empty = [unit.locator for unit in rom_book.units if not unit.wording.strip()]
        rom_note = {
            "empty_numbered_locators_sample": [
                loc for loc in empty if loc == "ROM.16.25"
            ],
            "leaf_ROM.14.13": (
                f"{by_start['ROM.14.13'].section.start}-{by_start['ROM.14.13'].section.end}"
                if "ROM.14.13" in by_start
                else None
            ),
            "leaf_ROM.14.24": (
                f"{by_start['ROM.14.24'].section.start}-{by_start['ROM.14.24'].section.end}"
                if "ROM.14.24" in by_start
                else None
            ),
            "criterion": (
                "witness-known empty and variant bridge ranges; "
                "not a full literary audit"
            ),
        }

    rev_note: dict[str, object] = {}
    if rev_path is not None:
        proposal = ref.Proposal.read(rev_path)
        rev = by_id[proposal.book]
        tree = ref.resolve(proposal, rev)
        bridge = [
            (
                node.section.start,
                node.section.end,
                node.units[0].chapter != node.units[-1].chapter,
            )
            for node in tree
            if node.leaf
            and node.section.start is not None
            and node.section.start.startswith("REV.10.")
            and node.section.end is not None
            and node.section.end.startswith("REV.11.")
        ]
        rev_note = {
            "cross_chapter_bridge_sample": bridge[:3],
            "criterion": "REV 10:1-11:14 spans retained as native-ordered coverage",
        }

    return {
        "not_a_philological_audit": True,
        "private_proposal_titles_not_republished": True,
        "criteria": [
            "native locator grammar and exact WEBC order for reference outlines",
            "alternatives validated by separate structural resolution and digest only",
            (
                "bilingual editorial titles sampled for methodology limits, "
                "not scored as defects"
            ),
            "biblical connections and semantic layers explicitly non-exhaustive",
        ],
        "samples": {
            "PSA_structural_units": psa_note,
            "ROM_witness_variants": rom_note,
            "REV_cross_chapter_bridge": rev_note,
        },
    }


def finalize_machine_status(
    material: list[dict[str, object]],
    per_book: list[PerBookRow],
    *,
    reproduction_complete: bool,
    structure_bundle_match: bool,
    observatory_v1_match: bool,
) -> MachineStatus:
    if material or any(row.get("machine_status") == "fail" for row in per_book):
        return "fail"
    if not reproduction_complete:
        return "incomplete"
    if not (structure_bundle_match and observatory_v1_match):
        return "fail"
    return "pass"


def run(inputs: AuditInputs) -> dict[str, object]:
    if not reproduction_supplied(inputs):
        raise ValueError(
            "publishable audit requires published bundle, observatory CSV, "
            "reviews and prior scope"
        )

    books, _ = webc.parse(inputs.archive)
    manifest = inputs.published_manifest
    manifest_digests = manifest_digest_map(manifest)
    expected = expected_outline_order()

    material, by_outline = validate_audit_scope(
        inputs.reference_paths,
        inputs.alternative_paths,
        manifest_digests,
        inputs.published_manifest_sha256,
    )
    per_book: list[PerBookRow] = []

    for outline in expected:
        path = by_outline.get(outline)
        if path is None:
            continue
        manifest_digest = manifest_digests.get(outline)
        if outline in bundle.ALTERNATIVES:
            proposal = alt.Proposal.read(path)
            book = ref.witness_book(proposal, books)
            row, found = audit_alternative(proposal, book, manifest_digest)
        else:
            proposal = ref.Proposal.read(path)
            book = ref.witness_book(proposal, books)
            row, found = audit_reference(proposal, book, manifest_digest)
        per_book.append(row)
        material.extend(found)

    totals = witness_totals(books)
    reference_rows = [
        row for row in per_book if row.get("outline_kind") == "reference"
    ]
    leaves = sum(int(row.get("leaves", 0)) for row in reference_rows)
    sections = sum(int(row.get("sections", 0)) for row in reference_rows)

    fp_rows = observatory_rows(
        inputs.archive, inputs.reference_paths, inputs.alternative_paths
    )
    regenerated_observatory_csv = fp.observatory_summary_v1(fp_rows)
    alternative_rows = alternative_observatory_count(regenerated_observatory_csv)
    observatory_v1_match = (
        inputs.published_observatory_csv == regenerated_observatory_csv
    )
    if not observatory_v1_match:
        material.append(
            {
                "severity": "material",
                "issue": (
                    "regenerated structural observatory v1 CSV "
                    "differs from published bytes"
                ),
            }
        )
    if (
        alternative_observatory_count(inputs.published_observatory_csv)
        != BUNDLE_ALTERNATIVES
    ):
        material.append(
            {
                "severity": "material",
                "issue": "published observatory CSV must expose three alternative rows",
            }
        )

    files, _ = growth_v.build(
        inputs.archive,
        list(inputs.reference_paths),
        list(inputs.alternative_paths),
        inputs.reviews,
        inputs.prior_scope,
        BASELINE_VERSION,
    )
    with TemporaryDirectory(prefix="s73-audit-repro-") as temp:
        repro = Path(temp) / "bundle"
        editorial.stage(repro, files)
        structure_bundle_match = bundle_file_digests(repro) == bundle_file_digests(
            inputs.published_bundle_dir
        )
    if not structure_bundle_match:
        material.append(
            {
                "severity": "material",
                "issue": (
                    "sacra73.growth_v_bundle v0.6.17 does not reproduce "
                    "the published structure bundle"
                ),
            }
        )

    machine_status = finalize_machine_status(
        material,
        per_book,
        reproduction_complete=True,
        structure_bundle_match=structure_bundle_match,
        observatory_v1_match=observatory_v1_match,
    )

    return {
        "schema_version": 1,
        "audit": "v0.6.18-full-canon",
        "baseline_release": BASELINE_VERSION,
        "reference_set": REFERENCE_SET,
        "audit_scope_outlines": list(expected),
        "witness_sha256": webc.DIGEST,
        "fingerprint_method_sha256": bundle.METHOD_SHA256,
        "structure_manifest_sha256": inputs.published_manifest_sha256,
        "machine_status": machine_status,
        "publishable_pass": machine_status == "pass",
        "material_defect_count": len(material),
        "material_defects": material,
        "editorial_sampling": witness_anchor_sampling(books, inputs.reference_paths),
        "factual_summary": {
            "reference_outlines": len(reference_rows),
            "alternative_outlines": BUNDLE_ALTERNATIVES,
            "alternative_observatory_rows": alternative_rows,
            "native_numbered_units": totals["numbered"],
            "native_structural_units": totals["structural"],
            "native_units": totals["units"],
            "empty_numbered_retained": totals["empty_numbered"],
            "terminal_leaves": leaves,
            "sections": sections,
            "outline_identity_scope": {
                "bundle_manifest_revision_rows": BUNDLE_SCOPE_REVISIONS,
                "bundle_reference_roots": BUNDLE_REFERENCE_ROOTS,
                "bundle_alternatives": BUNDLE_ALTERNATIVES,
                "canonical_database_revision_rows_documented": (
                    CANONICAL_DATABASE_REVISION_ROWS_DOCUMENTED
                ),
                "distinction": (
                    "76 rows are the selected v0.6.17 published manifest scope "
                    "(73 reference roots + 3 alternatives). "
                    f"{CANONICAL_DATABASE_REVISION_ROWS_DOCUMENTED} documents "
                    "append-only canonical history from v0.6.17 activation; "
                    "this audit does not query PostgreSQL."
                ),
            },
        },
        "per_book": per_book,
        "acceptance_evidence": {
            "native_validation": (
                "all 73 reference outlines resolve on the pinned WEBC witness "
                "with terminal sequences equal to native order; alternatives "
                "use separate structural resolution and manifest digests"
                if machine_status == "pass"
                else "see material_defects"
            ),
            "structure_bundle_reproduces_published_v0617": structure_bundle_match,
            "structural_observatory_v1_csv_reproduces_published": observatory_v1_match,
            "published_observatory_assets": (
                "observatory-v1.csv and observatory-v1.svg already distributed in the "
                f"{BASELINE_VERSION} structure bundle; not re-hosted for this audit"
            ),
            "consolidation_audit_retained": (
                "v0.6.6-consolidation-audit.json (33-outline scope) unchanged"
            ),
            "gospel_connections_coverage": "partial",
            "relational_observatory_coverage": "partial",
        },
        "limitations": [
            (
                "No independent human scholarly certification and no total "
                "philological audit."
            ),
            (
                "Editorial sampling documents witness anchors and methodology "
                "limits only; locator and byte checks do not prove doctrinal quality."
            ),
            (
                "Identical Spanish/English root titles are not machine defects; see "
                "editorial_sampling."
            ),
            (
                "Biblical Connections and semantic layers remain partial, "
                "not exhaustive."
            ),
            "Private per-book proposal text and editorial titles are not distributed.",
        ],
    }


def run_incomplete(
    archive: Path,
    reference_paths: tuple[Path, ...],
    alternative_paths: tuple[Path, ...],
    published_manifest: dict[str, object],
    published_manifest_sha256: str,
) -> dict[str, object]:
    """Structural checks only; never reports publishable pass."""
    books, _ = webc.parse(archive)
    manifest_digests = manifest_digest_map(published_manifest)
    expected = expected_outline_order()
    material, by_outline = validate_audit_scope(
        reference_paths,
        alternative_paths,
        manifest_digests,
        published_manifest_sha256,
    )
    per_book: list[PerBookRow] = []
    for outline in expected:
        path = by_outline.get(outline)
        if path is None:
            continue
        manifest_digest = manifest_digests.get(outline)
        if outline in bundle.ALTERNATIVES:
            proposal = alt.Proposal.read(path)
            book = ref.witness_book(proposal, books)
            row, found = audit_alternative(proposal, book, manifest_digest)
        else:
            proposal = ref.Proposal.read(path)
            book = ref.witness_book(proposal, books)
            row, found = audit_reference(proposal, book, manifest_digest)
        per_book.append(row)
        material.extend(found)
    status: MachineStatus = "fail" if material else "incomplete"
    return {
        "schema_version": 1,
        "audit": "v0.6.18-full-canon",
        "machine_status": status,
        "publishable_pass": False,
        "material_defect_count": len(material),
        "material_defects": material,
        "per_book": per_book,
    }


def load_manifest(path: Path) -> dict[str, object]:
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict):
        raise ValueError("expected a JSON manifest object")
    return cast(dict[str, object], value)


def render_markdown_summary(report: dict[str, object]) -> str:
    summary = cast(dict[str, object], report["factual_summary"])
    scope = cast(dict[str, object], summary["outline_identity_scope"])
    sampling = cast(dict[str, object], report.get("editorial_sampling", {}))
    lines = [
        "# Sacra73 v0.6.18 full-canon audit (machine summary)",
        "",
        f"- Machine status: **{report['machine_status']}**",
        f"- Publishable pass: **{report.get('publishable_pass')}**",
        f"- Manifest SHA-256: `{report['structure_manifest_sha256']}`",
        (
            f"- Coverage: {summary['reference_outlines']} references + "
            f"{summary['alternative_outlines']} alternatives; "
            f"{summary['native_units']} native positions"
        ),
        (
            f"- Bundle scope revisions: **{scope['bundle_manifest_revision_rows']}** "
            f"(canonical DB documented rows: "
            f"**{scope['canonical_database_revision_rows_documented']}**, "
            "not queried here)"
        ),
        "",
        "## Editorial sampling (limits, not defects)",
        "",
    ]
    criteria = cast(list[object], sampling.get("criteria", []))
    for criterion in criteria:
        lines.append(f"- {criterion}")
    lines.extend(["", "### Witness anchors", ""])
    samples = cast(dict[str, object], sampling.get("samples", {}))
    for key, value in samples.items():
        lines.append(f"- **{key}**: `{json.dumps(value, ensure_ascii=False)}`")
    lines.extend(
        [
            "",
            "## Distribution",
            "",
            "Audit-only JSON and checksums; v0.6.17 structure bundle and consolidation "
            "audit pointers unchanged; observatory v1 assets not re-hosted.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--reference", type=Path, action="append", required=True)
    parser.add_argument("--alternative", type=Path, action="append", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--published-bundle", type=Path, required=True)
    parser.add_argument("--published-observatory-csv", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--prior-scope", type=Path, required=True)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()
    manifest_path = args.manifest
    inputs = AuditInputs(
        archive=args.archive,
        reference_paths=tuple(args.reference),
        alternative_paths=tuple(args.alternative),
        published_manifest=load_manifest(manifest_path),
        published_manifest_sha256=webc.digest(manifest_path.read_bytes()),
        published_observatory_csv=args.published_observatory_csv.read_bytes(),
        published_bundle_dir=args.published_bundle,
        reviews=args.reviews,
        prior_scope=args.prior_scope,
    )
    report = run(inputs)
    payload = json.dumps(report, ensure_ascii=False, indent=2).encode() + b"\n"
    if args.output is not None:
        args.output.write_bytes(payload)
    else:
        sys.stdout.buffer.write(payload)
    if args.markdown is not None:
        args.markdown.write_text(render_markdown_summary(report), encoding="utf-8")


if __name__ == "__main__":
    main()
