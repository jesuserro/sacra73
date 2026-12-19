# SPDX-License-Identifier: Apache-2.0
import json
import re
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import pytest

from sacra73 import alternative_outline as alt
from sacra73 import editorial_bundle as editorial
from sacra73 import expansion_bundle as expansion
from sacra73 import fingerprint as fp
from sacra73 import growth_bundle as growth
from sacra73 import growth_iii_bundle as growth_iii
from sacra73 import growth_iv_bundle as growth_iv
from sacra73 import growth_v_bundle as growth_v
from sacra73 import reference_outline as ref
from sacra73 import structure_bundle as bundle
from sacra73 import webc

PARSE_ARCHIVE = webc.parse
ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Inputs:
    archive: Path
    references: list[Path]
    alternatives: list[Path]
    reviews: Path
    approval: Path

    def stage(self, out: Path) -> None:
        bundle.stage(
            out,
            self.archive,
            self.references,
            self.alternatives,
            self.reviews,
            self.approval,
        )


@pytest.fixture
def inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Inputs:
    books = [
        webc.parse_book(
            "private-path.usfm",
            f"\\id {code} fixture\n\\c 1\n\\v 1 PRIVATE WORDING\n".encode(),
            code,
            1,
            1,
        )
        for code in ref.SUPPORTED_REFERENCES.values()
    ]
    proposals: list[ref.Proposal] = []
    references: list[Path] = []
    alternatives: list[Path] = []
    approved: dict[str, str] = {}
    for outline in bundle.OUTLINES:
        provenance = (
            1,
            None,
            "PRIVATE REASON",
            "Codex",
            "Fixture model",
            "PRIVATE METHOD",
        )
        locator = f"{outline.split('.')[2].upper()}.1.1"
        if outline in ref.PILOTS:
            part = outline + ".001"
            proposal = ref.Proposal(
                *provenance,
                outline=outline,
                sections=(
                    ref.Section(outline, None, "Libro", "Book"),
                    ref.Section(part, outline, "Parte", "Part"),
                    ref.Section(
                        outline + ".002", part, "Inicio", "Opening", locator, locator
                    ),
                ),
            )
            selected = references
        else:
            proposal = alt.Proposal(
                *provenance,
                outline=outline,
                kind="thematic",
                overlap=False,
                sections=(
                    alt.Section(
                        outline,
                        None,
                        "Tema",
                        "Theme",
                        ranges=((locator, locator),),
                        boundary_note="PRIVATE NOTE",
                    ),
                ),
            )
            selected = alternatives
        proposals.append(proposal)
        approved[outline] = proposal.digest()
        document = dict(asdict(proposal), status="pending", witness=ref.WITNESS)
        if isinstance(proposal, alt.Proposal):
            document["sections"] = [
                {
                    key: value
                    for key, value in asdict(section).items()
                    if key not in {"start", "end"}
                }
                for section in proposal.sections
            ]
        path = tmp_path / f"{outline}.json"
        path.write_bytes(ref.json_bytes(document))
        selected.append(path)

    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", digest, bundle.REVIEWER, "2026-12-12")
                )
                for key, digest in approved.items()
            }
        )
    )
    approval = tmp_path / "approval.json"
    approval.write_bytes(
        ref.json_bytes(
            dict(
                ref.export_scope(),
                revisions=[
                    dict(outline=key, revision=1, content_sha256=approved[key])
                    for key in ref.PILOTS
                ],
                approved_by=bundle.AUTHORITY,
                decision=bundle.DECISION,
            )
        )
    )
    monkeypatch.setattr(bundle, "approved_digests", lambda: approved)
    # Pin synthetic evidence while leaving staging and projection code in use.
    proof = tmp_path / "synthetic-proof"
    fingerprints = [
        fp.record(proof, proposal, ref.witness_book(proposal, books))
        for proposal in proposals
    ]
    monkeypatch.setattr(bundle, "SVG_SHA256", webc.digest(fp.render(fingerprints)))
    monkeypatch.setattr(
        bundle,
        "FINGERPRINT_JSON_SHA256",
        {path.name: webc.digest(path.read_bytes()) for path in proof.iterdir()},
    )
    archive = tmp_path / "archive.zip"
    archive.write_bytes(b"wrong archive")

    def parse_fixture(
        _: Path,
    ) -> tuple[list[webc.Book], dict[str, dict[str, int | str]]]:
        return books, {}

    monkeypatch.setattr(bundle.webc, "parse", parse_fixture)
    return Inputs(archive, references, alternatives, reviews, approval)


@pytest.mark.parametrize(
    ("target", "before", "after", "error", "match"),
    [
        ("reference", b'"Libro"', b'"Changed"', PermissionError, "unapproved proposal"),
        (
            "alternative",
            b'"Tema"',
            b'"Changed"',
            PermissionError,
            "unapproved proposal",
        ),
        (
            "alternative",
            b'"Tema"',
            b'"Changed", "path": "/private"',
            ValueError,
            "unexpected alternative",
        ),
        (
            "reference",
            ref.WITNESS[-1].encode(),
            b"wrong",
            ValueError,
            "pinned reference",
        ),
        ("reviews", b'"accepted"', b'"rejected"', PermissionError, "unexpected review"),
        ("approval", b'"markdown"', b'"csv"', PermissionError, "rights approval"),
    ],
)
def test_stage_denies_invalid_inputs(
    inputs: Inputs,
    tmp_path: Path,
    target: str,
    before: bytes,
    after: bytes,
    error: type[Exception],
    match: str,
) -> None:
    path = {
        "reference": inputs.references[0],
        "alternative": inputs.alternatives[0],
        "reviews": inputs.reviews,
        "approval": inputs.approval,
    }[target]
    path.write_bytes(path.read_bytes().replace(before, after, 1))
    out = tmp_path / "denied"
    with pytest.raises(error, match=match):
        inputs.stage(out)
    assert not out.exists()


