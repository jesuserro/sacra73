# SPDX-License-Identifier: Apache-2.0
"""Offline checks of the deployment verifier with an invented site and client."""

import importlib.util
import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/verify_deployment.py"
SPEC = importlib.util.spec_from_file_location("verify_deployment", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
deploy: Any = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deploy)

COMMIT = "a" * 40
BASE = "https://invented.vercel.app"


@pytest.fixture
def site(tmp_path: Path) -> Path:
    root = tmp_path / "site"
    pages = {f"read/webc/b{n:02}/index.html": "x" * (n + 1) for n in range(20)}
    preview = {"preview": {"commit": COMMIT, "build_id": "invented"}}
    files = {
        "index.html": "home",
        "read/index.html": "compatibility page",
        "deep/index.html": "index",
        "_astro/style.css": "css",
        "nested/version.json": "not the version route",
        "home-search.js": "script",
        "version.json": json.dumps(preview),
        **pages,
    }
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


class Served:
    """Answer curl from the local files, with optional damage."""

    digests = deploy.Client.digests
    redirect = deploy.Client.redirect

    def __init__(self, site: Path) -> None:
        self.site = site
        self.answer: str = f"308 {BASE}/deep/"
        self.changed: dict[str, bytes | None] = {}
        self.commands: list[list[str]] = []

    def run(self, url: str, *options: str) -> bytes:
        self.commands.append([url, *options])
        if "--write-out" in options:
            return self.answer.encode()
        outputs = [options[i + 1] for i, o in enumerate(options) if o == "--output"]
        urls = [url, *(o for o in options if o.startswith("https://"))]
        for output, address in zip(outputs, urls, strict=True):
            route = address.removeprefix(BASE)
            name = route[1:] + ("index.html" if route.endswith("/") else "")
            data = self.changed.get(route, (self.site / name).read_bytes())
            if data is not None:
                Path(output).write_bytes(data)
        return b""


def test_routes_cover_every_page_style_and_version(site: Path) -> None:
    found = deploy.routes(site)
    assert len(found) == 24
    assert {"/", "/deep/", "/_astro/style.css", "/version.json"} <= found.keys()
    # The redirected page is checked apart; scripts were never in this gate.
    assert not {"/read/", "/home-search.js", "/nested/version.json"} & found.keys()
    for name in ("read/index.html", "version.json"):
        (site / name).rename(site / "aside")
        with pytest.raises(ValueError, match=r"no version\.json or no /read/"):
            deploy.routes(site)
        (site / "aside").rename(site / name)


def test_sample_is_repeatable_and_mixed(site: Path) -> None:
    found = deploy.routes(site)
    chosen = list(deploy.sample(found, 12))
    assert chosen == list(deploy.sample(found, 12))
    assert len(chosen) == len(set(chosen)) == 12
    assert {"/version.json", "/_astro/style.css", "/read/webc/b19/"} <= set(chosen)
    for size in (0, 25):
        with pytest.raises(ValueError, match="sample size"):
            deploy.sample(found, size)


def test_every_route_is_compared_once(
    site: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(deploy, "BATCH", 10)
    client = Served(site)
    record = deploy.verify(site, BASE, COMMIT, client)
    assert record["status"] == "PASS" and record["transfers"] == 4
    assert [row["route"] for row in record["routes"]] == sorted(deploy.routes(site))
    # version.json alone, then batches of 10, 10 and 3, then the redirect.
    assert len(client.commands) == 5
    assert client.commands[0][0] == BASE + "/version.json"
    for command in client.commands[:-1]:
        assert command[command.index("--parallel-max") + 1] == "4"
    partial = deploy.verify(site, BASE, COMMIT, Served(site), size=6)
    assert partial["status"] == "SAMPLE" and len(partial["routes"]) == 6


@pytest.mark.parametrize("route", ["/version.json", "/read/webc/b07/"])
def test_changed_or_missing_response_is_refused(site: Path, route: str) -> None:
    client = Served(site)
    client.changed[route] = b"other"
    with pytest.raises(RuntimeError, match=f"{route}: bytes differ"):
        deploy.verify(site, BASE, COMMIT, client)
    client.changed[route] = None
    with pytest.raises(RuntimeError, match="no response stored"):
        deploy.verify(site, BASE, COMMIT, client)


def test_wrong_version_stops_before_the_other_requests(site: Path) -> None:
    client = Served(site)
    with pytest.raises(ValueError, match="expected commit"):
        deploy.verify(site, BASE, "b" * 40, client)
    assert client.commands == []
    client.changed["/version.json"] = b"{}"
    with pytest.raises(RuntimeError, match="bytes differ"):
        deploy.verify(site, BASE, COMMIT, client)
    assert len(client.commands) == 1


@pytest.mark.parametrize(
    "answer", ["200 ", f"307 {BASE}/deep/", "308 https://example.com/deep/", ""]
)
def test_read_route_must_redirect_to_the_index(site: Path, answer: str) -> None:
    client = Served(site)
    client.answer = answer
    with pytest.raises(RuntimeError, match="308 redirect"):
        deploy.verify(site, BASE, COMMIT, client)


@pytest.mark.parametrize("transfers", [0, -1, 9, 100])
def test_transfers_are_bounded(site: Path, transfers: int) -> None:
    client = Served(site)
    with pytest.raises(ValueError, match="between 1 and 8"):
        deploy.verify(site, BASE, COMMIT, client, transfers=transfers)
    assert client.commands == []


def test_only_a_plain_https_origin_is_accepted() -> None:
    assert deploy.check_base(BASE + "/", staged=True) == BASE
    assert deploy.check_base("https://sacra73.com", staged=False)
    for base, staged in (
        ("http://invented.vercel.app", True),
        ("https://user:pw@invented.vercel.app", True),
        (BASE + "/deep/", True),
        (BASE + "?x=1", True),
        ("https://sacra73.com", True),
        ("https://vercel.app.example.com", True),
    ):
        with pytest.raises(ValueError, match="https origin"):
            deploy.check_base(base, staged=staged)


def test_failures_never_show_client_diagnostics(
    site: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen: list[Sequence[str]] = []

    def fail(command: Sequence[str], **options: Any) -> Any:
        seen.append(command)
        assert options["capture_output"] and options["timeout"] <= 300
        return subprocess.CompletedProcess(command, 22, b"", b"header: s3cret-value")

    monkeypatch.setattr(subprocess, "run", fail)
    for scope, head in (("team", ["vercel", "curl"]), (None, ["curl"])):
        with pytest.raises(RuntimeError, match="exit code 22") as caught:
            deploy.verify(site, BASE, COMMIT, deploy.Client(scope))
        assert "s3cret" not in str(caught.value)
        assert list(seen[-1][: len(head)]) == head
        assert not [part for part in seen[-1] if "bypass" in part or "token" in part]
    printed = capsys.readouterr()
    assert "s3cret" not in printed.out + printed.err
