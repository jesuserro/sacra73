# SPDX-License-Identifier: Apache-2.0
"""Compose configuration boundary between canonical and disposable projects.

Renders configuration only, without interpolation, env files or a Docker
daemon, so no credential value is read or expanded.
"""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
CANONICAL_PORT = "49340"


def config(file: str, *project: str) -> dict[str, Any]:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("COMPOSE_", "PG", "S73_"))
    }
    result = subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            "/dev/null",
            "-f",
            file,
            *project,
            "config",
            "--format",
            "json",
            "--no-interpolate",
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        timeout=60,
        check=False,
    )
    if result.returncode:
        pytest.fail(f"Compose config for {file} exited {result.returncode}")
    return json.loads(result.stdout)


def test_canonical_binds_only_fixed_loopback_port() -> None:
    # A port inherited from db/services.yml would be appended to this list.
    rendered = config("compose.yml")
    assert rendered["name"] == "sacra73-canonical"
    assert rendered["volumes"]["pgdata"] == {"name": "sacra73-canonical-pg19-postgis"}
    assert rendered["services"]["db"]["ports"] == [
        {
            "host_ip": "127.0.0.1",
            "mode": "ingress",
            "protocol": "tcp",
            "published": CANONICAL_PORT,
            "target": 5432,
        }
    ]
    assert "ports" not in rendered["services"]["migrate"]


def test_disposable_project_stays_dynamic() -> None:
    project = "sacra73-db-test-boundary"
    rendered = config("compose.test.yml", "-p", project)
    assert rendered["name"] == project
    assert rendered["volumes"]["pgdata"]["name"] == f"{project}_pgdata"
    assert not rendered["volumes"]["pgdata"].get("external")
    ports = rendered["services"]["db"]["ports"]
    assert ports == [
        {"host_ip": "127.0.0.1", "mode": "ingress", "protocol": "tcp", "target": 5432}
    ]
    assert "ports" not in rendered["services"]["migrate"]