def test_stage_rejects_archive_digest(
    inputs: Inputs,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(bundle.webc, "parse", PARSE_ARCHIVE)
    out = tmp_path / "denied"
    with pytest.raises(ValueError, match="archive size or digest mismatch"):
        inputs.stage(out)
    assert not out.exists()


def test_stage_is_byte_deterministic(inputs: Inputs, tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    inputs.stage(first)
    inputs.stage(second)
    files = {path.name: path.read_bytes() for path in first.iterdir()}
    assert files == {path.name: path.read_bytes() for path in second.iterdir()}
    checksums = files.pop("SHA256SUMS")
    assert (
        checksums
        == "".join(
            f"{webc.digest(data)}  {name}\n" for name, data in sorted(files.items())
        ).encode()
    )
    assert len(files) == 15
    for data in files.values():
        assert b"PRIVATE " not in data
        assert b"private-path" not in data
        assert b"boundary_note" not in data


def test_stage_rejects_changed_fingerprint_record(
    inputs: Inputs,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(bundle, "FINGERPRINT_JSON_SHA256", {})
    out = tmp_path / "denied"
    with pytest.raises(PermissionError, match="fingerprint JSON differs"):
        inputs.stage(out)
    assert not out.exists()


def prepare_editorial_reviews(inputs: Inputs) -> dict[str, str]:
    reviews = bundle.approved_digests()
    new_reviews = editorial.read_object(inputs.reviews)
    for path in [*inputs.references[1:], *inputs.alternatives]:
        document = json.loads(path.read_bytes())
        key = document["outline"]
        document.update(revision=2, predecessor_sha256=reviews[key])
        path.write_bytes(ref.json_bytes(document))
        reader = alt.Proposal if path in inputs.alternatives else ref.Proposal
        new_reviews[key] = asdict(
            ref.Review(
                "accepted",
                reader.read(path).digest(),
                editorial.REVIEWER,
                editorial.REVIEW_DATE,
            )
        )
    inputs.reviews.write_bytes(ref.json_bytes(new_reviews))
    return reviews


def test_editorial_stage_and_exact_scope(inputs: Inputs, tmp_path: Path) -> None:
    reviews = prepare_editorial_reviews(inputs)

    def build():
        return editorial.build(
            inputs.archive, inputs.references, inputs.alternatives, inputs.reviews
        )

    files, revisions = build()
    assert (files, revisions) == build()
    manifest = json.loads(files["structure-manifest.json"])
    assert manifest["status"] == "private-candidate"
    assert all(item["dataset_version"] == "0.2.0" for item in manifest["datasets"])
    assert len(files) == 18
    assert {"observatory-v1.svg", "observatory-v1.csv"} <= files.keys()
    for data in files.values():
        assert b"PRIVATE " not in data
        assert b"private-path" not in data
        assert b"boundary_note" not in data

    destination = tmp_path / "candidate"
    editorial.stage(destination, files)
    assert {path.name: path.read_bytes() for path in destination.iterdir()} == files
    with pytest.raises(FileExistsError):
        editorial.stage(destination, files)

    scope = {
        "status": "approved-scoped",
        "use": "public-distribution",
        "approved_by": bundle.AUTHORITY,
        "decision": "S73-20261213-TEST",
        "witness": ref.WITNESS,
        "revisions": revisions,
        "fingerprint_method_sha256": bundle.METHOD_SHA256,
        "formats": editorial.FORMATS,
        "fields": editorial.FIELDS,
        "rights": editorial.RIGHTS,
        "sha256": editorial.hashes(files),
    }
    inputs.approval.write_bytes(ref.json_bytes(scope))
    editorial.verify_scope(inputs.approval, files, revisions)
    invalid_scopes: tuple[dict[str, object], ...] = (
        {"status": "pending"},
        {"decision": bundle.DECISION},
        {"sha256": {}},
        {"formats": ["JSON"]},
        {"rights": {}},
        {"revisions": revisions[:-1]},
        {"witness": []},
        {"fingerprint_method_sha256": "0" * 64},
        {"extra": True},
    )
    for changes in invalid_scopes:
        inputs.approval.write_bytes(ref.json_bytes(dict(scope, **changes)))
        with pytest.raises(PermissionError, match="distribution scope"):
            editorial.verify_scope(inputs.approval, files, revisions)

    path = inputs.references[1]
    proposal_bytes = path.read_bytes()
    path.write_bytes(proposal_bytes.replace(reviews["s73.ref.jhn"].encode(), b"0" * 64))
    with pytest.raises(PermissionError, match="predecessor"):
        build()
    path.write_bytes(proposal_bytes.replace(b'"Libro"', b'"Changed"'))
    with pytest.raises(PermissionError, match="editorial review"):
        build()


def test_expansion_bundle_and_exact_scope(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    prepare_editorial_reviews(inputs)
    old_files, old_revisions = editorial.build(
        inputs.archive, inputs.references, inputs.alternatives, inputs.reviews
    )
    prior = tmp_path / "v045-scope.json"
    baseline = ref.json_bytes(
        {"revisions": old_revisions, "sha256": editorial.hashes(old_files)}
    )
    prior.write_bytes(baseline)
    monkeypatch.setattr(expansion, "V045_SCOPE_SHA256", webc.digest(baseline))

    references = inputs.references.copy()
    reviews: dict[str, dict[str, object]] = {}
    genesis = inputs.references[0].read_text()
    for outline in expansion.NEW_REFERENCES:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
        reviews[outline] = asdict(
            ref.Review(
                "accepted",
                ref.Proposal.read(path).digest(),
                "Independent",
                "2026-12-13",
            )
        )
    inputs.reviews.write_bytes(ref.json_bytes(reviews))

    def build():
        return expansion.build(
            inputs.archive, references, inputs.alternatives, inputs.reviews, prior
        )

    files, revisions = build()
    assert (files, revisions) == build()
    assert [row["outline"] for row in revisions] == list(expansion.OUTLINES)
    assert revisions[:4] + revisions[6:] == old_revisions
    manifest = json.loads(files["structure-manifest.json"])
    assert manifest["status"] == "private-candidate"
    assert [item["dataset_version"] for item in manifest["datasets"]] == [
        "0.3.0",
        "0.2.0",
        "0.3.0",
        "0.3.0",
    ]
    assert len(files) == len(old_files) + 2
    for name in ("alternative-outlines.json", "alternative-outlines.md"):
        assert files[name] == old_files[name]

    destination = tmp_path / "expansion"
    editorial.stage(destination, files)
    scope = {
        "status": "approved-scoped",
        "use": "public-distribution",
        "approved_by": bundle.AUTHORITY,
        "decision": "S73-20261213-EXPANSION-TEST",
        "witness": ref.WITNESS,
        "revisions": revisions,
        "fingerprint_method_sha256": bundle.METHOD_SHA256,
        "formats": editorial.FORMATS,
        "fields": editorial.FIELDS,
        "rights": editorial.RIGHTS,
        "sha256": editorial.hashes(files),
    }
    inputs.approval.write_bytes(
        ref.json_bytes(dict(scope, decision=expansion.V045_DECISION))
    )
    with pytest.raises(PermissionError, match="distribution scope"):
        expansion.verify_scope(inputs.approval, destination, files, revisions)
    inputs.approval.write_bytes(ref.json_bytes(scope))
    expansion.verify_scope(inputs.approval, destination, files, revisions)
    (destination / "SHA256SUMS").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="verified bytes"):
        expansion.verify_scope(inputs.approval, destination, files, revisions)

    prior.write_bytes(baseline + b"\n")
    with pytest.raises(PermissionError, match=r"exact v0.4.5"):
        build()
    prior.write_bytes(baseline)
    first = references[0]
    original = first.read_bytes()
    first.write_bytes(original.replace(b'"Libro"', b'"Changed"'))
    with pytest.raises(PermissionError, match=r"accepted v0.4.5 revision"):
        build()
    first.write_bytes(original)
    inputs.reviews.write_bytes(
        ref.json_bytes(
            dict(
                reviews,
                **{
                    "s73.ref.exo": dict(reviews["s73.ref.exo"], status="pending"),
                },
            )
        )
    )
    with pytest.raises(PermissionError, match="independent acceptance"):
        build()


def test_growth_bundle_and_exact_scope(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    references = inputs.references.copy()
    reviews: dict[str, dict[str, object]] = {}
    genesis = references[0].read_text()
    for outline in (*expansion.NEW_REFERENCES, *growth.NEW_REFERENCES):
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
        reviews[outline] = asdict(
            ref.Review(
                "accepted",
                ref.Proposal.read(path).digest(),
                "Independent",
                "2026-12-13",
            )
        )

    prior_proposals = [
        *(ref.Proposal.read(path) for path in references[:6]),
        *(alt.Proposal.read(path) for path in inputs.alternatives),
    ]
    prior_revisions: list[dict[str, object]] = [
        dict(
            outline=proposal.outline,
            revision=proposal.revision,
            predecessor_sha256=proposal.predecessor_sha256,
            content_sha256=proposal.digest(),
            reviewer="Original reviewer",
            reviewed_on="2026-12-13",
        )
        for proposal in prior_proposals
    ]
    prior_files = editorial.project_bundle(
        inputs.archive, prior_proposals, prior_revisions
    )
    prior = tmp_path / "v046-scope.json"
    baseline = ref.json_bytes(
        {"revisions": prior_revisions, "sha256": editorial.hashes(prior_files)}
    )
    prior.write_bytes(baseline)
    monkeypatch.setattr(growth, "V046_SCOPE_SHA256", webc.digest(baseline))

    def build():
        return growth.build(
            inputs.archive, references, inputs.alternatives, inputs.reviews, prior
        )

    new_reviews = {key: reviews[key] for key in growth.NEW_REFERENCES}
    inputs.reviews.write_bytes(ref.json_bytes(new_reviews))
    files, revisions = build()
    assert (files, revisions) == build()
    assert [row["outline"] for row in revisions] == list(growth.OUTLINES)
    assert revisions[:6] + revisions[11:] == prior_revisions
    manifest = json.loads(files["structure-manifest.json"])
    assert manifest["status"] == "private-candidate"
    assert [item["dataset_version"] for item in manifest["datasets"]] == [
        "0.4.0",
        "0.2.0",
        "0.4.0",
        "0.4.0",
    ]
    assert len(files) == len(prior_files) + 5
    for name in ("alternative-outlines.json", "alternative-outlines.md"):
        assert files[name] == prior_files[name]

    destination = tmp_path / "growth"
    editorial.stage(destination, files)
    scope = {
        "status": "approved-scoped",
        "use": "public-distribution",
        "approved_by": bundle.AUTHORITY,
        "decision": "S73-20261213-GROWTH-TEST",
        "witness": ref.WITNESS,
        "revisions": revisions,
        "fingerprint_method_sha256": bundle.METHOD_SHA256,
        "formats": editorial.FORMATS,
        "fields": editorial.FIELDS,
        "rights": editorial.RIGHTS,
        "sha256": editorial.hashes(files),
    }
    inputs.approval.write_bytes(ref.json_bytes(scope))
    growth.verify_scope(inputs.approval, destination, files, revisions)
    for decision in (bundle.DECISION, expansion.V045_DECISION, growth.V046_DECISION):
        inputs.approval.write_bytes(ref.json_bytes(dict(scope, decision=decision)))
        with pytest.raises(PermissionError, match="distribution scope"):
            growth.verify_scope(inputs.approval, destination, files, revisions)
    inputs.approval.write_bytes(ref.json_bytes(scope))
    (destination / "SHA256SUMS").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="verified bytes"):
        growth.verify_scope(inputs.approval, destination, files, revisions)

    prior.write_bytes(baseline + b"\n")
    with pytest.raises(PermissionError, match=r"exact v0.4.6"):
        build()
    prior.write_bytes(baseline)
    references[0], references[1] = references[1], references[0]
    with pytest.raises(PermissionError, match=r"v0.4.7 order"):
        build()
    references[0], references[1] = references[1], references[0]
    first = references[0]
    original = first.read_bytes()
    first.write_bytes(original.replace(b'"Libro"', b'"Changed"'))
    with pytest.raises(PermissionError, match=r"accepted v0.4.6 revision"):
        build()
    first.write_bytes(original)

    for invalid in (
        {"status": "pending"},
        {"content_sha256": "0" * 64},
        {"reviewer": "Codex"},
    ):
        inputs.reviews.write_bytes(
            ref.json_bytes(
                dict(
                    new_reviews,
                    **{"s73.ref.luk": dict(new_reviews["s73.ref.luk"], **invalid)},
                )
            )
        )
        with pytest.raises(PermissionError, match="independent acceptance"):
            build()
    inputs.reviews.write_bytes(ref.json_bytes(dict(list(new_reviews.items())[:3])))
    with pytest.raises(PermissionError, match="all five new references"):
        build()


def test_growth_iii_bundle_and_exact_scope(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    references = inputs.references.copy()
    reviews: dict[str, dict[str, object]] = {}
    genesis = references[0].read_text()
    added = (
        *expansion.NEW_REFERENCES,
        *growth.NEW_REFERENCES,
        *growth_iii.NEW_REFERENCES,
    )
    for outline in added:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
        reviews[outline] = asdict(
            ref.Review(
                "accepted",
                ref.Proposal.read(path).digest(),
                "Independent",
                "2026-12-18",
            )
        )

    prior_proposals = [
        *(ref.Proposal.read(path) for path in references[:11]),
        *(alt.Proposal.read(path) for path in inputs.alternatives),
    ]
    prior_revisions: list[dict[str, object]] = [
        dict(
            outline=proposal.outline,
            revision=proposal.revision,
            predecessor_sha256=proposal.predecessor_sha256,
            content_sha256=proposal.digest(),
            reviewer="Original reviewer",
            reviewed_on="2026-12-13",
        )
        for proposal in prior_proposals
    ]
    prior_files = editorial.project_bundle(
        inputs.archive, prior_proposals, prior_revisions, dataset_version="0.4.0"
    )
    prior = tmp_path / "v047-scope.json"
    baseline = ref.json_bytes(
        {"revisions": prior_revisions, "sha256": editorial.hashes(prior_files)}
    )
    prior.write_bytes(baseline)
    monkeypatch.setattr(growth_iii, "V047_SCOPE_SHA256", webc.digest(baseline))

    def build():
        return growth_iii.build(
            inputs.archive, references, inputs.alternatives, inputs.reviews, prior
        )

    new_reviews = {key: reviews[key] for key in growth_iii.NEW_REFERENCES}
    inputs.reviews.write_bytes(ref.json_bytes(new_reviews))
    files, revisions = build()
    assert (files, revisions) == build()
    assert [row["outline"] for row in revisions] == list(growth_iii.OUTLINES)
    assert revisions[:11] + revisions[14:] == prior_revisions
    assert [row["reviewer"] for row in revisions[11:14]] == ["Independent"] * 3
    manifest = json.loads(files["structure-manifest.json"])
    assert manifest["status"] == "private-candidate"
    assert manifest["revisions"] == revisions
    assert [item["dataset_version"] for item in manifest["datasets"]] == [
        "0.5.0",
        "0.2.0",
        "0.5.0",
        "0.5.0",
    ]
    assert b"Reference Outline Growth III candidate" in files["NOTICE.txt"]
    assert len(files) == len(prior_files) + 3
    for name in ("alternative-outlines.json", "alternative-outlines.md"):
        assert files[name] == prior_files[name]
    outline_roots = [
        section["id"]
        for section in json.loads(files["reference-outline.json"])
        if section["parent"] is None
    ]
    assert outline_roots == list(growth_iii.OUTLINES[:14])

    destination = tmp_path / "growth-iii"
    editorial.stage(destination, files)
    scope = {
        "status": "approved-scoped",
        "use": "public-distribution",
        "approved_by": bundle.AUTHORITY,
        "decision": "S73-20261218-GROWTH-TEST",
        "witness": ref.WITNESS,
        "revisions": revisions,
        "fingerprint_method_sha256": bundle.METHOD_SHA256,
        "formats": editorial.FORMATS,
        "fields": editorial.FIELDS,
        "rights": editorial.RIGHTS,
        "sha256": editorial.hashes(files),
    }
    inputs.approval.write_bytes(ref.json_bytes(scope))
    growth_iii.verify_scope(inputs.approval, destination, files, revisions)
    for decision in (
        bundle.DECISION,
        expansion.V045_DECISION,
        growth.V046_DECISION,
        growth_iii.V047_DECISION,
    ):
        inputs.approval.write_bytes(ref.json_bytes(dict(scope, decision=decision)))
        with pytest.raises(PermissionError, match=r"v0\.5\.2 distribution scope"):
            growth_iii.verify_scope(inputs.approval, destination, files, revisions)
    inputs.approval.write_bytes(ref.json_bytes(scope))
    (destination / "SHA256SUMS").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="verified bytes"):
        growth_iii.verify_scope(inputs.approval, destination, files, revisions)

    prior.write_bytes(baseline + b"\n")
    with pytest.raises(PermissionError, match=r"exact v0.4.7 scope"):
        build()
    prior.write_bytes(baseline)
    references[11], references[12] = references[12], references[11]
    with pytest.raises(PermissionError, match=r"seventeen proposals in v0.5.2 order"):
        build()
    references[11], references[12] = references[12], references[11]
    with pytest.raises(PermissionError, match=r"seventeen proposals"):
        growth_iii.build(
            inputs.archive, references[:13], inputs.alternatives, inputs.reviews, prior
        )
    luke = references[10]
    original = luke.read_bytes()
    luke.write_bytes(original.replace(b'"Libro"', b'"Changed"'))
    with pytest.raises(PermissionError, match=r"accepted v0.4.7 revision"):
        build()
    luke.write_bytes(original)

    ruth = references[13]
    original = ruth.read_bytes()
    second = json.loads(original)
    second.update(revision=2, predecessor_sha256="0" * 64)
    ruth.write_bytes(ref.json_bytes(second))
    with pytest.raises(PermissionError, match=r"first revision for s73\.ref\.rut"):
        build()
    ruth.write_bytes(original)

    for invalid in (
        {"status": "pending"},
        {"content_sha256": "0" * 64},
        {"reviewer": "Codex"},
    ):
        inputs.reviews.write_bytes(
            ref.json_bytes(
                dict(
                    new_reviews,
                    **{"s73.ref.jdg": dict(new_reviews["s73.ref.jdg"], **invalid)},
                )
            )
        )
        with pytest.raises(PermissionError, match="independent acceptance"):
            build()
    inputs.reviews.write_bytes(ref.json_bytes(dict(list(new_reviews.items())[:2])))
    with pytest.raises(PermissionError, match="all three new references"):
        build()
    inputs.reviews.write_bytes(ref.json_bytes(reviews))
    with pytest.raises(PermissionError, match="all three new references"):
        build()


def test_v052_release_keeps_pointers_and_binds_the_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.5.1.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.5.2.json").read_bytes())
    assert current["software_version"] == "0.5.2"
    for key in (
        "database_schema_version",
        "connections_bundle",
        "relational_observatory",
    ):
        assert current[key] == previous[key]
    assert current["datasets"][:-3] == previous["datasets"]
    pending = current["structure_bundle"]
    assert pending["status"] == "approved-scoped"
    assert all(
        item["manifest_sha256"] == pending["manifest_sha256"]
        and item["manifest"] == pending["manifest_url"]
        for item in current["datasets"][-3:]
    )
    approval = (ROOT / "releases" / pending["approval"]).read_bytes()
    assert webc.digest(approval) == pending["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == pending["decision"]
    assert decision["sha256"]["structure-manifest.json"] == pending["manifest_sha256"]
    accepted = {r["outline"]: r["content_sha256"] for r in decision["revisions"]}
    assert all(
        accepted[item["outline"]] == item["content_sha256"]
        for item in pending["new_references"]
    )
    assert pending["builder"] == growth_iii.__name__
    scope = (ROOT / "releases" / pending["prior_scope"]).read_bytes()
    assert webc.digest(scope) == pending["prior_scope_sha256"]
    assert pending["prior_scope_sha256"] == growth_iii.V047_SCOPE_SHA256
    assert json.loads(scope)["decision"] == pending["prior_decision"]
    assert pending["prior_decision"] == growth_iii.V047_DECISION
    assert pending["witness_sha256"] == ref.WITNESS[-1]
    assert pending["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["outline"] for item in pending["new_references"]] == list(
        growth_iii.NEW_REFERENCES
    )
    assert [item["dataset_version"] for item in pending["datasets"]] == [
        "0.5.0",
        "0.2.0",
        "0.5.0",
        "0.5.0",
    ]


def test_growth_iv_bundle_and_exact_scope(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    references = inputs.references.copy()
    reviews: dict[str, dict[str, object]] = {}
    genesis = references[0].read_text()
    added = (
        *expansion.NEW_REFERENCES,
        *growth.NEW_REFERENCES,
        *growth_iii.NEW_REFERENCES,
        *growth_iv.NEW_REFERENCES,
    )
    for outline in added:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
        reviews[outline] = asdict(
            ref.Review(
                "accepted",
                ref.Proposal.read(path).digest(),
                "Independent",
                "2026-12-18",
            )
        )

    prior_proposals = [
        *(ref.Proposal.read(path) for path in references[:14]),
        *(alt.Proposal.read(path) for path in inputs.alternatives),
    ]
    prior_revisions: list[dict[str, object]] = [
        dict(
            outline=proposal.outline,
            revision=proposal.revision,
            predecessor_sha256=proposal.predecessor_sha256,
            content_sha256=proposal.digest(),
            reviewer="Original reviewer",
            reviewed_on="2026-12-18",
        )
        for proposal in prior_proposals
    ]
    prior_files = editorial.project_bundle(
        inputs.archive, prior_proposals, prior_revisions, dataset_version="0.5.0"
    )
    prior = tmp_path / "v052-scope.json"
    baseline = ref.json_bytes(
        {"revisions": prior_revisions, "sha256": editorial.hashes(prior_files)}
    )
    prior.write_bytes(baseline)
    monkeypatch.setattr(growth_iv, "V052_SCOPE_SHA256", webc.digest(baseline))

    def build():
        return growth_iv.build(
            inputs.archive, references, inputs.alternatives, inputs.reviews, prior
        )

    new_reviews = {key: reviews[key] for key in growth_iv.NEW_REFERENCES}
    inputs.reviews.write_bytes(ref.json_bytes(new_reviews))
    files, revisions = build()
    assert (files, revisions) == build()
    assert [row["outline"] for row in revisions] == list(growth_iv.OUTLINES)
    assert revisions[:14] + revisions[18:] == prior_revisions
    assert [row["reviewer"] for row in revisions[14:18]] == ["Independent"] * 4
    manifest = json.loads(files["structure-manifest.json"])
    assert manifest["status"] == "private-candidate"
    assert [item["dataset_version"] for item in manifest["datasets"]] == [
        "0.6.0",
        "0.2.0",
        "0.6.0",
        "0.6.0",
    ]
    assert b"Reference Outline Growth IV candidate" in files["NOTICE.txt"]
    assert len(files) == len(prior_files) + 4
    for name in ("alternative-outlines.json", "alternative-outlines.md"):
        assert files[name] == prior_files[name]
    outline_roots = [
        section["id"]
        for section in json.loads(files["reference-outline.json"])
        if section["parent"] is None
    ]
    assert outline_roots == list(growth_iv.OUTLINES[:18])

    destination = tmp_path / "growth-iv"
    editorial.stage(destination, files)
    scope = {
        "status": "approved-scoped",
        "use": "public-distribution",
        "approved_by": bundle.AUTHORITY,
        "decision": "S73-20261218-GROWTH-TEST",
        "witness": ref.WITNESS,
        "revisions": revisions,
        "fingerprint_method_sha256": bundle.METHOD_SHA256,
        "formats": editorial.FORMATS,
        "fields": editorial.FIELDS,
        "rights": editorial.RIGHTS,
        "sha256": editorial.hashes(files),
    }
    inputs.approval.write_bytes(ref.json_bytes(scope))
    growth_iv.verify_scope(inputs.approval, destination, files, revisions)
    for decision in (
        bundle.DECISION,
        expansion.V045_DECISION,
        growth.V046_DECISION,
        growth_iii.V047_DECISION,
        growth_iv.V052_DECISION,
    ):
        inputs.approval.write_bytes(ref.json_bytes(dict(scope, decision=decision)))
        with pytest.raises(PermissionError, match=r"exact v0\.5\.4 distribution scope"):
            growth_iv.verify_scope(inputs.approval, destination, files, revisions)
    inputs.approval.write_bytes(ref.json_bytes(scope))
    (destination / "SHA256SUMS").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="verified bytes"):
        growth_iv.verify_scope(inputs.approval, destination, files, revisions)

    prior.write_bytes(baseline + b"\n")
    with pytest.raises(PermissionError, match=r"exact v0.5.2 scope"):
        build()
    prior.write_bytes(baseline)
    references[14], references[15] = references[15], references[14]
    with pytest.raises(PermissionError, match=r"twenty-one proposals in v0.5.4 order"):
        build()
    references[14], references[15] = references[15], references[14]
    joshua = references[11]
    original = joshua.read_bytes()
    joshua.write_bytes(original.replace(b'"Libro"', b'"Changed"'))
    with pytest.raises(PermissionError, match=r"accepted v0.5.2 revision"):
        build()
    joshua.write_bytes(original)

    for invalid in (
        {"status": "pending"},
        {"content_sha256": "0" * 64},
        {"reviewer": "Codex"},
    ):
        inputs.reviews.write_bytes(
            ref.json_bytes(
                dict(
                    new_reviews,
                    **{"s73.ref.2ki": dict(new_reviews["s73.ref.2ki"], **invalid)},
                )
            )
        )
        with pytest.raises(PermissionError, match="independent acceptance"):
            build()
    inputs.reviews.write_bytes(ref.json_bytes(dict(list(new_reviews.items())[:3])))
    with pytest.raises(PermissionError, match="all four new references"):
        build()


def test_v054_release_keeps_v053_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.5.3.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.5.4.json").read_bytes())
    assert current["software_version"] == "0.5.4"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_iv.__name__
    assert structure["prior_scope"] == "v0.5.2-structure-approval.json"
    assert structure["prior_scope_sha256"] == growth_iv.V052_SCOPE_SHA256
    assert structure["prior_decision"] == growth_iv.V052_DECISION
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.6.0",
        "0.2.0",
        "0.6.0",
        "0.6.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        growth_iv.NEW_REFERENCES
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"]
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert len(decision["revisions"]) == 21
    accepted = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == accepted[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.6.0"
        for item in current["datasets"][-3:]
    )


@pytest.mark.parametrize(
    ("version", "prior_dataset_version"),
    [
        ("v0.6.0", "0.6.0"),
        ("v0.6.1", "0.7.0"),
        ("v0.6.2", "0.8.0"),
        ("v0.6.3", "0.9.0"),
        ("v0.6.4", "0.10.0"),
    ],
)
def test_growth_v_bundle_and_exact_scope(
    inputs: Inputs,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    version: str,
    prior_dataset_version: str,
) -> None:
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    added_count = len(wave.new_references)
    total = len(order) - alternatives
    prior_count = total - added_count
    references = inputs.references.copy()
    reviews: dict[str, dict[str, object]] = {}
    genesis = references[0].read_text()
    for outline in order[len(ref.PILOTS) : total]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
        reviews[outline] = asdict(
            ref.Review(
                "accepted",
                ref.Proposal.read(path).digest(),
                "Independent",
                "2026-12-19",
            )
        )
    assert len(references) == total

    prior_proposals = [
        *(ref.Proposal.read(path) for path in references[:prior_count]),
        *(alt.Proposal.read(path) for path in inputs.alternatives),
    ]
    prior_revisions: list[dict[str, object]] = [
        dict(
            outline=proposal.outline,
            revision=proposal.revision,
            predecessor_sha256=proposal.predecessor_sha256,
            content_sha256=proposal.digest(),
            reviewer="Original reviewer",
            reviewed_on="2026-12-18",
        )
        for proposal in prior_proposals
    ]
    prior_files = editorial.project_bundle(
        inputs.archive,
        prior_proposals,
        prior_revisions,
        dataset_version=prior_dataset_version,
    )
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes(
        {"revisions": prior_revisions, "sha256": editorial.hashes(prior_files)}
    )
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )

    def build():
        return growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            inputs.reviews,
            prior,
            version,
        )

    new_reviews = {key: reviews[key] for key in wave.new_references}
    inputs.reviews.write_bytes(ref.json_bytes(new_reviews))
    files, revisions = build()
    assert (files, revisions) == build()
    assert [row["outline"] for row in revisions] == list(order)
    assert len(revisions) == len(order)
    assert revisions[:prior_count] + revisions[total:] == prior_revisions
    assert [row["reviewer"] for row in revisions[prior_count:total]] == [
        "Independent"
    ] * added_count
    manifest = json.loads(files["structure-manifest.json"])
    assert manifest["status"] == "private-candidate"
    assert [item["dataset_version"] for item in manifest["datasets"]] == [
        wave.dataset_version,
        "0.2.0",
        wave.dataset_version,
        wave.dataset_version,
    ]
    assert wave.notice_title.encode() in files["NOTICE.txt"]
    assert len(files) == len(prior_files) + added_count
    for name in ("alternative-outlines.json", "alternative-outlines.md"):
        assert files[name] == prior_files[name]
    outline_roots = [
        section["id"]
        for section in json.loads(files["reference-outline.json"])
        if section["parent"] is None
    ]
    assert outline_roots == list(order[:total])

    destination = tmp_path / "growth-v"
    editorial.stage(destination, files)
    scope = {
        "status": "approved-scoped",
        "use": "public-distribution",
        "approved_by": bundle.AUTHORITY,
        "decision": "S73-20261219-GROWTH-TEST",
        "witness": ref.WITNESS,
        "revisions": revisions,
        "fingerprint_method_sha256": bundle.METHOD_SHA256,
        "formats": editorial.FORMATS,
        "fields": editorial.FIELDS,
        "rights": editorial.RIGHTS,
        "sha256": editorial.hashes(files),
    }
    inputs.approval.write_bytes(ref.json_bytes(scope))
    growth_v.verify_scope(inputs.approval, destination, files, revisions, version)
    exact = rf"exact {re.escape(version)} distribution scope"
    for decision in growth_v.previous_decisions(version):
        inputs.approval.write_bytes(ref.json_bytes(dict(scope, decision=decision)))
        with pytest.raises(PermissionError, match=exact):
            growth_v.verify_scope(
                inputs.approval, destination, files, revisions, version
            )
    inputs.approval.write_bytes(ref.json_bytes(scope))
    (destination / "SHA256SUMS").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="verified bytes"):
        growth_v.verify_scope(inputs.approval, destination, files, revisions, version)

    prior_version = re.escape(wave.prior_version)
    prior.write_bytes(baseline + b"\n")
    with pytest.raises(PermissionError, match=rf"exact {prior_version} scope"):
        build()
    prior.write_bytes(baseline)
    first, second = prior_count, prior_count + 1
    references[first], references[second] = references[second], references[first]
    with pytest.raises(
        PermissionError,
        match=rf"{growth.COUNTS[len(order)]} proposals in {re.escape(version)} order",
    ):
        build()
    references[first], references[second] = references[second], references[first]
    accepted = references[prior_count - 1]
    original = accepted.read_bytes()
    accepted.write_bytes(original.replace(b'"Libro"', b'"Changed"'))
    with pytest.raises(PermissionError, match=rf"accepted {prior_version} revision"):
        build()
    accepted.write_bytes(original)

    last = wave.new_references[-1]
    for invalid in (
        {"status": "pending"},
        {"content_sha256": "0" * 64},
        {"reviewer": "Codex"},
    ):
        inputs.reviews.write_bytes(
            ref.json_bytes(
                dict(new_reviews, **{last: dict(new_reviews[last], **invalid)})
            )
        )
        with pytest.raises(PermissionError, match="independent acceptance"):
            build()
    inputs.reviews.write_bytes(ref.json_bytes(dict(list(new_reviews.items())[:-1])))
    with pytest.raises(
        PermissionError, match=f"all {growth.COUNTS[added_count]} new references"
    ):
        build()


def test_growth_v_wave_table_is_cumulative_and_drives_the_cli(
    tmp_path: Path,
) -> None:
    assert list(growth_v.WAVES) == [
        "v0.6.0",
        "v0.6.1",
        "v0.6.2",
        "v0.6.3",
        "v0.6.4",
        "v0.6.7",
        "v0.6.8",
        "v0.6.9",
        "v0.6.10",
        "v0.6.11",
        "v0.6.12",
        "v0.6.13",
        "v0.6.14",
        "v0.6.15",
        "v0.6.16",
        "v0.6.17",
    ]
    assert growth_v.LATEST == "v0.6.17"
    v060 = growth_v.WAVES["v0.6.0"]
    assert v060.prior_version == "v0.5.4"
    assert v060.dataset_version == "0.7.0"
    v060_order = growth_v.outlines("v0.6.0")
    assert v060_order == (
        *growth_iv.OUTLINES[: -len(bundle.ALTERNATIVES)],
        *v060.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v060_order) == 25
    assert growth_v.previous_decisions("v0.6.0") == (
        bundle.DECISION,
        expansion.V045_DECISION,
        growth.V046_DECISION,
        growth_iii.V047_DECISION,
        growth_iv.V052_DECISION,
        v060.prior_decision,
    )

    v061 = growth_v.WAVES["v0.6.1"]
    assert v061.new_references == ("s73.ref.tob", "s73.ref.jdt", "s73.ref.est")
    assert [ref.SUPPORTED_REFERENCES[key] for key in v061.new_references] == [
        "TOB",
        "JDT",
        "EST",
    ]
    assert v061.prior_version == "v0.6.0"
    assert v061.dataset_version == "0.8.0"
    assert v061.notice_title == "Reference Outline Growth VI candidate"
    v060_scope = (ROOT / "releases/v0.6.0-structure-approval.json").read_bytes()
    assert webc.digest(v060_scope) == v061.prior_scope_sha256
    assert json.loads(v060_scope)["decision"] == v061.prior_decision
    v061_order = growth_v.outlines("v0.6.1")
    assert v061_order == (
        *v060_order[: -len(bundle.ALTERNATIVES)],
        *v061.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v061_order) == 28
    assert growth_v.previous_decisions("v0.6.1") == (
        *growth_v.previous_decisions("v0.6.0"),
        v061.prior_decision,
    )

    v062 = growth_v.WAVES["v0.6.2"]
    assert v062.new_references == ("s73.ref.1ma", "s73.ref.2ma")
    assert [ref.SUPPORTED_REFERENCES[key] for key in v062.new_references] == [
        "1MA",
        "2MA",
    ]
    assert v062.prior_version == "v0.6.1"
    assert v062.dataset_version == "0.9.0"
    assert v062.notice_title == "Reference Outline Growth VII candidate"
    v061_scope = (ROOT / "releases/v0.6.1-structure-approval.json").read_bytes()
    assert webc.digest(v061_scope) == v062.prior_scope_sha256
    assert json.loads(v061_scope)["decision"] == v062.prior_decision
    v062_order = growth_v.outlines("v0.6.2")
    assert v062_order == (
        *v061_order[: -len(bundle.ALTERNATIVES)],
        *v062.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v062_order) == 30
    assert growth_v.previous_decisions("v0.6.2") == (
        *growth_v.previous_decisions("v0.6.1"),
        v062.prior_decision,
    )

    v063 = growth_v.WAVES["v0.6.3"]
    assert v063.new_references == (
        "s73.ref.job",
        "s73.ref.pro",
        "s73.ref.ecc",
        "s73.ref.sng",
    )
    assert [ref.SUPPORTED_REFERENCES[key] for key in v063.new_references] == [
        "JOB",
        "PRO",
        "ECC",
        "SNG",
    ]
    assert v063.prior_version == "v0.6.2"
    assert v063.dataset_version == "0.10.0"
    assert v063.notice_title == "Reference Outline Growth VIII candidate"
    v062_scope = (ROOT / "releases/v0.6.2-structure-approval.json").read_bytes()
    assert webc.digest(v062_scope) == v063.prior_scope_sha256
    assert json.loads(v062_scope)["decision"] == v063.prior_decision
    v063_order = growth_v.outlines("v0.6.3")
    assert v063_order == (
        *v062_order[: -len(bundle.ALTERNATIVES)],
        *v063.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v063_order) == 34
    assert growth_v.previous_decisions("v0.6.3") == (
        *growth_v.previous_decisions("v0.6.2"),
        v063.prior_decision,
    )

    v064 = growth_v.WAVES["v0.6.4"]
    assert v064.new_references == ("s73.ref.wis", "s73.ref.sir")
    assert [ref.SUPPORTED_REFERENCES[key] for key in v064.new_references] == [
        "WIS",
        "SIR",
    ]
    assert v064.prior_version == "v0.6.3"
    assert v064.dataset_version == "0.11.0"
    assert v064.notice_title == "Reference Outline Growth IX candidate"
    v063_scope = (ROOT / "releases/v0.6.3-structure-approval.json").read_bytes()
    assert webc.digest(v063_scope) == v064.prior_scope_sha256
    assert json.loads(v063_scope)["decision"] == v064.prior_decision
    v064_order = growth_v.outlines("v0.6.4")
    assert v064_order == (
        *v063_order[: -len(bundle.ALTERNATIVES)],
        *v064.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v064_order) == 36
    assert growth_v.previous_decisions("v0.6.4") == (
        *growth_v.previous_decisions("v0.6.3"),
        v064.prior_decision,
    )

    v067 = growth_v.WAVES["v0.6.7"]
    assert v067.new_references == ("s73.ref.isa",)
    assert ref.SUPPORTED_REFERENCES[v067.new_references[0]] == "ISA"
    assert v067.prior_version == "v0.6.4"
    assert v067.dataset_version == "0.12.0"
    assert v067.notice_title == "Reference Outline Growth X candidate"
    v064_scope = (ROOT / "releases/v0.6.4-structure-approval.json").read_bytes()
    assert webc.digest(v064_scope) == v067.prior_scope_sha256
    assert json.loads(v064_scope)["decision"] == v067.prior_decision
    order = growth_v.outlines("v0.6.7")
    assert order == (
        *v064_order[: -len(bundle.ALTERNATIVES)],
        *v067.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(order) == 37
    assert growth_v.previous_decisions("v0.6.7") == (
        *growth_v.previous_decisions("v0.6.4"),
        v067.prior_decision,
    )

    v068 = growth_v.WAVES["v0.6.8"]
    assert v068.new_references == ("s73.ref.jer", "s73.ref.lam", "s73.ref.bar")
    assert [ref.SUPPORTED_REFERENCES[key] for key in v068.new_references] == [
        "JER",
        "LAM",
        "BAR",
    ]
    assert v068.prior_version == "v0.6.7"
    assert v068.dataset_version == "0.13.0"
    assert v068.notice_title == "Reference Outline Growth XI candidate"
    v067_scope = (ROOT / "releases/v0.6.7-structure-approval.json").read_bytes()
    assert webc.digest(v067_scope) == v068.prior_scope_sha256
    assert json.loads(v067_scope)["decision"] == v068.prior_decision
    v068_order = growth_v.outlines("v0.6.8")
    assert v068_order == (
        *order[: -len(bundle.ALTERNATIVES)],
        *v068.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v068_order) == 40
    assert growth_v.previous_decisions("v0.6.8") == (
        *growth_v.previous_decisions("v0.6.7"),
        v068.prior_decision,
    )

    v069 = growth_v.WAVES["v0.6.9"]
    assert v069.new_references == ("s73.ref.ezk",)
    assert ref.SUPPORTED_REFERENCES[v069.new_references[0]] == "EZK"
    assert v069.prior_version == "v0.6.8"
    assert v069.dataset_version == "0.14.0"
    assert v069.notice_title == "Reference Outline Growth XII candidate"
    v068_scope = (ROOT / "releases/v0.6.8-structure-approval.json").read_bytes()
    assert webc.digest(v068_scope) == v069.prior_scope_sha256
    assert json.loads(v068_scope)["decision"] == v069.prior_decision
    v069_order = growth_v.outlines("v0.6.9")
    assert v069_order == (
        *v068_order[: -len(bundle.ALTERNATIVES)],
        *v069.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v069_order) == 41
    assert growth_v.previous_decisions("v0.6.9") == (
        *growth_v.previous_decisions("v0.6.8"),
        v069.prior_decision,
    )
    assert growth_v.previous_decisions() == growth_v.previous_decisions("v0.6.17")

    v0610 = growth_v.WAVES["v0.6.10"]
    assert v0610.new_references == (
        "s73.ref.hos",
        "s73.ref.jol",
        "s73.ref.amo",
        "s73.ref.oba",
        "s73.ref.jon",
        "s73.ref.mic",
    )
    assert [ref.SUPPORTED_REFERENCES[key] for key in v0610.new_references] == [
        "HOS",
        "JOL",
        "AMO",
        "OBA",
        "JON",
        "MIC",
    ]
    assert v0610.prior_version == "v0.6.9"
    assert v0610.dataset_version == "0.15.0"
    assert v0610.notice_title == "Reference Outline Growth XIII candidate"
    v069_scope = (ROOT / "releases/v0.6.9-structure-approval.json").read_bytes()
    assert webc.digest(v069_scope) == v0610.prior_scope_sha256
    assert json.loads(v069_scope)["decision"] == v0610.prior_decision
    v0610_order = growth_v.outlines("v0.6.10")
    assert v0610_order == (
        *v069_order[: -len(bundle.ALTERNATIVES)],
        *v0610.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v0610_order) == 47
    assert growth_v.previous_decisions("v0.6.10") == (
        *growth_v.previous_decisions("v0.6.9"),
        v0610.prior_decision,
    )

    v0611 = growth_v.WAVES["v0.6.11"]
    assert v0611.new_references == (
        "s73.ref.nam",
        "s73.ref.hab",
        "s73.ref.zep",
        "s73.ref.hag",
        "s73.ref.zec",
        "s73.ref.mal",
    )
    assert [ref.SUPPORTED_REFERENCES[key] for key in v0611.new_references] == [
        "NAM",
        "HAB",
        "ZEP",
        "HAG",
        "ZEC",
        "MAL",
    ]
    assert v0611.prior_version == "v0.6.10"
    assert v0611.dataset_version == "0.16.0"
    assert v0611.notice_title == "Reference Outline Growth XIV candidate"
    v0610_scope = (ROOT / "releases/v0.6.10-structure-approval.json").read_bytes()
    assert webc.digest(v0610_scope) == v0611.prior_scope_sha256
    assert json.loads(v0610_scope)["decision"] == v0611.prior_decision
    v0611_order = growth_v.outlines("v0.6.11")
    assert v0611_order == (
        *v0610_order[: -len(bundle.ALTERNATIVES)],
        *v0611.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v0611_order) == 53
    assert growth_v.previous_decisions("v0.6.11") == (
        *growth_v.previous_decisions("v0.6.10"),
        v0611.prior_decision,
    )

    v0612 = growth_v.WAVES["v0.6.12"]
    assert v0612.new_references == ("s73.ref.act", "s73.ref.rom")
    assert [ref.SUPPORTED_REFERENCES[key] for key in v0612.new_references] == [
        "ACT",
        "ROM",
    ]
    assert v0612.prior_version == "v0.6.11"
    assert v0612.dataset_version == "0.17.0"
    assert v0612.notice_title == "Reference Outline Growth XV candidate"
    v0611_scope = (ROOT / "releases/v0.6.11-structure-approval.json").read_bytes()
    assert webc.digest(v0611_scope) == v0612.prior_scope_sha256
    assert json.loads(v0611_scope)["decision"] == v0612.prior_decision
    v0612_order = growth_v.outlines("v0.6.12")
    assert v0612_order == (
        *v0611_order[: -len(bundle.ALTERNATIVES)],
        *v0612.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v0612_order) == 55
    assert growth_v.previous_decisions("v0.6.12") == (
        *growth_v.previous_decisions("v0.6.11"),
        v0612.prior_decision,
    )

    v0613 = growth_v.WAVES["v0.6.13"]
    assert v0613.new_references == (
        "s73.ref.1co",
        "s73.ref.2co",
        "s73.ref.gal",
        "s73.ref.eph",
    )
    assert [ref.SUPPORTED_REFERENCES[key] for key in v0613.new_references] == [
        "1CO",
        "2CO",
        "GAL",
        "EPH",
    ]
    assert v0613.prior_version == "v0.6.12"
    assert v0613.dataset_version == "0.18.0"
    assert v0613.notice_title == "Reference Outline Growth XVI candidate"
    v0612_scope = (ROOT / "releases/v0.6.12-structure-approval.json").read_bytes()
    assert webc.digest(v0612_scope) == v0613.prior_scope_sha256
    assert json.loads(v0612_scope)["decision"] == v0613.prior_decision
    v0613_order = growth_v.outlines("v0.6.13")
    assert v0613_order == growth_v.outlines("v0.6.13")
    assert v0613_order == (
        *v0612_order[: -len(bundle.ALTERNATIVES)],
        *v0613.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v0613_order) == 59
    assert growth_v.previous_decisions("v0.6.13") == (
        *growth_v.previous_decisions("v0.6.12"),
        v0613.prior_decision,
    )

    v0614 = growth_v.WAVES["v0.6.14"]
    assert v0614.new_references == (
        "s73.ref.php",
        "s73.ref.col",
        "s73.ref.1th",
        "s73.ref.2th",
    )
    assert [ref.SUPPORTED_REFERENCES[key] for key in v0614.new_references] == [
        "PHP",
        "COL",
        "1TH",
        "2TH",
    ]
    assert v0614.prior_version == "v0.6.13"
    assert v0614.dataset_version == "0.19.0"
    assert v0614.notice_title == "Reference Outline Growth XVII candidate"
    v0613_scope = (ROOT / "releases/v0.6.13-structure-approval.json").read_bytes()
    assert webc.digest(v0613_scope) == v0614.prior_scope_sha256
    assert json.loads(v0613_scope)["decision"] == v0614.prior_decision
    v0614_order = growth_v.outlines("v0.6.14")
    assert v0614_order == growth_v.outlines("v0.6.14")
    assert v0614_order == (
        *v0613_order[: -len(bundle.ALTERNATIVES)],
        *v0614.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v0614_order) == 63
    assert growth_v.previous_decisions("v0.6.14") == (
        *growth_v.previous_decisions("v0.6.13"),
        v0614.prior_decision,
    )

    v0615 = growth_v.WAVES["v0.6.15"]
    assert v0615.new_references == (
        "s73.ref.1ti",
        "s73.ref.2ti",
        "s73.ref.tit",
        "s73.ref.phm",
        "s73.ref.heb",
    )
    assert [ref.SUPPORTED_REFERENCES[key] for key in v0615.new_references] == [
        "1TI",
        "2TI",
        "TIT",
        "PHM",
        "HEB",
    ]
    assert v0615.prior_version == "v0.6.14"
    assert v0615.dataset_version == "0.20.0"
    assert v0615.notice_title == "Reference Outline Growth XVIII candidate"
    v0614_scope = (ROOT / "releases/v0.6.14-structure-approval.json").read_bytes()
    assert webc.digest(v0614_scope) == v0615.prior_scope_sha256
    assert json.loads(v0614_scope)["decision"] == v0615.prior_decision
    v0615_order = growth_v.outlines("v0.6.15")
    assert v0615_order == growth_v.outlines("v0.6.15")
    assert v0615_order == (
        *v0614_order[: -len(bundle.ALTERNATIVES)],
        *v0615.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v0615_order) == 68
    assert growth_v.previous_decisions("v0.6.15") == (
        *growth_v.previous_decisions("v0.6.14"),
        v0615.prior_decision,
    )

    v0616 = growth_v.WAVES["v0.6.16"]
    assert v0616.new_references == (
        "s73.ref.jas",
        "s73.ref.1pe",
        "s73.ref.2pe",
        "s73.ref.1jn",
        "s73.ref.2jn",
        "s73.ref.3jn",
        "s73.ref.jud",
    )
    assert [ref.SUPPORTED_REFERENCES[key] for key in v0616.new_references] == [
        "JAS",
        "1PE",
        "2PE",
        "1JN",
        "2JN",
        "3JN",
        "JUD",
    ]
    assert v0616.prior_version == "v0.6.15"
    assert v0616.dataset_version == "0.21.0"
    assert v0616.notice_title == "Reference Outline Growth XIX candidate"
    v0615_scope = (ROOT / "releases/v0.6.15-structure-approval.json").read_bytes()
    assert webc.digest(v0615_scope) == v0616.prior_scope_sha256
    assert json.loads(v0615_scope)["decision"] == v0616.prior_decision
    v0616_order = growth_v.outlines("v0.6.16")
    assert v0616_order == growth_v.outlines("v0.6.16")
    assert v0616_order == (
        *v0615_order[: -len(bundle.ALTERNATIVES)],
        *v0616.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v0616_order) == 75
    assert growth_v.previous_decisions("v0.6.16") == (
        *growth_v.previous_decisions("v0.6.15"),
        v0616.prior_decision,
    )

    v0617 = growth_v.WAVES["v0.6.17"]
    assert v0617.new_references == ("s73.ref.rev",)
    assert [ref.SUPPORTED_REFERENCES[key] for key in v0617.new_references] == ["REV"]
    assert v0617.prior_version == "v0.6.16"
    assert v0617.dataset_version == "0.22.0"
    assert v0617.notice_title == "Reference Outline Growth XX candidate"
    v0616_scope = (ROOT / "releases/v0.6.16-structure-approval.json").read_bytes()
    assert webc.digest(v0616_scope) == v0617.prior_scope_sha256
    assert json.loads(v0616_scope)["decision"] == v0617.prior_decision
    v0617_order = growth_v.outlines("v0.6.17")
    assert v0617_order == growth_v.outlines()
    assert v0617_order == (
        *v0616_order[: -len(bundle.ALTERNATIVES)],
        *v0617.new_references,
        *bundle.ALTERNATIVES,
    )
    assert len(v0617_order) == 76
    assert growth_v.previous_decisions("v0.6.17") == (
        *growth_v.previous_decisions("v0.6.16"),
        v0617.prior_decision,
    )
    for call in (growth_v.outlines, growth_v.previous_decisions):
        with pytest.raises(ValueError, match=r"unknown v0\.6\.x growth release"):
            call("v0.5.4")

    missing = tmp_path / "missing.json"
    base = [str(tmp_path / "archive.zip"), str(tmp_path / "out")]
    tail = [
        "--alternative",
        *[str(missing)] * len(bundle.ALTERNATIVES),
        "--review",
        str(missing),
        "--prior-scope",
        str(missing),
    ]
    for version, references in (
        ("v0.6.0", 22),
        ("v0.6.1", 25),
        ("v0.6.2", 27),
        ("v0.6.3", 31),
        ("v0.6.4", 33),
        ("v0.6.7", 34),
        ("v0.6.8", 37),
        ("v0.6.9", 38),
        ("v0.6.10", 44),
        ("v0.6.11", 50),
        ("v0.6.12", 52),
        ("v0.6.13", 56),
        ("v0.6.14", 60),
        ("v0.6.15", 65),
        ("v0.6.16", 72),
        ("v0.6.17", 73),
    ):
        assert len(growth_v.outlines(version)) - len(bundle.ALTERNATIVES) == references
        selected = ["--version", version]
        with pytest.raises(SystemExit):
            growth_v.main(
                [
                    *base,
                    *selected,
                    "--reference",
                    *[str(missing)] * (references - 1),
                    *tail,
                ]
            )
        with pytest.raises(FileNotFoundError):
            growth_v.main(
                [*base, *selected, "--reference", *[str(missing)] * references, *tail]
            )
    with pytest.raises(SystemExit):
        growth_v.main([*base, "--reference", *[str(missing)] * 27, *tail])
    with pytest.raises(SystemExit):
        growth_v.main([*base, "--reference", *[str(missing)] * 31, *tail])
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.4",
                "--reference",
                *[str(missing)] * 33,
                *tail,
            ]
        )
    with pytest.raises(SystemExit):
        growth_v.main([*base, "--reference", *[str(missing)] * 33, *tail])
    with pytest.raises(SystemExit):
        growth_v.main([*base, "--reference", *[str(missing)] * 34, *tail])
    with pytest.raises(SystemExit):
        growth_v.main([*base, "--reference", *[str(missing)] * 36, *tail])
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.9",
                "--reference",
                *[str(missing)] * 38,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.10",
                "--reference",
                *[str(missing)] * 44,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.11",
                "--reference",
                *[str(missing)] * 50,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.12",
                "--reference",
                *[str(missing)] * 52,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.13",
                "--reference",
                *[str(missing)] * 56,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.14",
                "--reference",
                *[str(missing)] * 60,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.15",
                "--reference",
                *[str(missing)] * 65,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.16",
                "--reference",
                *[str(missing)] * 72,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.17",
                "--reference",
                *[str(missing)] * 73,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.8",
                "--reference",
                *[str(missing)] * 37,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.7",
                "--reference",
                *[str(missing)] * 34,
                *tail,
            ]
        )
    with pytest.raises(FileNotFoundError):
        growth_v.main(
            [
                *base,
                "--version",
                "v0.6.3",
                "--reference",
                *[str(missing)] * 31,
                *tail,
            ]
        )
    with pytest.raises(SystemExit):
        growth_v.main(
            [*base, "--version", "v0.5.4", "--reference", *[str(missing)] * 22, *tail]
        )


