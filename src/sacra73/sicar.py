# SPDX-License-Identifier: Apache-2.0
"""Append pinned Sicar and Galilee passages to existing Atlas places."""

from sacra73 import atlas_append, relaciones

BATCH = atlas_append.Batch(
    name="sicar",
    source=("s73.sicar", "1"),
    schema="s73.sicar/1",
    approval_schema="s73.sicar-approval/1",
    approval_format="postgis-sicar",
    proposal_sha256="c3c21820ac0b985198b0f406aba3ea702b85f07d81709d6ac95a2594da57f492",
    rows_sha256="72c414287713d76139522ac76024d1ce377620d4389c93b23fdc5f6ab8b3410f",
    scope_path="releases/v0.14.6-sicar-scope.json",
    prior={
        "characters_sha256": (
            "f480bdc3121f7dc59b10104a3085b82c409fb697dd63b00a9336ee5f1f3ecb2f"
        ),
        "events_sha256": (
            "21ef883047a83218aa71afa848e3b11ca7a164e8486582d0bcc2260e2240b53b"
        ),
        "places_sha256": (
            "47f8e71b5f09287409acd287d6a315d532cfbe5afb3bc20c84431b7303d56956"
        ),
    },
    person_ids=(),
    event_ids=(),
    place_ids=(),
    after=(*relaciones.BATCH.after, relaciones.BATCH),
    passages=(
        ("sicar", 3),
        ("sicar", 4),
        ("samaria", 2),
        ("mar-de-galilea", 2),
        ("mar-de-galilea", 3),
        ("mar-de-galilea", 4),
        ("cafarnaum", 3),
        ("cafarnaum", 4),
        ("nazaret", 3),
        ("nazaret", 4),
        ("nazaret", 5),
    ),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
