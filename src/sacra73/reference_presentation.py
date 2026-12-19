# SPDX-License-Identifier: Apache-2.0
"""Reorder published reference-outline artifacts into Catholic presentation order."""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import cast

from sacra73 import reference_outline as ref
from sacra73.catalogue import load_books

BOOK_ARTIFACTS = ("reference-outline.md", "reference-outline.json")
_ROOT_LINE = re.compile(
    rb"(?m)^- [^\r\n]*? `(s73\.ref\.[a-z0-9]+)` [^\r\n]*",
)
_MACCABEES = ("1MA", "2MA")


def presentation_book_ids(*, books_tsv: bytes | None = None) -> tuple[str, ...]:
    """Return 73 Catholic book IDs in official presentation order."""
    data = (
        books_tsv
        if books_tsv is not None
        else Path(__file__).with_name("books.tsv").read_bytes()
    )
    book_ids = [book["id"] for book in load_books(data)]
    for book_id in _MACCABEES:
        book_ids.remove(book_id)
    esther = book_ids.index("EST")
    book_ids[esther + 1 : esther + 1] = list(_MACCABEES)
    if len(book_ids) != 73:
        raise ValueError("expected exactly 73 presentation book IDs")
    return tuple(book_ids)


def presentation_outline_order(*, books_tsv: bytes | None = None) -> tuple[str, ...]:
    """Return the 73 reference root outline IDs in presentation order."""
    return tuple(
        f"s73.ref.{book_id.lower()}"
        for book_id in presentation_book_ids(books_tsv=books_tsv)
    )


def split_markdown_blocks(data: bytes) -> dict[str, bytes]:
    """Split a whole-Bible reference-outline Markdown file into book blocks."""
    nodes = list(_ROOT_LINE.finditer(data))
    if len(nodes) != 73:
        raise ValueError(f"expected 73 book roots, found {len(nodes)}")
    blocks: dict[str, bytes] = {}
    for index, node in enumerate(nodes):
        outline = node.group(1).decode()
        if outline in blocks:
            raise ValueError(f"duplicate book root: {outline}")
        end = nodes[index + 1].start() if index + 1 < len(nodes) else len(data)
        blocks[outline] = data[node.start() : end].rstrip(b"\r\n")
    return blocks


def markdown_header(data: bytes) -> bytes:
    nodes = list(_ROOT_LINE.finditer(data))
    if not nodes:
        raise ValueError("missing book roots in Markdown")
    return data[: nodes[0].start()]


def split_json_blocks(
    rows: Sequence[dict[str, object]],
) -> tuple[dict[str, list[dict[str, object]]], int]:
    """Split projected JSON rows into per-book blocks."""
    blocks: dict[str, list[dict[str, object]]] = {}
    current: str | None = None
    for row in rows:
        outline = str(row["id"])
        parent = row["parent"]
        if parent is None:
            current = outline
            if current in blocks:
                raise ValueError(f"duplicate book root: {current}")
            blocks[current] = []
        elif current is None or not outline.startswith(f"{current}."):
            raise ValueError("JSON rows are not grouped by book root")
        blocks[current].append(row)
    if len(blocks) != 73:
        raise ValueError(f"expected 73 book roots, found {len(blocks)}")
    return blocks, len(rows)


def load_json_blocks(path: Path) -> tuple[dict[str, list[dict[str, object]]], int]:
    loaded = json.loads(path.read_bytes(), object_pairs_hook=ref.unique_fields)
    if not isinstance(loaded, list):
        raise ValueError("reference-outline.json must be a top-level array")
    rows = cast(list[dict[str, object]], loaded)
    return split_json_blocks(rows)


def render_markdown(
    header: bytes,
    blocks: Mapping[str, bytes],
    order: Sequence[str],
) -> bytes:
    if set(blocks) != set(order) or len(order) != 73:
        raise ValueError("blocks and order must describe the same 73-book set")
    return header + b"\n\n".join(blocks[outline] for outline in order) + b"\n"


def render_json(
    blocks: Mapping[str, list[dict[str, object]]],
    order: Sequence[str],
) -> bytes:
    if set(blocks) != set(order) or len(order) != 73:
        raise ValueError("blocks and order must describe the same 73-book set")
    rows = [row for outline in order for row in blocks[outline]]
    return ref.json_bytes(rows)


def reorder_directory(
    source: Path, out: Path, *, books_tsv: bytes | None = None
) -> None:
    """Write canonical-order reference-outline Markdown and JSON under out."""
    if source.resolve() == out.resolve():
        raise ValueError("source and output directory must differ")
    order = presentation_outline_order(books_tsv=books_tsv)
    md_bytes = (source / BOOK_ARTIFACTS[0]).read_bytes()
    md_blocks = split_markdown_blocks(md_bytes)
    json_blocks, _ = load_json_blocks(source / BOOK_ARTIFACTS[1])
    header = markdown_header(md_bytes)
    rendered = {
        BOOK_ARTIFACTS[0]: render_markdown(header, md_blocks, order),
        BOOK_ARTIFACTS[1]: render_json(json_blocks, order),
    }
    out.mkdir(parents=True, exist_ok=True)
    for name, payload in rendered.items():
        (out / name).write_bytes(payload)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory with source outline files")
    parser.add_argument("out", type=Path, help="output directory")
    args = parser.parse_args(argv)
    reorder_directory(args.source, args.out)


if __name__ == "__main__":
    main()
