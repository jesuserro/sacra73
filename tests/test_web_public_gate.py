# SPDX-License-Identifier: Apache-2.0
"""Lightweight public gate for the study web: no Node, no private data."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
MARK = "[SINTÉTICO] "
IGNORED = {"node_modules", "dist", ".astro", "__pycache__"}
# Reviewed publication list for web/ (code, invented-fixture generator, docs).
PUBLISHED = {
    ".gitignore",
    "README.md",
    "astro.config.mjs",
    "package-lock.json",
    "package.json",
    "profiles.json",
    "public/home-search.js",
    "public/continuity.js",
    "public/explore.js",
    "scripts/project_deep.py",
    "scripts/project_editorial.py",
    "scripts/synthetic_fixtures.py",
    "scripts/webc_titles.py",
    "src/components/ChapterStructure.astro",
    "src/components/IndexSelector.astro",
    "src/components/IndexTree.astro",
    "src/components/PartList.astro",
    "src/atlas-page.astro",
    "src/atlas-counts.ts",
    "src/atlas-href.ts",
    "src/atlas-map.ts",
    "src/geography.ts",
    "src/levant-basemap.json",
    "src/public-geography.ts",
    "src/chronology.ts",
    "src/public-chronology.ts",
    "src/atlas-person-page.astro",
    "src/atlas-event-page.astro",
    "src/atlas-place-page.astro",
    "src/components/AtlasCrumb.astro",
    "src/components/AtlasRefs.astro",
    "src/components/AtlasMap.astro",
    "src/components/AtlasHypotheses.astro",
    "src/places-page.astro",
    "src/places.ts",
    "src/public-places.ts",
    "src/public-relations.ts",
    "src/public-graph.ts",
    "src/graph-page.astro",
    "src/components/AtlasGraph.astro",
    "src/components/Related.astro",
    "src/events-page.astro",
    "src/events.ts",
    "src/public-events.ts",
    "src/characters-page.astro",
    "src/characters.ts",
    "src/public-characters.ts",
    "src/connections-page.astro",
    "src/public-connections.ts",
    "src/atlas.ts",
    "src/lexical.ts",
    "src/lexical-page.astro",
    "test/atlas-counts.mjs",
    "test/lexical.mjs",
    "src/public-atlas.ts",
    "src/similarity.ts",
    "src/similarity-page.astro",
    "src/public-site/assets/similarity-ranking.js",
    "test/similarity-ranking.mjs",
    "test/similarity-explore-browser.mjs",
    "src/public-site/assets/similarity.js",
    "src/public-site/assets/text-similarity.js",
    "src/text-similarity-page.astro",
    "src/text-similarity-data.ts",
    "src/text-similarity.ts",
    "test/text-similarity.mjs",
    "test/text-explanation-browser.mjs",
    "test/similarity.mjs",
    "src/citation.ts",
    "src/deep.css",
    "src/deep.ts",
    "src/index.css",
    "src/indexes.ts",
    "src/layouts/Study.astro",
    "src/pages/deep/[book]/[chapter].astro",
    "src/pages/deep/index.astro",
    "src/pages/deep/torres/index.astro",
    "src/public-torres-index.ts",
    "src/public-torres-index-page.astro",
    "src/public-torres-index.css",
    "src/public-site/assets/torres-index.js",
    "data/torres-nt-index.json",
    "data/torres-native-index.json",
    "src/pages/deep/webc/index.astro",
    "src/pages/explore.astro",
    "src/pages/index.astro",
    "src/pages/indice-profundo/[book]/[chapter].astro",
    "src/pages/read/[edition]/[book].astro",
    "src/pages/read/index.astro",
    "src/pages/search/[edition]/[kind].json.ts",
    "src/pages/version.json.ts",
    "src/preview.ts",
    "src/PrivacyPreferences.astro",
    "src/privacy-page.astro",
    "src/profile.ts",
    "src/public-site/assets/analytics.js",
    "src/public-site/assets/favicon.svg",
    "src/public-site/assets/favicon-32x32.png",
    "src/public-site/assets/apple-touch-icon.png",
    "src/public-site/assets/brand/logo-1024.png",
    "src/public-corpus.ts",
    "src/public-search.ts",
    "src/public-continuity.ts",
    "src/study.css",
    "src/study.ts",
    "test/browser.mjs",
    "test/cantar-extension-browser.mjs",
    "test/deep-browser.mjs",
    "test/index-selector-browser.mjs",
    "test/juan-extension-browser.mjs",
    "test/juan-one-browser.mjs",
    "test/preview.mjs",
    "test/consolidation-browser.mjs",
    "test/recursive-fixture/src/pages/index.astro",
    "test/verify.py",
    "test/verify_public.py",
    "test/public-browser.mjs",
    "test/continuity.mjs",
    "test/analytics-browser.mjs",
    "test/atlas.mjs",
    "test/characters.mjs",
    "test/atlas-reader.mjs",
    "test/places.mjs",
    "test/events.mjs",
    "test/public-profile.mjs",
    "test/relations-browser.mjs",
    "test/poblaciones-browser.mjs",
    "test/graph-browser.mjs",
    "test/verify_indexes.py",
}
# The exact private inputs of the validated study build. Never relax these.
PRIVATE_SHA256 = {
    "S73_PAYLOAD": "ccbd29001afd6c71dbd2b84c708fb98a3227cbd37c108af5ad7a715ed0bc397b",
    "S73_CANONICAL_OUTLINE": (
        "94bd7d1b6ef34fb23679d37b2b16df07859ef0b4dc8d964946d409b94202615b"
    ),
    "S73_WEBC_OUTLINE": (
        "a65b3859f2c54032e4a66cd47d63f2de4e958162e03398b523163806f7bebdd3"
    ),
    "S73_WEBC_USFM": (
        "69d34bc4ecbc086aa966abc71ee1513ffe95dbfd5a3a410eddd7896b1b7c019b"
    ),
    "S73_DEEP_INDEX": (
        "cc9dc84e91d5cacc2ff0534c8fb50d4ae1ad539bcf604be682a797eb26254a48"
    ),
    "S73_DEEP_EDITORIAL": (
        "698cfe87b63426d3f6d75f63c55f9dc17b42a4f3183cdfcab255365e16206a46"
    ),
}
V080_PUBLIC_INPUTS = (
    "S73_PUBLIC_WEBC",
    "S73_PUBLIC_MANIFEST",
    "S73_PUBLIC_REFERENCE",
    "S73_PUBLIC_TORRES",
    "S73_PUBLIC_TORRES_MANIFEST",
)
OBSERVATORY_SHA256 = "9ef9c0b4d79c6ba30c7f7461a9482f39bb003126dc5c75b49a16a2d09151d04f"
PRIVATE_EXTENSION_SHA256 = (
    "80c7a27008a2ac1c4cbf44f1ccda9960344521a7320260800279d9305b03b621"
)


def profiles() -> Any:
    return json.loads((WEB / "profiles.json").read_bytes())


def generate(directory: Path) -> dict[str, bytes]:
    subprocess.run(
        [sys.executable, "-I", str(WEB / "scripts/synthetic_fixtures.py"), directory],
        check=True,
        capture_output=True,
    )
    return {path.name: path.read_bytes() for path in sorted(directory.iterdir())}


def test_synthetic_fixtures_are_deterministic_and_pinned(tmp_path: Path) -> None:
    first = generate(tmp_path / "a")
    second = generate(tmp_path / "b")
    assert first == second
    pins = json.loads((WEB / "profiles.json").read_bytes())["synthetic"]["sha256"]
    by_variable = {
        "S73_PAYLOAD": "payload.json",
        "S73_CANONICAL_OUTLINE": "canonical-outline.json",
        "S73_WEBC_OUTLINE": "webc-outline.json",
        "S73_WEBC_USFM": "webc-usfm.zip",
        "S73_DEEP_INDEX": "deep-index.json",
        "S73_DEEP_EDITORIAL": "deep-editorial.json",
    }
    assert set(pins) == set(by_variable)
    assert set(first) == set(by_variable.values())
    for variable, name in by_variable.items():
        assert hashlib.sha256(first[name]).hexdigest() == pins[variable], name


def test_synthetic_fixtures_are_marked_invented(tmp_path: Path) -> None:
    files = generate(tmp_path)
    payload = json.loads(files["payload.json"])
    assert payload["synthetic"] is True
    assert json.loads(files["deep-index.json"])["synthetic"] is True
    assert json.loads(files["webc-outline.json"])["synthetic"] is True
    units = [
        unit["wording"]
        for witness in payload["witnesses"].values()
        for book in witness["corpus"]["books"]
        for chapter in book["chapters"]
        for unit in chapter["verses"] + chapter.get("structural", [])
    ]
    assert units and all(text.startswith(MARK) for text in units)
    titles = [
        row["titles"]["es"] for row in json.loads(files["canonical-outline.json"])
    ]
    assert titles and all(title.startswith(MARK) for title in titles)
    editorial = json.loads(files["deep-editorial.json"])["fichas"]["JHN.1"]
    assert all(r["title"].startswith(MARK) for r in editorial["ranges"])


def test_private_profile_pins_are_unchanged_and_disjoint() -> None:
    data = profiles()
    private = data["private"]
    assert private["sha256"] == PRIVATE_SHA256
    assert private["extension"]["sha256"] == PRIVATE_EXTENSION_SHA256
    assert private["pages"] == 178
    synthetic = data["synthetic"]
    assert synthetic["extension"] is None
    synthetic_pins = {str(value) for value in synthetic["sha256"].values()}
    assert not synthetic_pins & set(PRIVATE_SHA256.values())


def test_web_tree_is_the_reviewed_publication_list() -> None:
    files = {
        str(path.relative_to(WEB))
        for path in WEB.rglob("*")
        if path.is_file() and not IGNORED & set(path.relative_to(WEB).parts)
    }
    assert files == PUBLISHED
    png_sizes = {
        "src/public-site/assets/favicon-32x32.png": 32,
        "src/public-site/assets/apple-touch-icon.png": 180,
        "src/public-site/assets/brand/logo-1024.png": 1024,
    }
    for name in files:
        data = (WEB / name).read_bytes()
        if name in png_sizes:
            assert data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR")
            assert data[16:24] == png_sizes[name].to_bytes(4, "big") * 2
        text = data.decode("latin-1" if name in png_sizes else "utf-8")
        assert not re.search(r"/home/\w", text), name
        assert ".local/share" not in text, name
        assert "/nix/store" not in text, name


def test_v070_release_keeps_v0619_blocks_and_is_code_only() -> None:
    previous = json.loads((ROOT / "releases/v0.6.19.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.7.0.json").read_bytes())
    assert current["software_version"] == "0.7.0"
    changed = {key for key in previous if previous[key] != current[key]}
    assert changed == {"software_version", "release_kind", "dataset_changes"}
    assert set(current) - set(previous) == {"study_web"}
    study = current["study_web"]
    assert study["scope"] == "code only"
    assert study["status"] == "approved-scoped"
    assert study["private_profile"]["reproduces_preview_revision"] == (
        "e4455fd6fc458c4f409de3b26c28544d0ad323c3"
    )
    assert "/home/" not in json.dumps(current)


def test_v071_release_retains_datasets_and_profile_counts() -> None:
    previous = json.loads((ROOT / "releases/v0.7.0.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.7.1.json").read_bytes())
    assert current["software_version"] == "0.7.1"
    assert set(previous) == set(current)
    assert {key for key in previous if previous[key] != current[key]} == {
        "software_version",
        "dataset_changes",
        "study_web",
    }
    study = current["study_web"]
    assert study["scope"] == "code only"
    assert study["public_profile"] == previous["study_web"]["public_profile"]
    private = study["private_profile"]
    assert private["html_pages"] == 178
    assert private["html_pages_with_extension"] == 190
    assert (
        private["baseline_preview_revision"]
        == previous["study_web"]["private_profile"]["reproduces_preview_revision"]
    )


def test_v072_public_format_scope_and_inputs_are_pinned() -> None:
    previous = json.loads((ROOT / "releases/v0.7.1.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.7.2.json").read_bytes())
    assert current["software_version"] == "0.7.2"
    assert set(previous) == set(current)
    assert {key for key in previous if previous[key] != current[key]} == {
        "software_version",
        "release_kind",
        "dataset_changes",
        "study_web",
    }
    study = current["study_web"]
    assert study["private_profile"] == previous["study_web"]["private_profile"]
    assert study["public_profile"] == previous["study_web"]["public_profile"]
    public = study["public_site"]
    assert public["mode"] == "public"
    approval = (ROOT / "releases" / public["approval"]).read_bytes()
    assert hashlib.sha256(approval).hexdigest() == public["approval_sha256"]
    decision = json.loads(approval)
    assert decision["approved_on"] == "2026-12-23"
    sources = decision["sources"]
    profile = profiles()["public"]
    # v0.8.0 adds Torres pins; the v0.7.2 WEBC and reference pins stay unchanged.
    assert {
        "S73_PUBLIC_WEBC": sources["webc"]["sha256"],
        "S73_PUBLIC_MANIFEST": sources["webc"]["manifest_sha256"],
        "S73_PUBLIC_REFERENCE": sources["reference"]["sha256"],
    }.items() <= profile["sha256"].items()
    assert (
        sources["reference"]["sha256"]
        == previous["reference_presentation"]["output_sha256"]["reference-outline.json"]
    )
    assert (
        hashlib.sha256((ROOT / "src/sacra73/books.tsv").read_bytes()).hexdigest()
        == (sources["book_names"]["sha256"])
    )
    assert public["html_pages"] == 76
    assert profile["witness_counts"]["webc"] == [1328, 35408, 139]
    assert profile["canonical"] == {"nodes": 3401, "depth": 4}
    assert profile["extension"] is None


def test_v080_public_torres_scope_and_pins() -> None:
    previous = json.loads((ROOT / "releases/v0.7.2.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.8.0.json").read_bytes())
    assert current["software_version"] == "0.8.0"
    assert set(previous) == set(current)
    assert {key for key in previous if previous[key] != current[key]} == {
        "software_version",
        "release_kind",
        "dataset_changes",
        "datasets",
        "study_web",
    }
    assert current["datasets"][:-1] == previous["datasets"]
    added = current["datasets"][-1]
    assert added["dataset_id"] == "s73-torres-amat-public"
    study = current["study_web"]
    for key in ("private_profile", "public_profile"):
        assert study[key] == previous["study_web"][key]
    public = study["public_site"]
    assert public["prior_approval"] == previous["study_web"]["public_site"]["approval"]
    approval = (ROOT / "releases" / public["approval"]).read_bytes()
    assert hashlib.sha256(approval).hexdigest() == public["approval_sha256"]
    torres = json.loads(approval)["sources"]["torres"]
    assert torres["licence"] == "CC0-1.0"
    assert torres["manifest_sha256"] == added["manifest_sha256"]
    profile = profiles()["public"]
    v072 = json.loads((ROOT / "releases/v0.7.2-web-format-approval.json").read_bytes())
    v080_pins = {key: profile["sha256"][key] for key in V080_PUBLIC_INPUTS}
    assert set(profile["sha256"]) == set(V080_PUBLIC_INPUTS) | {
        "S73_PUBLIC_OBSERVATORY",
        "S73_PUBLIC_CHARACTERS",
        "S73_PUBLIC_EVENTS",
        "S73_PUBLIC_PLACES",
        "S73_PUBLIC_RELATIONS",
        "S73_PUBLIC_GEOGRAPHY",
        "S73_PUBLIC_OPENBIBLE",
        "S73_PUBLIC_POBLACIONES",
        "S73_PUBLIC_CHRONOLOGY",
        *[
            "S73_PUBLIC_CONNECTIONS_" + code
            for code in ("MAT", "MRK", "LUK", "JHN", "ACT")
        ],
    }
    assert v080_pins == {
        "S73_PUBLIC_WEBC": v072["sources"]["webc"]["sha256"],
        "S73_PUBLIC_MANIFEST": v072["sources"]["webc"]["manifest_sha256"],
        "S73_PUBLIC_REFERENCE": v072["sources"]["reference"]["sha256"],
        "S73_PUBLIC_TORRES": torres["dataset_sha256"],
        "S73_PUBLIC_TORRES_MANIFEST": torres["manifest_sha256"],
    }
    assert public["html_pages"] == 149
    assert profile["witness_counts"] == {
        "torres": [1334, 35807, 0],
        "webc": [1328, 35408, 139],
    }
    assert profile["canonical"] == {"nodes": 3401, "depth": 4}
    assert profile["extension"] is None


def test_v081_download_links_only() -> None:
    previous = json.loads((ROOT / "releases/v0.8.0.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.8.1.json").read_bytes())
    assert current["software_version"] == "0.8.1"
    assert set(previous) == set(current)
    assert {key for key in previous if previous[key] != current[key]} == {
        "software_version",
        "release_kind",
        "dataset_changes",
        "study_web",
    }
    study, before = current["study_web"], previous["study_web"]
    assert {key for key in before if before[key] != study[key]} == {"public_site"}
    public = dict(study["public_site"])
    downloads = public.pop("downloads")
    assert public == before["public_site"]
    profile = profiles()["public"]
    assert study["public_site"]["html_pages"] == 149
    pins = {
        "torres-amat-es": profile["sha256"]["S73_PUBLIC_TORRES"],
        "webc-en": profile["sha256"]["S73_PUBLIC_WEBC"],
        "reference-outline-es": profile["sha256"]["S73_PUBLIC_REFERENCE"],
    }
    assert {item["slug"]: item["sha256"] for item in downloads["items"]} == pins
    base = "https://github.com/jesuserro/sacra73/releases/download/"
    home = (WEB / "src/pages/index.astro").read_text(encoding="utf-8")
    for item in downloads["items"]:
        assert item["url"] == f"{base}{item['release']}/{item['url'].rsplit('/', 1)[1]}"
        assert f"slug: '{item['slug']}'" in home
        assert f"tag: '{item['release']}'" in home
    assert '{publicMode && <section class="downloads"' in home


def test_v082_analytics_only() -> None:
    previous = json.loads((ROOT / "releases/v0.8.1.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.8.2.json").read_bytes())
    assert current["software_version"] == "0.8.2"
    assert set(previous) == set(current)
    assert {key for key in previous if previous[key] != current[key]} == {
        "software_version",
        "release_kind",
        "dataset_changes",
        "study_web",
    }
    study, before = current["study_web"], previous["study_web"]
    assert {key for key in before if before[key] != study[key]} == {"public_site"}
    public = dict(study["public_site"])
    analytics = public.pop("analytics")
    assert analytics["material_slugs"] == [
        item["slug"] for item in public["downloads"]["items"]
    ]
    assert analytics["sections"] == [
        "/",
        "/read/",
        "/read/torres/",
        "/read/webc/",
        "/deep/",
    ]
    public["downloads"]["tracking"] = before["public_site"]["downloads"]["tracking"]
    assert public == before["public_site"]


def test_v090_public_atlas_scope_and_pin() -> None:
    previous = json.loads((ROOT / "releases/v0.8.2.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.9.0.json").read_bytes())
    assert current["software_version"] == "0.9.0"
    assert set(previous) == set(current)
    assert {key for key in previous if previous[key] != current[key]} == {
        "software_version",
        "release_kind",
        "dataset_changes",
        "study_web",
    }
    study, before = current["study_web"], previous["study_web"]
    assert {key for key in before if before[key] != study[key]} == {"public_site"}
    public = dict(study["public_site"])
    atlas = public.pop("atlas")
    assert public["html_pages"] == 150
    assert public["analytics"]["sections"] == [
        *before["public_site"]["analytics"]["sections"],
        "/atlas/",
    ]
    assert public["analytics"]["events"] == ["download"]
    public["html_pages"] = 149
    public["analytics"] = before["public_site"]["analytics"]
    assert public == before["public_site"]
    # The observatory digest is the one published in v0.6.17 and audited in v0.6.18.
    audit = json.loads((ROOT / "releases/v0.6.18-full-canon-audit.json").read_bytes())
    v0617 = json.loads((ROOT / "releases/v0.6.17-structure-approval.json").read_bytes())
    assert audit["scope"]["structural_observatory_v1_csv_sha256"] == OBSERVATORY_SHA256
    assert OBSERVATORY_SHA256 in json.dumps(v0617)
    assert (
        audit["factual_summary"]["native_units"] == atlas["native_positions"] == 35547
    )
    assert (
        audit["factual_summary"]["terminal_leaves"] == atlas["terminal_leaves"] == 2768
    )
    assert atlas["input"]["sha256"] == OBSERVATORY_SHA256
    approval = (ROOT / "releases" / atlas["approval"]).read_bytes()
    assert hashlib.sha256(approval).hexdigest() == atlas["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == atlas["decision"] == "S73-20261223-ATLAS-01"
    source = decision["sources"]["observatory"]
    assert source["sha256"] == OBSERVATORY_SHA256
    assert source["release_decision"] == v0617["decision"]
    assert source["audit_decision"] == audit["decision"]
    assert decision["coverage"]["native_positions"] == 35547
    assert decision["coverage"]["structural_units"] == 139
    # Public profile: the original pins and subsequent Atlas inputs. Private and
    # synthetic profiles never name it, so their builds reject it as a conflict.
    data = profiles()
    profile = data["public"]
    assert list(profile["sha256"]) == [
        *V080_PUBLIC_INPUTS,
        "S73_PUBLIC_OBSERVATORY",
        *[
            "S73_PUBLIC_CONNECTIONS_" + code
            for code in ("MAT", "MRK", "LUK", "JHN", "ACT")
        ],
        "S73_PUBLIC_CHARACTERS",
        "S73_PUBLIC_EVENTS",
        "S73_PUBLIC_PLACES",
        "S73_PUBLIC_RELATIONS",
        "S73_PUBLIC_GEOGRAPHY",
        "S73_PUBLIC_OPENBIBLE",
        "S73_PUBLIC_POBLACIONES",
        "S73_PUBLIC_CHRONOLOGY",
    ]
    assert profile["sha256"]["S73_PUBLIC_OBSERVATORY"] == OBSERVATORY_SHA256
    for mode in ("private", "synthetic"):
        assert "S73_PUBLIC_OBSERVATORY" not in data[mode]["sha256"]
    # Only the public build injects the page; no observatory data is stored in Git.
    config = (WEB / "astro.config.mjs").read_text(encoding="utf-8")
    assert "'/atlas/': './src/atlas-page.astro'" in config
    assert not (WEB / "src/pages/atlas.astro").exists()
    assert not list(ROOT.glob("**/observatory-v1.csv"))
    layout = (WEB / "src/layouts/Study.astro").read_text(encoding="utf-8")
    assert layout.count('href="/atlas/"') == 1
    assert '{publicMode && <a href="/atlas/"' in layout
    tracker = (WEB / "src/public-site/assets/analytics.js").read_text(encoding="utf-8")
    assert "path === '/atlas/' ? ['/atlas/', 'Atlas estructural']" in tracker


def test_v091_similarity_scope() -> None:
    before = json.loads((ROOT / "releases/v0.9.0.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.9.1.json").read_bytes())
    assert current["software_version"] == "0.9.1"
    assert current["datasets"] == before["datasets"]
    public = current["study_web"]["public_site"]
    old = before["study_web"]["public_site"]
    similarity = public.pop("similarity")
    assert public["html_pages"] == 151
    assert public["analytics"]["sections"].pop() == "/atlas/similitud/"
    public["html_pages"] = 150
    assert public == old
    assert similarity["method"] == "s73.sim.structure/1"
    assert similarity["input"]["sha256"] == OBSERVATORY_SHA256
    assert similarity["cells"] == 5329
    assert similarity["diagonal"] == 73
    assert similarity["unordered_distinct_pairs"] == 2628
    approval = (ROOT / "releases" / similarity["approval"]).read_bytes()
    assert hashlib.sha256(approval).hexdigest() == similarity["approval_sha256"]
    assert json.loads(approval)["decision"] == "S73-20261223-ATLAS-02"


def test_v092_connections_scope() -> None:
    before = json.loads((ROOT / "releases/v0.9.1.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.9.2.json").read_bytes())
    assert current["software_version"] == "0.9.2"
    assert current["datasets"] == before["datasets"]
    public = current["study_web"]["public_site"]
    connections = public.pop("connections")
    assert public["html_pages"] == 152
    assert public["analytics"]["sections"].pop() == "/atlas/conexiones/"
    public["html_pages"] = 151
    assert public == before["study_web"]["public_site"]
    approval = (ROOT / "releases" / connections["approval"]).read_bytes()
    assert hashlib.sha256(approval).hexdigest() == connections["approval_sha256"]
    assert json.loads(approval)["decision"] == "S73-20261223-ATLAS-03"
    for source in connections["sources"]:
        original = (ROOT / "releases" / source["approval"]).read_bytes()
        assert hashlib.sha256(original).hexdigest() == source["approval_sha256"]
        original_decision = json.loads(original)
        assert original_decision["decision"] == source["decision"]
        assert (
            original_decision["payload_sha256"]["connections.json"] == source["sha256"]
        )
        assert original_decision["use"] == "public-distribution"
        assert original_decision["editorial_license"] == "CC-BY-4.0"
        assert original_decision["factual_license"] == "CC0-1.0"
        assert profiles()["public"]["sha256"][source["variable"]] == source["sha256"]
        assert all(
            source["variable"] not in profiles()[mode]["sha256"]
            for mode in ("private", "synthetic")
        )


def test_v0100_lexical_scope_pending() -> None:
    previous = json.loads((ROOT / "releases/v0.9.2.json").read_bytes())
    candidate = json.loads((ROOT / "releases/v0.10.0.json").read_bytes())
    assert candidate["software_version"] == "0.10.0"
    assert candidate["datasets"] == previous["datasets"]
    public = candidate["study_web"]["public_site"]
    lexical = public.pop("lexical")
    assert public["html_pages"] == 153
    public["html_pages"] = 152
    assert public == previous["study_web"]["public_site"]
    record = (ROOT / "releases" / lexical.pop("scope_record")).read_bytes()
    assert hashlib.sha256(record).hexdigest() == lexical.pop("scope_sha256")
    assert lexical == json.loads(record)
    assert lexical["status"].startswith("pending Dot")
    assert lexical["method"] == "s73.lexical/1"
    assert lexical["books_per_edition"] == 73
    pins = profiles()["public"]["sha256"]
    for source, name in zip(lexical["sources"], ("TORRES", "WEBC"), strict=True):
        assert source["sha256"] == pins["S73_PUBLIC_" + name]
        manifest = (
            "S73_PUBLIC_TORRES_MANIFEST" if name == "TORRES" else "S73_PUBLIC_MANIFEST"
        )
        assert source["manifest_sha256"] == pins[manifest]
    assert [source["numbered"] for source in lexical["sources"]] == [35807, 35408]


def test_v0101_textual_similarity_scope_pending() -> None:
    previous = json.loads((ROOT / "releases/v0.10.0.json").read_bytes())
    candidate = json.loads((ROOT / "releases/v0.10.1.json").read_bytes())
    assert candidate["software_version"] == "0.10.1"
    assert candidate["datasets"] == previous["datasets"]
    web = candidate["study_web"]
    public = web["public_site"]
    similarity = public.pop("text_similarity")
    assert public["html_pages"] == 154
    public["html_pages"] = 153
    assert web == previous["study_web"]
    record = (ROOT / "releases" / similarity.pop("scope_record")).read_bytes()
    assert hashlib.sha256(record).hexdigest() == similarity.pop("scope_sha256")
    assert similarity == json.loads(record)
    assert similarity["status"].startswith("pending Dot")
    assert similarity["method"] == "s73.sim.text/1"
    assert similarity["sources"] == public["lexical"]["sources"]
    assert similarity["rights"] == public["lexical"]["rights"]
    assert similarity["books_per_edition"] == 73
    assert similarity["cells_per_edition"] == 5329
    assert similarity["unordered_distinct_pairs_per_edition"] == 2628


def test_v0102_comparison_scope_pending() -> None:
    base = json.loads((ROOT / "releases/v0.10.1.json").read_bytes())
    candidate = json.loads((ROOT / "releases/v0.10.2.json").read_bytes())
    assert candidate["software_version"] == "0.10.2"
    assert candidate["datasets"] == base["datasets"]
    similarity = candidate["study_web"]["public_site"]["text_similarity"]
    explanation = similarity.pop("explanation")
    assert candidate["study_web"] == base["study_web"]
    record = (ROOT / "releases" / explanation.pop("scope_record")).read_bytes()
    assert hashlib.sha256(record).hexdigest() == explanation.pop("scope_sha256")
    assert explanation == json.loads(record)
    assert explanation["status"].startswith("pending Dot")
    for key in ("method", "sources", "rights", "route", "default_edition"):
        assert explanation[key] == similarity[key]
    assert explanation["unordered_pairs_per_edition_including_diagonal"] == 2701
    assert explanation["assets"] == [
        explanation["route"] + edition + ".json" for edition in ("torres", "webc")
    ]


def test_v0103_only_extends_analytics_sections() -> None:
    base = json.loads((ROOT / "releases/v0.10.2.json").read_bytes())
    candidate = json.loads((ROOT / "releases/v0.10.3.json").read_bytes())
    assert candidate["software_version"] == "0.10.3"
    assert candidate["release_kind"] == "nonmodal consent and generic Atlas visits"
    base["software_version"] = candidate["software_version"]
    base["release_kind"] = candidate["release_kind"]
    base["study_web"]["public_site"]["analytics"]["sections"].extend(
        ["/atlas/huellas-lexicas/", "/atlas/similitud-textual/"]
    )
    assert candidate == base


def test_v0104_unified_index_only_changes_reader_entry() -> None:
    base = json.loads((ROOT / "releases/v0.10.3.json").read_bytes())
    candidate = json.loads((ROOT / "releases/v0.10.4.json").read_bytes())
    assert candidate["software_version"] == "0.10.4"
    assert candidate["release_kind"] == "unified canonical index and reader entry"
    entry = candidate["study_web"]["public_site"].pop("reading_entry")
    assert entry["route"] == "/deep/"
    assert entry["navigation"] == "Inicio, Índice canónico, Atlas"
    base["software_version"] = candidate["software_version"]
    base["release_kind"] = candidate["release_kind"]
    base["study_web"]["public_site"]["analytics"]["sections"].remove("/read/")
    assert candidate == base
    analytics = (WEB / "src/public-site/assets/analytics.js").read_text(
        encoding="utf-8"
    )
    assert "path === '/read/'" not in analytics and "'Lectura'" not in analytics
    for edition in ("torres", "webc"):
        assert f"['/read/{edition}/', " in analytics
    layout = (WEB / "src/layouts/Study.astro").read_text(encoding="utf-8")
    assert 'href="/read/"' not in layout and ">Leer<" not in layout
    alias = (WEB / "src/pages/read/index.astro").read_text(encoding="utf-8")
    assert 'http-equiv="refresh"' in alias and "<script" not in alias


def test_v0105_only_changes_reader_continuity() -> None:
    base = json.loads((ROOT / "releases/v0.10.4.json").read_bytes())
    candidate = json.loads((ROOT / "releases/v0.10.5.json").read_bytes())
    assert candidate["software_version"] == "0.10.5"
    assert candidate["release_kind"] == "reader to canonical index continuity"
    entry = candidate["study_web"]["public_site"]["reading_entry"]
    assert entry.pop("return_links")
    base["software_version"] = candidate["software_version"]
    base["release_kind"] = candidate["release_kind"]
    assert entry["legacy_route"].endswith("readers retain their native anchors")
    entry["legacy_route"] = base["study_web"]["public_site"]["reading_entry"][
        "legacy_route"
    ]
    assert candidate == base


def test_v0106_only_changes_engineering_release_metadata() -> None:
    base = json.loads((ROOT / "releases/v0.10.5.json").read_bytes())
    candidate = json.loads((ROOT / "releases/v0.10.6.json").read_bytes())
    assert candidate == {
        **base,
        "software_version": "0.10.6",
        "release_kind": "engineering only",
    }


def test_v0107_public_privacy_only() -> None:
    base = json.loads((ROOT / "releases/v0.10.6.json").read_bytes())
    candidate = json.loads((ROOT / "releases/v0.10.7.json").read_bytes())
    public = candidate["study_web"]["public_site"]
    assert candidate["software_version"] == "0.10.7"
    assert public["html_pages"] == 155
    assert public.pop("privacy")["route"] == "/privacidad/"
    assert "/privacidad/" not in public["analytics"]["sections"]
    previous = base["study_web"]["public_site"]
    assert public["analytics"]["consent"] == previous["analytics"]["consent"].replace(
        "withdrawal in footer;", "withdrawal in footer and on /privacidad/;"
    )
    public["analytics"]["consent"] = previous["analytics"]["consent"]
    public["html_pages"] -= 1
    candidate["software_version"] = base["software_version"]
    assert candidate == base
    config = (WEB / "astro.config.mjs").read_text(encoding="utf-8")
    assert "'/privacidad/': './src/privacy-page.astro'" in config
    assert not (WEB / "src/pages/privacidad").exists()


def test_v0108_public_brand_only() -> None:
    base = json.loads((ROOT / "releases/v0.10.7.json").read_bytes())
    candidate = json.loads((ROOT / "releases/v0.10.8.json").read_bytes())
    assert candidate["software_version"] == "0.10.8"
    assert candidate["study_web"]["public_site"].pop("brand") == {
        "favicon": "/favicon.svg",
        "fallback": "/favicon-32x32.png",
        "apple_touch_icon": "/apple-touch-icon.png",
        "logo": "/brand/logo-1024.png",
        "home_og_image": "https://sacra73.com/brand/logo-1024.png",
    }
    assert candidate == {**base, "software_version": "0.10.8"}


NT_INDEX_SHA256 = "38de865ee10e24e084d695a15718ffe3f5fcc61c65845950a5871ab3f9897658"
NT_APPROVAL_SHA256 = "ec062c3a0250ceda46a659e21f2d58a10627927f08e6c1b6390e38555368e926"


def test_v0110_public_torres_nt_index_scope() -> None:
    previous = json.loads((ROOT / "releases/v0.10.8.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.11.0.json").read_bytes())
    assert current["software_version"] == "0.11.0"
    assert current["datasets"] == previous["datasets"]
    public = current["study_web"]["public_site"]
    index = public.pop("torres_nt_index")
    assert public["html_pages"] == 156
    public["html_pages"] = 155
    previous_public = previous["study_web"]["public_site"]
    assert public == previous_public
    artifact = (WEB / "data/torres-nt-index.json").read_bytes()
    approval = (ROOT / "releases/v0.11.0-torres-nt-approval.json").read_bytes()
    assert hashlib.sha256(artifact).hexdigest() == NT_INDEX_SHA256 == index["sha256"]
    assert (
        hashlib.sha256(approval).hexdigest()
        == NT_APPROVAL_SHA256
        == index["approval_sha256"]
    )
    decision = json.loads(approval)
    assert decision["decision"] == index["decision"] == "S73-20261226-TORRES-NT-01"
    assert decision["artifact"]["sha256"] == NT_INDEX_SHA256
    payload = json.loads(artifact)
    assert payload["schema"] == "s73.torres.nt-native-index/1"
    assert len(payload["chapters"]) == index["chapters"] == 260
    assert index["books"] == 27 and index["route"] == "/deep/torres/"
    assert index["null_printed_headings"] == 4


FULL_INDEX_SHA256 = "c72ac1d9142302f10410c145bab2a6c94865d33c6c24386fa13e0b2d105ab08e"


def test_v0112_similarity_exploration_is_interface_only() -> None:
    previous = json.loads((ROOT / "releases/v0.11.1.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.11.2.json").read_bytes())
    assert current["software_version"] == "0.11.2"
    assert current["datasets"] == previous["datasets"]
    explorer = current["study_web"]["public_site"].pop("similarity_explorer")
    assert current["study_web"] == previous["study_web"]
    assert explorer["neighbours"] == 10 and explorer["candidates"] == 72
    ranking = (WEB / "src/public-site/assets/similarity-ranking.js").read_text(
        encoding="utf-8"
    )
    assert "fetch(" not in ranking and "const limit = 10;" in ranking


def test_v0111_public_torres_full_index_candidate_scope() -> None:
    previous = json.loads((ROOT / "releases/v0.11.0.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.11.1.json").read_bytes())
    assert current["software_version"] == "0.11.1"
    assert current["datasets"] == previous["datasets"]
    public = current["study_web"]["public_site"]
    index = public.pop("torres_index")
    previous_public = previous["study_web"]["public_site"]
    previous_public.pop("torres_nt_index")
    assert public == previous_public
    assert public["html_pages"] == 156
    approval = (ROOT / "releases/v0.11.1-torres-full-approval.json").read_bytes()
    assert index["sha256"] == FULL_INDEX_SHA256
    assert hashlib.sha256(approval).hexdigest() == index["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == index["decision"] == "S73-20261229-TORRES-FULL-01"
    assert decision["status"].startswith("candidate; pending exact Director approval")
    assert decision["artifact"]["sha256"] == FULL_INDEX_SHA256
    assert index["books"] == 73 and index["chapters"] == 1334
    data = profiles()
    for mode in ("private", "synthetic"):
        assert data[mode]["pages"] == (178 if mode == "private" else 160)
        assert "S73_PUBLIC_TORRES" not in data[mode]["sha256"]


PARATEXT_INDEX_SHA256 = (
    "ae15b224ba87c82d7660e8067d84175142adb838daa8e1f3d6a455d07bafc117"
)


def test_v0113_public_torres_omitted_paratexts_candidate_scope() -> None:
    previous = json.loads((ROOT / "releases/v0.11.2.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.11.3.json").read_bytes())
    assert current["software_version"] == "0.11.3"
    assert current["datasets"] == previous["datasets"]
    index = current["study_web"]["public_site"].pop("torres_index")
    previous_index = previous["study_web"]["public_site"].pop("torres_index")
    assert current["study_web"] == previous["study_web"]
    assert previous_index["sha256"] == FULL_INDEX_SHA256
    artifact = (WEB / "data/torres-native-index.json").read_bytes()
    approval = (ROOT / "releases/v0.11.3-torres-paratext-approval.json").read_bytes()
    assert (
        hashlib.sha256(artifact).hexdigest() == PARATEXT_INDEX_SHA256 == index["sha256"]
    )
    assert hashlib.sha256(approval).hexdigest() == index["approval_sha256"]
    decision = json.loads(approval)
    assert (
        decision["decision"] == index["decision"] == "S73-20261229-TORRES-PARATEXT-01"
    )
    assert decision["status"].startswith("candidate; pending exact Director approval")
    assert decision["artifact"]["sha256"] == PARATEXT_INDEX_SHA256

    # Reverting only the four book objects and omissions restores v0.11.1 bytes.
    data = json.loads(artifact)
    books = {book["code"]: book for book in data["books"]}
    for code in ("SNG", "JHN", "ACT", "ROM"):
        assert [item["kind"] for item in books[code]["paratexts"]] == ["advertencia"]
        books[code]["paratexts"] = []
    for code in ("JHN", "ACT", "ROM"):
        assert books[code]["printed_title"]
        books[code]["printed_title"] = None
    assert data["omissions"] == {"printed_title": [], "book_paratext": []}
    data["omissions"] = {
        "printed_title": ["JHN", "ACT", "ROM"],
        "book_paratext": ["SNG", "JHN", "ACT", "ROM"],
    }
    reverted = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    assert hashlib.sha256(reverted.encode()).hexdigest() == FULL_INDEX_SHA256

    config = (WEB / "astro.config.mjs").read_text(encoding="utf-8")
    assert "'/deep/torres/': './src/public-torres-index-page.astro'" in config
    assert "'/deep/webc/'" not in config and "torres-nt" not in config
    loader = (WEB / "src/public-torres-index.ts").read_text(encoding="utf-8")
    assert PARATEXT_INDEX_SHA256 in loader and "publicMode" in loader
    assert "public-corpus" not in loader and "publicTorres()" not in loader
    assert "witnesses.torres" in loader and "torres-nt-index.json" not in loader
    page = (WEB / "src/public-torres-index-page.astro").read_text(encoding="utf-8")
    assert "torresSourceUrl" in page and "TORRES_PDM" in page
    assert "public-torres-index.css" in page and "deep.css" not in page
    assert "no es una licencia ni una garantía" in page
    private_page = (WEB / "src/pages/deep/torres/index.astro").read_text(
        encoding="utf-8"
    )
    assert "public-torres" not in private_page
    assert "torres-native-index.json" not in private_page
    selector = (WEB / "src/components/IndexSelector.astro").read_text(encoding="utf-8")
    assert "'Torres Amat'" in selector and "publicMode" in selector
    for name in (
        "data/torres-native-index.json",
        "src/public-torres-index.ts",
        "src/public-torres-index-page.astro",
        "src/public-torres-index.css",
        "src/components/IndexSelector.astro",
    ):
        text = (WEB / name).read_text(encoding="utf-8")
        assert "source_scan" not in text and "ficha" not in text
        assert "/home/" not in text and ".local/share" not in text
    # New Testament rows published in v0.11.0 are preserved field by field.
    rows = {
        chapter["locator"]: chapter
        for book in json.loads(artifact)["books"]
        for chapter in book["chapters"]
    }
    assert len(rows) == 1334
    published = json.loads((WEB / "data/torres-nt-index.json").read_bytes())
    for row in published["chapters"]:
        assert {key: rows[row["locator"]][key] for key in row} == row


def test_v0120_acts_candidate_scope_and_pins() -> None:
    previous = json.loads((ROOT / "releases/v0.11.3.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.12.0.json").read_bytes())
    assert current["software_version"] == "0.12.0"
    assert current["datasets"][:-1] == previous["datasets"]
    assert current["growth_bundles"] == previous["growth_bundles"]
    assert current["database_schema_version"] == previous["database_schema_version"]
    connections = current["study_web"]["public_site"]["connections"]
    gospel = previous["study_web"]["public_site"]["connections"]
    candidate = connections.pop("acts_candidate")
    coverage = connections.pop("coverage")
    connections["coverage"] = connections.pop("gospel_coverage")
    assert connections == gospel
    assert candidate["status"] == "approved-scoped"
    raw = (ROOT / "releases" / candidate["scope_record"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == candidate["scope_sha256"]
    record = json.loads(raw)
    scope = record["proposed_scope"]
    assert record["public_export"] == "denied"
    assert scope["status"] == "proposed" and scope["review"] is None
    dataset = current["datasets"][-1]
    assert dataset["dataset"] == scope["dataset"] == "s73.xref.act"
    assert dataset["content_sha256"] == scope["content_sha256"]
    assert dataset["status"] == "approved-scoped"
    assert dataset["manifest_sha256"] == (
        "e22e26613fb9d4f3cd13a7dcba8e0059c908e709820f58c4f028a5880f23e191"
    )
    assert dataset["checksums_sha256"] == (
        "695da39f807326cc8a00e8c2cb2ac9887fc9238e4db20ab096f178b3c9364614"
    )
    accepted_raw = (ROOT / "releases" / candidate["approval"]).read_bytes()
    assert hashlib.sha256(accepted_raw).hexdigest() == candidate["approval_sha256"]
    accepted = json.loads(accepted_raw)
    assert accepted["status"] == "approved"
    assert accepted["decision"] == candidate["decision"]
    assert accepted["review"]["status"] == "accepted"
    assert accepted["review"]["content_sha256"] == dataset["content_sha256"]
    assert accepted["payload_sha256"] == scope["payload_sha256"]
    assert set(dataset["assets"]) == {
        "connections.json",
        "connections.csv",
        "NOTICE.txt",
        "manifest.json",
        "SHA256SUMS",
    }
    for name, url in dataset["assets"].items():
        assert (
            url
            == f"https://github.com/jesuserro/sacra73/releases/download/v0.12.0/{name}"
        )
    variable = candidate["variable"]
    assert variable == "S73_PUBLIC_CONNECTIONS_ACT"
    assert profiles()["public"]["sha256"][variable] == candidate["sha256"]
    assert candidate["sha256"] == scope["payload_sha256"]["connections.json"]
    assert all(
        variable not in profiles()[mode]["sha256"] for mode in ("synthetic", "private")
    )
    metrics = record["metrics"]
    assert metrics["coverage"] == "partial"
    added = {
        "rows": metrics["links"],
        **metrics["resolution"],
        "explicit_quotation": metrics["relation"]["explicit-quotation"],
        "explicit_reference": 0,
        "high": metrics["confidence"]["high"],
        "medium": metrics["confidence"]["medium"],
    }
    assert {key: candidate[key] for key in ("rows", "mapped", "unresolved")} == {
        key: added[key] for key in ("rows", "mapped", "unresolved")
    }
    assert coverage == {
        key: count + added[key] for key, count in gospel["coverage"].items()
    }


def test_v0121_character_candidate_scope() -> None:
    release = json.loads((ROOT / "releases/v0.12.1.json").read_bytes())
    previous = json.loads((ROOT / "releases/v0.12.0.json").read_bytes())
    assert release["software_version"] == "0.12.1"
    assert release["datasets"] == previous["datasets"]
    site = release["study_web"]["public_site"]
    character = site.pop("characters")
    assert site["html_pages"] == 157
    assert {**site, "html_pages": 156} == previous["study_web"]["public_site"]
    raw = (ROOT / "releases" / character["scope_record"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == character["scope_sha256"]
    scope = json.loads(raw)
    assert scope["status"] == "pending"
    assert character["status"] == "approved-scoped"
    approved = (ROOT / "releases" / character["approval"]).read_bytes()
    assert hashlib.sha256(approved).hexdigest() == character["approval_sha256"]
    approval = json.loads(approved)
    assert approval["status"] == character["status"]
    assert approval["decision"] == character["decision"]
    assert approval["scope_record"] == character["scope_record"]
    assert approval["scope_sha256"] == character["scope_sha256"]
    assert approval["proposal_sha256"] == character["proposal_sha256"]
    assert approval["editorial_review"]["status"] == "accepted"
    assert approval["editorial_review"]["profiles"] == 4
    assert approval["editorial_review"]["rows"] == sum(scope["passages"]) == 23
    assert approval["editorial_review"]["native_ranges"] == 46
    assert approval["editorial_review"]["reader_links"] == 76
    rights = approval["rights_decision"]
    assert rights["status"] == "approved"
    assert rights["format"] == scope["web"]["format"] == "static HTML only"
    assert rights["route"] == character["route"]
    assert rights["terms"] == scope["proposed_terms"]
    assert rights["dataset_export"] == scope["public_export"] == "denied"
    assert {r["input_sha256"] for r in approval["source_rights"]} == {
        record["sha256"] for record in scope["sources"].values()
    }
    for source in approval["source_rights"]:
        record = (ROOT / "releases" / source["record"]).read_bytes()
        assert hashlib.sha256(record).hexdigest() == source["record_sha256"]
    assert scope["editorial_review"] is scope["rights_decision"] is None
    assert scope["public_export"] == "denied"
    assert scope["web"]["route"] == character["route"] == "/atlas/personajes/"
    assert scope["web"]["input"] == "S73_PUBLIC_CHARACTERS"
    assert scope["proposal_sha256"] == character["proposal_sha256"]
    assert character["proposal_sha256"] == (
        "0412ed78ec7c8d9c68b7e6cb9b3787eed8761d501c2f895d0b5b2cba6f11ba41"
    )


def test_v0122_character_expansion_scope() -> None:
    releases = ROOT / "releases"
    previous = json.loads((releases / "v0.12.1.json").read_bytes())
    release = json.loads((releases / "v0.12.2.json").read_bytes())
    assert release["software_version"] == "0.12.2"
    assert release["datasets"] == previous["datasets"]
    assert release["database_schema_version"] == previous["database_schema_version"]
    character = release["study_web"]["public_site"].pop("characters")
    prior = previous["study_web"]["public_site"].pop("characters")
    assert release["study_web"] == previous["study_web"]
    assert character["scope_record"] == "v0.12.2-characters-scope.json"
    raw = (releases / character["scope_record"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == character["scope_sha256"]
    scope = json.loads(raw)
    assert scope["status"] == "pending" and scope["revision"] == 2
    assert scope["editorial_review"] is scope["rights_decision"] is None
    assert scope["public_export"] == "denied"
    assert scope["previous_proposal_sha256"] == prior["proposal_sha256"]
    assert scope["coverage"] == "partial"
    assert scope["characters"] == [
        "melchizedek",
        "abraham",
        "moses",
        "david",
        "adam",
        "noah",
        "isaac",
        "jacob",
        "joseph-egypt",
        "elijah",
        "isaiah",
        "jonah",
        "daniel",
        "mary-mother",
        "john-baptist",
        "peter",
        "paul",
        "jesus-christ",
    ]
    assert scope["passages"] == [8, 6, 7, 5, 5, 5, 5, 4, 4, 5, 5, 5, 5, 5, 5, 5, 4, 7]
    assert scope["web"] == {
        "route": "/atlas/personajes/",
        "format": "static HTML only",
        "input": "S73_PUBLIC_CHARACTERS",
    }
    assert scope["web"]["route"] == character["route"]
    old_scope = json.loads((releases / prior["scope_record"]).read_bytes())
    for field in ("sources", "excludes", "proposed_terms"):
        assert scope[field] == old_scope[field]
    data = profiles()
    pins = data["public"]["sha256"]
    assert scope["proposal_sha256"] == character["proposal_sha256"]
    assert pins["S73_PUBLIC_CHARACTERS"] != character["proposal_sha256"]
    assert scope["sources"]["webc"]["sha256"] == pins["S73_PUBLIC_WEBC"]
    assert (
        scope["sources"]["es-torres-amat-1884"]["sha256"] == pins["S73_PUBLIC_TORRES"]
    )
    for mode in ("private", "synthetic"):
        assert "S73_PUBLIC_CHARACTERS" not in data[mode]["sha256"]

    if character["status"] == "pending":
        assert not {"approval", "approval_sha256", "decision"} & character.keys()
        return
    assert character["status"] == "approved-scoped"
    assert character["approval"] == "v0.12.2-characters-approval.json"
    approved = (releases / character["approval"]).read_bytes()
    assert hashlib.sha256(approved).hexdigest() == character["approval_sha256"]
    approval = json.loads(approved)
    for field in (
        "status",
        "decision",
        "scope_record",
        "scope_sha256",
        "proposal_sha256",
    ):
        assert approval[field] == character[field]
    review = approval["editorial_review"]
    assert review["status"] == "accepted"
    assert (
        review["profiles"],
        review["rows"],
        review["native_ranges"],
        review["reader_links"],
    ) == (18, 95, 190, 342)
    rights = approval["rights_decision"]
    assert rights["status"] == "approved" and rights["dataset_export"] == "denied"
    assert rights["route"] == character["route"]
    assert rights["format"] == scope["web"]["format"]
    assert rights["terms"] == scope["proposed_terms"]
    for source in approval["source_rights"]:
        record = (releases / source["record"]).read_bytes()
        assert hashlib.sha256(record).hexdigest() == source["record_sha256"]
    assert {r["input_sha256"] for r in approval["source_rights"]} == {
        record["sha256"] for record in scope["sources"].values()
    }


def test_v0123_events_scope() -> None:
    releases = ROOT / "releases"
    previous = json.loads((releases / "v0.12.2.json").read_bytes())
    release = json.loads((releases / "v0.12.3.json").read_bytes())
    assert release["software_version"] == "0.12.3"
    assert (releases / "v0.12.3.md").is_file()
    site = release["study_web"]["public_site"]
    events = site.pop("events")
    data = profiles()
    assert site["html_pages"] == 158
    site["html_pages"] = 157
    assert {
        k: v
        for k, v in release.items()
        if k not in {"software_version", "release_kind", "dataset_changes"}
    } == {
        k: v
        for k, v in previous.items()
        if k not in {"software_version", "release_kind", "dataset_changes"}
    }
    assert events["scope_record"] == "v0.12.3-events-scope.json"
    raw = (releases / events["scope_record"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == events["scope_sha256"]
    scope = json.loads(raw)
    assert scope["schema"] == "s73.events-scope/1"
    assert scope["status"] == "pending" and scope["coverage"] == "partial"
    assert scope["editorial_review"] is scope["rights_decision"] is None
    assert scope["public_export"] == "denied"
    assert scope["web"] == {
        "route": "/atlas/acontecimientos/",
        "format": "static HTML only",
        "input": "S73_PUBLIC_EVENTS",
    }
    assert scope["web"]["route"] == events["route"]
    assert scope["groups"] == {
        "fundamentos": [
            "creacion",
            "diluvio",
            "sacrificio-de-isaac",
            "pascua-de-egipto",
            "cruce-del-mar",
            "serpiente-de-bronce",
            "jonas-y-el-pez",
        ],
        "vida-de-cristo": [
            "anunciacion",
            "nacimiento",
            "bautismo",
            "transfiguracion",
            "crucifixion",
            "resurreccion",
        ],
        "iglesia-apostolica": ["pentecostes"],
    }
    assert scope["counts"] == {
        "events": 14,
        "rows": 30,
        "native_ranges": 60,
        "reader_links": 114,
        "character_links": 37,
        "connection_links": 3,
    }
    assert scope["proposed_terms"] == {
        "Sacra73 Spanish titles, summaries, descriptions and roles": "CC-BY-4.0",
        "factual identifiers and native locators": "CC0-1.0 where permitted",
    }
    pins = data["public"]["sha256"]
    assert scope["proposal_sha256"] == events["proposal_sha256"]
    assert pins["S73_PUBLIC_EVENTS"] != events["proposal_sha256"]
    assert scope["characters_sha256"] == site["characters"]["proposal_sha256"]
    assert pins["S73_PUBLIC_CHARACTERS"] != site["characters"]["proposal_sha256"]
    prior_scope = json.loads(
        (releases / site["characters"]["scope_record"]).read_bytes()
    )
    assert scope["sources"] == prior_scope["sources"]
    assert set(prior_scope["excludes"]) <= set(scope["excludes"])
    assert "raw proposal" in scope["excludes"]
    assert scope["connections"] == {
        k: v for k, v in pins.items() if k.startswith("S73_PUBLIC_CONNECTIONS_")
    }
    for mode in ("private", "synthetic"):
        assert "S73_PUBLIC_EVENTS" not in data[mode]["sha256"]

    if events["status"] == "pending":
        assert not {"approval", "approval_sha256", "decision"} & events.keys()
        return
    assert events["status"] == "approved-scoped"
    assert events["approval"] == "v0.12.3-events-approval.json"
    approved = (releases / events["approval"]).read_bytes()
    assert hashlib.sha256(approved).hexdigest() == events["approval_sha256"]
    approval = json.loads(approved)
    assert re.fullmatch(r"S73-[0-9]{8}-EVENTS-[0-9]{2}", events["decision"])
    for field in (
        "status",
        "decision",
        "scope_record",
        "scope_sha256",
        "proposal_sha256",
    ):
        assert approval[field] == events[field]
    review = approval["editorial_review"]
    assert review["status"] == "accepted"
    assert {key: review[key] for key in scope["counts"]} == scope["counts"]
    rights = approval["rights_decision"]
    assert rights["status"] == "approved" and rights["dataset_export"] == "denied"
    assert rights["route"] == events["route"]
    assert rights["format"] == scope["web"]["format"]
    assert rights["terms"] == scope["proposed_terms"]
    assert approval["characters_sha256"] == scope["characters_sha256"]
    assert approval["connections"] == scope["connections"]
    for source in approval["source_rights"]:
        record = (releases / source["record"]).read_bytes()
        assert hashlib.sha256(record).hexdigest() == source["record_sha256"]
    assert {r["input_sha256"] for r in approval["source_rights"]} == {
        record["sha256"] for record in scope["sources"].values()
    }


def test_v0124_places_scope() -> None:
    releases = ROOT / "releases"
    previous = json.loads((releases / "v0.12.3.json").read_bytes())
    release = json.loads((releases / "v0.12.4.json").read_bytes())
    assert release["software_version"] == "0.12.4"
    assert release["database_schema_version"] == 5
    assert (releases / "v0.12.4.md").is_file()
    site = release["study_web"]["public_site"]
    places = site.pop("places")
    data = profiles()
    assert site["html_pages"] == 159
    site["html_pages"] = 158
    for key in (
        "software_version",
        "database_schema_version",
        "release_kind",
        "dataset_changes",
    ):
        release.pop(key)
        previous.pop(key)
    assert release == previous
    assert places["scope_record"] == "v0.12.4-places-scope.json"
    raw = (releases / places["scope_record"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == places["scope_sha256"]
    scope = json.loads(raw)
    assert scope["schema"] == "s73.places-scope/1"
    assert scope["status"] == "pending" and scope["coverage"] == "partial"
    assert scope["editorial_review"] is scope["rights_decision"] is None
    assert scope["public_export"] == "denied"
    assert scope["web"] == {
        "route": "/atlas/lugares/",
        "format": "static HTML only",
        "input": "S73_PUBLIC_PLACES",
        "event_display": "Sin fecha determinada",
    }
    assert scope["web"]["route"] == places["route"]
    assert scope["counts"] == {
        "places": 12,
        "rows": 18,
        "native_ranges": 36,
        "reader_links": 50,
        "character_links": 10,
        "event_links": 4,
        "representative_points": 3,
        "undetermined_locations": 9,
        "undetermined_dates": 14,
    }
    assert len(set(scope["places"])) == len(scope["places"]) == 12
    event_scope = json.loads((releases / site["events"]["scope_record"]).read_bytes())
    assert scope["sources"] == event_scope["sources"]
    pins = data["public"]["sha256"]
    for key in ("characters", "events"):
        assert scope[key + "_sha256"] == site[key]["proposal_sha256"]
        assert pins["S73_PUBLIC_" + key.upper()] != site[key]["proposal_sha256"]
    assert scope["proposal_sha256"] == places["proposal_sha256"]
    assert pins["S73_PUBLIC_PLACES"] != places["proposal_sha256"]
    for mode in ("synthetic", "private"):
        assert "S73_PUBLIC_PLACES" not in data[mode]["sha256"]
    geo = scope["geography"]
    assert geo["license"] == "https://creativecommons.org/licenses/by/3.0/us/"
    assert set(geo["records"]) == {"nazaret", "jerusalen", "cafarnaum"}
    for record in geo["records"].values():
        assert record["role"] == "modern_representative"
        assert record["license"] == "CC-BY-3.0"
        assert record["attribution"] and record["accuracy_m"] == 10
        assert re.fullmatch(r"[a-f0-9]{64}", record["sha256"])
    if places["status"] == "pending":
        assert not {"approval", "approval_sha256", "decision"} & places.keys()
        return
    assert places["status"] == "approved-scoped"
    approved = (releases / places["approval"]).read_bytes()
    assert hashlib.sha256(approved).hexdigest() == places["approval_sha256"]
    approval = json.loads(approved)
    for field in ("decision", "scope_sha256", "proposal_sha256", "scope_record"):
        assert approval[field] == places[field]
    assert approval["status"] == "approved-scoped"


def test_v0125_postgis_infra_release() -> None:
    releases = ROOT / "releases"
    previous = json.loads((releases / "v0.12.4.json").read_bytes())
    release = json.loads((releases / "v0.12.5.json").read_bytes())
    assert release["software_version"] == "0.12.5"
    assert release["database_schema_version"] == 6
    assert (releases / "v0.12.5.md").is_file()
    for key in (
        "software_version",
        "database_schema_version",
        "release_kind",
        "dataset_changes",
    ):
        release.pop(key)
        previous.pop(key)
    assert release == previous


def test_v0126_corpus_storage_release() -> None:
    releases = ROOT / "releases"
    previous = json.loads((releases / "v0.12.5.json").read_bytes())
    release = json.loads((releases / "v0.12.6.json").read_bytes())
    assert release["software_version"] == "0.12.6"
    assert release["database_schema_version"] == 7
    assert (releases / "v0.12.6.md").is_file()
    for key in (
        "software_version",
        "database_schema_version",
        "release_kind",
        "dataset_changes",
    ):
        release.pop(key)
        previous.pop(key)
    assert release == previous


def test_v0127_atlas_storage_release() -> None:
    releases = ROOT / "releases"
    previous = json.loads((releases / "v0.12.6.json").read_bytes())
    release = json.loads((releases / "v0.12.7.json").read_bytes())
    assert release["software_version"] == "0.12.7"
    assert release["database_schema_version"] == 8
    assert (releases / "v0.12.7.md").is_file()
    for key in (
        "software_version",
        "database_schema_version",
        "release_kind",
        "dataset_changes",
    ):
        release.pop(key)
        previous.pop(key)
    assert release == previous
