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
    "public/explore.js",
    "scripts/project_deep.py",
    "scripts/project_editorial.py",
    "scripts/synthetic_fixtures.py",
    "scripts/webc_titles.py",
    "src/components/ChapterStructure.astro",
    "src/components/IndexSelector.astro",
    "src/components/IndexTree.astro",
    "src/components/PartList.astro",
    "src/citation.ts",
    "src/deep.css",
    "src/deep.ts",
    "src/index.css",
    "src/indexes.ts",
    "src/layouts/Study.astro",
    "src/pages/deep/[book]/[chapter].astro",
    "src/pages/deep/index.astro",
    "src/pages/deep/torres/index.astro",
    "src/pages/deep/webc/index.astro",
    "src/pages/explore.astro",
    "src/pages/index.astro",
    "src/pages/indice-profundo/[book]/[chapter].astro",
    "src/pages/read/[edition]/[book].astro",
    "src/pages/read/index.astro",
    "src/pages/search/[edition]/[kind].json.ts",
    "src/pages/version.json.ts",
    "src/preview.ts",
    "src/profile.ts",
    "src/public-site/assets/analytics.js",
    "src/public-corpus.ts",
    "src/public-search.ts",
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
    "test/analytics-browser.mjs",
    "test/public-profile.mjs",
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
    for name in files:
        text = (WEB / name).read_text(encoding="utf-8")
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
    assert profile["sha256"] == {
        "S73_PUBLIC_WEBC": v072["sources"]["webc"]["sha256"],
        "S73_PUBLIC_MANIFEST": v072["sources"]["webc"]["manifest_sha256"],
        "S73_PUBLIC_REFERENCE": v072["sources"]["reference"]["sha256"],
        "S73_PUBLIC_TORRES": torres["dataset_sha256"],
        "S73_PUBLIC_TORRES_MANIFEST": torres["manifest_sha256"],
    }
    assert profile["pages"] == public["html_pages"] == 149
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
    assert profile["pages"] == 149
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
