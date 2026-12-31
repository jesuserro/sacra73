# SPDX-License-Identifier: Apache-2.0
"""Append the pinned childhood Atlas identities (Matthew 1-2 and Luke 1-2)."""

from sacra73 import atlas_append

BATCH = atlas_append.Batch(
    name="infancia",
    source=("s73.infancia", "1"),
    schema="s73.infancia/1",
    approval_schema="s73.infancia-approval/1",
    approval_format="postgis-infancia",
    proposal_sha256="3531caf31fcd185aad157fc42e80e45917c893c923df17c346ef0618e80c89f1",
    rows_sha256="f4b56d44101adb7990d317f431ad14b0969fd04b2e57c4b94b69783e68807385",
    scope_path="releases/v0.14.1-infancia-scope.json",
    prior={
        "characters_sha256": (
            "b333bdb7ca50667868d984fb7443a445832e9a438e2195c2c0ee232e4e038ec2"
        ),
        "events_sha256": (
            "b94ec5bae9c5f92942de5b6e2f35813821aecf891e705ba58fd688859f127644"
        ),
        "places_sha256": (
            "bc2e6dfb9af2d413ae2b07abf82ffad907cb27fd44bd31cedaed4690223a211f"
        ),
    },
    person_ids=(
        "joseph-husband",
        "elizabeth",
        "zacharias",
        "simeon",
        "anna",
        "herod-great",
    ),
    event_ids=(
        "visitacion",
        "visita-de-los-magos",
        "presentacion-en-el-templo",
        "huida-a-egipto",
        "hallazgo-en-el-templo",
    ),
    place_ids=("egipto", "templo-de-jerusalen"),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
