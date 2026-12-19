# SPDX-License-Identifier: Apache-2.0
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINNED_OUTPUT_SHA256 = {
    "reference-outline.json": (
        "94bd7d1b6ef34fb23679d37b2b16df07859ef0b4dc8d964946d409b94202615b"
    ),
    "reference-outline.md": (
        "765d87a22ba10ca076f3cca2a18db1e862fa229a1594103d5837c288b08fc452"
    ),
}
PINNED_SOURCE_SHA256 = {
    "reference-outline.json": (
        "1ff2dcb38bb730cbf7cbbcb22eb65f926c10380058eb7c30ea3a5623c616e089"
    ),
    "reference-outline.md": (
        "4b981c7c99bb43e0421a26060b7a748ee24700491e6347fbb8b5990bb1ee2217"
    ),
}
PINNED_APPROVAL_SHA256 = (
    "c7810223d7debb71f4e87e43a9121c6cd9eaa8f19c1df804e4a022a898bf4ce3"
)
PINNED_CHECKSUMS_SHA256 = (
    "a7d784d7a09765ed00d8676cf94aa938f32f92825c5b6e8906f2104177265664"
)
V0617_RIGHTS = {
    "editorial": "CC-BY-4.0 where Sacra73 holds rights",
    "factual": "CC0-1.0 where rights permit",
    "publisher_terms": "https://ebible.org/eng-web-c/copyright.htm",
}
BASE_URL = "https://github.com/jesuserro/sacra73/releases/download/v0.6.19/"
SHA256 = re.compile(r"[0-9a-f]{64}")


def test_v0619_release_binds_presentation_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.18.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.19.json").read_bytes())
    assert current["software_version"] == "0.6.19"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in (
        "connections_bundle",
        "relational_observatory",
        "structure_bundle",
        "growth_bundles",
        "consolidation_audit",
        "full_canon_audit",
        "datasets",
    ):
        assert current[key] == previous[key], key
    assert "pending_candidates" not in current
    assert "director-v06" not in json.dumps(current)
    presentation = current["reference_presentation"]
    assert presentation["status"] == "approved-scoped"
    assert presentation["approved_by"] == "Sacra73 Director"
    assert presentation["decision"] == "S73-20261219-PRESENTATION-01"
    assert presentation["reviewed_on"] == "2026-12-19"
    assert presentation["book_count"] == 73
    assert presentation["section_count"] == 3401
    assert presentation["transition_book_ids"] == [
        "MAL",
        "MAT",
        "MRK",
        "LUK",
        "JHN",
        "ACT",
    ]
    assert presentation["source_sha256"] == PINNED_SOURCE_SHA256
    assert presentation["output_sha256"] == PINNED_OUTPUT_SHA256
    assert presentation["output_urls"] == {
        "reference-outline.md": f"{BASE_URL}reference-outline.md",
        "reference-outline.json": f"{BASE_URL}reference-outline.json",
    }
    assert presentation["approval"] == "v0.6.19-presentation-approval.json"
    assert presentation["approval_sha256"] == PINNED_APPROVAL_SHA256
    assert presentation["checksums"] == "v0.6.19-reference-SHA256SUMS"
    assert presentation["checksums_sha256"] == PINNED_CHECKSUMS_SHA256
    for key in ("candidate", "candidate_sha256", "staged_build", "presentation_order"):
        assert key not in presentation
    approval_bytes = (ROOT / "releases" / presentation["approval"]).read_bytes()
    assert hashlib.sha256(approval_bytes).hexdigest() == PINNED_APPROVAL_SHA256
    assert SHA256.fullmatch(PINNED_APPROVAL_SHA256)
    approval = json.loads(approval_bytes)
    assert approval["status"] == "approved-scoped"
    assert approval["decision"] == "S73-20261219-PRESENTATION-01"
    assert approval["approved_by"] == "Sacra73 Director"
    assert approval["reviewed_on"] == "2026-12-19"
    assert approval["rights"] == V0617_RIGHTS
    assert approval["sha256"] == PINNED_OUTPUT_SHA256
    assert approval["historical_source"]["reference_outline_sha256"] == (
        PINNED_SOURCE_SHA256
    )
    assert "director-v06" not in json.dumps(approval)
    sums_path = ROOT / "releases" / presentation["checksums"]
    sums_bytes = sums_path.read_bytes()
    assert hashlib.sha256(sums_bytes).hexdigest() == PINNED_CHECKSUMS_SHA256
    assert sums_bytes.endswith(b"\n")
    expected_sums = {
        "reference-outline.json": PINNED_OUTPUT_SHA256["reference-outline.json"],
        "reference-outline.md": PINNED_OUTPUT_SHA256["reference-outline.md"],
        "v0.6.19-presentation-approval.json": PINNED_APPROVAL_SHA256,
    }
    for line in sums_bytes.decode().splitlines():
        digest, name = line.split(maxsplit=1)
        assert SHA256.fullmatch(digest)
        assert digest == expected_sums[name]
