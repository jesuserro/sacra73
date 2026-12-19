# SPDX-License-Identifier: Apache-2.0
import hashlib
import json
import re
from pathlib import Path
from typing import cast

import pytest

from sacra73 import full_canon_audit as audit
from sacra73 import growth_v_bundle as growth_v
from sacra73 import relational_observatory as obs
from sacra73 import webc

ROOT = Path(__file__).resolve().parents[1]
_PRIVATE = Path.home() / ".local/share/sacra73"
SHA256 = re.compile(r"[0-9a-f]{64}")
_DOT_AUDIT_JSON = _PRIVATE / "director-v06/v0618-review/dot-audit-1.json"
_DOT_AUDIT_MD = _PRIVATE / "director-v06/v0618-review/dot-audit-1.md"
PINNED_AUDIT_REPORT_SHA256 = (
    "9850b128292fae8648a9730babed8bf4a627c6a024ba2aa822e5cb423048c6b7"
)
PINNED_AUDIT_MD_SHA256 = (
    "34fde661c97f44168ec0bbda62a7ff4bc2b12e32c69334b72cf3f8cc79863f0f"
)
PINNED_APPROVAL_SHA256 = (
    "2710a7e7b5329d85cdb396eca1fc2b74c84c9d13e596edddaa1801964ba7df7b"
)


def _audit_report_per_book(report: dict[str, object]) -> list[dict[str, object]]:
    per_book_raw: object = report["per_book"]
    assert isinstance(per_book_raw, list)
    per_book = cast(list[object], per_book_raw)
    rows: list[dict[str, object]] = []
    for item in per_book:
        assert isinstance(item, dict)
        rows.append(cast(dict[str, object], item))
    return rows


def _audit_report_material_defect_count(report: dict[str, object]) -> int:
    count = report["material_defect_count"]
    assert isinstance(count, int)
    return count


def _v0617_audit_paths() -> (
    tuple[Path, tuple[Path, ...], tuple[Path, ...], Path, Path, Path] | None
):
    required = (
        _PRIVATE / f"webc/{webc.DIGEST}.zip",
        _PRIVATE / "director-v06/inputs.json",
        _PRIVATE / "director-v06/v0617-review/build2/structure-manifest.json",
        _PRIVATE / "director-v06/v0617-review/build2/observatory-v1.csv",
        ROOT / "releases/v0.6.16-structure-approval.json",
        _PRIVATE / "director-v06/v0617-review/reviews.json",
    )
    if not all(path.exists() for path in required):
        return None
    cfg = json.loads((_PRIVATE / "director-v06/inputs.json").read_text())["v0.6.17"]
    reviews_path = cfg["reviews"]
    prior_scope_file = cfg["prior_scope_file"]
    if not isinstance(reviews_path, str) or not isinstance(prior_scope_file, str):
        return None
    return (
        _PRIVATE / f"webc/{webc.DIGEST}.zip",
        tuple(Path(p) for p in cfg["references"]),
        tuple(Path(p) for p in cfg["alternatives"]),
        _PRIVATE / "director-v06/v0617-review/build2",
        Path(reviews_path),
        ROOT / prior_scope_file,
    )


def test_published_audit_report_matches_expected_totals() -> None:
    report_path = ROOT / "releases/v0.6.18-audit-report.json"
    report_bytes = report_path.read_bytes()
    assert hashlib.sha256(report_bytes).hexdigest() == PINNED_AUDIT_REPORT_SHA256
    report = json.loads(report_bytes)
    assert report["machine_status"] == "pass"
    assert report["publishable_pass"] is True
    assert report["material_defect_count"] == 0
    assert report["structure_manifest_sha256"] == audit.PINNED_MANIFEST_SHA256
    assert len(report["audit_scope_outlines"]) == 76
    summary = report["factual_summary"]
    assert summary["reference_outlines"] == 73
    scope = summary["outline_identity_scope"]
    assert scope["bundle_manifest_revision_rows"] == 76
    assert scope["canonical_database_revision_rows_documented"] == 83
    assert summary["native_units"] == 35547
    assert len(report["per_book"]) == 76
    for row in report["per_book"]:
        assert row["machine_status"] == "pass"
        assert row["manifest_digest_match"] is True
        if row["outline_kind"] == "reference":
            assert row["native_sequence_match"] is True
        else:
            assert "native_sequence_match" not in row
            assert row["structural_resolution"] == "pass"
    assert "editorial_sampling" in report
    assert "editorial_findings" not in report


