# SPDX-License-Identifier: Apache-2.0
import hashlib
import json
import re
import subprocess
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import asdict, replace
from pathlib import Path
from typing import cast

import pytest

from sacra73 import connections as xref
from sacra73 import fingerprint, webc
from sacra73 import relational_observatory as obs

ROOT = Path(__file__).resolve().parents[1]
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
    paths += [
        b"src/sacra73/fingerprint.py",
        b"src/sacra73/connections.py",
        b"db",
    ]
    assert not git("diff", "--name-only", BASE, "--", *(p.decode() for p in paths))


def test_release_keeps_dataset_pointers_and_binds_the_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.5.0.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.5.1.json").read_bytes())
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert current["software_version"] == project["project"]["version"] == "0.5.1"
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