def test_v060_release_keeps_v054_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.5.4.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.0.json").read_bytes())
    assert current["software_version"] == "0.6.0"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.0"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.0/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == "v0.5.4-structure-approval.json"
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.7.0",
        "0.2.0",
        "0.7.0",
        "0.7.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == [
        *growth_v.outlines("v0.6.0")[:18],
        *growth_v.outlines("v0.6.0")[22:],
    ]
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"]
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.0")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.0")
    )
    assert decision["revisions"][:18] + decision["revisions"][22:] == prior["revisions"]
    accepted = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == accepted[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.7.0"
        for item in current["datasets"][-3:]
    )


def test_v061_release_keeps_v060_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.0.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.1.json").read_bytes())
    assert current["software_version"] == "0.6.1"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.1"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.1/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == (previous["structure_bundle"]["approval_sha256"])
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.8.0",
        "0.2.0",
        "0.8.0",
        "0.8.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == [
        *growth_v.outlines("v0.6.1")[:22],
        *growth_v.outlines("v0.6.1")[25:],
    ]
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-08"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.1")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.1")
    )
    assert decision["revisions"][:22] + decision["revisions"][25:] == prior["revisions"]
    accepted = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == accepted[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.8.0"
        for item in current["datasets"][-3:]
    )


def test_v062_release_keeps_v061_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.1.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.2.json").read_bytes())
    assert current["software_version"] == "0.6.2"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.2"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.2/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == (previous["structure_bundle"]["approval_sha256"])
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.9.0",
        "0.2.0",
        "0.9.0",
        "0.9.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == [
        *growth_v.outlines("v0.6.2")[:25],
        *growth_v.outlines("v0.6.2")[27:],
    ]
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-09"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.2")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.2")
    )
    assert decision["revisions"][:25] + decision["revisions"][27:] == prior["revisions"]
    accepted = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == accepted[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.9.0"
        for item in current["datasets"][-3:]
    )


