# SPDX-License-Identifier: Apache-2.0
"""The active Atlas totals have one approved home: `atlas_counts` in profiles.json."""

import json
import tomllib
from typing import Any

import pytest

from sacra73 import atlas_append, relations, webc

ROOT = relations.atlas.ROOT
PUBLIC = json.loads((ROOT / "web/profiles.json").read_bytes())["public"]
COUNTS = PUBLIC["atlas_counts"]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]


def test_active_release_and_scope_agree_with_the_approved_counts() -> None:
    for name in ("package.json", "package-lock.json"):
        package = json.loads((ROOT / "web" / name).read_bytes())
        assert package["version"] == VERSION
    release = json.loads((ROOT / f"releases/v{VERSION}.json").read_bytes())
    assert release["software_version"] == VERSION
    site = release["study_web"]["public_site"]
    graph = site["atlas_graph"]
    identities = COUNTS["people"] + COUNTS["events"] + COUNTS["places"]
    assert graph["entities"] == identities
    assert {key: graph[key] for key in ("ranges", "roles", "citations")} == {
        key: COUNTS[key] for key in ("ranges", "roles", "citations")
    }
    assert graph["projection_sha256"] == PUBLIC["sha256"]["S73_PUBLIC_RELATIONS"]
    # 160 pages exist without fichas.
    assert site["html_pages"] == PUBLIC["pages"] == 160 + identities
    scope = json.loads((ROOT / atlas_append.batches()[-1].scope_path).read_bytes())
    recorded = scope["counts"]
    assert {
        "people": recorded["merged_people"],
        "events": recorded["merged_events"],
        "places": recorded["merged_places"],
        "ranges": recorded["native_ranges"],
        "roles": recorded["roles"],
        "citations": recorded["citations"],
    }.items() <= COUNTS.items()


