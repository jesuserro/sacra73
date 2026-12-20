# SPDX-License-Identifier: Apache-2.0
"""Extract only approved auxiliary WEBC heading titles from pinned USFM bytes."""

import hashlib
import io
import json
import os
import sys
from pathlib import Path
from zipfile import ZipFile

PROFILES = Path(__file__).resolve().parents[1] / "profiles.json"


def profile():
    mode = os.environ.get("S73_MODE", "private")
    profiles = json.loads(PROFILES.read_bytes())
    if mode not in profiles:
        raise ValueError('S73_MODE must be "private" or "synthetic".')
    return profiles[mode]["sha256"]


def pinned(variable, digest):
    raw = Path(os.environ[variable]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"{variable} checksum mismatch")
    return raw


def titles():
    digests = profile()
    outline = json.loads(pinned("S73_WEBC_OUTLINE", digests["S73_WEBC_OUTLINE"]))
    archive = pinned("S73_WEBC_USFM", digests["S73_WEBC_USFM"])
    result = {}
    with ZipFile(io.BytesIO(archive)) as source:
        for section in outline["sections"]:
            if section["kind"] == "structural-anchor":
                continue
            marker = outline["markers"][section["marker_position"] - 1]
            (name,) = [
                name
                for name in source.namelist()
                if name.endswith(f"-{marker['book']}eng-web-c.usfm")
            ]
            line = source.read(name)[marker["start_byte"] : marker["end_byte"]]
            prefix = f"\\{marker['code']} ".encode()
            if not line.startswith(prefix):
                raise ValueError("Approved marker offset mismatch")
            title = line[len(prefix) :].split(b"\\f ", 1)[0].decode("utf-8").strip()
            if title and "\\" not in title:
                result[section["id"]] = title
    return result


if __name__ == "__main__":
    json.dump(titles(), sys.stdout, ensure_ascii=True)