def test_v063_release_keeps_v062_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.2.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.3.json").read_bytes())
    assert current["software_version"] == "0.6.3"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.3"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.3/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == (previous["structure_bundle"]["approval_sha256"])
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.10.0",
        "0.2.0",
        "0.10.0",
        "0.10.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == [
        *growth_v.outlines("v0.6.3")[:27],
        *growth_v.outlines("v0.6.3")[31:],
    ]
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-10"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.3")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.3")
    )
    assert decision["revisions"][:27] + decision["revisions"][31:] == prior["revisions"]
    accepted = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == accepted[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.10.0"
        for item in current["datasets"][-3:]
    )


def test_v064_release_keeps_v063_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.3.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.4.json").read_bytes())
    assert current["software_version"] == "0.6.4"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.4"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.4/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == (previous["structure_bundle"]["approval_sha256"])
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.11.0",
        "0.2.0",
        "0.11.0",
        "0.11.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == [
        *growth_v.outlines("v0.6.4")[:31],
        *growth_v.outlines("v0.6.4")[33:],
    ]
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-11"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.4")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.4")
    )
    assert decision["revisions"][:31] + decision["revisions"][33:] == prior["revisions"]
    accepted = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == accepted[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.11.0"
        for item in current["datasets"][-3:]
    )