def test_v0145_relaciones_adds_passages_without_identities() -> None:
    previous = json.loads((ROOT / "releases/v0.14.4.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.5.json").read_bytes())
    assert (ROOT / "releases/v0.14.5.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    relaciones = site.pop("atlas_relaciones")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert {key for key in graph if graph[key] != prior_graph[key]} == {
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (99, 628, 231)
    batch = atlas_append.batches()[4]
    assert (relaciones["entities"], relaciones["passages"]) == (0, len(batch.passages))
    assert relaciones["proposal_sha256"] == batch.proposal_sha256


def test_v0146_sicar_adds_passages_without_identities() -> None:
    previous = json.loads((ROOT / "releases/v0.14.5.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.6.json").read_bytes())
    assert (ROOT / "releases/v0.14.6.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    sicar = site.pop("atlas_sicar")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert {key for key in graph if graph[key] != prior_graph[key]} == {
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (99, 650, 256)
    batch = atlas_append.batches()[5]
    assert (sicar["entities"], sicar["passages"]) == (0, len(batch.passages))
    assert sicar["proposal_sha256"] == batch.proposal_sha256


def test_v0147_encuentros_adds_events_and_linked_passages() -> None:
    previous = json.loads((ROOT / "releases/v0.14.6.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.7.json").read_bytes())
    assert (ROOT / "releases/v0.14.7.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    encuentros = site.pop("atlas_encuentros")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    assert (site.pop("html_pages"), prior_site.pop("html_pages")) == (264, 259)
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert {key for key in graph if graph[key] != prior_graph[key]} == {
        "entities",
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (104, 698, 284)
    batch = atlas_append.batches()[6]
    assert (encuentros["entities"], encuentros["passages"]) == (5, len(batch.passages))
    assert encuentros["events"] == len(batch.event_ids)
    assert encuentros["proposal_sha256"] == batch.proposal_sha256


def test_v0148_exodo_adds_one_person_two_places_and_two_events() -> None:
    previous = json.loads((ROOT / "releases/v0.14.7.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.8.json").read_bytes())
    assert (ROOT / "releases/v0.14.8.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    exodo = site.pop("atlas_exodo")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    assert (site.pop("html_pages"), prior_site.pop("html_pages")) == (269, 264)
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert {key for key in graph if graph[key] != prior_graph[key]} == {
        "entities",
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (109, 724, 300)
    batch = atlas_append.batches()[7]
    assert (exodo["people"], exodo["events"], exodo["places"]) == tuple(
        len(ids) for ids in (batch.person_ids, batch.event_ids, batch.place_ids)
    )
    assert exodo["entities"] == 5
    assert exodo["proposal_sha256"] == batch.proposal_sha256


def test_v0149_samuel_adds_three_people_one_place_and_two_events() -> None:
    previous = json.loads((ROOT / "releases/v0.14.8.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.9.json").read_bytes())
    assert (ROOT / "releases/v0.14.9.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    added = site.pop("atlas_samuel")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    assert (site.pop("html_pages"), prior_site.pop("html_pages")) == (275, 269)
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert {key for key in graph if graph[key] != prior_graph[key]} == {
        "entities",
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (115, 756, 317)
    batch = atlas_append.batches()[8]
    assert tuple(added[key] for key in ("people", "events", "places", "passages")) == (
        len(batch.person_ids),
        len(batch.event_ids),
        len(batch.place_ids),
        len(batch.passages),
    )
    assert added["entities"] == 6
    assert added["proposal_sha256"] == batch.proposal_sha256


def test_v01410_egipto_adds_passages_without_identities() -> None:
    previous = json.loads((ROOT / "releases/v0.14.9.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.10.json").read_bytes())
    assert (ROOT / "releases/v0.14.10.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    egipto = site.pop("atlas_egipto")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert {key for key in graph if graph[key] != prior_graph[key]} == {
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (115, 778, 333)
    batch = atlas_append.batches()[9]
    assert (egipto["entities"], egipto["passages"]) == (0, len(batch.passages))
    assert egipto["proposal_sha256"] == batch.proposal_sha256


def test_v01411_jerusalen_adds_passages_without_identities() -> None:
    previous = json.loads((ROOT / "releases/v0.14.10.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.11.json").read_bytes())
    assert (ROOT / "releases/v0.14.11.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    jerusalen = site.pop("atlas_jerusalen")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert {key for key in graph if graph[key] != prior_graph[key]} == {
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (115, 802, 347)
    batch = atlas_append.batches()[10]
    assert (jerusalen["entities"], jerusalen["passages"]) == (0, len(batch.passages))
    assert jerusalen["proposal_sha256"] == batch.proposal_sha256


def test_v01413_judea_adds_passages_without_identities() -> None:
    previous = json.loads((ROOT / "releases/v0.14.12.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.13.json").read_bytes())
    assert (ROOT / "releases/v0.14.13.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    judea = site.pop("atlas_judea")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert {key for key in graph if graph[key] != prior_graph[key]} == {
        "ranges",
        "roles",
        "projection_sha256",
        "web_version",
    }
    assert (graph["entities"], graph["ranges"], graph["roles"]) == (115, 826, 355)
    batch = atlas_append.batches()[11]
    assert graph["citations"] == 113
    assert (judea["entities"], judea["passages"]) == (0, len(batch.passages))
    assert judea["proposal_sha256"] == batch.proposal_sha256


def test_v01414_poblaciones_adds_settlement_points() -> None:
    previous = json.loads((ROOT / "releases/v0.14.13.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.14.14.json").read_bytes())
    assert (ROOT / "releases/v0.14.14.md").is_file()
    site, prior_site = (r["study_web"]["public_site"] for r in (release, previous))
    poblaciones = site.pop("atlas_poblaciones")
    graph, prior_graph = site.pop("atlas_graph"), prior_site.pop("atlas_graph")
    for field in ("software_version", "release_kind", "dataset_changes"):
        release.pop(field)
        previous.pop(field)
    assert release == previous
    assert {key for key in graph if graph[key] != prior_graph[key]} == {"web_version"}
    assert (graph["entities"], graph["ranges"], graph["roles"], graph["citations"]) == (
        115,
        826,
        355,
        113,
    )
    assert poblaciones["locations"] == 7 and poblaciones["places"] == 4
    assert poblaciones["web_version"] == "0.14.14"


RANGES: list[Any] = [
    ("place", "invented", 1, "webc", "TST.1.1", "TST.1.1", ["TST.1.1"])
]
ROLES: list[Any] = [("place", "invented", 1, "nobody", "[INVENTED]")]


def pins(**counts: int) -> dict[str, Any]:
    data = relations.atlas.compact_json({"ranges": RANGES, "roles": ROLES, "links": []})
    return {
        "atlas_counts": {"ranges": 1, "roles": 1, "citations": 0} | counts,
        "sha256": {"S73_PUBLIC_RELATIONS": webc.digest(data)},
    }


def test_projection_accepts_only_the_pinned_rows() -> None:
    assert json.loads(relations.checked(RANGES, ROLES, [], pins()))["links"] == []
    for ranges, roles, public in (
        (RANGES, ROLES, pins(ranges=2)),
        (RANGES, ROLES, pins(roles=0)),
        (RANGES, ROLES, pins(citations=1)),
        (RANGES * 2, ROLES, pins()),
        (RANGES, [], pins()),
        (RANGES, ROLES, {"sha256": pins()["sha256"]}),
        (RANGES, ROLES, pins() | {"atlas_counts": {"ranges": 1, "roles": 1}}),
    ):
        with pytest.raises(ValueError, match="incomplete"):
            relations.checked(ranges, roles, [], public)
    # Same totals, other content: a duplicate or a changed row fails on the digest.
    doubled = pins(ranges=2)
    changed = [("place", "other", *RANGES[0][2:])]
    for ranges, public in ((RANGES * 2, doubled), (changed, pins())):
        with pytest.raises(ValueError, match="checksum mismatch"):
            relations.checked(ranges, ROLES, [], public)
