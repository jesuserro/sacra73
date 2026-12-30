# SPDX-License-Identifier: Apache-2.0
import hashlib
import json
from pathlib import Path

import pytest

from sacra73 import relations


@pytest.mark.parametrize("key", sorted(relations.PINS))
def test_acts_rejects_changed_bytes(tmp_path: Path, key: str) -> None:
    path = tmp_path / "input.json"
    path.write_bytes(b"{}")
    with pytest.raises(ValueError, match="checksum mismatch"):
        relations.pinned(path, key)


def test_release_binds_approved_inputs_and_private_projection() -> None:
    root = relations.atlas.ROOT
    previous = json.loads((root / "releases/v0.12.7.json").read_bytes())
    release = json.loads((root / "releases/v0.13.0.json").read_bytes())
    assert release["software_version"] == "0.13.0"
    assert release["database_schema_version"] == 8
    assert (root / "releases/v0.13.0.md").is_file()
    navigation = release["study_web"]["public_site"].pop("relations")
    assert navigation["coverage"] == "partial"
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    profiles = json.loads((root / "web/profiles.json").read_bytes())
    projection = navigation["projection"]
    assert projection["input"] == "S73_PUBLIC_RELATIONS"
    assert profiles["public"]["sha256"][projection["input"]] == projection["sha256"]
    for mode in ("private", "synthetic"):
        assert projection["input"] not in profiles[mode]["sha256"]
    for name in ("package.json", "package-lock.json"):
        package = json.loads((root / "web" / name).read_bytes())
        assert package["version"] == navigation["web_version"] == "0.13.0"
    acts = navigation["acts"]
    raw = relations.APPROVAL.read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == acts["approval_sha256"]
        == relations.PINS["approval"]
    )
    approval = json.loads(raw)
    assert approval["payload_sha256"]["connections.json"] == relations.PINS["export"]
    assert approval["content_sha256"] == acts["content_sha256"]
    assert acts["pentecost"] == relations.PENTECOST
    assert (acts["dataset"], acts["revision"]) == (relations.ACTS, 1)
    assert approval["review"]["content_sha256"] == acts["content_sha256"]
