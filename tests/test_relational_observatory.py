# SPDX-License-Identifier: Apache-2.0
import hashlib
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import asdict, replace
from pathlib import Path
from typing import cast

import pytest

from sacra73 import connections as xref
from sacra73 import fingerprint, webc
from sacra73 import relational_observatory as obs

ROOT = Path(__file__).resolve().parents[1]
PRODUCTION_ACCEPTED = dict(obs.ACCEPTED)
BASE = "0349cdd2311fc7fcefed7718ccbad7cd0d47c2a9"
SVG_NS = "{http://www.w3.org/2000/svg}"
WORDING = b"Zephyrine"


def book(native: str, position: int, canon: int, body: bytes) -> webc.Book:
    return webc.parse_book(
        f"{native.lower()}.usfm", b"\\id " + native.encode() + b" x\n" + body,
        native, position, canon,
    )  # fmt: skip


BOOKS = [
    book("ISA", 1, 27, b"\\c 7\n\\p\n\\v 1 Zephyrine A.\n\\v 2 Zephyrine B.\n"),
    book("JER", 2, 28, b"\\c 1\n\\p\n\\v 1 Zephyrine C.\n"),
    book(
        "MAT",
        3,
        47,
        b"\\c 1\n\\p\n\\v 1 Zephyrine D.\n\\v 2 E.\n\\v 3 F.\n\\c 2\n\\p\n\\v 1 G.\n",
    ),
    book("MRK", 4, 48, b"\\c 1\n\\p\n\\v 1 Zephyrine H.\n\\v 2 I.\n"),
    book("LUK", 5, 52, b"\\c 1\n\\p\n\\v 1 Zephyrine J.\n\\v 2 K.\n"),
    book("JHN", 6, 53, b"\\c 1\n\\p\n\\v 1 Zephyrine L.\n\\v 2 M.\n"),
]


def evidence(locator: str, uncertainty: str = "") -> dict[str, str]:
    return {
        "formula_locator": locator,
        "formula": "Fixture formula.",
        "correspondence": "Fixture correspondence.",
        "uncertainty": uncertainty,
    }


def mapped(
    source: str, target: str, confidence: str, relation: str = "explicit-quotation"
) -> xref.Link:
    note = "" if confidence == "high" else "Fixture note."
    return xref.Link(
        relation,
        xref.Range(source, source),
        xref.Range(target, target),
        None,
        "mapped",
        confidence,
        evidence(source, note),
    )


def unresolved(source: str, claim: str, book_id: str | None) -> xref.Link:
    return xref.Link(
        "explicit-quotation",
        xref.Range(source, source),
        None,
        xref.Unresolved(book_id, claim),
        "unresolved",
        None,
        evidence(source, "Fixture note."),
    )


PROPOSAL = xref.Proposal(
    "s73.xref.mat",
    1,
    None,
    "Fixture",
    "Fixture proposer",
    "Fixture model",
    "Fixture methodology",
    "partial",
    (
        mapped("MAT.1.1", "ISA.7.1", "high"),
        mapped("MAT.1.1", "JER.1.1", "medium"),
        mapped("MAT.1.2", "ISA.7.2", "low", "explicit-reference"),
        unresolved("MAT.1.3", "secretclaimbeta", "JER"),
        unresolved("MAT.2.1", "secretclaimalpha", None),
    ),
)
REVIEW = xref.Review("accepted", PROPOSAL.digest(), "Independent", "2026-12-18")
RAW = xref.payload(xref.validate(PROPOSAL, BOOKS))["connections.json"]
ACCEPTED = {
    hashlib.sha256(RAW).hexdigest(): obs.Accepted(
        "s73.xref.mat", 1, PROPOSAL.digest(), "partial", "S73-TEST-INPUT"
    )
}


def data() -> obs.Input:
    return obs.read_published(RAW, ACCEPTED)


