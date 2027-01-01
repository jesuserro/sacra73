# SPDX-License-Identifier: Apache-2.0
"""Append pinned public-ministry encounters and their links to existing places."""

from sacra73 import atlas_append, sicar

BATCH = atlas_append.Batch(
    name="encuentros",
    source=("s73.encuentros", "1"),
    schema="s73.encuentros/1",
    approval_schema="s73.encuentros-approval/1",
    approval_format="postgis-encuentros",
    proposal_sha256="33ae22fac03a651da370f33dfdb85c861e0d6ad2ff255c79b13d5262d18e17d3",
    rows_sha256="c7a13fb55802af0e0a4bfc51473ad84eeff6adc8d9753910989b978764c60430",
    scope_path="releases/v0.14.7-encuentros-scope.json",
    prior={
        "characters_sha256": (
            "f480bdc3121f7dc59b10104a3085b82c409fb697dd63b00a9336ee5f1f3ecb2f"
        ),
        "events_sha256": (
            "21ef883047a83218aa71afa848e3b11ca7a164e8486582d0bcc2260e2240b53b"
        ),
        "places_sha256": (
            "8a50a36aae41be8fe33aaf32469e4f9d8f0508bac13b8518c7e2fa70969824d3"
        ),
    },
    person_ids=(),
    event_ids=(
        "encuentro-con-la-samaritana",
        "curacion-en-la-piscina-de-jerusalen",
        "curacion-del-ciego-de-nacimiento",
        "confesion-de-pedro",
        "curacion-de-diez-leprosos",
    ),
    place_ids=(),
    after=(*sicar.BATCH.after, sicar.BATCH),
    passages=(
        ("sicar", 5),
        ("jerusalen", 6),
        ("templo-de-jerusalen", 4),
        ("samaria", 3),
    ),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
