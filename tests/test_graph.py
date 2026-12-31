# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path

from sacra73.betania import BATCH as BETANIA
from sacra73.galilea import BATCH as GALILEA
from sacra73.ministerio import BATCH as MINISTERIO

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
    assert infancia["entities"] == 13 and infancia["people"] == 6
    assert infancia["events"] == 5 and infancia["places"] == 2
    assert infancia["proposal_sha256"] == (
        "3531caf31fcd185aad157fc42e80e45917c893c923df17c346ef0618e80c89f1"
    )
    assert infancia["status"] == "candidate"


def test_v0142_ministerio_extends_the_atlas_without_schema_change() -> None:
    previous = json.loads((ROOT / "releases/v0.14.1.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.2.json").read_bytes())
    assert release["software_version"] == "0.14.2"
    assert release["database_schema_version"] == 8
    assert (ROOT / "releases/v0.14.2.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    ministerio = site.pop("atlas_ministerio")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    assert (site.pop("html_pages"), prior_site.pop("html_pages")) == (231, 217)
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    changed = {key for key in graph if graph[key] != prior_graph[key]}
    assert graph.keys() == prior_graph.keys()
    assert changed == {
        "entities",
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (71, 428, 119)
    assert graph["projection_sha256"] == (
        "e6ee42cdcedcd07b5e2c0646f201e2b7d1aef0b7788289c5394c932ebe5049dd"
    )
    assert ministerio["entities"] == 14 and ministerio["status"] == "candidate"
    assert ministerio["proposal_sha256"] == MINISTERIO.proposal_sha256


def test_v0143_galilea_extends_the_atlas_without_schema_change() -> None:
    previous = json.loads((ROOT / "releases/v0.14.2.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.3.json").read_bytes())
    assert release["software_version"] == "0.14.3"
    assert release["database_schema_version"] == 8
    assert (ROOT / "releases/v0.14.3.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    galilea = site.pop("atlas_galilea")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    assert (site.pop("html_pages"), prior_site.pop("html_pages")) == (245, 231)
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert graph.keys() == prior_graph.keys()
    assert {key for key in graph if graph[key] != prior_graph[key]} == {
        "entities",
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (85, 512, 159)
    assert graph["projection_sha256"] == (
        "8ee5114d1730aed30ea22f0fb8c4821ce0b0a768c7a953e03cc40da8ecbd47bc"
    )
    assert galilea["entities"] == 14 and galilea["status"] == "candidate"
    assert galilea["proposal_sha256"] == GALILEA.proposal_sha256


def test_v0144_betania_extends_the_atlas_without_schema_change() -> None:
    previous = json.loads((ROOT / "releases/v0.14.3.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.4.json").read_bytes())
    assert release["software_version"] == "0.14.4"
    assert release["database_schema_version"] == 8
    assert (ROOT / "releases/v0.14.4.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    betania = site.pop("atlas_betania")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    assert (site.pop("html_pages"), prior_site.pop("html_pages")) == (259, 245)
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert graph.keys() == prior_graph.keys()
    assert {key for key in graph if graph[key] != prior_graph[key]} == {
        "entities",
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (99, 608, 206)
    public = json.loads((ROOT / "web/profiles.json").read_bytes())["public"]
    assert public["pages"] == 259
    assert graph["projection_sha256"] == public["sha256"]["S73_PUBLIC_RELATIONS"]
    assert betania["entities"] == 14 and betania["status"] == "candidate"
    assert betania["proposal_sha256"] == BETANIA.proposal_sha256
    for name in ("package.json", "package-lock.json"):
        package = json.loads((ROOT / "web" / name).read_bytes())
        assert package["version"] == "0.14.4"
