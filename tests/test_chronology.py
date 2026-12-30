# SPDX-License-Identifier: Apache-2.0
import copy
import json
from pathlib import Path
from typing import Any

import pytest

from sacra73 import atlas_load, chronology

ROOT = atlas_load.ROOT
SCOPE = json.loads((ROOT / "releases/v0.13.3-chronology-scope.json").read_bytes())


def proposal() -> dict[str, Any]:
    return copy.deepcopy(
        {
            "schema": chronology.SCHEMA,
            "coverage": "partial",
            "sources": SCOPE["sources"],
            "assertions": SCOPE["assertions"],
        }
    )


def test_scope_matches_the_code_and_pins() -> None:
    assert SCOPE["status"] == "candidate-pending-director-review"
    assert SCOPE["proposal_sha256"] == chronology.PROPOSAL_SHA256
    assert SCOPE["events_sha256"] == atlas_load.EVENTS_SHA256
    chronology.check_proposal(proposal())
    dated = {row["event_id"] for row in SCOPE["assertions"]}
    undated = {row["event_id"] for row in SCOPE["undated"]}
    assert not dated & undated and dated | undated == set(atlas_load.EVENT_IDS)
    profiles = json.loads((ROOT / "web/profiles.json").read_bytes())
    pin = profiles["public"]["sha256"]["S73_PUBLIC_CHRONOLOGY"]
    assert pin == SCOPE["projection_sha256"]
    release = json.loads((ROOT / "releases/v0.13.3.json").read_bytes())
    assert release["database_schema_version"] == 8
    for name in ("package.json", "package-lock.json"):
        package = json.loads((ROOT / "web" / name).read_bytes())
        assert package["version"] == release["software_version"] == "0.13.3"


def test_signed_years_read_back_canonically() -> None:
    rows = chronology.expected_rows()
    assert len(rows) == len(set(rows)) == 10
    birth = [row[5] for row in rows if row[0] == "nacimiento"]
    assert birth == ["[-6,-4]", "[-4,-4]"]
    assert {row[9] for row in rows} == {"uncertain"}


def test_proposal_accepts_only_the_exact_records(tmp_path: Path) -> None:
    mutations: list[tuple[str, int, str, object]] = [
        ("assertions", 0, "years", [-1300, -1200]),
        ("assertions", 2, "certainty", "asserted"),
        ("assertions", 4, "event_id", "creacion"),
        ("assertions", 5, "axis", "years_before_1950"),
        ("sources", 0, "sha256", "0" * 64),
    ]
    for section, index, key, value in mutations:
        document = proposal()
        document[section][index][key] = value
        with pytest.raises(ValueError, match="unexpected chronology"):
            chronology.check_proposal(document)
    for section in ("assertions", "sources"):
        document = proposal()
        document[section].append(document[section][0])
        with pytest.raises(ValueError, match="unexpected chronology"):
            chronology.check_proposal(document)
    path = tmp_path / "proposal.json"
    path.write_bytes(chronology.compact_json(proposal()))
    with pytest.raises(ValueError, match="checksum"):
        chronology.read_proposal(path)


def test_approval_must_be_exact(tmp_path: Path) -> None:
    approval = {
        "schema": chronology.APPROVAL_SCHEMA,
        "status": "approved-scoped",
        "decision": "TEST",
        "proposal_sha256": chronology.PROPOSAL_SHA256,
        "reviewer": "test",
        "decided_on": "2026-12-30",
    }
    path = tmp_path / "approval.json"
    path.write_text(json.dumps(approval))
    assert chronology.read_approval(path) == approval
    for key, value in (
        ("status", "candidate-pending-director-review"),
        ("proposal_sha256", "0" * 64),
        ("decision", " "),
    ):
        path.write_text(json.dumps({**approval, key: value}))
        with pytest.raises(PermissionError):
            chronology.read_approval(path)