def test_both_inputs_agree_and_outputs_are_deterministic() -> None:
    from_proposal = obs.from_proposal(PROPOSAL, BOOKS, REVIEW, ACCEPTED)
    assert from_proposal == data()
    first, second = obs.payload(data()), obs.payload(from_proposal)
    assert first == second
    for value in first.values():
        assert not re.search(rb"\d{4}-\d{2}-\d{2}T|/home/|/tmp/", value)
    table = [row.split(",") for row in first[obs.CSV].decode().splitlines()]
    header, rows = (
        table[0],
        [dict(zip(table[0], row, strict=True)) for row in table[1:]],
    )
    assert header[:11] == [
        "method",
        "method_version",
        "display_version",
        "dataset",
        "revision",
        "content_sha256",
        "connections_sha256",
        "witness",
        "witness_revision",
        "coverage",
        "source_book",
    ]
    assert {row["content_sha256"] for row in rows} == {PROPOSAL.digest()}
    assert {row["method"] + row["method_version"] for row in rows} == {
        "s73.obs.relational1"
    }
    summary = {
        (row["row"], row["target_book"]): (
            row["links"],
            row["relation_explicit_quotation"],
            row["relation_explicit_reference"],
            row["confidence_high"],
            row["confidence_medium"],
            row["confidence_low"],
            row["resolution_mapped"],
            row["resolution_unresolved"],
            row["source_units"],
            row["target_units"],
        )
        for row in rows
    }
    # Canon order, the canon-level unresolved group last, then the total.
    assert list(summary) == [
        ("target-book", "ISA"),
        ("target-book", "JER"),
        ("unresolved-canon", ""),
        ("total", ""),
    ]
    assert summary[("target-book", "ISA")] == tuple("2111012022")
    assert summary[("target-book", "JER")] == tuple("2200101121")
    assert summary[("unresolved-canon", "")] == tuple("1100000110")
    assert summary[("total", "")] == tuple("5411113243")


def test_svg_is_accessible_and_keeps_unresolved_links_visible() -> None:
    svg = obs.render(data())
    root = ET.fromstring(svg)
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "heading"
    assert root.get("aria-describedby") == "description"
    assert root.get("data-method") == "s73.obs.relational"
    assert root.get("data-method-version") == root.get("data-display-version") == "1"
    title = root.find(f"{SVG_NS}title")
    desc = root.find(f"{SVG_NS}desc")
    assert title is not None and title.get("id") == "heading"
    assert desc is not None and desc.get("id") == "description"
    text = svg.decode()
    for phrase in (
        "Legend",
        "High confidence",
        "Medium confidence",
        "Low confidence",
        "Unresolved (no target range)",
        "one source book (MAT)",
        "coverage partial",
        "one witness revision",
        "not importance",
        "MAT → ISA",
        "MAT → unresolved",
        "2 links · 0 high · 1 medium · 0 low · 1 unresolved",
        "Total: 5 links · 3 mapped · 2 unresolved",
    ):
        assert phrase in text, phrase
    cells = [
        rect
        for rect in root.iter(f"{SVG_NS}rect")
        if rect.find(f"{SVG_NS}title") is not None
    ]
    assert len(cells) == 5
    dashed = [rect for rect in cells if rect.get("stroke-dasharray") is not None]
    assert len(dashed) == 2
    assert all("no target range" in str(r.findtext(f"{SVG_NS}title")) for r in dashed)
    fills = {rect.get("fill") for rect in cells}
    assert fills == {"#3e4c59", "url(#medium)", "url(#low)", "#ffffff"}


def test_outputs_exclude_wording_evidence_and_claims(tmp_path: Path) -> None:
    files = obs.candidate(tmp_path / "out", data(), ROOT)
    for value in files.values():
        for forbidden in (WORDING, b"Fixture formula", b"Fixture note", b"secretclaim"):
            assert forbidden not in value


@pytest.mark.parametrize(
    "change",
    [
        {"direction": "target-to-source"},
        {"relation": "allusion"},
        {"confidence": None},
        {"resolution": "maybe"},
        {"extra": True},
        {"id": "s73.xref.gen.0"},
        {"source": None},
    ],
)
def test_published_input_fails_closed_on_malformed_links(
    change: dict[str, object],
) -> None:
    items = json.loads(RAW)
    items[0] |= change
    raw = json.dumps(items).encode()
    accepted = {hashlib.sha256(raw).hexdigest(): ACCEPTED[next(iter(ACCEPTED))]}
    with pytest.raises(ValueError):
        obs.read_published(raw, accepted)


def test_unaccepted_inputs_fail_closed() -> None:
    with pytest.raises(PermissionError, match="HOLD"):
        obs.read_published(RAW)
    with pytest.raises(PermissionError, match="HOLD"):
        obs.read_published(RAW + b" ", ACCEPTED)
    with pytest.raises(PermissionError):
        obs.from_proposal(PROPOSAL, BOOKS, replace(REVIEW, status="pending"), ACCEPTED)
    with pytest.raises(PermissionError):
        obs.from_proposal(PROPOSAL, BOOKS, replace(REVIEW, reviewer="Fixture model"))
    with pytest.raises(PermissionError, match="HOLD"):
        obs.from_proposal(PROPOSAL, BOOKS, REVIEW)
    wrong = {
        sha: replace(meta, content_sha256="0" * 64) for sha, meta in ACCEPTED.items()
    }
    with pytest.raises(PermissionError, match="HOLD"):
        obs.from_proposal(PROPOSAL, BOOKS, REVIEW, wrong)
    changed = replace(PROPOSAL, coverage="complete")
    review = replace(REVIEW, content_sha256=changed.digest())
    with pytest.raises(PermissionError, match="HOLD"):
        obs.from_proposal(changed, BOOKS, review, ACCEPTED)


