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
    assert profiles["synthetic"]["pages"] == 160
    assert graph["entities"] == 44 and graph["ranges"] == 286 and graph["roles"] == 51
    assert graph["projection_sha256"] == (
        "eedc6fb6ede14ad419cf5fc9cbea5b4f44521844b5e10004922cd0ea4daec5e7"
    )
    assert graph["route"] == "/atlas/grafo/"


def test_v0141_infancia_extends_the_atlas_without_schema_change() -> None:
    previous = json.loads((ROOT / "releases/v0.14.0.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.1.json").read_bytes())
    assert release["software_version"] == "0.14.1"
    assert release["database_schema_version"] == 8
    assert (ROOT / "releases/v0.14.1.md").is_file()
    infancia = release["study_web"]["public_site"].pop("atlas_infancia")
    graph = release["study_web"]["public_site"]["atlas_graph"]
    assert graph["entities"] == 57
    assert release["study_web"]["public_site"]["html_pages"] == 217
    release["study_web"]["public_site"]["html_pages"] = 204
    graph["entities"] = 44
    graph["ranges"] = 286
    graph["roles"] = 51
    graph["web_version"] = "0.14.0"
    graph["projection_sha256"] = (
        "eedc6fb6ede14ad419cf5fc9cbea5b4f44521844b5e10004922cd0ea4daec5e7"
    )
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    profiles = json.loads((ROOT / "web/profiles.json").read_bytes())
    assert profiles["public"]["pages"] == 217
    assert infancia["entities"] == 13 and infancia["people"] == 6
    assert infancia["events"] == 5 and infancia["places"] == 2
    assert infancia["proposal_sha256"] == (
        "3531caf31fcd185aad157fc42e80e45917c893c923df17c346ef0618e80c89f1"
    )
    assert infancia["status"] == "candidate"
    for name in ("package.json", "package-lock.json"):
        package = json.loads((ROOT / "web" / name).read_bytes())
        assert package["version"] == "0.14.1"