def test_v067_release_keeps_v066_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.6.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.7.json").read_bytes())
    assert current["software_version"] == "0.6.7"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.7"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.7/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.12.0",
        "0.2.0",
        "0.12.0",
        "0.12.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    isa = {item["outline"]: item for item in structure["new_references"]}["s73.ref.isa"]
    assert isa["units"] == 1292
    assert isa["leaves"] == 84
    assert isa["content_sha256"] == (
        "d02d330639159a27ab1fd91954e9d6c76f25363befe80a3753c7a70e36f2f0df"
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.4")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-12"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.7")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.7")
    )
    assert decision["revisions"][:33] + decision["revisions"][34:] == prior["revisions"]
    accepted = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == accepted[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.12.0"
        for item in current["datasets"][-3:]
    )


def test_growth_v068_rejects_wrong_proposal_count(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert growth.COUNTS[40] == "forty"
    version = "v0.6.8"
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    reference_count = len(order) - alternatives
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes({"revisions": [], "decision": wave.prior_decision})
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )
    genesis = inputs.references[0].read_text()
    references: list[Path] = []
    for outline in order[: reference_count - 1]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}-short.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", "0" * 64, "Independent", "2026-12-19")
                )
                for key in wave.new_references
            }
        )
    )
    with pytest.raises(PermissionError, match=r"forty proposals in v0\.6\.8 order"):
        growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            reviews,
            prior,
            version,
        )