def test_private_candidate_is_deterministic_and_stays_outside_git(
    tmp_path: Path,
) -> None:
    first = obs.candidate(tmp_path / "one", data(), ROOT)
    second = obs.candidate(tmp_path / "two", data(), ROOT)
    assert first == second
    assert list(first) == [*obs.PAYLOAD, "manifest.json", "SHA256SUMS"]
    assert (tmp_path / "one").stat().st_mode & 0o777 == 0o700
    for name, value in first.items():
        path = tmp_path / "one" / name
        assert path.read_bytes() == value
        assert path.stat().st_mode & 0o777 == 0o600
    sums: dict[str, str] = {}
    for line in first["SHA256SUMS"].decode().splitlines():
        digest, name = line.split("  ")
        sums[name] = digest
    assert sums == {
        name: hashlib.sha256(value).hexdigest()
        for name, value in first.items()
        if name != "SHA256SUMS"
    }
    manifest = json.loads(first["manifest.json"])
    rights = manifest["rights"]
    assert rights["status"] == "pending" and rights["public_export"] == "denied"
    proposed = rights["proposed_scope"]
    assert proposed["status"] == "proposed"
    assert proposed["design_license"] == "CC-BY-4.0"
    assert proposed["factual_license"] == "CC0-1.0"
    assert proposed["formats"] == ["svg", "csv"]
    assert proposed["content_sha256"] == PROPOSAL.digest()
    assert proposed["connections_sha256"] == hashlib.sha256(RAW).hexdigest()
    assert proposed["method_sha256"] == manifest["method_sha256"]
    for name in (obs.SVG, obs.CSV):
        assert proposed["payload_sha256"][name] == manifest["sha256"][name]
    assert b"PRIVATE PENDING CANDIDATE" in first["NOTICE.txt"]
    assert b"CC-BY" not in first["NOTICE.txt"]
    assert manifest["totals"]["resolution"] == {"mapped": 3, "unresolved": 2}
    with pytest.raises(FileExistsError):
        obs.candidate(tmp_path / "one", data(), ROOT)
    for inside in (ROOT / "dist" / "observatory", ROOT / ".webc" / "observatory"):
        with pytest.raises(PermissionError, match="outside the repository"):
            obs.candidate(inside, data(), ROOT)


def test_stage_requires_exact_director_approval(tmp_path: Path) -> None:
    value = data()
    scope = obs.export_scope(value)
    approval = dict(scope, approved_by="Director", decision="S73-TEST")
    hashes = cast(dict[str, str], scope["payload_sha256"])
    for bad in (
        {},
        dict(scope, status="proposed", approved_by="Director", decision="S73-TEST"),
        dict(approval, approved_by=" "),
        dict(approval, formats=["svg", "csv", "png"]),
        dict(approval, method_version=2),
        dict(approval, display_version=2),
        dict(approval, content_sha256="0" * 64),
        dict(approval, connections_sha256="0" * 64),
        dict(approval, design_license="CC0-1.0"),
        dict(approval, payload_sha256=dict(hashes, **{obs.SVG: "0" * 64})),
    ):
        with pytest.raises(PermissionError, match="HOLD"):
            obs.stage(tmp_path / "out", value, bad, ROOT)
    assert not (tmp_path / "out").exists()
    with pytest.raises(PermissionError, match="outside the repository"):
        obs.stage(ROOT / "dist" / "observatory", value, approval, ROOT)
    files = obs.stage(tmp_path / "out", value, approval, ROOT)
    assert json.loads(files["manifest.json"])["rights"] == approval
    for name, digest in hashes.items():
        assert hashlib.sha256(files[name]).hexdigest() == digest
    # The approved SVG and CSV are the exact candidate bytes.
    candidate = obs.candidate(tmp_path / "candidate", value, ROOT)
    assert [files[n] for n in (obs.SVG, obs.CSV)] == [
        candidate[n] for n in (obs.SVG, obs.CSV)
    ]


