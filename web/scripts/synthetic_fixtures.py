# SPDX-License-Identifier: Apache-2.0
"""Write the invented, deterministic inputs for the public synthetic web build.

Every string below is invented for testing and is marked as synthetic. Only the
project-owned CC0 book catalogue (src/sacra73/books.tsv) is read. No Scripture
wording, no third-party outline and no private input is used or downloaded.
The output directory must be outside the repository.
"""

import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MARK = "[SINTÉTICO]"
FILES = (
    "payload.json",
    "canonical-outline.json",
    "webc-outline.json",
    "webc-usfm.zip",
    "deep-index.json",
    "deep-editorial.json",
)
# Edition-native codes retained by the reader (canonical EST and DAN).
TORRES_NATIVE = {"EST": "ESG", "DAN": "DAG"}
# Chapter and verse shape: enough to exercise every route and check.
CHAPTERS = {"PSA": 23, "SNG": 2}
VERSES = {("JHN", 1): 6, ("SNG", 1): 5}
MERGED = {("SNG", 1): (3, 4)}


def catalogue():
    rows = [line.split("\t") for line in (ROOT / "src/sacra73/books.tsv").read_text(
        encoding="utf-8"
    ).splitlines()]
    codes = [row[0] for row in rows]
    maccabees = ["1MA", "2MA"]
    order = [code for code in codes if code not in maccabees]
    order[order.index("EST") + 1:order.index("EST") + 1] = maccabees
    return codes, order


def labels(code, chapter):
    count = VERSES.get((code, chapter), 2)
    merged = MERGED.get((code, chapter))
    result = []
    number = 1
    while number <= count:
        if merged and number == merged[0]:
            result.append((f"{merged[0]}-{merged[1]}", number))
            number = merged[1] + 1
            continue
        result.append((str(number), number))
        number += 1
    return result


def witness(codes, edition):
    books = []
    for position, code in enumerate(codes, 1):
        native = TORRES_NATIVE.get(code, code) if edition == "torres" else code
        chapters = []
        for chapter in range(1, CHAPTERS.get(code, 1) + 1):
            verses = [
                {
                    "label": label,
                    "locator": f"{native}.{chapter}.{number}",
                    "wording": (
                        f"{MARK} Texto inventado {native} {chapter}:{label}; "
                        "no es texto bíblico."
                        if edition == "torres"
                        else f"{MARK} Invented text {native} {chapter}:{label}; "
                        "not Scripture."
                    ),
                }
                for label, number in labels(code, chapter)
            ]
            item = {"label": str(chapter), "verses": verses}
            if edition == "webc":
                item["structural"] = (
                    [
                        {
                            "kind": "psalm-superscription",
                            "locator": f"PSA.{chapter}.u{chapter}",
                            "marker": "d",
                            "wording": f"{MARK} Invented superscription {chapter}.",
                        }
                    ]
                    if code == "PSA" and chapter in (3, 23)
                    else []
                )
            chapters.append(item)
        book = {"code": native, "position": position, "chapters": chapters}
        if edition == "torres":
            book["title_usfm_h"] = f"{MARK} Título inventado {native}"
        else:
            book["native_usfm"] = native
        books.append(book)
    return {"corpus": {"books": books}}


def payload(codes):
    return {
        "reader_schema_version": 1,
        "synthetic": True,
        "witnesses": {"torres": witness(codes, "torres"), "webc": witness(codes, "webc")},
    }


def canonical(order, webc):
    books = {book["code"]: book for book in webc["corpus"]["books"]}
    rows = []
    for code in order:
        verses = [v["locator"] for c in books[code]["chapters"] for v in c["verses"]]
        root = f"s73.syn.{code.lower()}"
        rows.append({
            "id": root, "parent": None,
            "titles": {"es": f"{MARK} Libro inventado {code}"},
            "native_locators": [verses[0], verses[-1]],
        })
        # One book reaches the maximum depth of four levels.
        depth = 4 if code == "JHN" else 2
        parent = root
        for level in range(2, depth + 1):
            node = f"{parent}.{level:03d}"
            rows.append({
                "id": node, "parent": parent,
                "titles": {"es": f"{MARK} Sección inventada {code} {level}"},
                "native_locators": verses[: max(1, len(verses) - level + 1)],
            })
            parent = node
    return rows