def test_v068_release_keeps_v067_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.7.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.8.json").read_bytes())
    assert current["software_version"] == "0.6.8"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.8"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.8/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.13.0",
        "0.2.0",
        "0.13.0",
        "0.13.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    accepted = {item["outline"]: item for item in structure["new_references"]}
    assert accepted["s73.ref.jer"]["units"] == 1364
    assert accepted["s73.ref.jer"]["leaves"] == 102
    assert accepted["s73.ref.jer"]["content_sha256"] == (
        "6c2d5bc613ac0cf211e2dad15b932212a0126f6d35ea424ad83820541e187f5f"
    )
    assert accepted["s73.ref.lam"]["units"] == 154
    assert accepted["s73.ref.lam"]["leaves"] == 11
    assert accepted["s73.ref.lam"]["content_sha256"] == (
        "919220ab9ae019d9925b28ca8252d03426fd30d9ae2d4a7251bcdd7712a57796"
    )
    assert accepted["s73.ref.bar"]["units"] == 213
    assert accepted["s73.ref.bar"]["leaves"] == 12
    assert accepted["s73.ref.bar"]["content_sha256"] == (
        "d4c9c68ffd67e17316fd954895640a168de528a9d47d4f8ee6ab082534d0c5a7"
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.7")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-13"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.8")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.8")
    )
    assert decision["revisions"][:34] + decision["revisions"][37:] == prior["revisions"]
    reviewed = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == reviewed[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.13.0"
        for item in current["datasets"][-3:]
    )


def test_growth_v069_rejects_wrong_proposal_count(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert growth.COUNTS[41] == "forty-one"
    version = "v0.6.9"
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    reference_count = len(order) - alternatives
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes({"revisions": [], "decision": wave.prior_decision})
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )
    genesis = inputs.references[0].read_text()
    references: list[Path] = []
    for outline in order[: reference_count - 1]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}-short.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", "0" * 64, "Independent", "2026-12-19")
                )
                for key in wave.new_references
            }
        )
    )
    with pytest.raises(PermissionError, match=r"forty-one proposals in v0\.6\.9 order"):
        growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            reviews,
            prior,
            version,
        )


def test_v069_release_keeps_v068_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.8.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.9.json").read_bytes())
    assert current["software_version"] == "0.6.9"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.9"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.9/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.14.0",
        "0.2.0",
        "0.14.0",
        "0.14.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    accepted = {item["outline"]: item for item in structure["new_references"]}
    assert accepted["s73.ref.ezk"]["units"] == 1273
    assert accepted["s73.ref.ezk"]["leaves"] == 90
    assert accepted["s73.ref.ezk"]["content_sha256"] == (
        "0feab93b779df87856b9456953b009ad8c02e261b0af8b3f686adea2235a4162"
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.8")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-14"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.9")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.9")
    )
    assert decision["revisions"][:37] + decision["revisions"][38:] == prior["revisions"]
    reviewed = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == reviewed[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.14.0"
        for item in current["datasets"][-3:]
    )


def test_growth_v0610_rejects_wrong_proposal_count(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert growth.COUNTS[47] == "forty-seven"
    version = "v0.6.10"
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    reference_count = len(order) - alternatives
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes({"revisions": [], "decision": wave.prior_decision})
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )
    genesis = inputs.references[0].read_text()
    references: list[Path] = []
    for outline in order[: reference_count - 1]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}-short.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", "0" * 64, "Independent", "2026-12-19")
                )
                for key in wave.new_references
            }
        )
    )
    with pytest.raises(
        PermissionError, match=r"forty-seven proposals in v0\.6\.10 order"
    ):
        growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            reviews,
            prior,
            version,
        )


def test_v0610_release_keeps_v069_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.9.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.10.json").read_bytes())
    assert current["software_version"] == "0.6.10"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.10"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.10/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.15.0",
        "0.2.0",
        "0.15.0",
        "0.15.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    accepted = {item["outline"]: item for item in structure["new_references"]}
    assert accepted["s73.ref.hos"]["content_sha256"] == (
        "a4f59ab9a0712f456af41f3c498b279c8e444fe0e3c2c5d0f069a854746b9b86"
    )
    assert accepted["s73.ref.jol"]["content_sha256"] == (
        "0f81c7b1bf1cb1696ae1f573f44843e31fd3a1dc784597800e7d0e3a65a233e5"
    )
    assert accepted["s73.ref.amo"]["content_sha256"] == (
        "d693f54f39d0adb65d892464b01d505d2377ac69a8f0d6171488a28ced88d0fc"
    )
    assert accepted["s73.ref.jon"]["content_sha256"] == (
        "fe0f59f682674a0c970a06cf5b90536d5250839ed171130c9ffbd3de69245b02"
    )
    assert accepted["s73.ref.mic"]["content_sha256"] == (
        "fbd5ab71a8a6379274c2d81438604dda505d1e167d16cb09e562be0232d7e2de"
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.9")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-15"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.10")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.10")
    )
    assert decision["revisions"][:38] + decision["revisions"][44:] == prior["revisions"]
    reviewed = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == reviewed[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.15.0"
        for item in current["datasets"][-3:]
    )


def test_growth_v0611_rejects_wrong_proposal_count(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert growth.COUNTS[53] == "fifty-three"
    version = "v0.6.11"
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    reference_count = len(order) - alternatives
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes({"revisions": [], "decision": wave.prior_decision})
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )
    genesis = inputs.references[0].read_text()
    references: list[Path] = []
    for outline in order[: reference_count - 1]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}-short.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", "0" * 64, "Independent", "2026-12-19")
                )
                for key in wave.new_references
            }
        )
    )
    with pytest.raises(
        PermissionError, match=r"fifty-three proposals in v0\.6\.11 order"
    ):
        growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            reviews,
            prior,
            version,
        )


def test_growth_v0612_rejects_wrong_proposal_count(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert growth.COUNTS[55] == "fifty-five"
    version = "v0.6.12"
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    reference_count = len(order) - alternatives
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes({"revisions": [], "decision": wave.prior_decision})
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )
    genesis = inputs.references[0].read_text()
    references: list[Path] = []
    for outline in order[: reference_count - 1]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}-short.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", "0" * 64, "Independent", "2026-12-19")
                )
                for key in wave.new_references
            }
        )
    )
    with pytest.raises(
        PermissionError, match=r"fifty-five proposals in v0\.6\.12 order"
    ):
        growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            reviews,
            prior,
            version,
        )


def test_growth_v0613_rejects_wrong_proposal_count(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert growth.COUNTS[59] == "fifty-nine"
    version = "v0.6.13"
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    reference_count = len(order) - alternatives
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes({"revisions": [], "decision": wave.prior_decision})
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )
    genesis = inputs.references[0].read_text()
    references: list[Path] = []
    for outline in order[: reference_count - 1]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}-short.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", "0" * 64, "Independent", "2026-12-19")
                )
                for key in wave.new_references
            }
        )
    )
    with pytest.raises(
        PermissionError, match=r"fifty-nine proposals in v0\.6\.13 order"
    ):
        growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            reviews,
            prior,
            version,
        )


def test_growth_v0614_rejects_wrong_proposal_count(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert growth.COUNTS[63] == "sixty-three"
    version = "v0.6.14"
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    reference_count = len(order) - alternatives
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes({"revisions": [], "decision": wave.prior_decision})
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )
    genesis = inputs.references[0].read_text()
    references: list[Path] = []
    for outline in order[: reference_count - 1]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}-short.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", "0" * 64, "Independent", "2026-12-19")
                )
                for key in wave.new_references
            }
        )
    )
    with pytest.raises(
        PermissionError, match=r"sixty-three proposals in v0\.6\.14 order"
    ):
        growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            reviews,
            prior,
            version,
        )


def test_growth_v0615_rejects_wrong_proposal_count(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert growth.COUNTS[68] == "sixty-eight"
    version = "v0.6.15"
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    reference_count = len(order) - alternatives
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes({"revisions": [], "decision": wave.prior_decision})
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )
    genesis = inputs.references[0].read_text()
    references: list[Path] = []
    for outline in order[: reference_count - 1]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}-short.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", "0" * 64, "Independent", "2026-12-19")
                )
                for key in wave.new_references
            }
        )
    )
    with pytest.raises(
        PermissionError, match=r"sixty-eight proposals in v0\.6\.15 order"
    ):
        growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            reviews,
            prior,
            version,
        )