def test_run_requires_reproduction_inputs() -> None:
    manifest = json.loads(
        (ROOT / "releases/v0.6.17-structure-approval.json").read_bytes()
    )
    with pytest.raises(ValueError, match="publishable audit requires"):
        audit.run(
            audit.AuditInputs(
                archive=Path("/nonexistent/archive.zip"),
                reference_paths=(),
                alternative_paths=(),
                published_manifest=manifest,
                published_manifest_sha256=audit.PINNED_MANIFEST_SHA256,
                published_observatory_csv=b"",
                published_bundle_dir=Path("/nonexistent"),
                reviews=Path("/nonexistent/reviews.json"),
                prior_scope=Path("/nonexistent/prior.json"),
            )
        )


@pytest.mark.skipif(_v0617_audit_paths() is None, reason="private v0.6.17 audit inputs")
def test_run_incomplete_reports_incomplete_status() -> None:
    paths = _v0617_audit_paths()
    assert paths is not None
    archive, references, alternatives, bundle_dir, _, _ = paths
    manifest_path = bundle_dir / "structure-manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    partial = audit.run_incomplete(
        archive,
        references,
        alternatives,
        manifest,
        webc.digest(manifest_path.read_bytes()),
    )
    assert partial["publishable_pass"] is False
    assert partial["machine_status"] in {"incomplete", "fail"}


@pytest.mark.skipif(_v0617_audit_paths() is None, reason="private v0.6.17 audit inputs")
def test_wrong_manifest_sha_fails_machine_pass() -> None:
    paths = _v0617_audit_paths()
    assert paths is not None
    archive, references, alternatives, bundle_dir, reviews, prior_scope = paths
    manifest_path = bundle_dir / "structure-manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    report = audit.run(
        audit.AuditInputs(
            archive=archive,
            reference_paths=references,
            alternative_paths=alternatives,
            published_manifest=manifest,
            published_manifest_sha256="0" * 64,
            published_observatory_csv=(bundle_dir / "observatory-v1.csv").read_bytes(),
            published_bundle_dir=bundle_dir,
            reviews=reviews,
            prior_scope=prior_scope,
        )
    )
    assert report["machine_status"] == "fail"
    assert report["publishable_pass"] is False
    per_book = _audit_report_per_book(report)
    defect_count = _audit_report_material_defect_count(report)
    assert (
        any(
            row.get("machine_status") == "fail"
            or not row.get("manifest_digest_match", True)
            for row in per_book
        )
        or defect_count > 0
    )


