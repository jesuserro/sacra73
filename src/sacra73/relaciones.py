# SPDX-License-Identifier: Apache-2.0
"""Append pinned passages to existing Atlas places after the Bethany batch."""

from sacra73 import atlas_append, betania

BATCH = atlas_append.Batch(
    name="relaciones",
    source=("s73.relaciones", "1"),
    schema="s73.relaciones/1",
    approval_schema="s73.relaciones-approval/1",
    approval_format="postgis-relaciones",
    proposal_sha256="3036294bbbfd37b2c516976cdb55ee9f2be694d9d66fd0641257003ccf5aedd9",
    rows_sha256="58f47c78c8220e2020cf42c38b53321fdbf6330b12528f1fd3cdc3c355acc8ef",
    scope_path="releases/v0.14.5-relaciones-scope.json",
    prior={
        "characters_sha256": (
            "f480bdc3121f7dc59b10104a3085b82c409fb697dd63b00a9336ee5f1f3ecb2f"
        ),
        "events_sha256": (
            "21ef883047a83218aa71afa848e3b11ca7a164e8486582d0bcc2260e2240b53b"
        ),
        "places_sha256": (
            "fbe060f5c15d55869c8a8d06d6c236b47aed8b223338d689f304adf36ac51dc2"
        ),
    },
    person_ids=(),
    event_ids=(),
    place_ids=(),
    after=(*betania.BATCH.after, betania.BATCH),
    passages=(
        ("betania-cerca-de-jerusalen", 3),
        ("betania-cerca-de-jerusalen", 4),
        ("betania-cerca-de-jerusalen", 5),
        ("betania-cerca-de-jerusalen", 6),
        ("betania-cerca-de-jerusalen", 7),
        ("jerusalen", 3),
        ("jerusalen", 4),
        ("jerusalen", 5),
        ("cana", 4),
        ("cafarnaum", 2),
    ),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
