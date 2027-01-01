# SPDX-License-Identifier: Apache-2.0
"""Append pinned Samuel, Saul, Goliath, the valley of Elah and two David events."""

from sacra73 import atlas_append, exodo

BATCH = atlas_append.Batch(
    name="samuel",
    source=("s73.samuel", "1"),
    schema="s73.samuel/1",
    approval_schema="s73.samuel-approval/1",
    approval_format="postgis-samuel",
    proposal_sha256="9889cacb3fe1a51f72f424d2596fab60060470bcec810dbee0a1832967fe709f",
    rows_sha256="cc48ab10dd3a6a3fb5669e49ece9547ac532aca15b1e340aa72ec45c7b2f3974",
    scope_path="releases/v0.14.9-samuel-scope.json",
    prior={
        "characters_sha256": (
            "1597e42fa8eaeb9853010dde2c9b1af6cad1c791141ce381a002a99f63a88434"
        ),
        "events_sha256": (
            "1c6ac95c4be6ef4354d27640308e235238976b5576523643b63cd6e8634640f1"
        ),
        "places_sha256": (
            "c74f67f9504379a0411fbb490e26c8db06c3f7672faca8da995257180a46c424"
        ),
    },
    person_ids=("samuel", "saul", "goliath"),
    event_ids=("uncion-de-david", "combate-de-david-y-goliat"),
    place_ids=("valle-de-ela",),
    after=(*exodo.BATCH.after, exodo.BATCH),
    passages=(("belen", 3),),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