def test_growth_v0616_rejects_wrong_proposal_count(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert growth.COUNTS[75] == "seventy-five"
    version = "v0.6.16"
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    reference_count = len(order) - alternatives
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes({"revisions": [], "decision": wave.prior_decision})
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )
    genesis = inputs.references[0].read_text()
    references: list[Path] = []
    for outline in order[: reference_count - 1]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}-short.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", "0" * 64, "Independent", "2026-12-19")
                )
                for key in wave.new_references
            }
        )
    )
    with pytest.raises(
        PermissionError, match=r"seventy-five proposals in v0\.6\.16 order"
    ):
        growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            reviews,
            prior,
            version,
        )


def test_growth_v0617_rejects_wrong_proposal_count(
    inputs: Inputs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert growth.COUNTS[76] == "seventy-six"
    version = "v0.6.17"
    wave = growth_v.WAVES[version]
    order = growth_v.outlines(version)
    alternatives = len(bundle.ALTERNATIVES)
    reference_count = len(order) - alternatives
    prior = tmp_path / "prior-scope.json"
    baseline = ref.json_bytes({"revisions": [], "decision": wave.prior_decision})
    prior.write_bytes(baseline)
    monkeypatch.setitem(
        growth_v.WAVES,
        version,
        replace(wave, prior_scope_sha256=webc.digest(baseline)),
    )
    genesis = inputs.references[0].read_text()
    references: list[Path] = []
    for outline in order[: reference_count - 1]:
        book = ref.SUPPORTED_REFERENCES[outline]
        path = tmp_path / f"{book}-short.json"
        path.write_text(
            genesis.replace(ref.OUTLINE, outline).replace("GEN.", f"{book}.")
        )
        references.append(path)
    reviews = tmp_path / "reviews.json"
    reviews.write_bytes(
        ref.json_bytes(
            {
                key: asdict(
                    ref.Review("accepted", "0" * 64, "Independent", "2026-12-19")
                )
                for key in wave.new_references
            }
        )
    )
    with pytest.raises(
        PermissionError, match=r"seventy-six proposals in v0\.6\.17 order"
    ):
        growth_v.build(
            inputs.archive,
            references,
            inputs.alternatives,
            reviews,
            prior,
            version,
        )


def test_v0617_release_keeps_v0616_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.16.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.17.json").read_bytes())
    assert current["software_version"] == "0.6.17"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.17"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.17/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.22.0",
        "0.2.0",
        "0.22.0",
        "0.22.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    accepted = {item["outline"]: item for item in structure["new_references"]}
    assert accepted["s73.ref.rev"]["content_sha256"] == (
        "90ad475a574f1af6aec7dc0392d80522905beed30360e7316257a4cf7b76f939"
    )
    assert accepted["s73.ref.rev"]["units"] == 404
    assert accepted["s73.ref.rev"]["leaves"] == 41
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.16")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-22"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.17")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.17")
    )
    assert decision["revisions"][:72] + decision["revisions"][73:] == prior["revisions"]
    reviewed = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == reviewed[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.22.0"
        for item in current["datasets"][-3:]
    )


def test_v0616_release_keeps_v0615_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.15.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.16.json").read_bytes())
    assert current["software_version"] == "0.6.16"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.16"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.16/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.21.0",
        "0.2.0",
        "0.21.0",
        "0.21.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    accepted = {item["outline"]: item for item in structure["new_references"]}
    assert accepted["s73.ref.jas"]["content_sha256"] == (
        "7c9f66bdb7a90dc051ccf5cd75fa34c05b058108cacae268da9f10ae3accdc45"
    )
    assert accepted["s73.ref.jas"]["units"] == 108
    assert accepted["s73.ref.jas"]["leaves"] == 12
    assert accepted["s73.ref.1pe"]["content_sha256"] == (
        "ce65c11e756720f928f5be5878cc7383b94ad98d8cbbf8e90e0f446f29d5cf45"
    )
    assert accepted["s73.ref.1pe"]["units"] == 105
    assert accepted["s73.ref.1pe"]["leaves"] == 14
    assert accepted["s73.ref.2pe"]["content_sha256"] == (
        "4423a73abf9e36df5f5df7f89e9332551c8eb1bbb701d1d9aa9460bfbda3b07b"
    )
    assert accepted["s73.ref.2pe"]["units"] == 61
    assert accepted["s73.ref.2pe"]["leaves"] == 7
    assert accepted["s73.ref.1jn"]["content_sha256"] == (
        "ef56775bc963b234c75483ae23d7a194133444e804db3441bc1d3f9202b09642"
    )
    assert accepted["s73.ref.1jn"]["units"] == 105
    assert accepted["s73.ref.1jn"]["leaves"] == 14
    assert accepted["s73.ref.2jn"]["content_sha256"] == (
        "e7178894f213ac6eca80cfeee2dbc4903ddf9f6e4a2a200fb58bc0362853103c"
    )
    assert accepted["s73.ref.2jn"]["units"] == 13
    assert accepted["s73.ref.2jn"]["leaves"] == 4
    assert accepted["s73.ref.3jn"]["content_sha256"] == (
        "fcf038e53264631236a02c9e75383b025e10898f753a1261f7e5bf2e4a25871b"
    )
    assert accepted["s73.ref.3jn"]["units"] == 14
    assert accepted["s73.ref.3jn"]["leaves"] == 4
    assert accepted["s73.ref.jud"]["content_sha256"] == (
        "467a0a740ec0f086e41a22b13290e59c33d558cb03fa317acd1f4a766a9c7e35"
    )
    assert accepted["s73.ref.jud"]["units"] == 25
    assert accepted["s73.ref.jud"]["leaves"] == 5
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.15")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-21"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.16")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.16")
    )
    assert decision["revisions"][:65] + decision["revisions"][72:] == prior["revisions"]
    reviewed = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == reviewed[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.21.0"
        for item in current["datasets"][-3:]
    )


def test_v0615_release_keeps_v0614_pointers_and_binds_approval() -> None:
    """Bind frozen v0.6.15 manifest metadata; not live pyproject."""
    previous = json.loads((ROOT / "releases/v0.6.14.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.15.json").read_bytes())
    assert current["software_version"] == "0.6.15"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.15"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.15/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.20.0",
        "0.2.0",
        "0.20.0",
        "0.20.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    accepted = {item["outline"]: item for item in structure["new_references"]}
    assert accepted["s73.ref.1ti"]["content_sha256"] == (
        "01deb9b7cca4b8cb44f8099b07fe49f1046d5ac18f36d16a70425408e3e2ac1e"
    )
    assert accepted["s73.ref.1ti"]["units"] == 113
    assert accepted["s73.ref.1ti"]["leaves"] == 21
    assert accepted["s73.ref.2ti"]["content_sha256"] == (
        "c05f86d3759f029142a763d9d46600726790c903ef6307d8994ed73a74d4ae03"
    )
    assert accepted["s73.ref.2ti"]["units"] == 83
    assert accepted["s73.ref.2ti"]["leaves"] == 16
    assert accepted["s73.ref.tit"]["content_sha256"] == (
        "5f548f1ffa305016e1f7a1faab763a891b44ff3be926e3a7ce3a6bcb5641335a"
    )
    assert accepted["s73.ref.tit"]["units"] == 46
    assert accepted["s73.ref.tit"]["leaves"] == 9
    assert accepted["s73.ref.phm"]["content_sha256"] == (
        "c0b172bd1b5e2166ebb6d0ec3c57d7609b1532b630803ca2b34534934298d019"
    )
    assert accepted["s73.ref.phm"]["units"] == 25
    assert accepted["s73.ref.phm"]["leaves"] == 6
    assert accepted["s73.ref.heb"]["content_sha256"] == (
        "8d9e78c92d24ac98aaa36271f55bb23da3d51fc3ede6e0502fbcc0bee4faa1b1"
    )
    assert accepted["s73.ref.heb"]["units"] == 303
    assert accepted["s73.ref.heb"]["leaves"] == 41
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.14")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-20"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.15")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.15")
    )
    assert decision["revisions"][:60] + decision["revisions"][65:] == prior["revisions"]
    reviewed = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == reviewed[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.20.0"
        for item in current["datasets"][-3:]
    )


def test_v0614_release_keeps_v0613_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.13.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.14.json").read_bytes())
    assert current["software_version"] == "0.6.14"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.14"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.14/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.19.0",
        "0.2.0",
        "0.19.0",
        "0.19.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    accepted = {item["outline"]: item for item in structure["new_references"]}
    assert accepted["s73.ref.php"]["content_sha256"] == (
        "9fcd4a35fd7f81939c3362ee83cc9a5f6dd748c4be41bed64cb707e0ae635ee2"
    )
    assert accepted["s73.ref.php"]["units"] == 104
    assert accepted["s73.ref.php"]["leaves"] == 18
    assert accepted["s73.ref.col"]["content_sha256"] == (
        "77ae89c4ca7476cb8a1f0c238c872f531746247e43b2d3333eb103b9014bd650"
    )
    assert accepted["s73.ref.col"]["units"] == 95
    assert accepted["s73.ref.col"]["leaves"] == 15
    assert accepted["s73.ref.1th"]["content_sha256"] == (
        "41c92467f5e3ad7796918495a924fad386a1c544ab12601949489b48750e3e5a"
    )
    assert accepted["s73.ref.1th"]["units"] == 89
    assert accepted["s73.ref.1th"]["leaves"] == 10
    assert accepted["s73.ref.2th"]["content_sha256"] == (
        "be92c23edec91edcdb4f5480499e891692da9fba69bcd385e84e3424127d545f"
    )
    assert accepted["s73.ref.2th"]["units"] == 47
    assert accepted["s73.ref.2th"]["leaves"] == 8
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.13")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-19"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.14")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.14")
    )
    assert decision["revisions"][:56] + decision["revisions"][60:] == prior["revisions"]
    reviewed = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == reviewed[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.19.0"
        for item in current["datasets"][-3:]
    )


def test_v0613_release_keeps_v0612_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.12.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.13.json").read_bytes())
    assert current["software_version"] == "0.6.13"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.13"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.13/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.18.0",
        "0.2.0",
        "0.18.0",
        "0.18.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    accepted = {item["outline"]: item for item in structure["new_references"]}
    assert accepted["s73.ref.1co"]["content_sha256"] == (
        "218aa515b1d04a85bb1e7b05ca373cd10cfdc45c183bb2308efe8d2598aca939"
    )
    assert accepted["s73.ref.1co"]["units"] == 437
    assert accepted["s73.ref.1co"]["leaves"] == 34
    assert accepted["s73.ref.2co"]["content_sha256"] == (
        "893450e8f5a4883bf970b819d5bad8ec5cc44e24be7fd61ab2021556495399fd"
    )
    assert accepted["s73.ref.2co"]["units"] == 257
    assert accepted["s73.ref.2co"]["leaves"] == 22
    assert accepted["s73.ref.gal"]["content_sha256"] == (
        "a70feafcb399bce12e5e34674e5162a813ce5b456fb357924d3caca4dcee028a"
    )
    assert accepted["s73.ref.gal"]["units"] == 149
    assert accepted["s73.ref.gal"]["leaves"] == 14
    assert accepted["s73.ref.eph"]["content_sha256"] == (
        "25682d5bc4e70b5f78482de98329f691f90978bc039b9528a1fd49eeda3fe02e"
    )
    assert accepted["s73.ref.eph"]["units"] == 155
    assert accepted["s73.ref.eph"]["leaves"] == 14
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.12")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-18"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.13")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.13")
    )
    assert decision["revisions"][:52] + decision["revisions"][56:] == prior["revisions"]
    reviewed = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == reviewed[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.18.0"
        for item in current["datasets"][-3:]
    )