def native_outline():
    lines = [
        ("PSA", "ms1", "\\ms1 [SYNTHETIC] Invented book heading"),
        ("PSA", "d", "\\d [SYNTHETIC] superscription marker"),
        ("DAN", "s1", "\\s1 [SYNTHETIC] Invented inferred heading"),
        ("GEN", "ip", "\\ip [SYNTHETIC] Invented introduction \\f + \\ft note\\f*"),
    ]
    files = {}
    markers = []
    for book, code, line in lines:
        data = files.setdefault(book, bytearray(b"\\id " + book.encode() + b"\n"))
        start = len(data)
        data += line.encode() + b"\n"
        markers.append({"book": book, "code": code, "start_byte": start,
                        "end_byte": len(data) - 1})
    sections = [
        {"id": "PSA:ms1:1", "kind": "section-heading", "marker_position": 1,
         "parent_position": None, "position": 1},
        {"id": "PSA:d:3", "kind": "structural-anchor", "marker_position": 2,
         "parent_position": 1, "position": 2},
        {"id": "DAN:s1:1", "kind": "section-heading", "marker_position": 3,
         "parent_position": None, "position": 3},
        {"id": "GEN:ip:1", "kind": "introduction", "marker_position": 4,
         "parent_position": None, "position": 4},
    ]
    passages = [
        {"id": "syn/PSA:ms1:1", "spans": [{"locator": "PSA.1.1"}, {"locator": "PSA.2.2"}]},
        {"id": "syn/PSA:d:3", "spans": [{"locator": "PSA.3.u3"}]},
        {"id": "syn/DAN:s1:1", "spans": [{"locator": "DAN.1.1"}, {"locator": "DAN.1.2"}]},
    ]
    links = [
        {"section_id": "PSA:ms1:1", "passage_id": "syn/PSA:ms1:1",
         "start_basis": "explicit", "end_basis": "explicit"},
        {"section_id": "PSA:d:3", "passage_id": "syn/PSA:d:3",
         "start_basis": "explicit", "end_basis": "explicit"},
        {"section_id": "DAN:s1:1", "passage_id": "syn/DAN:s1:1",
         "start_basis": "explicit", "end_basis": "inferred"},
    ]
    outline = {"synthetic": True, "sections": sections, "links": links,
               "passages": passages, "markers": markers}
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_STORED) as target:
        for book, data in sorted(files.items()):
            info = zipfile.ZipInfo(f"00-{book}eng-web-c.usfm", (2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            target.writestr(info, bytes(data))
    return outline, archive.getvalue()


def deep(torres):
    tiers = ("facsimile_visual", "ocr_concordant", "pending")
    fichas = {
        "JHN.1": {
            "native_locator": "JHN.1",
            "paratext": [
                {"kind": "printed_chapter_argument", "label": "Argumento",
                 "transcription": f"{MARK} Argumento inventado.", "in_digital_usfm": False,
                 "facsimile": "p. 0 (sintética)"},
            ],
            "printed_references": ["p. 0 (sintética)"],
            "observations": f"{MARK} Observación inventada.",
        },
        "SNG.1": {
            "native_locator": "SNG.1",
            "paratext": [
                {"kind": "chapter_label", "label": "Capítulo",
                 "transcription": f"{MARK} CAP. I", "in_digital_usfm": True,
                 "source": "fixture"},
                {"kind": "printed_internal_section", "label": "§ 1",
                 "transcription": f"{MARK} Primera parte", "in_digital_usfm": False,
                 "locator": "SNG.1.1", "locator_end": "SNG.1.2", "verse_range": "1–2",
                 "crosschecked": "Cotejo inventado"},
                {"kind": "printed_internal_section", "label": "§ 2",
                 "transcription": f"{MARK} Segunda parte", "in_digital_usfm": False,
                 "locator": "SNG.1.3", "locator_end": "SNG.1.5"},
                {"kind": "printed_note_reference", "label": "Nota",
                 "in_digital_usfm": False, "locator": "SNG.1.9",
                 "description": f"{MARK} Ancla sin versículo nativo."},
            ],
            "printed_references": [],
            "observations": "",
        },
        "PSA.22": {
            "native_locator": "PSA.22",
            "paratext": [
                {"kind": "printed_section_heading", "label": "Encabezado",
                 "transcription": f"{MARK} Encabezado inventado", "in_digital_usfm": False,
                 "locator": "PSA.22.2"},
            ],
            "printed_references": [],
            "observations": "",
        },
        "ESG.1": {
            "native_locator": "ESG.1",
            "paratext": [
                {"kind": "chapter_label", "label": "Capítulo",
                 "transcription": f"{MARK} CAP. I", "in_digital_usfm": True},
            ],
            "printed_references": [],
            "observations": "",
        },
    }
    chapters = []
    index = 0
    for book in torres["corpus"]["books"]:
        for chapter in book["chapters"]:
            key = f"{book['code']}.{chapter['label']}"
            chapters.append({"chapter_key": key, "coverage_tier": tiers[index % 3],
                             "deep_reader_ficha": key in fichas})
            index += 1
    return {"schema_version": 1, "synthetic": True, "chapters": chapters,
            "fichas": fichas}


def editorial():
    return {
        "schema_version": 1,
        "pilot_revision": "synthetic",
        "fichas": {
            "JHN.1": {
                "citation": "Jn",
                "intro": f"{MARK} Propuesta editorial inventada.",
                "note": f"{MARK} Nota editorial inventada.",
                "ranges": [
                    {"start": 1, "end": 2, "title": f"{MARK} Rango A"},
                    {"start": 3, "end": 4, "title": f"{MARK} Rango B"},
                    {"start": 5, "end": 6, "title": f"{MARK} Rango C"},
                ],
            }
        },
    }


def encode(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def build():
    codes, order = catalogue()
    source = payload(codes)
    outline, archive = native_outline()
    return {
        "payload.json": encode(source),
        "canonical-outline.json": encode(canonical(order, source["witnesses"]["webc"])),
        "webc-outline.json": encode(outline),
        "webc-usfm.zip": archive,
        "deep-index.json": encode(deep(source["witnesses"]["torres"])),
        "deep-editorial.json": encode(editorial()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory outside the repository")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(ROOT):
        parser.error("Output must be outside the repository.")
    output.mkdir(parents=True, exist_ok=True)
    for name, data in build().items():
        (output / name).write_bytes(data)
        print(f"{hashlib.sha256(data).hexdigest()}  {name}")


if __name__ == "__main__":
    main()
