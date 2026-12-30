# SPDX-License-Identifier: Apache-2.0
import copy
import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from sacra73 import atlas_load, geography

ROOT = atlas_load.ROOT
SCOPE = json.loads((ROOT / "releases/v0.13.2-geography-scope.json").read_bytes())


def change(path: str, value: object) -> Callable[[dict[str, Any]], None]:
    def apply(document: dict[str, Any]) -> None:
        *parents, leaf = [int(k) if k.isdigit() else k for k in path.split(".")]
        node: Any = document
        for key in parents:
            node = node[key]
        node[leaf] = value

    return apply


def proposal() -> dict[str, Any]:
    geometries: dict[str, Any] = {
        "Point": [35.5, 33.0],
        "MultiLineString": [[[35.5, 32.0], [35.6, 32.1]]],
        "Polygon": [[[35.5, 32.7], [35.6, 32.7], [35.6, 32.8], [35.5, 32.7]]],
    }
    return {
        "schema": geography.SCHEMA,
        "coverage": "partial",
        "observations": [
            {
                **spec.record(),
                "geometry": {
                    "type": spec.geometry_type,
                    "coordinates": geometries[spec.geometry_type],
                },
            }
            for spec in geography.FEATURES
        ],
    }


def test_scope_matches_the_code_and_tracked_basemap() -> None:
    assert SCOPE["status"] == "candidate-pending-director-review"
    assert SCOPE["proposal_sha256"] == geography.PROPOSAL_SHA256
    assert SCOPE["places_sha256"] == atlas_load.PLACES_SHA256
    raw = (ROOT / SCOPE["basemap"]["path"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SCOPE["basemap"]["sha256"]
    basemap = json.loads(raw)
    assert basemap["license"] == geography.LICENSE
    for source in SCOPE["sources"]:
        assert geography.LAYERS[source["layer"]][0] == source["sha256"]
    profiles = json.loads((ROOT / "web/profiles.json").read_bytes())
    pins = profiles["public"]["sha256"]
    assert pins["S73_PUBLIC_GEOGRAPHY"] == SCOPE["projection_sha256"]
    release = json.loads((ROOT / "releases/v0.13.2.json").read_bytes())
    assert release["database_schema_version"] == 8
    for name in ("package.json", "package-lock.json"):
        package = json.loads((ROOT / "web" / name).read_bytes())
        assert package["version"] == release["software_version"] == "0.13.2"


def test_proposal_accepts_only_the_exact_records(tmp_path: Path) -> None:
    geography.check_proposal(proposal())
    for mutate in (
        change("observations", proposal()["observations"][:2]),
        change("observations.0.place_id", "cedron"),
        change("observations.1.license", "ODbL"),
        change("observations.2.role", "ancient_site"),
        change("observations.2.geometry.type", "Polygon"),
        change("observations.0.valid_years", "[1,30]"),
    ):
        value = copy.deepcopy(proposal())
        mutate(value)
        with pytest.raises(ValueError, match="unexpected geography"):
            geography.check_proposal(value)
    path = tmp_path / "proposal.json"
    path.write_bytes(geography.compact_json(proposal()))
    with pytest.raises(ValueError, match="checksum"):
        geography.read_proposal(path)


def test_approval_must_be_exact(tmp_path: Path) -> None:
    approval = {
        "schema": geography.APPROVAL_SCHEMA,
        "status": "approved-scoped",
        "decision": "TEST",
        "proposal_sha256": geography.PROPOSAL_SHA256,
        "reviewer": "test",
        "decided_on": "2026-12-30",
    }
    path = tmp_path / "approval.json"
    path.write_text(json.dumps(approval))
    assert geography.read_approval(path) == approval
    for key, value in (
        ("status", "candidate-pending-director-review"),
        ("proposal_sha256", "0" * 64),
        ("reviewer", " "),
    ):
        path.write_text(json.dumps({**approval, key: value}))
        with pytest.raises(PermissionError):
            geography.read_approval(path)
