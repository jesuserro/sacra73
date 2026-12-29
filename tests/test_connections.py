# SPDX-License-Identifier: Apache-2.0
import hashlib
import json
import os
import subprocess
from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

from sacra73 import connections as xref
from sacra73 import relational_observatory as obs
from sacra73 import webc

ROOT = Path(__file__).resolve().parents[1]
BASE = "72347fc801c1624f997de6219db11a643d3edfb5"


def book(native: str, position: int, canon: int, body: bytes) -> webc.Book:
    return webc.parse_book(
        f"{native.lower()}.usfm", b"\\id " + native.encode() + b" x\n" + body,
        native, position, canon,
    )  # fmt: skip


BOOKS = [
    book("ISA", 1, 23, b"\\c 7\n\\p\n\\v 1 A.\n\\v 2 B.\n"),
    book("JER", 2, 24, b"\\c 1\n\\p\n\\v 1 C.\n"),
    book(
        "MAT",
        3,
        47,
        b"\\c 1\n\\p\n\\v 1 D.\n\\v 2 E.\n\\v 3 F.\n\\c 2\n\\p\n\\v 1 G.\n",
    ),
    book("MRK", 4, 48, b"\\c 1\n\\p\n\\v 1 H.\n\\v 2 I.\n"),
]


def evidence(locator: str = "MAT.1.1", uncertainty: str = "") -> dict[str, str]:
    return {
        "formula_locator": locator,
        "formula": "Fixture formula.",
        "correspondence": "Fixture correspondence.",
        "uncertainty": uncertainty,
    }


def mapped(
    start: str = "MAT.1.1",
    end: str = "MAT.1.2",
    target: tuple[str, str] = ("ISA.7.1", "ISA.7.2"),
    **changes: object,
) -> xref.Link:
    link = xref.Link(
        "explicit-quotation",
        xref.Range(start, end),
        xref.Range(*target),
        None,
        "mapped",
        "high",
        evidence(start),
    )
    return replace(link, **changes)  # type: ignore[arg-type]


def unresolved(claim: str, book_id: str | None = None) -> xref.Link:
    return xref.Link(
        "explicit-quotation",
        xref.Range("MAT.1.3", "MAT.1.3"),
        None,
        xref.Unresolved(book_id, claim),
        "unresolved",
        None,
        evidence("MAT.1.3", "No witness verse identified."),
    )


def proposal(*links: xref.Link, **changes: object) -> xref.Proposal:
    value = xref.Proposal(
        "s73.xref.mat",
        1,
        None,
        "Fixture",
        "Fixture proposer",
        "Fixture model",
        "Fixture methodology",
        "partial",
        links or (mapped(),),
    )
    return replace(value, **changes)  # type: ignore[arg-type]


def test_valid_proposal_round_trips_deterministically() -> None:
    value = proposal(mapped(), unresolved("first"))
    raw = json.dumps(value.document(), ensure_ascii=False).encode()
    parsed = xref.Proposal.parse(raw)
    assert parsed == value
    assert parsed.digest() == value.digest()
    tree = xref.validate(parsed, BOOKS)
    assert [unit.locator for unit in tree[0].source] == ["MAT.1.1", "MAT.1.2"]
    assert [unit.locator for unit in tree[0].target] == ["ISA.7.1", "ISA.7.2"]
    assert tree[1].target == ()
    assert xref.metrics(value, tree)["resolution"] == {"mapped": 1, "unresolved": 1}


def test_endpoint_and_link_identity_are_stable_across_revisions() -> None:
    first = mapped()
    later = mapped("MAT.1.1", "MAT.1.1", ("JER.1.1", "JER.1.1"))
    one = proposal(first)
    two = proposal(later, first, revision=2, predecessor_sha256=one.digest())
    ids_one = [item.id for item in xref.validate(one, BOOKS)]
    ids_two = [item.id for item in xref.validate(two, BOOKS)]
    # The unchanged link keeps its ID although its position moved.
    assert ids_one == [first.link_id("s73.xref.mat")] == ids_two[1:]
    assert ids_two[0] == later.link_id("s73.xref.mat") != ids_one[0]
    assert first.source.endpoint() == (
        "s73.range/eng-web-c/2026-12-07/MAT.1.1..MAT.1.2"
    )
    rows_one = xref.records(one, xref.validate(one, BOOKS))
    rows_two = xref.records(two, xref.validate(two, BOOKS))
    assert set(rows_one["native_passage"]) <= set(rows_two["native_passage"])
    # A different relation is a different link.
    other = replace(first, relation="explicit-reference")
    assert other.link_id("s73.xref.mat") != first.link_id("s73.xref.mat")


