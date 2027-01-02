# SPDX-License-Identifier: Apache-2.0
"""Append pinned Egypt and Horeb passages to existing Atlas places."""

from sacra73 import atlas_append, samuel

BATCH = atlas_append.Batch(
    name="egipto",
    source=("s73.egipto", "1"),
    schema="s73.egipto/1",
    approval_schema="s73.egipto-approval/1",
    approval_format="postgis-egipto",
    proposal_sha256="805059ea747887cf9559ec99a7470b23e099068e812780f35a1342dd825f0f6c",
    rows_sha256="81c4dce286a3c30432221077a400ab9594e8ccfccc9cb6c1a2c09e459681017a",
    scope_path="releases/v0.14.10-egipto-scope.json",
    prior={
        "characters_sha256": (
            "e9c4a34ce3f626972b0aeaf7d75538edc2d3646141ec78d41afdc1a9db67efab"
        ),
        "events_sha256": (
            "aec61f2bbd21f649bd885db149879e903b9d635bcbd1f7630abad217dbb4db41"
        ),
        "places_sha256": (
            "1df6880f4a1d47af263dc2c0c4d8509747119995aa3b719dc3e391d0b2bfa3f1"
        ),
    },
    person_ids=(),
    event_ids=(),
    place_ids=(),
    after=(*samuel.BATCH.after, samuel.BATCH),
    passages=(
        ("egipto", 2),
        ("egipto", 3),
        ("egipto", 4),
        ("egipto", 5),
        ("egipto", 6),
        ("egipto", 7),
        ("egipto", 8),
        ("egipto", 9),
        ("egipto", 10),
        ("egipto", 11),
        ("horeb", 2),
    ),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