def test_cli_refuses_unaccepted_or_unapproved_runs(tmp_path: Path) -> None:
    path = tmp_path / "connections.json"
    path.write_bytes(RAW)
    with pytest.raises(PermissionError, match="HOLD"):
        obs.main(["--connections", str(path)])
    with pytest.raises(SystemExit):
        obs.main(["--connections", str(path), "--export", str(tmp_path / "x")])
    with pytest.raises(SystemExit):
        obs.main(["--proposal", str(path)])


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def test_historical_methods_payloads_and_releases_are_unchanged() -> None:
    method = fingerprint.canonical(asdict(fingerprint.ALGORITHM))
    pinned = "e8ab25907a582e828853d3cd2efb4f28470f169658d545ba45eee21fb9982c93"
    assert hashlib.sha256(method).hexdigest() == pinned
    assert f'fingerprint_method_sha256 = "{pinned}"' in (
        ROOT / "docs/sources.toml"
    ).read_text(encoding="utf-8")
    approval = json.loads(
        (ROOT / "releases/v0.5.0-connections-approval.json").read_bytes()
    )
    published = approval["payload_sha256"]
    assert (
        hashlib.sha256(xref.CLEARED_NOTICE.encode()).hexdigest()
        == (published["NOTICE.txt"])
    )
    accepted = obs.ACCEPTED[published["connections.json"]]
    assert (
        accepted.dataset,
        accepted.revision,
        accepted.content_sha256,
        accepted.decision,
    ) == (
        approval["dataset"],
        approval["revision"],
        approval["content_sha256"],
        approval["decision"],
    )
    paths = git("ls-tree", "-r", "--name-only", BASE, "--", "releases").split()
    paths += [b"src/sacra73/fingerprint.py"]
    assert not git("diff", "--name-only", BASE, "--", *(p.decode() for p in paths))

    # 001-005 stay byte-identical. Later additive work may change only the
    # pinned image, bootstrap grants and a new changeset after 005.
    changed_db = git("diff", "--name-only", BASE, "--", "db").decode().split()
    assert set(changed_db) <= {"db/schema.sql", "db/services.yml", "db/bootstrap.sh"}
    historical = git("show", f"{BASE}:db/schema.sql")
    before_005 = "443b192dedee1e49a58612e2f323dec434d613ba"
    assert historical == git("show", f"{before_005}:db/schema.sql")
    schema = (ROOT / "db/schema.sql").read_bytes()
    assert schema.startswith(historical)
    released = git("show", "b1e8acd952e7c3c67281037ad0d5a43bef3eef53:db/schema.sql")
    assert released.startswith(historical)
    assert schema.startswith(released)
    suffix_005 = released[len(historical) :]
    marker = b"\n--changeset sacra73:005-atlas-assertions splitStatements:false\n"
    assert suffix_005.startswith(marker) and suffix_005.count(b"--changeset") == 1
    assert hashlib.sha256(suffix_005).hexdigest() == (
        "d1e85018263afc5c9c16286fc8f87bb620a513760f57eea4329f3f92a423e9b0"
    )
    marker_006 = b"\n--changeset sacra73:006-native-geometry splitStatements:false\n"
    marker_007 = (
        b"\n--changeset sacra73:007-torres-native-storage splitStatements:false\n"
    )
    marker_008 = b"\n--changeset sacra73:008-atlas-layers splitStatements:false\n"
    after_005 = schema[len(released) :]
    assert after_005.startswith(marker_006)
    start_007 = after_005.find(marker_007)
    start_008 = after_005.find(marker_008)
    assert start_007 > 0 and start_008 > start_007
    suffix_006 = after_005[:start_007]
    suffix_007 = after_005[start_007:start_008]
    suffix_008 = after_005[start_008:]
    assert suffix_006.count(b"--changeset") == 1
    assert hashlib.sha256(suffix_006).hexdigest() == (
        "11fcd08e57c1e7d00c19416b6e93f47a052fd9eb16f8d4adc3dcc54376bf6b12"
    )
    assert suffix_007.startswith(marker_007)
    assert suffix_007.count(b"--changeset") == 1
    assert hashlib.sha256(suffix_007).hexdigest() == (
        "222423d0e0567f4d4b196b9efcbba1ee0c8362fb269f4c6156446fc85c573763"
    )
    assert suffix_008.startswith(marker_008)
    assert suffix_008.count(b"--changeset") == 1

    # The connections model only registers further source books.
    changed = [
        line
        for line in git("diff", "-U0", BASE, "--", "src/sacra73/connections.py")
        .decode()
        .splitlines()
        if line[:1] in "+-" and not line.startswith(("+++", "---"))
    ]
    assert all(
        "SOURCE_BOOKS" in line
        or line[1:].strip() in ("{", "}")
        or "s73.xref." in line
        or line[1:].startswith("#")
        for line in changed
    )
    assert xref.SOURCE_BOOKS["s73.xref.mat"] == "MAT"
    assert xref.SOURCE_BOOKS["s73.xref.jhn"] == "JHN"


