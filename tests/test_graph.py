# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_v0140_graph_manifest_keeps_pins_and_adds_one_page() -> None:
    previous = json.loads((ROOT / "releases/v0.13.3.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.0.json").read_bytes())
    assert release["software_version"] == "0.14.0"
    assert release["database_schema_version"] == 8
    assert (ROOT / "releases/v0.14.0.md").is_file()
    graph = release["study_web"]["public_site"].pop("atlas_graph")
    assert release["study_web"]["public_site"]["html_pages"] == 204
    release["study_web"]["public_site"]["html_pages"] = 203
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    profiles = json.loads((ROOT / "web/profiles.json").read_bytes())
    assert profiles["public"]["pages"] == 204
    assert profiles["synthetic"]["pages"] == 160
    assert graph["entities"] == 44 and graph["ranges"] == 286 and graph["roles"] == 51
    assert (
        graph["projection_sha256"]
        == profiles["public"]["sha256"]["S73_PUBLIC_RELATIONS"]
    )
    assert graph["route"] == "/atlas/grafo/"
    for name in ("package.json", "package-lock.json"):
        package = json.loads((ROOT / "web" / name).read_bytes())
        assert package["version"] == "0.14.0"
