# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path

import pytest

from sacra73 import atlas_load, infancia

ROOT = atlas_load.ROOT
SCOPE = json.loads((ROOT / "releases/v0.14.1-infancia-scope.json").read_bytes())


def test_scope_is_a_pending_candidate() -> None:
    assert SCOPE["schema"] == "s73.infancia-scope/1"
    assert SCOPE["status"] == "candidate-pending-director-review"
    assert SCOPE["proposal_sha256"] == infancia.PROPOSAL_SHA256
    assert SCOPE["prior"] == infancia.PRIOR
    assert SCOPE["people"] == list(infancia.PERSON_IDS)
    assert SCOPE["events"] == list(infancia.EVENT_IDS)
    assert SCOPE["places"] == list(infancia.PLACE_IDS)
    assert SCOPE["counts"]["entities"] == 13
    assert SCOPE["public_export"] == "denied"
    assert SCOPE["editorial_review"] is SCOPE["rights_decision"] is None
    profiles = json.loads((ROOT / "web/profiles.json").read_bytes())
    assert profiles["public"]["pages"] == 217
    assert profiles["public"]["sha256"]["S73_PUBLIC_CHARACTERS"] == (
        "df6d3132833099b86dcfa3aee350ce242e9bf589357945e53dd6827e9896b8b7"
    )
    assert profiles["public"]["sha256"]["S73_PUBLIC_EVENTS"] == (
        "d15b437e768c3cbad0c3d3a78baa8130a363706afde03dc1044651815ba0420c"
    )
    assert profiles["public"]["sha256"]["S73_PUBLIC_PLACES"] == (
        "88d3e6cdc1bfc37b8fed12b408d69c0704722db89045d32ea5e9725ea175a2f2"
    )
    assert profiles["public"]["sha256"]["S73_PUBLIC_RELATIONS"] == (
        "bb820b792e30a8e09ff6cc7c64414a41b419bcabde8650a8f9b3b0dbb8bdfd29"
    )
    assert infancia.PRIOR["characters_sha256"] == atlas_load.CHARACTERS_SHA256
    assert infancia.PRIOR["events_sha256"] == atlas_load.EVENTS_SHA256
    assert infancia.PRIOR["places_sha256"] == atlas_load.PLACES_SHA256


def test_rejects_changed_proposal_bytes(tmp_path: Path) -> None:
    path = tmp_path / "infancia.json"
    path.write_bytes(b"{}\n")
    with pytest.raises(ValueError, match="checksum mismatch"):
        infancia.read_proposal(path)


def test_rejects_incomplete_approval(tmp_path: Path) -> None:
    path = tmp_path / "approval.json"
    path.write_text(
        json.dumps(
            {
                "schema": infancia.APPROVAL_SCHEMA,
                "status": "approved-scoped",
                "decision": "",
                "proposal_sha256": infancia.PROPOSAL_SHA256,
                "reviewer": "rehearsal",
                "decided_on": "2026-12-31",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(PermissionError, match="scoped grant"):
        infancia.read_approval(path)