def test_v0618_release_keeps_v0617_pointers_and_binds_audit() -> None:
    previous = json.loads((ROOT / "releases/v0.6.17.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.18.json").read_bytes())
    assert current["software_version"] == "0.6.18"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in (
        "connections_bundle",
        "relational_observatory",
        "structure_bundle",
        "growth_bundles",
        "consolidation_audit",
        "datasets",
    ):
        assert current[key] == previous[key], key
    assert "pending_candidates" not in current
    canon = current["full_canon_audit"]
    assert canon["status"] == "approved-scoped"
    assert "distribution_authorization" not in canon
    assert canon["machine_status"] == "pass"
    assert canon["decision"] == "S73-20261219-AUDIT-02"
    assert canon["material_defects"] == 0
    assert canon["publishable_pass"] is True
    assert canon["reviewed_on"] == "2026-12-19"
    assert canon["factual_license"] == "CC0-1.0"
    assert canon["documentation_license"] == "Apache-2.0"
    assert canon["reproducible_report_sha256"] == PINNED_AUDIT_REPORT_SHA256
    assert canon["audit_report_sha256"] == PINNED_AUDIT_REPORT_SHA256
    assert canon["approval_sha256"] == PINNED_APPROVAL_SHA256
    assert canon["structure_manifest_sha256"] == audit.PINNED_MANIFEST_SHA256
    structure = previous["structure_bundle"]
    assert canon["structure_manifest_sha256"] == structure["manifest_sha256"]
    approval = (ROOT / "releases" / canon["approval"]).read_bytes()
    assert hashlib.sha256(approval).hexdigest() == canon["approval_sha256"]
    report = (ROOT / "releases" / canon["audit_report"]).read_bytes()
    assert hashlib.sha256(report).hexdigest() == canon["audit_report_sha256"]
    markdown = (ROOT / "releases" / canon["audit_markdown"]).read_bytes()
    assert hashlib.sha256(markdown).hexdigest() == PINNED_AUDIT_MD_SHA256
    record = json.loads(approval)
    assert record["status"] == "approved-scoped"
    assert record["approved_by"] == "Sacra73 Director"
    assert record["decision"] == "S73-20261219-AUDIT-02"
    assert record["reviewed_on"] == "2026-12-19"
    assert record["reproducible_report_sha256"] == PINNED_AUDIT_REPORT_SHA256
    assert record["rights"]["factual_license"] == "CC0-1.0"
    assert record["rights"]["documentation_license"] == "Apache-2.0"
    assert record["factual_summary"]["license"] == "CC0-1.0"
    assert record["scope"]["bundle_manifest_revision_rows"] == 76
    assert record["scope"]["canonical_database_revision_rows_documented"] == 83
    assert "not re-hosted" in record["scope"]["observatory_distribution"].lower()
    assert obs.SHA256.fullmatch(record["scope"]["structural_observatory_v1_csv_sha256"])
    sums_path = ROOT / "releases/v0.6.18-audit-SHA256SUMS"
    for line in sums_path.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        payload = (ROOT / "releases" / name).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == digest
        assert SHA256.fullmatch(digest)


@pytest.mark.skipif(
    not _DOT_AUDIT_JSON.is_file() or not _DOT_AUDIT_MD.is_file(),
    reason="Dot independent review audit artifacts",
)
def test_bound_audit_report_matches_dot_independent_review_bytes() -> None:
    report = (ROOT / "releases/v0.6.18-audit-report.json").read_bytes()
    markdown = (ROOT / "releases/v0.6.18-audit-report.md").read_bytes()
    assert report == _DOT_AUDIT_JSON.read_bytes()
    assert markdown == _DOT_AUDIT_MD.read_bytes()


@pytest.mark.skipif(_v0617_audit_paths() is None, reason="private v0.6.17 audit inputs")
def test_full_canon_audit_reproduces_v0617_bundle_and_observatory() -> None:
    paths = _v0617_audit_paths()
    assert paths is not None
    archive, references, alternatives, bundle_dir, reviews, prior_scope = paths
    manifest_path = bundle_dir / "structure-manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    report = audit.run(
        audit.AuditInputs(
            archive=archive,
            reference_paths=references,
            alternative_paths=alternatives,
            published_manifest=manifest,
            published_manifest_sha256=webc.digest(manifest_path.read_bytes()),
            published_observatory_csv=(bundle_dir / "observatory-v1.csv").read_bytes(),
            published_bundle_dir=bundle_dir,
            reviews=reviews,
            prior_scope=prior_scope,
        )
    )
    assert report["machine_status"] == "pass"
    assert report["publishable_pass"] is True


def test_growth_v0618_outlines_still_terminate_at_v0617() -> None:
    assert growth_v.LATEST == "v0.6.17"
    roots = growth_v.outlines("v0.6.17")
    assert len(roots) == 76
    assert sum(1 for outline in roots if outline.startswith("s73.ref.")) == 73