def test_release_keeps_dataset_pointers_and_binds_the_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.5.0.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.5.1.json").read_bytes())
    assert current["software_version"] == "0.5.1"
    assert current["database_schema_version"] == previous["database_schema_version"]
    assert current["datasets"][:-1] == previous["datasets"]
    assert current["connections_bundle"] == previous["connections_bundle"]
    bundle = current["relational_observatory"]
    assert bundle["status"] == "approved-scoped"
    assert bundle["method"] == obs.METHOD.id
    assert bundle["method_version"] == obs.METHOD.version
    assert bundle["display_version"] == obs.DISPLAY_VERSION
    assert bundle["connections_sha256"] in obs.ACCEPTED
    added = current["datasets"][-1]
    assert added["dataset_id"] == "s73-relational-observatory"
    assert added["manifest_sha256"] == bundle["manifest_sha256"]
    approval = (ROOT / "releases" / bundle["approval"]).read_bytes()
    assert hashlib.sha256(approval).hexdigest() == bundle["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == bundle["decision"]
    assert decision["method_sha256"] == hashlib.sha256(obs.method_bytes()).hexdigest()
    assert decision["connections_sha256"] == bundle["connections_sha256"]


MARK = xref.Proposal(
    "s73.xref.mrk",
    1,
    None,
    "Fixture",
    "Fixture proposer",
    "Fixture model",
    "Fixture methodology",
    "partial",
    (
        mapped("MRK.1.1", "ISA.7.1", "high"),
        unresolved("MRK.1.2", "secretclaimgamma", None),
    ),
)
MARK_RAW = xref.payload(xref.validate(MARK, BOOKS))["connections.json"]
MARK_SHA = hashlib.sha256(MARK_RAW).hexdigest()
REGISTRY = {
    MARK_SHA: {
        "dataset": "s73.xref.mrk",
        "revision": 1,
        "content_sha256": MARK.digest(),
        "coverage": "partial",
        "decision": "S73-TEST-MARK",
    }
}


@pytest.fixture(autouse=True)
def synthetic_registry_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin only Matthew, so the synthetic Mark fixture stands in for revision 1."""
    pinned = {k: v for k, v in obs.ACCEPTED.items() if v.dataset == "s73.xref.mat"}
    monkeypatch.setattr(obs, "ACCEPTED", pinned)


def both() -> obs.View:
    registry = obs.load_registry(json.dumps(REGISTRY).encode())
    mark = obs.read_published(MARK_RAW, registry | ACCEPTED)
    # Inputs are put in source-book canon order whatever order they come in.
    return obs.multi([mark, data()])


def test_multi_dataset_display_v2_keeps_sections_digests_and_unresolved() -> None:
    view = both()
    assert [x.source_book for x in view.inputs] == ["MAT", "MRK"]
    files = obs.payload(view)
    assert files == obs.payload(both())
    # Display v1 of the Matthew input is unchanged by the second dataset.
    assert obs.payload(data()) == obs.payload(obs.as_view(data()))
    table = [row.split(",") for row in files[obs.CSV].decode().splitlines()]
    rows = [dict(zip(table[0], row, strict=True)) for row in table[1:]]
    assert {row["display_version"] for row in rows} == {"2"}
    assert {row["method"] + row["method_version"] for row in rows} == {
        "s73.obs.relational1"
    }
    assert [(r["source_book"], r["row"], r["target_book"]) for r in rows] == [
        ("MAT", "target-book", "ISA"),
        ("MAT", "target-book", "JER"),
        ("MAT", "unresolved-canon", ""),
        ("MAT", "source-total", ""),
        ("MRK", "target-book", "ISA"),
        ("MRK", "unresolved-canon", ""),
        ("MRK", "source-total", ""),
        ("", "total", ""),
    ]
    decisions = {(r["dataset"], r["decision"], r["content_sha256"]) for r in rows}
    assert decisions == {
        ("s73.xref.mat", "S73-TEST-INPUT", PROPOSAL.digest()),
        ("s73.xref.mrk", "S73-TEST-MARK", MARK.digest()),
        ("", "", ""),
    }
    assert rows[-1]["links"] == "7"
    assert rows[-1]["resolution_unresolved"] == "3"
    assert rows[3]["links"] == "5" and rows[6]["links"] == "2"
    svg = files[obs.SVG]
    root = ET.fromstring(svg)
    assert root.get("data-display-version") == "2"
    assert root.get("data-method-version") == "1"
    text = svg.decode()
    for phrase in (
        "2 of 73 canon books as source (MAT, MRK)",
        "Source MAT · dataset s73.xref.mat revision 1 · coverage partial"
        " · decision S73-TEST-INPUT",
        "decision S73-TEST-MARK",
        f"connections sha256 {MARK_SHA}",
        "MRK → ISA",
        "MRK → unresolved",
        "MRK total: 2 links · 1 mapped · 1 unresolved",
        "Total: 7 links · 4 mapped · 3 unresolved",
        "A book without a section has no accepted dataset yet",
        "display v2",
    ):
        assert phrase in text, phrase
    cells = [
        rect
        for rect in root.iter(f"{SVG_NS}rect")
        if rect.find(f"{SVG_NS}title") is not None
    ]
    assert len(cells) == 7
    assert len([r for r in cells if r.get("stroke-dasharray") is not None]) == 3
    notice = files["NOTICE.txt"].decode()
    assert "s73.xref.mat revision 1 (partial coverage), S73-TEST-INPUT." in notice
    assert "s73.xref.mrk revision 1 (partial coverage), S73-TEST-MARK." in notice
    for value in files.values():
        for forbidden in (WORDING, b"Fixture formula", b"Fixture note", b"secretclaim"):
            assert forbidden not in value


def test_registry_is_explicit_and_cannot_override_pinned_revisions() -> None:
    with pytest.raises(PermissionError, match="HOLD"):
        obs.read_published(MARK_RAW)
    pinned = next(iter(obs.ACCEPTED))
    entry = REGISTRY[MARK_SHA]
    bads: list[object] = [
        {},
        [],
        {"not-a-sha": entry},
        {MARK_SHA: entry | {"extra": 1}},
        {MARK_SHA: entry | {"dataset": "s73.xref.gen"}},
        {MARK_SHA: entry | {"revision": 0}},
        {MARK_SHA: entry | {"revision": True}},
        {MARK_SHA: entry | {"content_sha256": "x"}},
        {MARK_SHA: entry | {"coverage": "exhaustive"}},
        {MARK_SHA: entry | {"decision": " "}},
    ]
    for bad in bads:
        with pytest.raises(ValueError):
            obs.load_registry(json.dumps(bad).encode())
    for conflict in (
        {pinned: entry},
        {MARK_SHA: entry | {"dataset": "s73.xref.mat"}},
    ):
        with pytest.raises(PermissionError, match="HOLD"):
            obs.load_registry(json.dumps(conflict).encode())
    with pytest.raises(ValueError, match="duplicate fields"):
        doubled = json.dumps(REGISTRY)[:-1] + ", " + json.dumps(REGISTRY)[1:]
        obs.load_registry(doubled.encode())
    # Re-stating a pinned entry exactly is harmless.
    meta = obs.ACCEPTED[pinned]
    same = {pinned: asdict(meta)}
    assert obs.load_registry(json.dumps(same).encode()) == obs.ACCEPTED


def test_views_fail_closed() -> None:
    view = both()
    mat, mark = view.inputs
    with pytest.raises(ValueError, match="exactly one"):
        obs.View((mat, mark), obs.DISPLAY_VERSION)
    with pytest.raises(ValueError, match="display"):
        obs.View((mat,), 3)
    with pytest.raises(ValueError, match="no input"):
        obs.multi([])
    with pytest.raises(ValueError, match="one accepted revision"):
        obs.multi([mat, mat])
    with pytest.raises(ValueError, match="canon order"):
        obs.View((mark, mat), obs.MULTI_DISPLAY_VERSION)
    # A single dataset can also use display v2, with its own hashes.
    single = obs.multi([mat])
    assert obs.payload(single)[obs.SVG] != obs.payload(mat)[obs.SVG]


def test_multi_dataset_candidate_and_stage_bind_every_input(tmp_path: Path) -> None:
    view = both()
    first = obs.candidate(tmp_path / "one", view, ROOT)
    assert first == obs.candidate(tmp_path / "two", view, ROOT)
    manifest = json.loads(first["manifest.json"])
    assert manifest["display_version"] == 2
    assert manifest["source_coverage"] == {
        "source_books": ["MAT", "MRK"],
        "canon_books": 73,
    }
    assert [x["decision"] for x in manifest["inputs"]] == [
        "S73-TEST-INPUT",
        "S73-TEST-MARK",
    ]
    assert manifest["totals"]["links"] == 7
    assert manifest["totals"]["target_groups"] == 5
    rights = manifest["rights"]
    assert rights["status"] == "pending" and rights["public_export"] == "denied"
    proposed = rights["proposed_scope"]
    assert proposed["display_version"] == 2
    assert [x["connections_sha256"] for x in proposed["inputs"]] == [
        next(iter(ACCEPTED)),
        MARK_SHA,
    ]
    assert b"PRIVATE PENDING CANDIDATE" in first["NOTICE.txt"]
    scope = obs.export_scope(view)
    approval = dict(scope, approved_by="Director", decision="S73-TEST")
    inputs = cast(list[dict[str, object]], scope["inputs"])
    for bad in (
        dict(approval, display_version=1),
        dict(approval, inputs=inputs[:1]),
        dict(approval, inputs=[inputs[0], dict(inputs[1], decision="other")]),
        dict(approval, method_sha256="0" * 64),
    ):
        with pytest.raises(PermissionError, match="HOLD"):
            obs.stage(tmp_path / "out", view, bad, ROOT)
    # An approval of one dataset's v2 output does not cover two datasets.
    single = obs.export_scope(obs.multi([view.inputs[0]]))
    with pytest.raises(PermissionError, match="HOLD"):
        obs.stage(
            tmp_path / "out", view, dict(single, approved_by="D", decision="X"), ROOT
        )
    assert not (tmp_path / "out").exists()
    files = obs.stage(tmp_path / "out", view, approval, ROOT)
    assert [files[n] for n in (obs.SVG, obs.CSV)] == [
        first[n] for n in (obs.SVG, obs.CSV)
    ]


LUKE = xref.Proposal(
    "s73.xref.luk",
    1,
    None,
    "Fixture",
    "Fixture proposer",
    "Fixture model",
    "Fixture methodology",
    "partial",
    (
        mapped("LUK.1.1", "ISA.7.1", "high"),
        unresolved("LUK.1.2", "secretclaimdelta", None),
    ),
)
JOHN = xref.Proposal(
    "s73.xref.jhn",
    1,
    None,
    "Fixture",
    "Fixture proposer",
    "Fixture model",
    "Fixture methodology",
    "partial",
    (
        mapped("JHN.1.1", "ISA.7.1", "high"),
        mapped("JHN.1.2", "JER.1.1", "medium", "explicit-reference"),
    ),
)
LUKE_RAW = xref.payload(xref.validate(LUKE, BOOKS))["connections.json"]
JOHN_RAW = xref.payload(xref.validate(JOHN, BOOKS))["connections.json"]
LUKE_SHA = hashlib.sha256(LUKE_RAW).hexdigest()
JOHN_SHA = hashlib.sha256(JOHN_RAW).hexdigest()
FOUR_REGISTRY = {
    **REGISTRY,
    LUKE_SHA: {
        "dataset": "s73.xref.luk",
        "revision": 1,
        "content_sha256": LUKE.digest(),
        "coverage": "partial",
        "decision": "S73-TEST-LUKE",
    },
    JOHN_SHA: {
        "dataset": "s73.xref.jhn",
        "revision": 1,
        "content_sha256": JOHN.digest(),
        "coverage": "partial",
        "decision": "S73-TEST-JOHN",
    },
}


def four() -> obs.View:
    registry = obs.load_registry(json.dumps(FOUR_REGISTRY).encode())
    return obs.multi(
        [
            data(),
            obs.read_published(MARK_RAW, registry | ACCEPTED),
            obs.read_published(LUKE_RAW, registry | ACCEPTED),
            obs.read_published(JOHN_RAW, registry | ACCEPTED),
        ]
    )


def test_v065_accepted_registry_pins_luke_and_john() -> None:
    pinned = PRODUCTION_ACCEPTED
    assert len(pinned) == 4
    luk = pinned["4217839b7868dc9a6b90b16515ae2fe4e91a96819af85b8f71fcfa8e27ab1611"]
    jhn = pinned["075d3496a452d503afaf1b2a66ff4fd68f6c0834d9f2e8f70dcd60ebaed2d683"]
    assert (
        luk.dataset == "s73.xref.luk" and luk.decision == "S73-20261219-CONNECTIONS-03"
    )
    assert (
        jhn.dataset == "s73.xref.jhn" and jhn.decision == "S73-20261219-CONNECTIONS-04"
    )
    assert (
        luk.content_sha256
        == "83ec4b5fa3330249b165f59cb206eb12aad7b4786349f18e6b52d5783bea2548"
    )
    assert (
        jhn.content_sha256
        == "27b806ef263a4e024b12677ee4d60384a3fac92c4457ea10bf53c2a50a762331"
    )


def _v065_release_assets() -> Path | None:
    root = Path.home() / ".local/share/sacra73/director-v06/v065-review"
    assets = root / "release-assets"
    if not (assets / "luke-connections.json").is_file():
        return None
    if not (root / "historic-matthew/connections.json").is_file():
        return None
    return assets


@pytest.mark.skipif(_v065_release_assets() is None, reason="Director release-assets")
def test_v065_regenerated_observatory_matches_approved_payload_hashes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(obs, "ACCEPTED", PRODUCTION_ACCEPTED)
    assets = _v065_release_assets()
    assert assets is not None
    review = assets.parent
    mat = obs.read_published(
        (review / "historic-matthew/connections.json").read_bytes()
    )
    mrk = obs.read_published((review / "historic-mark/connections.json").read_bytes())
    luk = obs.read_published((assets / "luke-connections.json").read_bytes())
    jhn = obs.read_published((assets / "john-connections.json").read_bytes())
    release = json.loads((ROOT / "releases/v0.6.5.json").read_bytes())
    four = obs.payload(obs.multi([mat, mrk, luk, jhn]))
    obs_bundle = release["growth_bundles"][-1]
    for name in (obs.SVG, obs.CSV):
        assert (
            hashlib.sha256(four[name]).hexdigest()
            == obs_bundle["assets"][name]["sha256"]
        )
    pair = obs.payload(obs.multi([mat, mrk]))
    old_pair = release["growth_bundles"][1]
    for name in (obs.SVG, obs.CSV):
        assert (
            hashlib.sha256(pair[name]).hexdigest() == old_pair["assets"][name]["sha256"]
        )
    v1 = obs.payload(mat)
    historic_v1 = review / "historic-observatory-v1/relational-observatory.svg"
    if historic_v1.is_file():
        assert v1[obs.SVG] == historic_v1.read_bytes()


def test_four_gospel_display_v2_keeps_matthew_v1_and_pair_v2_exact() -> None:
    view = four()
    assert [x.source_book for x in view.inputs] == ["MAT", "MRK", "LUK", "JHN"]
    files = obs.payload(view)
    assert files == obs.payload(four())
    assert obs.payload(data()) == obs.payload(obs.as_view(data()))
    assert obs.payload(both()) == obs.payload(obs.multi([data(), both().inputs[1]]))
    svg = files[obs.SVG].decode()
    assert "4 of 73 canon books as source (MAT, MRK, LUK, JHN)" in svg
    assert "decision S73-TEST-LUKE" in svg and "decision S73-TEST-JOHN" in svg
    assert files[obs.CSV].decode().count("display_version") >= 1
    table = [row.split(",") for row in files[obs.CSV].decode().splitlines()]
    rows = [dict(zip(table[0], row, strict=True)) for row in table[1:]]
    assert rows[-1]["links"] == "11"
    assert {row["display_version"] for row in rows} == {"2"}


def test_cli_projects_several_datasets_only_with_a_trusted_registry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(obs, "ACCEPTED", ACCEPTED)
    mat, mark = tmp_path / "mat.json", tmp_path / "mrk.json"
    mat.write_bytes(RAW)
    mark.write_bytes(MARK_RAW)
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps(REGISTRY))
    args = ["--connections", str(mat), "--connections", str(mark)]
    with pytest.raises(PermissionError, match="HOLD"):
        obs.main(args)
    obs.main([*args, "--accepted", str(registry), "--candidate", str(tmp_path / "c")])
    assert (tmp_path / "c" / obs.SVG).read_bytes() == obs.payload(both(), False)[
        obs.SVG
    ]
    with pytest.raises(ValueError, match="exactly one"):
        obs.main([*args, "--accepted", str(registry), "--display", "1"])
    obs.main(["--connections", str(mat), "--candidate", str(tmp_path / "v1")])
    assert (tmp_path / "v1" / obs.SVG).read_bytes() == obs.payload(data())[obs.SVG]


@pytest.mark.skipif(
    "S73_PUBLISHED_CONNECTIONS" not in os.environ,
    reason="provide the published v0.5.0 connections.json",
)
def test_display_v1_reproduces_the_published_observatory(tmp_path: Path) -> None:
    raw = Path(os.environ["S73_PUBLISHED_CONNECTIONS"]).read_bytes()
    value = obs.read_published(raw)
    approval = json.loads(
        (ROOT / "releases/v0.5.1-observatory-approval.json").read_bytes()
    )
    files = obs.stage(tmp_path / "out", value, approval, ROOT)
    release = json.loads((ROOT / "releases/v0.5.1.json").read_bytes())
    bundle = release["relational_observatory"]
    assert (
        hashlib.sha256(files["manifest.json"]).hexdigest() == bundle["manifest_sha256"]
    )
    assert hashlib.sha256(files["SHA256SUMS"]).hexdigest() == bundle["checksums_sha256"]
    published = os.environ.get("S73_PUBLISHED_OBSERVATORY")
    if published is not None:
        for name, data_ in files.items():
            assert (Path(published) / name).read_bytes() == data_