def test_v0612_release_keeps_v0611_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.11.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.12.json").read_bytes())
    assert current["software_version"] == "0.6.12"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.12"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.12/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.17.0",
        "0.2.0",
        "0.17.0",
        "0.17.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    accepted = {item["outline"]: item for item in structure["new_references"]}
    assert accepted["s73.ref.act"]["content_sha256"] == (
        "402e35be26d6540cd27dafbf61694a63c24d026830cccc4b1ef8b4b848c37db8"
    )
    assert accepted["s73.ref.act"]["units"] == 1007
    assert accepted["s73.ref.act"]["leaves"] == 75
    assert accepted["s73.ref.rom"]["content_sha256"] == (
        "f65546d39286941f85502fab29b127980a85548de56daddc41a324c3ec573423"
    )
    assert accepted["s73.ref.rom"]["units"] == 434
    assert accepted["s73.ref.rom"]["leaves"] == 38
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.11")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-17"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.12")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.12")
    )
    assert decision["revisions"][:50] + decision["revisions"][52:] == prior["revisions"]
    reviewed = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == reviewed[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.17.0"
        for item in current["datasets"][-3:]
    )


def test_v0611_release_keeps_v0610_pointers_and_binds_approval() -> None:
    previous = json.loads((ROOT / "releases/v0.6.10.json").read_bytes())
    current = json.loads((ROOT / "releases/v0.6.11.json").read_bytes())
    assert current["software_version"] == "0.6.11"
    assert current["database_schema_version"] == previous["database_schema_version"]
    for key in ("connections_bundle", "relational_observatory", "growth_bundles"):
        assert current[key] == previous[key], key
    assert current["consolidation_audit"] == previous["consolidation_audit"]
    assert current["datasets"][:-3] == previous["datasets"]
    assert "pending_candidates" not in current
    wave = growth_v.WAVES["v0.6.11"]
    structure = current["structure_bundle"]
    assert structure["status"] == "approved-scoped"
    assert structure["builder"] == growth_v.__name__
    assert structure["manifest_url"] == (
        "https://github.com/jesuserro/sacra73/releases/download/v0.6.11/"
        "structure-manifest.json"
    )
    assert structure["prior_scope"] == previous["structure_bundle"]["approval"]
    assert structure["prior_scope_sha256"] == wave.prior_scope_sha256
    assert (
        structure["prior_scope_sha256"]
        == previous["structure_bundle"]["approval_sha256"]
    )
    assert structure["prior_decision"] == wave.prior_decision
    assert structure["prior_decision"] == previous["structure_bundle"]["decision"]
    assert structure["witness_sha256"] == ref.WITNESS[-1]
    assert structure["fingerprint_method_sha256"] == bundle.METHOD_SHA256
    assert [item["dataset_version"] for item in structure["datasets"]] == [
        "0.16.0",
        "0.2.0",
        "0.16.0",
        "0.16.0",
    ]
    assert [item["outline"] for item in structure["new_references"]] == list(
        wave.new_references
    )
    accepted = {item["outline"]: item for item in structure["new_references"]}
    assert accepted["s73.ref.nam"]["content_sha256"] == (
        "8df1167483337624456478e045b267c5588190e931096eb2ca8b64161020576c"
    )
    assert accepted["s73.ref.hab"]["content_sha256"] == (
        "5216ca71b3eade7e53615e1e32441ce62a236c0a5e1c8d590ba35eb821d3fb19"
    )
    assert accepted["s73.ref.zep"]["content_sha256"] == (
        "0009e758fd0c7065bffda1f79610a2599aee4c8e61d86d7e407594ceae2a6064"
    )
    assert accepted["s73.ref.hag"]["content_sha256"] == (
        "4009c3a35529126da373457138b6f0e2f9228ff0d5efaa39f6b7b7dae5e4bc11"
    )
    assert accepted["s73.ref.zec"]["content_sha256"] == (
        "3a29c0e63f937af16956d473586e56bdd959673880bace72c712143eabaf130f"
    )
    assert accepted["s73.ref.mal"]["content_sha256"] == (
        "202acadde58000d829b4255f0c2f7a15789c569cf4c3bdc02611e8dc52b87dad"
    )
    scope = (ROOT / "releases" / structure["prior_scope"]).read_bytes()
    assert webc.digest(scope) == structure["prior_scope_sha256"]
    prior = json.loads(scope)
    assert [item["outline"] for item in prior["revisions"]] == list(
        growth_v.outlines("v0.6.10")
    )
    approval = (ROOT / "releases" / structure["approval"]).read_bytes()
    assert webc.digest(approval) == structure["approval_sha256"]
    decision = json.loads(approval)
    assert decision["decision"] == structure["decision"] == "S73-20261219-GROWTH-16"
    assert decision["decision"] not in growth_v.previous_decisions("v0.6.11")
    assert decision["status"] == "approved-scoped"
    assert decision["sha256"]["structure-manifest.json"] == structure["manifest_sha256"]
    assert decision["sha256"]["SHA256SUMS"] == structure["checksums_sha256"]
    assert [item["outline"] for item in decision["revisions"]] == list(
        growth_v.outlines("v0.6.11")
    )
    assert decision["revisions"][:44] + decision["revisions"][50:] == prior["revisions"]
    reviewed = {item["outline"]: item for item in decision["revisions"]}
    for item in structure["new_references"]:
        for key in ("revision", "content_sha256", "reviewer", "reviewed_on"):
            assert item[key] == reviewed[item["outline"]][key]
    assert all(
        item["manifest_sha256"] == structure["manifest_sha256"]
        and item["manifest"] == structure["manifest_url"]
        and item["dataset_version"] == "0.16.0"
        for item in current["datasets"][-3:]
    )


_PRIVATE = Path.home() / ".local/share/sacra73"


def _historical_growth_paths() -> Path | None:
    required = (
        _PRIVATE
        / "webc/69d34bc4ecbc086aa966abc71ee1513ffe95dbfd5a3a410eddd7896b1b7c019b.zip",
        _PRIVATE / "director/v047-review/reviews.json",
        _PRIVATE / "director/v047-review/bundle/SHA256SUMS",
        _PRIVATE / "director-v05/v052-review/reviews.json",
        _PRIVATE / "director-v05/v052-review/build1/SHA256SUMS",
        _PRIVATE / "director-v05/v054-review/reviews.json",
        _PRIVATE / "director-v05/v054-review/build1/SHA256SUMS",
        _PRIVATE / "director-v06/v060-review/reviews.json",
        _PRIVATE / "director-v06/v060-review/build1/SHA256SUMS",
        _PRIVATE / "director-v06/v061-review/reviews.json",
        _PRIVATE / "director-v06/v061-review/build1/SHA256SUMS",
        ROOT / "releases/v0.4.6-structure-approval.json",
        ROOT / "releases/v0.4.7-structure-approval.json",
        ROOT / "releases/v0.5.2-structure-approval.json",
        ROOT / "releases/v0.5.4-structure-approval.json",
        ROOT / "releases/v0.6.0-structure-approval.json",
        ROOT / "releases/v0.6.1-structure-approval.json",
        _PRIVATE / "director-v06/v062-review/reviews.json",
        _PRIVATE / "director-v06/v062-review/build1/SHA256SUMS",
    )
    if all(path.exists() for path in required):
        return _PRIVATE
    return None


@pytest.mark.skipif(_historical_growth_paths() is None, reason="private growth inputs")
def test_historical_growth_bundles_match_published_bytes(tmp_path: Path) -> None:
    private = _historical_growth_paths()
    assert private is not None
    archive = (
        private
        / "webc/69d34bc4ecbc086aa966abc71ee1513ffe95dbfd5a3a410eddd7896b1b7c019b.zip"
    )
    director = private / "director"
    v052_private = private / "director-v05/v052-private/proposals"
    references = [
        director / "v041-candidates/genesis-reference-r1.json",
        director / "v045-reviewed/packet/john-reference-r2.json",
        director / "v045-reviewed/packet/psalms-reference-r2.json",
        director / "v045-reviewed/packet/daniel-reference-r2.json",
        director / "v046-review/refined-packet/exodus-reference-r1.json",
        director / "v046-review/refined-packet/matthew-reference-r1.json",
        director / "v047-review/wave-a/leviticus-reference-r1.json",
        director / "v047-review/wave-a/numbers-reference-r1.json",
        director / "v047-review/wave-a/deuteronomy-reference-r1.json",
        director / "v047-review/wave-b/mark-reference-r1.json",
        director / "v047-review/wave-b/luke-reference-r1.json",
    ]
    alternatives = [
        director / "v045-reviewed/packet/s73.alt.gen.narrative-of-promise-r2.json",
        director / "v045-reviewed/packet/s73.alt.jhn.signs-r2.json",
        director / "v045-reviewed/packet/s73.alt.psa.theme-refuge-r2.json",
    ]

    def compare(out: Path, published: Path) -> None:
        sums = published / "SHA256SUMS"
        for line in sums.read_text(encoding="utf-8").splitlines():
            digest, name = line.split(maxsplit=1)
            assert webc.digest((out / name.strip()).read_bytes()) == digest

    v047_out = tmp_path / "v047"
    files, _ = growth.build(
        archive,
        references,
        alternatives,
        director / "v047-review/reviews.json",
        ROOT / "releases/v0.4.6-structure-approval.json",
    )
    editorial.stage(v047_out, files)
    compare(v047_out, director / "v047-review/bundle")

    growth_refs = [
        *references,
        v052_private / "joshua-reference-r1.json",
        v052_private / "judges-reference-r1.json",
        v052_private / "ruth-reference-r1.json",
    ]
    v052_out = tmp_path / "v052"
    files, _ = growth_iii.build(
        archive,
        growth_refs,
        alternatives,
        private / "director-v05/v052-review/reviews.json",
        ROOT / "releases/v0.4.7-structure-approval.json",
    )
    editorial.stage(v052_out, files)
    compare(v052_out, private / "director-v05/v052-review/build1")

    v054_private = private / "director-v05/v054-private"
    v054_refs = [
        *growth_refs,
        v054_private / "e1/1samuel-reference-r1.json",
        v054_private / "e1/2samuel-reference-r1.json",
        v054_private / "e2/1kings-reference-r1.json",
        v054_private / "e2/2kings-reference-r1.json",
    ]
    v054_out = tmp_path / "v054"
    files, _ = growth_iv.build(
        archive,
        v054_refs,
        alternatives,
        private / "director-v05/v054-review/reviews.json",
        ROOT / "releases/v0.5.2-structure-approval.json",
    )
    editorial.stage(v054_out, files)
    compare(v054_out, private / "director-v05/v054-review/build1")

    v060_private = private / "director-v06/v060-private/proposals"
    v060_refs = [
        *v054_refs,
        v060_private / "1chronicles-reference-r1.json",
        v060_private / "2chronicles-reference-r1.json",
        v060_private / "ezra-reference-r1.json",
        v060_private / "nehemiah-reference-r1.json",
    ]
    v060_out = tmp_path / "v060"
    files, _ = growth_v.build(
        archive,
        v060_refs,
        alternatives,
        private / "director-v06/v060-review/reviews.json",
        ROOT / "releases/v0.5.4-structure-approval.json",
        "v0.6.0",
    )
    editorial.stage(v060_out, files)
    compare(v060_out, private / "director-v06/v060-review/build1")

    v061_private = private / "director-v06/v061-private/proposals"
    v061_refs = [
        *v060_refs,
        v061_private / "tobit-reference-r1.json",
        v061_private / "judith-reference-r1.json",
        v061_private / "esther-reference-r1.json",
    ]
    v061_out = tmp_path / "v061"
    files, _ = growth_v.build(
        archive,
        v061_refs,
        alternatives,
        private / "director-v06/v061-review/reviews.json",
        ROOT / "releases/v0.6.0-structure-approval.json",
        "v0.6.1",
    )
    editorial.stage(v061_out, files)
    compare(v061_out, private / "director-v06/v061-review/build1")

    v062_private = private / "director-v06/v062-private/proposals"
    v062_refs = [
        *v061_refs,
        v062_private / "1maccabees-reference-r1.json",
        v062_private / "2maccabees-reference-r1.json",
    ]
    v062_out = tmp_path / "v062"
    files, _ = growth_v.build(
        archive,
        v062_refs,
        alternatives,
        private / "director-v06/v062-review/reviews.json",
        ROOT / "releases/v0.6.1-structure-approval.json",
        "v0.6.2",
    )
    editorial.stage(v062_out, files)
    compare(v062_out, private / "director-v06/v062-review/build1")
