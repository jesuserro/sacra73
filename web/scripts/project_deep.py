# SPDX-License-Identifier: Apache-2.0
"""Generate the private deep-index input from the exact approved P2 revision."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

P2_HEAD = "cb5fa557091835e9254a93ba77a1c83f2873cf92"
MODULE = "src/sacra73/torres_amat_reader_deep.py"
MODULE_SHA = "5876a94cbf9c1adf593066599285007e3f2b742d239bdd6deb6b6ad1463304f9"
COVERAGE_SHA = "f981e15cc1808a9408f5be1de4ef2ee39aebb3b238ce8a40d749704e763fc4ee"
TIERS = {"facsimile_visual": 17, "ocr_concordant": 760, "pending": 557}
LAYER_FIELDS = (
    "kind", "label", "transcription", "scope", "crosschecked", "in_digital_usfm",
    "source", "locator", "locator_end", "verse_range", "description",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def printed_observations(key, text):
    """Retain the printed observations and remove external comparison sentences."""
    if "Scriptura" not in text:
        return text
    before, after = text.split("Scriptura", 1)
    if key == "PRO.14":
        # The comparison is between two independent printed observations.
        before += "Notas " + after.split(". Notas ", 1)[1]
    return before.strip()


def project(p2_worktree, coverage_path):
    module = subprocess.check_output(
        ["git", "-C", str(p2_worktree), "show", f"{P2_HEAD}:{MODULE}"]
    )
    coverage = coverage_path.read_bytes()
    if sha(module) != MODULE_SHA or sha(coverage) != COVERAGE_SHA:
        raise ValueError("Frozen P2 module or coverage checksum mismatch.")

    # The reviewed module is standalone. Read its committed bytes without
    # importing packages, writing __pycache__, or checking out another revision.
    namespace = {"__name__": "p2_frozen_deep"}
    exec(compile(module, MODULE, "exec"), namespace)
    fichas = namespace["deep_chapter_index"]()
    assets = namespace["facsimile_assets"]()
    chapters = [
        {key: row[key] for key in ("chapter_key", "coverage_tier", "deep_reader_ficha")}
        for row in json.loads(coverage)["chapters"]
    ]
    if (
        len(chapters) != 1334
        or len({row["chapter_key"] for row in chapters}) != 1334
        or Counter(row["coverage_tier"] for row in chapters) != TIERS
        or len(fichas) != 13
        or set(fichas) != {
            row["chapter_key"] for row in chapters if row["deep_reader_ficha"]
        }
    ):
        raise ValueError("Unexpected coverage or ficha inventory.")

    projected = {}
    for key, ficha in fichas.items():
        layers = []
        for layer in ficha["paratext"]:
            item = {field: layer[field] for field in LAYER_FIELDS if field in layer}
            for facsimile in ("facsimile", "note_body_facsimile"):
                if facsimile in layer:
                    item[facsimile] = layer[facsimile]["printed_reference"]
            layers.append(item)
        projected[key] = {
            "native_locator": ficha["native_locator"],
            "paratext": layers,
            "printed_references": [
                assets[key][field]
                for field in ("printed_reference", "continuation_printed_reference")
                if key in assets and field in assets[key]
            ],
            "observations": printed_observations(key, ficha.get("notes", "")),
        }
    return {
        "schema_version": 1,
        "p2_revision": P2_HEAD,
        "coverage_sha256": COVERAGE_SHA,
        "chapters": chapters,
        "fichas": projected,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("p2_worktree", type=Path)
    parser.add_argument("coverage", type=Path, help="Frozen coverage-catalog.json")
    parser.add_argument("output", type=Path, help="Private JSON outside Git")
    args = parser.parse_args()
    output = args.output.resolve()
    # Keep the actual projection outside the repository.
    repository = Path(__file__).resolve().parents[2]
    if output.is_relative_to(repository):
        parser.error("Output must be outside the repository.")
    data = project(args.p2_worktree, args.coverage)
    encoded = (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    fd, temporary = tempfile.mkstemp(prefix=".deep-", dir=output.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
        os.replace(temporary, output)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print(f"13 fichas, 1334 chapters; SHA-256 {sha(encoded)}")


if __name__ == "__main__":
    main()
