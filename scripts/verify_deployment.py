# SPDX-License-Identifier: Apache-2.0
"""Compare every page of a deployment with the local build, byte for byte.

Read-only. Any missing route, changed byte, wrong version or failed request
stops the check without a PASS record. Protected deployments go through the
native `vercel curl`; its diagnostics may name credentials, so they are never
printed or stored.
"""

import argparse
import hashlib
import json
import subprocess
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

MAX_TRANSFERS = 8  # simultaneous transfers inside one client process
DEFAULT_TRANSFERS = 4
BATCH = 65
REDIRECT = ("/read/", "/deep/")  # served as a platform redirect, not as its page
CURL = ("--silent", "--show-error", "--max-time", "45")


def routes(site: Path) -> dict[str, Path]:
    """Every HTML page, stylesheet and version.json, except the redirected page."""
    found: dict[str, Path] = {}
    for path in sorted(site.rglob("*")):
        name = path.relative_to(site).as_posix()
        if path.is_file() and (
            path.suffix in {".html", ".css"} or name == "version.json"
        ):
            found["/" + name.removesuffix("index.html")] = path
    if "/version.json" not in found or found.pop(REDIRECT[0], None) is None:
        raise ValueError("the site has no version.json or no /read/ page")
    return found


def sample(found: dict[str, Path], size: int) -> dict[str, Path]:
    """Same routes every time: version, styles, largest pages, then an even spread."""
    if not 1 <= size <= len(found):
        raise ValueError("sample size is outside the route list")
    fixed = [r for r in found if r == "/version.json" or r.endswith(".css")]
    pages = sorted(
        found.keys() - set(fixed), key=lambda r: (-found[r].stat().st_size, r)
    )
    large, rest = pages[: size // 4], sorted(pages[size // 4 :])
    need = size - len(fixed) - len(large)
    spread = [rest[i * len(rest) // need] for i in range(need)] if need > 0 else []
    return {route: found[route] for route in [*fixed, *large, *spread][:size]}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_base(base: str, *, staged: bool) -> str:
    parts = urlsplit(base)
    host = parts.hostname or ""
    if (
        parts.scheme != "https"
        or parts.netloc != host
        or parts.path not in {"", "/"}
        or parts.query
        or parts.fragment
        or (staged and not host.endswith(".vercel.app"))
    ):
        raise ValueError("use the plain https origin of the deployment")
    return f"https://{host}"


class Client:
    """Native requests; a scope selects the protected `vercel curl` path."""

    def __init__(self, scope: str | None) -> None:
        self.head = ["curl"] if scope is None else ["vercel", "curl"]
        self.tail = [] if scope is None else ["--scope", scope, "--"]

    def run(self, url: str, *options: str) -> bytes:
        command = [*self.head, url, *self.tail, *CURL, *options]
        done = subprocess.run(command, capture_output=True, timeout=300, check=False)
        if done.returncode:
            raise RuntimeError(f"request failed with exit code {done.returncode}")
        return done.stdout

    def digests(self, urls: Sequence[str], transfers: int) -> list[str]:
        """One client process per batch: starting it costs more than a page."""
        with tempfile.TemporaryDirectory(prefix="s73-deploy-") as directory:
            files = [Path(directory) / str(index) for index in range(len(urls))]
            more = [
                option
                for file, url in zip(files[1:], urls[1:], strict=True)
                for option in ("--output", str(file), url)
            ]
            self.run(
                urls[0],
                *("--fail", "--fail-early", "--output", str(files[0])),
                *("--parallel", "--parallel-max", str(transfers), *more),
            )
            for file, url in zip(files, urls, strict=True):
                if not file.is_file():
                    raise RuntimeError(f"no response stored for {url}")
            return [digest(file) for file in files]

    def redirect(self, url: str) -> str:
        form = "%{http_code} %{redirect_url}"
        return self.run(url, "--output", "/dev/null", "--write-out", form).decode()


def verify(
    site: Path,
    base: str,
    commit: str,
    client: Client,
    *,
    transfers: int = DEFAULT_TRANSFERS,
    size: int | None = None,
) -> dict[str, object]:
    if not 1 <= transfers <= MAX_TRANSFERS:
        raise ValueError(f"transfers must be between 1 and {MAX_TRANSFERS}")
    found = routes(site)
    version = cast(dict[str, Any], json.loads(found["/version.json"].read_bytes()))
    preview = cast(dict[str, Any], version.get("preview") or {})
    if preview.get("commit") != commit:
        raise ValueError("the local build is not the expected commit")
    chosen = found if size is None else sample(found, size)
    checked: dict[str, str] = {}

    def check(batch: Sequence[str]) -> None:
        answers = client.digests([base + route for route in batch], transfers)
        for route, actual in zip(batch, answers, strict=True):
            if actual != digest(found[route]):
                raise RuntimeError(f"{route}: bytes differ from the local build")
            checked[route] = actual

    started = time.monotonic()
    # The wrong deployment stops here, before the other requests.
    check(["/version.json"])
    rest = [route for route in chosen if route != "/version.json"]
    for index in range(0, len(rest), BATCH):
        check(rest[index : index + BATCH])
    if checked.keys() != chosen.keys():
        raise RuntimeError("the checked routes differ from the route list")
    origin, target = REDIRECT
    if client.redirect(base + origin) != f"308 {base}{target}":
        raise RuntimeError(f"{origin}: expected a 308 redirect to {target}")
    return {
        "status": "PASS" if size is None else "SAMPLE",
        "deployment": base,
        "commit": commit,
        "transfers": transfers,
        "seconds": round(time.monotonic() - started, 1),
        "redirect": list(REDIRECT),
        "routes": [{"route": r, "sha256": checked[r]} for r in sorted(checked)],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="local build directory")
    parser.add_argument("deployment", help="https origin, without a path")
    parser.add_argument("--commit", required=True, help="expected build commit")
    parser.add_argument("--scope", help="Vercel scope of a protected deployment")
    parser.add_argument("--transfers", type=int, default=DEFAULT_TRANSFERS)
    parser.add_argument("--sample", type=int, help="timing subset; never a PASS")
    parser.add_argument("--output", type=Path, required=True, help="new JSON record")
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("the output record already exists")
    base = check_base(args.deployment, staged=args.scope is not None)
    record = verify(
        args.site,
        base,
        args.commit,
        Client(args.scope),
        transfers=args.transfers,
        size=args.sample,
    )
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(record, indent=2) + "\n")
    print(record["status"], record["deployment"], record["seconds"], "s")


if __name__ == "__main__":
    main()