@pytest.mark.parametrize(
    ("link", "message"),
    [
        (mapped(start="MAT.9.9"), "missing native locator"),
        (mapped(target=("ISA.7.1", "ISA.7.9")), "missing native locator"),
        (mapped(target=("ISA.7.2", "ISA.7.1")), "invalid native range"),
        (mapped(target=("ISA.7.1", "JER.1.1")), "invalid native range"),
        (mapped(start="ISA.7.1", end="ISA.7.1"), "source must lie in MAT"),
        (mapped(target=("MAT.1.1", "MAT.1.2")), "own source"),
        (mapped(confidence=None), "target and confidence"),
        (mapped(relation="allusion"), "unknown relation"),
        (mapped(resolution="maybe"), "unknown resolution"),
        (mapped(confidence="medium"), "need a note"),
        (mapped(evidence=evidence("MAT.1.3")), "outside the source"),
        (mapped(evidence={"formula_locator": "MAT.1.1"}), "evidence"),
        (replace(unresolved("x"), confidence="low"), "explicit claim"),
        (replace(unresolved("x"), unresolved=None), "explicit claim"),
        (unresolved("Not A Slug"), "explicit claim"),
        (unresolved("x", "ZZZ"), "explicit claim"),
        (replace(unresolved("x"), evidence=evidence("MAT.1.3")), "need a note"),
    ],
)
def test_invalid_links_fail_closed(link: xref.Link, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        xref.validate(proposal(link), BOOKS)


def test_distinct_unresolved_targets_are_kept_and_duplicates_rejected() -> None:
    first, second = unresolved("alpha"), unresolved("beta", "JER")
    tree = xref.validate(proposal(first, second), BOOKS)
    assert [item.link.target_key() for item in tree] == [
        "unresolved:canon:alpha",
        "unresolved:JER:beta",
    ]
    assert len({item.id for item in tree}) == 2
    with pytest.raises(ValueError, match="duplicate connection"):
        xref.validate(proposal(first, first), BOOKS)
    with pytest.raises(ValueError, match="duplicate connection"):
        xref.validate(proposal(mapped(), mapped()), BOOKS)


def test_links_follow_source_then_target_order() -> None:
    early = mapped("MAT.1.1", "MAT.1.1", ("ISA.7.1", "ISA.7.1"))
    later = mapped("MAT.1.1", "MAT.1.1", ("JER.1.1", "JER.1.1"))
    xref.validate(proposal(early, later, unresolved("z")), BOOKS)
    with pytest.raises(ValueError, match="source order"):
        xref.validate(proposal(later, early), BOOKS)
    with pytest.raises(ValueError, match="source order"):
        xref.validate(proposal(unresolved("z"), early), BOOKS)


@pytest.mark.parametrize(
    "change",
    [
        {"status": "accepted"},
        {"direction": "target-to-source"},
        {"basis": "external-cross-references"},
        {"witness": ["webc", "eng-web-c", "2026-12-07", "0" * 64]},
        {"versification": ["kjv", "1"]},
    ],
)
def test_parse_rejects_unpinned_or_redirected_documents(
    change: dict[str, object],
) -> None:
    document = proposal().document() | change
    with pytest.raises(ValueError, match="pending proposal"):
        xref.Proposal.parse(json.dumps(document).encode())


def test_parse_rejects_duplicate_fields() -> None:
    raw = json.dumps(proposal().document())[:-1] + ', "coverage": "complete"}'
    with pytest.raises(ValueError, match="duplicate fields"):
        xref.Proposal.parse(raw.encode())


@pytest.mark.parametrize(
    "change",
    [
        {"revision": 0},
        {"revision": 2},
        {"predecessor_sha256": "0" * 64},
        {"proposer": " "},
        {"coverage": "exhaustive"},
        {"dataset": "s73.xref.gen"},
        {"links": ()},
    ],
)
def test_proposal_metadata_fails_closed(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        xref.validate(proposal(**change), BOOKS)


def test_review_must_be_independent_and_exact() -> None:
    value = proposal()
    ok = xref.Review("accepted", value.digest(), "Independent", "2026-12-18")
    assert str(ok.accepted_date(value)) == "2026-12-18"
    for review in (
        replace(ok, status="pending"),
        replace(ok, content_sha256="0" * 64),
        replace(ok, reviewer="fixture proposer"),
        replace(ok, reviewer="Fixture Model"),
        replace(ok, reviewer=" "),
    ):
        with pytest.raises(PermissionError):
            review.accepted_date(value)


def test_private_candidate_is_deterministic_and_denies_export(
    tmp_path: Path,
) -> None:
    value = proposal(mapped(), unresolved("alpha"))
    first = xref.candidate(tmp_path / "one", value, BOOKS, ROOT)
    second = xref.candidate(tmp_path / "two", value, BOOKS, ROOT)
    assert first == second
    assert sorted(path.name for path in (tmp_path / "one").iterdir()) == sorted(first)
    assert (tmp_path / "one").stat().st_mode & 0o777 == 0o700
    manifest = json.loads(first["manifest.json"])
    assert manifest["rights"]["status"] == "pending"
    assert manifest["rights"]["public_export"] == "denied"
    assert manifest["content_sha256"] == value.digest()
    assert first["NOTICE.txt"] == xref.CANDIDATE_NOTICE.encode()
    assert b"PENDING" in first["NOTICE.txt"]
    assert b"CC-BY" not in first["NOTICE.txt"]
    proposed = manifest["rights"]["proposed_scope"]
    assert proposed["status"] == "proposed" and proposed["review"] is None
    assert (
        proposed["payload_sha256"]["NOTICE.txt"]
        == hashlib.sha256(xref.CLEARED_NOTICE.encode()).hexdigest()
    )
    for name, digest in manifest["sha256"].items():
        assert hashlib.sha256(first[name]).hexdigest() == digest
    rows = first["connections.csv"].decode().splitlines()
    assert len(rows) == 3
    assert ",unresolved:canon:alpha," in rows[2]
    with pytest.raises(FileExistsError):
        xref.candidate(tmp_path / "one", value, BOOKS, ROOT)
    with pytest.raises(PermissionError, match="outside the repository"):
        xref.candidate(ROOT / "dist" / "candidate", value, BOOKS, ROOT)


def test_public_stage_requires_review_and_exact_rights_approval(
    tmp_path: Path,
) -> None:
    value = proposal()
    tree = xref.validate(value, BOOKS)
    review = xref.Review("accepted", value.digest(), "Independent", "2026-12-18")
    scope = xref.export_scope(value, tree, review)
    approval = dict(scope, approved_by="Director", decision="S73-TEST")
    hashes = cast(dict[str, str], scope["payload_sha256"])
    assert list(hashes) == ["connections.json", "connections.csv", "NOTICE.txt"]
    mutated = xref.payload(tree, xref.CLEARED_NOTICE + "extra\n")
    for bad in (
        {},
        dict(approval, formats=["json", "csv", "sql"]),
        dict(approval, content_sha256="0" * 64),
        dict(approval, approved_by=" "),
        dict(approval, review=None),
        dict(approval, payload_sha256=dict(hashes, **{"NOTICE.txt": "0" * 64})),
        dict(
            approval,
            payload_sha256={
                k: hashlib.sha256(v).hexdigest() for k, v in mutated.items()
            },
        ),
    ):
        with pytest.raises(PermissionError, match="HOLD"):
            xref.stage(tmp_path / "out", value, BOOKS, review, bad, ROOT)
    # Another reviewer or date than the one the decision names is refused.
    for other in (
        replace(review, reviewer="Another independent reviewer"),
        replace(review, reviewed_on="2026-12-19"),
    ):
        with pytest.raises(PermissionError, match="HOLD"):
            xref.stage(tmp_path / "out", value, BOOKS, other, approval, ROOT)
    with pytest.raises(PermissionError):
        xref.stage(
            tmp_path / "out",
            value,
            BOOKS,
            replace(review, reviewer="Fixture proposer"),
            approval,
            ROOT,
        )
    # A changed proposal no longer matches the approved payload.
    changed = proposal(replace(mapped(), evidence=dict(evidence(), formula="Other.")))
    changed_review = replace(review, content_sha256=changed.digest())
    with pytest.raises(PermissionError, match="HOLD"):
        xref.stage(tmp_path / "out", changed, BOOKS, changed_review, approval, ROOT)
    assert not (tmp_path / "out").exists()
    files = xref.stage(tmp_path / "out", value, BOOKS, review, approval, ROOT)
    assert json.loads(files["manifest.json"])["rights"] == approval
    assert files["NOTICE.txt"] == xref.CLEARED_NOTICE.encode()
    for name, digest in hashes.items():
        assert hashlib.sha256(files[name]).hexdigest() == digest


def test_schema_changes_are_additive() -> None:
    base = subprocess.check_output(
        ["git", "show", f"{BASE}:db/schema.sql"], cwd=ROOT
    ).decode()
    current = (ROOT / "db/schema.sql").read_text(encoding="utf-8")
    assert current.startswith(base)
    assert (
        current[len(base) :].lstrip().startswith("--changeset sacra73:004-connections")
    )


def test_release_preserves_historical_dataset_pointers() -> None:
    previous = json.loads((ROOT / "releases/v0.4.8.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.5.0.json").read_bytes())
    assert current["software_version"] == "0.5.0"
    assert current["database_schema_version"] == 4
    assert current["datasets"][:-1] == previous["datasets"]
    added = current["datasets"][-1]
    bundle = current["connections_bundle"]
    assert added["dataset_id"] == "s73-biblical-connections"
    assert added["manifest_sha256"] == bundle["manifest_sha256"]
    approval = (ROOT / "releases" / bundle["approval"]).read_bytes()
    assert hashlib.sha256(approval).hexdigest() == bundle["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == bundle["decision"]
    assert decision["content_sha256"] == bundle["content_sha256"]
    assert decision["review"]["content_sha256"] == bundle["content_sha256"]


def test_mark_dataset_is_registered_with_the_same_gates() -> None:
    assert xref.SOURCE_BOOKS == {
        "s73.xref.mat": "MAT",
        "s73.xref.mrk": "MRK",
        "s73.xref.luk": "LUK",
        "s73.xref.jhn": "JHN",
        "s73.xref.act": "ACT",
    }
    link = mapped("MRK.1.1", "MRK.1.2", ("ISA.7.1", "ISA.7.1"))
    mark = proposal(link, unresolved("alpha"), dataset="s73.xref.mrk")
    with pytest.raises(ValueError, match="source must lie in MRK"):
        xref.validate(mark, BOOKS)
    claim = replace(
        unresolved("alpha"),
        source=xref.Range("MRK.1.2", "MRK.1.2"),
        evidence=evidence("MRK.1.2", "No witness verse identified."),
    )
    mark = proposal(link, claim, dataset="s73.xref.mrk")
    tree = xref.validate(mark, BOOKS)
    assert [item.id.rsplit(".", 1)[0] for item in tree] == ["s73.xref.mrk"] * 2
    # The same ranges in another dataset are another link with the same endpoints.
    assert tree[0].id != link.link_id("s73.xref.mat")
    assert xref.metrics(mark, tree)["dataset"] == "s73.xref.mrk"
    raw = json.dumps(mark.document()).encode()
    assert xref.Proposal.parse(raw) == mark
    with pytest.raises(ValueError, match="source must lie in MAT"):
        xref.validate(proposal(link), BOOKS)


def test_acts_registration_and_source_gate() -> None:
    books = [*BOOKS, book("ACT", 5, 51, b"\\c 2\n\\p\n\\v 25 J.\n\\v 26 K.\n")]
    link = mapped("ACT.2.25", "ACT.2.26")
    acts = proposal(link, dataset="s73.xref.act")
    tree = xref.validate(acts, books)
    assert tree[0].id == link.link_id(acts.dataset)
    assert [unit.locator for unit in tree[0].source] == ["ACT.2.25", "ACT.2.26"]
    with pytest.raises(ValueError, match="source must lie in ACT"):
        xref.validate(replace(acts, links=(mapped(),)), books)
    with pytest.raises(ValueError, match="outside the source"):
        wrong = replace(link, evidence=evidence("ACT.2.27"))
        xref.validate(replace(acts, links=(wrong,)), books)


@pytest.mark.skipif(
    "S73_CONNECTIONS_PROPOSAL" not in os.environ,
    reason="provide the private Matthew proposal, review and pinned archive",
)
def test_matthew_revision_1_still_stages_the_published_bundle(tmp_path: Path) -> None:
    proposal_ = xref.Proposal.read(Path(os.environ["S73_CONNECTIONS_PROPOSAL"]))
    review = xref.Review(
        **json.loads(Path(os.environ["S73_CONNECTIONS_REVIEW"]).read_bytes())
    )
    books, _ = webc.parse(Path(os.environ["S73_REFERENCE_USFM"]))
    approval = json.loads(
        (ROOT / "releases/v0.5.0-connections-approval.json").read_bytes()
    )
    assert proposal_.digest() == approval["content_sha256"]
    files = xref.stage(tmp_path / "out", proposal_, books, review, approval, ROOT)
    bundle = json.loads((ROOT / "releases/v0.5.0.json").read_bytes())[
        "connections_bundle"
    ]
    digest = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    assert digest["manifest.json"] == bundle["manifest_sha256"]
    assert digest["SHA256SUMS"] == bundle["checksums_sha256"]


def test_v053_release_keeps_v052_pointers_and_binds_approvals() -> None:
    previous = json.loads((ROOT / "releases/v0.5.2.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.5.3.json").read_bytes())
    assert current["software_version"] == "0.5.3"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in (
        "connections_bundle",
        "relational_observatory",
        "structure_bundle",
    ):
        assert current[key] == previous[key], key
    assert current["datasets"][:-2] == previous["datasets"]
    bundles = current["growth_bundles"]
    assert [item["kind"] for item in bundles] == [
        "connections",
        "relational-observatory",
    ]
    names: set[str] = set()
    for item, added in zip(bundles, current["datasets"][-2:], strict=True):
        assert item["status"] == "approved-scoped"
        approval = (ROOT / "releases" / item["approval"]).read_bytes()
        assert hashlib.sha256(approval).hexdigest() == item["approval_sha256"]
        decision = json.loads(approval)
        assert decision["decision"] == item["decision"]
        assets = item["assets"]
        manifest = [a for a in assets.values() if a["bundle_name"] == "manifest.json"]
        assert [a["sha256"] for a in manifest] == [added["manifest_sha256"]]
        payload = {a["bundle_name"]: a["sha256"] for a in assets.values()}
        for name, sha in decision["payload_sha256"].items():
            assert payload[name] == sha
        assert not names & set(assets)
        names |= set(assets)
    assert bundles[0]["dataset"] == "s73.xref.mrk"
    assert bundles[0]["content_sha256"] in {
        meta.content_sha256 for meta in obs.ACCEPTED.values()
    }
    assert bundles[1]["display_version"] == 2


def test_v065_release_keeps_v064_pointers_and_binds_approvals() -> None:
    previous = json.loads((ROOT / "releases/v0.6.4.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.5.json").read_bytes())
    assert current["software_version"] == "0.6.5"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "structure_bundle"):
        assert current[key] == previous[key], key
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    bundles = current["growth_bundles"]
    assert len(bundles) == len(previous["growth_bundles"]) + 3
    assert bundles[:2] == previous["growth_bundles"]
    assert [item["kind"] for item in bundles[2:]] == [
        "connections",
        "connections",
        "relational-observatory",
    ]
    names: set[str] = set()
    for item, added in zip(bundles[2:], current["datasets"][-3:], strict=True):
        assert item["status"] == "approved-scoped"
        approval = (ROOT / "releases" / item["approval"]).read_bytes()
        assert hashlib.sha256(approval).hexdigest() == item["approval_sha256"]
        decision = json.loads(approval)
        assert decision["decision"] == item["decision"]
        assets = item["assets"]
        manifest = [a for a in assets.values() if a["bundle_name"] == "manifest.json"]
        assert [a["sha256"] for a in manifest] == [added["manifest_sha256"]]
        payload = {a["bundle_name"]: a["sha256"] for a in assets.values()}
        for name, sha in decision["payload_sha256"].items():
            assert payload[name] == sha
        assert not names & set(assets)
        names |= set(assets)
    assert bundles[2]["dataset"] == "s73.xref.luk"
    assert bundles[3]["dataset"] == "s73.xref.jhn"
    assert bundles[2]["content_sha256"] in {
        meta.content_sha256 for meta in obs.ACCEPTED.values()
    }
    assert bundles[4]["display_version"] == 2
    assert len(bundles[4]["inputs"]) == 4


def test_v066_release_keeps_v065_pointers_and_binds_audit_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.5.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.6.json").read_bytes())
    assert current["software_version"] == "0.6.6"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in (
        "connections_bundle",
        "relational_observatory",
        "structure_bundle",
        "growth_bundles",
    ):
        assert current[key] == previous[key], key
    assert current["datasets"] == previous["datasets"]
    assert "pending_candidates" not in current
    audit = current["consolidation_audit"]
    assert audit["status"] == "approved-scoped"
    assert audit["decision"] == "S73-20261219-AUDIT-01"
    assert audit["material_defects"] == 0
    assert audit["reference_outlines"] == 33
    assert audit["native_units"] == 26022
    assert audit["leaves"] == 1861
    assert audit["gospel_connections_coverage"] == "partial"
    assert audit["relational_observatory_coverage"] == "partial"
    assert audit["factual_license"] == "CC0-1.0"
    prior_structure = previous["structure_bundle"]
    structure_manifest = prior_structure["manifest_sha256"]
    assert obs.SHA256.fullmatch(structure_manifest)
    assert audit["structure_manifest_sha256"] == structure_manifest
    assert audit["witness_sha256"] == prior_structure["witness_sha256"]
    assert (
        audit["fingerprint_method_sha256"]
        == prior_structure["fingerprint_method_sha256"]
    )
    assert audit["relational_observatory_links"] == 102
    assert audit["relational_observatory_mapped"] == 87
    assert audit["relational_observatory_unresolved"] == 15
    approval = (ROOT / "releases" / audit["approval"]).read_bytes()
    assert hashlib.sha256(approval).hexdigest() == audit["approval_sha256"]
    assert obs.SHA256.fullmatch(audit["approval_sha256"])
    record = json.loads(approval)
    assert record["decision"] == audit["decision"]
    assert record["status"] == "approved-scoped"
    scope = record["scope"]
    assert scope["structure_manifest_sha256"] == structure_manifest
    assert obs.SHA256.fullmatch(scope["witness_sha256"])
    assert obs.SHA256.fullmatch(scope["fingerprint_method_sha256"])
    assert obs.SHA256.fullmatch(record["private_record_sha256"])
    assert record["private_record_sha256"] == audit["private_summary_sha256"]
    factual = record["factual_summary"]
    assert factual["native_units"] == 26022
    assert factual["leaves"] == 1861
    assert factual["reference_outlines_audited"] == 33
    obs_four = record["acceptance_evidence"]["relational_observatory_v2_four_gospels"]
    obs_bundle = previous["growth_bundles"][-1]
    for name, key in (("svg_sha256", obs.SVG), ("csv_sha256", obs.CSV)):
        assert obs_four[name] == obs_bundle["assets"][key]["sha256"]
        assert obs.SHA256.fullmatch(obs_four[name])
    assert record["acceptance_evidence"]["gospel_connections_coverage"] == "partial"
    assert "No independent human scholarly certification." in record["limitations"]
