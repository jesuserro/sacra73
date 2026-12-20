# SPDX-License-Identifier: Apache-2.0
"""Generate the private Juan 1 editorial sidecar from the validated pilot commit.

The validated private preview (pilot commit PILOT_HEAD) embedded three Juan 1
editorial range titles and two notes in its source. Those titles follow the
printed 1883-1884 chapter argument closely, so they are kept out of the public
repository. This helper reads the two committed blobs from the operator's
existing pilot clone, verifies their checksums, and writes the same strings to
a private JSON file outside Git. The public build reads that file through
S73_DEEP_EDITORIAL and pins its SHA-256.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

PILOT_HEAD = "e4455fd6fc458c4f409de3b26c28544d0ad323c3"
BLOBS = {
    "web/src/deep.ts": (
        "e741bbc294f1defb459d6987ffe8ec39ab1781aef81b466a69c5995fca945286"
    ),
    "web/src/components/ChapterStructure.astro": (
        "b8a0470db8a88fdcfcac3f45e6da21fcc7b1d9d5d3fe802df7b97ec37a91aa8e"
    ),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(pilot, path):
    data = subprocess.check_output(
        ["git", "-C", str(pilot), "show", f"{PILOT_HEAD}:{path}"]
    )
    if sha(data) != BLOBS[path]:
        raise ValueError(f"Pilot blob checksum mismatch: {path}")
    return data.decode("utf-8")


def project(pilot):
    deep = blob(pilot, "web/src/deep.ts")
    structure = blob(pilot, "web/src/components/ChapterStructure.astro")
    block = deep.split("if (key === 'JHN.1') {", 1)[1].split("] as const;", 1)[0]
    ranges = [
        {"start": int(start), "end": int(end), "title": title}
        for start, end, title in re.findall(r"\[(\d+), (\d+), '([^']+)'\]", block)
    ]
    intro = re.search(
        r"chapter\.key === 'JHN\.1' \? <p class=\"muted\">(.+?)</p>", structure
    )
    note = re.search(
        r"chapter\.key === 'JHN\.1' && <p class=\"muted\">(.+?)</p>", structure
    )
    if len(ranges) != 3 or not intro or not note:
        raise ValueError("Unexpected pilot Juan 1 editorial block.")
    return {
        "schema_version": 1,
        "pilot_revision": PILOT_HEAD,
        "fichas": {
            "JHN.1": {
                "citation": "Jn",
                "intro": intro.group(1),
                "note": note.group(1),
                "ranges": ranges,
            }
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path, help="Clone containing PILOT_HEAD")
    parser.add_argument("output", type=Path, help="Private JSON outside Git")
    args = parser.parse_args()
    output = args.output.resolve()
    repository = Path(__file__).resolve().parents[2]
    if output.is_relative_to(repository):
        parser.error("Output must be outside the repository.")
    data = project(args.pilot)
    encoded = (
        json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()
    fd, temporary = tempfile.mkstemp(prefix=".editorial-", dir=output.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
        os.replace(temporary, output)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print(f"1 editorial ficha, 3 ranges; SHA-256 {sha(encoded)}")


if __name__ == "__main__":
    main()
