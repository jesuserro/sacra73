# SPDX-License-Identifier: Apache-2.0
"""Append pinned Jerusalem and Temple passages to existing Atlas places."""

from sacra73 import atlas_append, egipto

BATCH = atlas_append.Batch(
    name="jerusalen",
    source=("s73.jerusalen", "1"),
    schema="s73.jerusalen/1",
    approval_schema="s73.jerusalen-approval/1",
    approval_format="postgis-jerusalen",
    proposal_sha256="1f913fcac383b7061ec3ff5dd4446179211ccc4fac211752ebab2f1ae8120d0b",
    rows_sha256="652052ec272558b2239bb9dd3a4dda2c887a37ec2c27500a40c4e5cf17ccb4fc",
    scope_path="releases/v0.14.11-jerusalen-scope.json",
    prior={
        "characters_sha256": (
            "e9c4a34ce3f626972b0aeaf7d75538edc2d3646141ec78d41afdc1a9db67efab"
        ),
        "events_sha256": (
            "aec61f2bbd21f649bd885db149879e903b9d635bcbd1f7630abad217dbb4db41"
        ),
        "places_sha256": (
            "5940f6666bb3afede33b5103c01bd104f90548dee9dc3a01c6c57c530bcc55f4"
        ),
    },
    person_ids=(),
    event_ids=(),
    place_ids=(),
    after=(*egipto.BATCH.after, egipto.BATCH),
    passages=(
        ("jerusalen", 7),
        ("jerusalen", 8),
        ("jerusalen", 9),
        ("jerusalen", 10),
        ("jerusalen", 11),
        ("jerusalen", 12),
        ("templo-de-jerusalen", 5),
        ("templo-de-jerusalen", 6),
        ("templo-de-jerusalen", 7),
        ("templo-de-jerusalen", 8),
        ("templo-de-jerusalen", 9),
        ("templo-de-jerusalen", 10),
    ),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
