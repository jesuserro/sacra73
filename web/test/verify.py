# SPDX-License-Identifier: Apache-2.0
"""Verify the static projection against the pinned source, without logging wording.

S73_MODE selects the profile in ../profiles.json: "private" (default) checks the
exact private study build; "synthetic" checks the public invented sample.
"""

from collections import Counter
import hashlib
import json
import os
import re
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

MODE = os.environ.get("S73_MODE", "private")
if MODE == "public" and __name__ == "__main__":
    from verify_public import main as verify_public
    verify_public()
    raise SystemExit(0)
PROFILES = json.loads((Path(__file__).resolve().parents[1] / "profiles.json").read_bytes())
assert MODE in PROFILES, "S73_MODE must be private or synthetic"
PROFILE = PROFILES[MODE]
EXTENSION = PROFILE["extension"] if os.getenv("S73_DEEP_EXTENSION") else None
assert not (os.getenv("S73_DEEP_EXTENSION") and MODE != "private")
BANNER = "MUESTRA SINTÉTICA"


def pinned(variable, digest=None):
    raw = Path(os.environ[variable]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (digest or PROFILE["sha256"][variable]), variable
    return json.loads(raw)


class Page(HTMLParser):
    def __init__(self, path, home=False, explore=False):
        super().__init__(convert_charrefs=True)
        self.home = home
        self.explore = explore
        self.comparison_books = None
        self.scripts = []
        self.stylesheets = []
        self.in_script = False
        self.csp = None
        self.site_links = []
        self.in_site_nav = False
        self.ids = set()
        self.links = []
        self.books = []
        self.units = {}
        self.chapters = []
        self.deep_rows = {}
        self.layers = []
        self.parts = []
        self.part_ranges = []
        self.in_part_range = False
        self.in_summary = False
        self.ficha_key = None
        self.active_row = None
        self.row_depth = 0
        self.active_layer = None
        self.text = ""
        self.unit = None
        self.capture = None
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        assert tag not in {"iframe", "object", "embed"}
        if tag == "script":
            assert (self.home and attrs == {"src": "/home-search.js", "defer": None}) or (
                self.explore and attrs == {"src": "/explore.js", "defer": None}
            ) or attrs == {"src": "/continuity.js", "defer": None}
            self.scripts.append(attrs["src"])
            self.in_script = True
        if tag == "link":
            assert attrs.get("rel") == "stylesheet"
            self.stylesheets.append(attrs["href"])
        if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy":
            self.csp = attrs["content"]
        if tag == "nav" and attrs.get("class") == "site-nav":
            assert not self.site_links
            self.in_site_nav = True
        for key in ("src", "href", "action", "poster", "formaction"):
            if key in attrs:
                target = urlsplit(attrs[key])
                assert not target.scheme and not target.netloc
        assert "srcset" not in attrs
        assert not any(key.startswith("on") for key in attrs)
        if attrs.get("id") == "comparison":
            self.comparison_books = json.loads(attrs["data-books"])
        if "id" in attrs:
            identifier = attrs["id"]
            assert identifier not in self.ids
            self.ids.add(identifier)
        if tag == "summary":
            self.in_summary = True
        if tag == "details" and attrs.get("class") == "deep-chapter":
            assert self.active_row is not None
            self.active_row["controls"] += 1
        if "data-part-kind" in attrs:
            part = (attrs["data-part-kind"], attrs["data-start"], attrs.get("data-end"))
            self.parts.append(part)
            if self.active_row is not None:
                self.active_row["parts"].append(part)
        if tag == "a":
            assert not self.in_summary
            self.links.append(attrs["href"])
            if self.in_site_nav:
                self.site_links.append((attrs["href"], attrs.get("aria-current")))
            if self.active_row is not None:
                self.active_row["links"].append(attrs["href"])
            if self.active_layer is not None:
                self.active_layer["links"].append(attrs["href"])
        if tag == "li" and self.active_row is not None:
            self.row_depth += 1
        if "data-deep-chapter" in attrs:
            key = attrs["data-deep-chapter"]
            assert key not in self.deep_rows
            self.active_row = {
                "tier": attrs["data-tier"], "ficha": attrs["data-ficha"],
                "links": [], "text": "", "parts": [], "controls": 0, "summary": "", "part_ranges": [],
            }
            self.deep_rows[key] = self.active_row
            self.row_depth = 1
        if "data-ficha-key" in attrs:
            self.ficha_key = attrs["data-ficha-key"]
        if "data-layer-kind" in attrs:
            self.active_layer = {"kind": attrs["data-layer-kind"], "links": [], "text": ""}
            self.layers.append(self.active_layer)
        if "data-book" in attrs:
            self.books.append(attrs["data-book"])
        cls = attrs.get("class")
        if cls == "part-range":
            self.in_part_range = True
            self.part_ranges.append("")
            if self.active_row is not None:
                self.active_row["part_ranges"].append("")
        if cls == "chapter":
            self.chapters.append(attrs["id"])
        if cls in {"verse", "structural"}:
            self.unit = attrs["id"]
            self.units[self.unit] = {"wording": "", "label": ""}
        if self.unit and cls in {"wording", "verse-number"}:
            self.capture = "wording" if cls == "wording" else "label"

    def handle_endtag(self, tag):
        if tag == "summary":
            self.in_summary = False
        if tag == "script":
            self.in_script = False
        if tag == "nav":
            self.in_site_nav = False
        if tag == "li":
            if self.active_row is not None:
                self.row_depth -= 1
                if self.row_depth == 0:
                    self.active_row = None
            self.active_layer = None
        if tag in {"a", "span"}:
            self.capture = None
            self.in_part_range = False
        if tag == "p":
            self.unit = None

    def handle_data(self, data):
        assert not self.in_script or not data.strip()
        self.text += data
        if self.in_part_range:
            self.part_ranges[-1] += data
            if self.active_row is not None:
                self.active_row["part_ranges"][-1] += data
        if self.active_row is not None:
            self.active_row["text"] += data
            if self.in_summary:
                self.active_row["summary"] += data
        if self.active_layer is not None:
            self.active_layer["text"] += data
        if self.unit and self.capture:
            self.units[self.unit][self.capture] += data


def main():
    source = pinned("S73_PAYLOAD")
    assert bool(source.get("synthetic")) == (MODE == "synthetic")
    root = Path(os.environ.get("S73_TEST_SITE", "dist"))
    pages = {
        "/" + str(path.relative_to(root)).removesuffix("index.html"): Page(path, path == root / "index.html", path == root / "explore/index.html")
        for path in root.rglob("index.html")
    }
    extra_count = len(EXTENSION["fichas"]) if EXTENSION else 0
    base_fichas = len(PROFILE["deep"]["fichas"])
    assert len(pages) == PROFILE["pages"] + 2 * extra_count
    verify_mode(root)
    assert not (root / "analytics.js").exists()
    assert not (root / "atlas/similitud-textual").exists()
    assert not any("analytics.jesuserro.com" in path.read_text() for path in root.rglob("index.html"))
    assert not any("data-s73-download" in path.read_text() for path in root.rglob("index.html"))
    aliases = {}
    for route in list(pages):
        if route.startswith("/deep/") and route not in {"/deep/", "/deep/torres/", "/deep/webc/"}:
            alias = pages.pop(route)
            assert len(alias.links) == 1
            destination = alias.links[0]
            assert destination.startswith("/indice-profundo/")
            assert destination in pages
            assert f'content="0; url={destination}"' in (root / route.strip("/") / "index.html").read_text()
            aliases[route] = destination
    assert len(aliases) == base_fichas + extra_count
    # /read/ is only a static compatibility alias of the canonical index.
    legacy = pages.pop("/read/")
    assert legacy.links == ["/deep/"] and not legacy.scripts and not legacy.stylesheets and not legacy.site_links
    assert 'content="0; url=/deep/"' in (root / "read/index.html").read_text()
    assert all("/read/" not in page.links for page in pages.values())
    catalogue = [line.split("\t")[0] for line in Path("../src/sacra73/books.tsv").read_text().splitlines()]
    catalogue = [code for code in catalogue if code not in {"1MA", "2MA"}]
    esther = catalogue.index("EST")
    catalogue[esther + 1:esther + 1] = ["1MA", "2MA"]
    assert len(set(catalogue)) == 73
    assert pages["/deep/"].books == catalogue
    assert catalogue[45:51] == ["MAL", "MAT", "MRK", "LUK", "JHN", "ACT"]
    for route, page in pages.items():
        csp = "default-src 'none'; style-src 'self' 'unsafe-inline'; base-uri 'none'; form-action 'none'"
        continuity = route == "/deep/" or route.startswith("/read/webc/")
        assert page.csp == csp + ("; script-src 'self'; connect-src 'self'" if route == "/" else "; script-src 'self'" if route == "/explore/" or continuity else "")
        assert page.scripts == (["/home-search.js"] if route == "/" else ["/explore.js"] if route == "/explore/" else ["/continuity.js"] if continuity else [])
        assert page.site_links == [
            (prefix, "page" if prefix == route else "location"
             if prefix != "/" and (route.startswith(prefix) or
                                    (prefix == "/deep/" and route.startswith(("/indice-profundo/", "/read/")))) else None)
            for prefix in ("/", "/deep/", "/explore/")
        ]
        for link in page.links:
            target = urlsplit(link)
            assert not target.scheme and not target.netloc and not target.query
            destination = target.path or route
            assert destination in pages, (route, destination)
            assert not target.fragment or target.fragment in pages[destination].ids
    for edition, witness in source["witnesses"].items():
        chapters = verses = structural = 0
        for book in witness["corpus"]["books"]:
            code = {"ESG": "EST", "DAG": "DAN"}.get(book["code"], book["code"])
            route = f"/read/{edition}/{code.lower()}/"
            assert route in pages["/deep/"].links
            assert f"/deep/#book-{code.lower()}" in pages[route].links
            page = pages[route]
            expected = {}
            assert page.chapters == [f"chapter-{chapter['label']}" for chapter in book["chapters"]]
            for chapter in book["chapters"]:
                chapters += 1
                for unit in chapter["verses"]:
                    verses += 1
                    expected[unit["locator"]] = {"label": unit["label"], "wording": unit["wording"]}
                for unit in chapter.get("structural", []):
                    structural += 1
                    expected[unit["locator"]] = {"label": "", "wording": unit["wording"]}
            assert page.units.keys() == expected.keys(), route
            for locator, unit in expected.items():
                assert page.units[locator] == unit, (route, locator, "wording or label mismatch")
        assert [chapters, verses, structural] == PROFILE["witness_counts"][edition]
        print(f"{edition}: 73 books, {chapters} chapters, {verses} verses, {structural} structural units")
    assert "/read/torres/psa/#chapter-22" in pages["/read/webc/psa/"].links
    assert "/read/webc/psa/#chapter-23" in pages["/read/torres/psa/"].links
    assert {"/read/torres/sng/", "/read/torres/pro/"} <= set(pages["/explore/"].links)
    comparison = pages["/explore/"].comparison_books
    assert [book["code"] for book in comparison] == catalogue
    torres = {
        {"ESG": "EST", "DAG": "DAN"}.get(book["code"], book["code"]): book
        for book in source["witnesses"]["torres"]["corpus"]["books"]
    }
    for item in comparison:
        book = torres[item["code"]]
        units = [unit for chapter in book["chapters"] for unit in chapter["verses"]]
        lengths = [len(unit["wording"]) for unit in units]
        assert item["chapters"] == len(book["chapters"])
        assert item["verses"] == len(units)
        assert item["min"] == min(lengths) and item["max"] == max(lengths)
        assert abs(float(item["mean"]) - sum(lengths) / len(lengths)) <= 0.050000001
        assert item["minLocator"] == units[lengths.index(min(lengths))]["locator"]
        assert item["maxLocator"] == units[lengths.index(max(lengths))]["locator"]
        assert item["url"] == f"/read/torres/{item['code'].lower()}/"
        assert {item["minLocator"], item["maxLocator"]} <= pages[item["url"]].ids
    assets = {str(path.relative_to(root)) for path in root.rglob("*")
              if path.is_file() and path.suffix != ".html"}
    stylesheets = {href.removeprefix("/") for page in pages.values() for href in page.stylesheets}
    assert all(path.startswith("_astro/") and path.endswith(".css") for path in stylesheets)
    assert assets == stylesheets | {"home-search.js", "explore.js", "continuity.js", "version.json"} | {
        f"search/{edition}/{kind}.json" for edition in ("torres", "webc")
        for kind in ("index", "text")
    }
    verify_preview(root)
    verify_search(root, source, catalogue, pages)
    verify_deep(pages, source, catalogue, aliases)
    from verify_indexes import verify
    verify(root, source, catalogue)
    print(f"{MODE}: {PROFILE['pages'] + 2 * extra_count} static HTML pages (including {base_fichas + extra_count + 1} compatibility redirects); canonical order, all local links, native labels and verbatim units verified.")


def verify_mode(root):
    """Synthetic output is marked on every page; private output carries no marker."""
    for path in root.rglob("index.html"):
        html = path.read_text(encoding="utf-8")
        marked = 'data-s73-mode="synthetic"' in html and 'name="s73-build" content="synthetic"' in html
        if MODE == "synthetic":
            redirect = 'http-equiv="refresh"' in html
            assert marked and (redirect or BANNER in html), path
        else:
            assert not marked and "s73-build" not in html and BANNER not in html, path
    if MODE == "synthetic":
        for edition in ("torres", "webc"):
            wordings = json.loads((root / f"search/{edition}/text.json").read_bytes())
            flat = [text for book in wordings for chapter in book for text in chapter]
            assert flat and all(text.startswith("[SINTÉTICO] ") for text in flat), edition
    print(f"Build profile {MODE}: {PROFILE['label']}.")


def verify_preview(root):
    """/version.json and the home marker carry the same explicitly supplied identity, or none."""
    commit = os.environ.get("S73_PREVIEW_COMMIT")
    build = os.environ.get("S73_PREVIEW_BUILD_ID")
    expected = {"commit": commit, "build_id": build} if commit or build else None
    served = json.loads((root / "version.json").read_bytes())
    assert served == {"schema": "s73-preview-identity/1", "preview": expected}, "version.json identity"
    for path in root.rglob("index.html"):
        markers = re.findall(r'<meta name="s73-preview" content="([^"]*)"', path.read_text(encoding="utf-8"))
        home = path == root / "index.html"
        assert markers == ([f"{commit} {build}"] if expected and home else []), path
    print("Preview identity: " + (f"commit {commit}, build {build}" if expected else "none (unmarked)") + ".")


def verify_search(root, source, catalogue, pages):
    names = {code: (en, es) for code, en, es in (
        line.split("\t") for line in Path("../src/sacra73/books.tsv").read_text().splitlines()
    )}
    for edition, witness in source["witnesses"].items():
        index = json.loads((root / f"search/{edition}/index.json").read_bytes())
        text = json.loads((root / f"search/{edition}/text.json").read_bytes())
        books = {
            {"ESG": "EST", "DAG": "DAN"}.get(book["code"], book["code"]): book
            for book in witness["corpus"]["books"]
        }
        assert [item["code"] for item in index] == catalogue
        assert len(text) == len(index)
        for item, wordings in zip(index, text, strict=True):
            code = item["code"]
            book = books[code]
            route = f"/read/{edition}/{code.lower()}/"
            assert item["url"] == route
            assert (item["en"], item["es"]) == names[code]
            assert item["native"] == book.get("native_usfm", book["code"])
            assert len(item["chapters"]) == len(wordings) == len(book["chapters"])
            for ch, verses, original in zip(item["chapters"], wordings, book["chapters"], strict=True):
                assert ch["label"] == original["label"]
                assert ch["anchor"] == f"chapter-{original['label']}"
                assert ch["anchor"] in pages[route].ids
                assert ch["verses"] == [[v["label"], v["locator"]] for v in original["verses"]]
                assert verses == [v["wording"] for v in original["verses"]]
                assert all(locator in pages[route].ids for _, locator in ch["verses"])
    print("Both search indexes and lazy text assets match all native verses and reader anchors.")


def verify_deep(pages, source, catalogue, aliases):
    expected_deep = PROFILE["deep"]
    deep = pinned("S73_DEEP_INDEX")
    editorial = pinned("S73_DEEP_EDITORIAL")
    assert editorial["schema_version"] == 1
    assert list(editorial["fichas"]) == expected_deep["editorial"]
    extension = {}
    if EXTENSION:
        batch = pinned("S73_DEEP_EXTENSION", EXTENSION["sha256"])
        assert batch["schema_version"] == 1 and len(batch["fichas"]) == len(EXTENSION["fichas"])
        extension = {ficha["native_locator"]: ficha for ficha in batch["fichas"]}
        assert set(extension) == set(EXTENSION["fichas"])
        assert not set(extension) & set(deep["fichas"])
    index = pages["/deep/torres/"]
    assert index.books == catalogue
    assert len(index.deep_rows) == expected_deep["chapters"]
    assert "/deep/" in pages["/"].links and "/deep/" in pages["/deep/torres/"].links
    coverage = {item["chapter_key"]: item for item in deep["chapters"]}
    assert Counter(row["tier"] for row in index.deep_rows.values()) == expected_deep["tiers"]
    assert set(index.deep_rows) == set(coverage)
    assert sum(row["ficha"] == "true" for row in index.deep_rows.values()) == len(expected_deep["fichas"]) + len(extension)
    expected_fichas = set(expected_deep["fichas"])
    assert set(deep["fichas"]) == expected_fichas
    rendered_fichas = {page.ficha_key for page in pages.values() if page.ficha_key}
    assert rendered_fichas == expected_fichas | set(extension)
    names = {code.lower(): es for code, _, es in (
        line.split("\t") for line in Path("../src/sacra73/books.tsv").read_text().splitlines()
    )}
    layer_count = 0
    part_count = Counter()
    structured_count = 0
    covered_units = Counter()
    subdivision_count = 0
    for book in source["witnesses"]["torres"]["corpus"]["books"]:
        native = book["code"]
        code = {"ESG": "EST", "DAG": "DAN"}.get(native, native).lower()
        reader = f"/read/torres/{code}/"
        assert f"/deep/torres/#book-{code}" in pages[reader].links
        for chapter in book["chapters"]:
            label = chapter["label"]
            key = f"{native}.{label}"
            row = index.deep_rows[key]
            record = coverage[key]
            chapter_link = f"{reader}#chapter-{label}"
            assert row["tier"] == record["coverage_tier"]
            has_ficha = record["deep_reader_ficha"] or key in extension
            assert row["ficha"] == str(has_ficha).lower()
            assert chapter_link in row["links"]
            verses = chapter["verses"]
            labels = [verse["label"] for verse in verses]
            locators_ordered = [verse["locator"] for verse in verses]
            native_range = labels[0] if len(labels) == 1 else f"{labels[0]}–{labels[-1]}"
            assert row["controls"] == 1, key
            assert f"vv. {native_range}" in row["summary"], key
            if not has_ficha:
                assert row["links"] == [chapter_link]
                assert "Sin ficha detallada" in row["text"]
                assert "Sin estructura interna documentada" in row["text"]
                assert not row["parts"]
                continue
            slug = re.sub(r"[^a-z0-9]+", "-", "".join(
                char for char in unicodedata.normalize("NFD", names[code].lower())
                if not unicodedata.combining(char)
            )).strip("-")
            route = f"/indice-profundo/{slug}/{label}/"
            assert aliases[f"/deep/{code}/{label}/"] == route
            ficha = extension[key] if key in extension else deep["fichas"][key]
            expected_parts = [
                (layer["kind"], layer["locator"], layer.get("locator_end"))
                for layer in ficha["paratext"]
                if layer["kind"] in {"printed_internal_section", "printed_section_heading"}
                and layer.get("locator")
            ]
            citation = None
            if key in editorial["fichas"]:
                citation = editorial["fichas"][key]["citation"]
                expected_parts = [
                    ("editorial", f"{key}.{entry['start']}", f"{key}.{entry['end']}")
                    for entry in editorial["fichas"][key]["ranges"]
                ]
            child_parts = set()
            if key in extension and "editorial_parts" in ficha:
                def partition(ranges, start, end, child=False):
                    next_index = start
                    flat = []
                    for entry in ranges:
                        first = locators_ordered.index(entry["start"])
                        last = locators_ordered.index(entry["end"])
                        assert next_index == first <= last <= end
                        next_index = last + 1
                        item = ("editorial", entry["start"], entry["end"])
                        flat.append(item)
                        if child:
                            child_parts.add(item)
                        if "children" in entry:
                            flat.extend(partition(entry["children"], first, last, True))
                    assert next_index == end + 1
                    return flat
                expected_parts = partition(ficha["editorial_parts"], 0, len(verses) - 1)
                subdivision_count += len(child_parts)
            for layer in ficha["paratext"]:
                if layer["kind"] in {"chapter_label", "printed_chapter_argument"} and layer.get("transcription"):
                    assert layer["transcription"] in row["text"], key
            assert row["parts"] == expected_parts
            page = pages[route]
            assert page.parts == expected_parts
            assert f"vv. {native_range}" in page.text
            assert page.ficha_key == key
            assert chapter_link in page.links
            starts = [f"{reader}#{start}" for _, start, _ in expected_parts]
            assert row["links"] == [chapter_link, route, *starts]
            assert "Ficha disponible" in row["text"]
            if not expected_parts:
                assert "Sin estructura interna documentada" in row["text"]
                assert "Sin estructura interna documentada" in page.text
            else:
                structured_count += 1
            previous_end = -1
            expected_ranges = []
            for kind, start, end in expected_parts:
                first = locators_ordered.index(start)
                last = locators_ordered.index(end) if end else first
                if (kind, start, end) not in child_parts:
                    assert previous_end < first <= last
                    previous_end = last
                    part_count[kind] += 1
                    covered_units[kind] += last - first + 1
                assert f"{reader}#{start}" in page.links
                display = f"{labels[first]}–{labels[last]}" if end and first != last else labels[first]
                if not end:
                    display = f"Ancla: v. {display}"
                expected_ranges.append(
                    f"{citation or {'JHN': 'Jn', 'SNG': 'Cant', 'ACT': 'Act'}.get(native, native)} {label}:{display}"
                    if kind == "editorial" else display
                )
            assert row["part_ranges"] == page.part_ranges == expected_ranges, key
            assert len(page.layers) == len(ficha["paratext"])
            locators = {verse["locator"] for verse in chapter["verses"]}
            for actual, expected in zip(page.layers, ficha["paratext"], strict=True):
                layer_count += 1
                assert actual["kind"] == expected["kind"], key
                for field in ("label", "transcription", "description", "crosschecked",
                              "facsimile", "note_body_facsimile", "source", "verse_range"):
                    if expected.get(field):
                        assert expected[field] in actual["text"], (key, field)
                expected_links = [
                    f"{reader}#{expected[field]}"
                    for field in ("locator", "locator_end")
                    if expected.get(field) in locators
                ]
                if expected["kind"] == "chapter_label":
                    expected_links.append(chapter_link)
                assert actual["links"] == expected_links, (key, expected["kind"])
            assert ficha["observations"] in page.text, key
            for reference in ficha["printed_references"]:
                assert reference in page.text, key
            assert "scriptura" not in page.text.lower()
            assert "/home/" not in page.text and "facsimile-extension/" not in page.text
    def total(field):
        return Counter(expected_deep[field]) + Counter(EXTENSION[field] if EXTENSION else {})

    assert layer_count == expected_deep["layers"] + (EXTENSION["layers"] if EXTENSION else 0)
    assert structured_count == expected_deep["structured"] + (EXTENSION["structured"] if EXTENSION else 0)
    assert subdivision_count == (EXTENSION["subdivisions"] if EXTENSION else 0)
    assert part_count == total("parts")
    assert covered_units == total("units")
    print(f"Editorial subdivisions: {subdivision_count} (excluded from primary coverage totals).")
    print(f"Structure: {structured_count} chapters, {dict(part_count)}; native units by kind: {dict(covered_units)}.")
    print(f"{len(expected_fichas) + len(extension)} detailed fichas, {layer_count} ordered layers; all {expected_deep['chapters']:,} chapter entries, separate coverage tiers, native links and printed wording verified.")


if __name__ == "__main__":
    main()
