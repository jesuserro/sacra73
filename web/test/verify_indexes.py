# SPDX-License-Identifier: Apache-2.0
"""Check rendered hierarchy, headings, links and ranges against approved inputs."""

import hashlib
import json
import os
from html.parser import HTMLParser
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from webc_titles import titles  # noqa: E402

MODE = os.environ.get("S73_MODE", "private")
PROFILE = json.loads((Path(__file__).resolve().parents[1] / "profiles.json").read_bytes())[MODE]


class Tree(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.nodes = {}
        self.stack = []
        self.capture = None
        self.feed(path.read_text())

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if "data-index-node" in attrs:
            key = attrs["data-index-node"]
            assert key not in self.nodes
            self.nodes[key] = {
                "parent": self.stack[-1] if self.stack else None,
                "level": int(attrs["data-level"]), "book": attrs.get("data-book"),
                "title": "", "range": "", "href": None, "details": False, "editions": [],
            }
            self.stack.append(key)
        if not self.stack:
            return
        node = self.nodes[self.stack[-1]]
        if tag == "details":
            node["details"] = True
        if attrs.get("class") in {"index-title", "index-range"}:
            self.capture = attrs["class"].removeprefix("index-")
        if tag == "a" and "data-edition" in attrs:
            node["editions"].append((attrs["data-edition"], attrs["href"], attrs.get("hreflang")))
        if tag == "a" and attrs.get("class") == "index-reading":
            assert node["href"] is None
            node["href"] = attrs["href"]

    def handle_endtag(self, tag):
        if tag in {"span", "strong"}:
            self.capture = None
        if tag == "li" and self.stack:
            self.stack.pop()

    def handle_data(self, data):
        if self.capture and self.stack:
            self.nodes[self.stack[-1]][self.capture] += data


def verify(root, source, catalogue):
    units = {}
    for book in source["witnesses"]["webc"]["corpus"]["books"]:
        code = {"ESG": "EST", "DAG": "DAN"}.get(book["code"], book["code"])
        for chapter in book["chapters"]:
            for item in chapter["verses"] + chapter.get("structural", []):
                locator = item["locator"]
                units[locator] = (
                    f"/read/webc/{code.lower()}/#{locator}",
                    item.get("label"), item["wording"],
                )

    def read(variable):
        raw = Path(os.environ[variable]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == PROFILE["sha256"][variable], variable
        return json.loads(raw)

    def citation(locator):
        _, chapter, verse = locator.split(".")
        return f"Cap. {chapter} · encabezado / heading" if verse.startswith("u") else f"{chapter}:{units[locator][1]}"

    def check(node, title, locators):
        assert node["title"] == title
        if locators:
            first, last = locators[0], locators[-1]
            assert node["href"] == units[first][0]
            assert node["range"] == (citation(first) if first == last else f"{citation(first)}–{citation(last)}")
            assert all(locator in units for locator in locators)
        else:
            assert node["href"] is None
            assert node["range"] == ""

    reference = read("S73_CANONICAL_OUTLINE")
    tree = Tree(root / "deep/index.html").nodes
    assert list(tree) == [row["id"] for row in reference]
    assert [node["book"] for node in tree.values() if node["book"]] == catalogue
    parents = {row["parent"] for row in reference}
    for row in reference:
        node = tree[row["id"]]
        assert node["parent"] == row["parent"]
        assert node["level"] == (tree[row["parent"]]["level"] + 1 if row["parent"] else 1)
        assert node["details"] == (row["id"] in parents)
        check(node, row["titles"]["es"], row["native_locators"])
        expected_editions = [] if row["parent"] else [
            (edition, f"/read/{edition}/{node['book'].lower()}/", lang)
            for edition, lang in (("torres", "es"), ("webc", "en"))
        ]
        assert node["editions"] == expected_editions, row["id"]
    assert sum(len(node["editions"]) for node in tree.values()) == 2 * len(catalogue)
    canonical = PROFILE["canonical"]
    assert len(tree) == canonical["nodes"]
    assert max(node["level"] for node in tree.values()) == canonical["depth"]

    outline = read("S73_WEBC_OUTLINE")
    tree = Tree(root / "deep/webc/index.html").nodes
    assert [node["book"] for node in tree.values() if node["book"]] == catalogue
    sections = {row["id"]: row for row in outline["sections"]}
    by_position = {row["position"]: row["id"] for row in outline["sections"]}
    links = {row["section_id"]: row for row in outline["links"]}
    passages = {row["id"]: row["spans"] for row in outline["passages"]}
    headings = titles()
    native = PROFILE["native"]
    assert len(headings) == native["headings"]
    # Compare one approved heading by SHA-256 so no auxiliary wording is published.
    section_id, digest = native["heading_sha256"]
    assert hashlib.sha256(headings[section_id].encode("utf-8")).hexdigest() == digest
    assert len(sections) == native["sections"] and len(links) == native["links"]
    assert len(outline["markers"]) == native["markers"]
    assert set(tree) == set(sections) | {f"book-{code.lower()}" for code in catalogue}
    assert not any(node["editions"] for node in tree.values())
    for code in catalogue:
        book_id = f"book-{code.lower()}"
        assert tree[book_id]["href"] == f"/read/webc/{code.lower()}/"
        expected = [row["id"] for row in outline["sections"]
                    if {"ESG": "EST", "DAG": "DAN"}.get(row["id"].split(":")[0], row["id"].split(":")[0]) == code]
        assert [key for key in tree if key in expected] == expected
        for key in expected:
            row = sections[key]
            node = tree[key]
            parent = by_position.get(row["parent_position"], book_id)
            assert node["parent"] == parent
            assert node["level"] == tree[parent]["level"] + 1
            assert node["details"] == any(item["parent"] == key for item in tree.values())
            locators = [span["locator"] for span in passages[links[key]["passage_id"]]] if key in links else []
            title = units[locators[0]][2] if row["kind"] == "structural-anchor" else headings[key]
            check(node, title, locators)
    print(
        f"Canonical: 73 books, {canonical['nodes']} exact nodes, depth {canonical['depth']}. "
        f"WEBC: 73 books, {native['sections']} exact entries, {native['links']} passages, "
        f"{native['markers']} markers."
    )
