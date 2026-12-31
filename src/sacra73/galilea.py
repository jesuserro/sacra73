# SPDX-License-Identifier: Apache-2.0
"""Append the pinned Galilee Atlas identities after the early-ministry batch."""

from sacra73 import atlas_append, infancia, ministerio

BATCH = atlas_append.Batch(
    name="galilea",
    source=("s73.galilea", "1"),
    schema="s73.galilea/1",
    approval_schema="s73.galilea-approval/1",
    approval_format="postgis-galilea",
    proposal_sha256="79b41b77448bc78cc4bda1ddf72c84669227cc1cf6fa169a0b43682266955f64",
    rows_sha256="4769cd7686b9f5dea38f1e27ff7033e8e2b0b1c3c8a9aa81a5afa43f82542bb1",
    scope_path="releases/v0.14.3-galilea-scope.json",
    prior={
        "characters_sha256": (
            "a7cddbddd15f82d01492711c7703a47473653c372031a49a58d6e5eb2772518c"
        ),
        "events_sha256": (
            "c8516bb7878c1ac343bd9323ce1d4628c8f5969104ec400a48fd18fdd642474d"
        ),
        "places_sha256": (
            "0dad1517043f19054be5a3c8edc2f8d6f2792114619c81e13d84f48a65be4713"
        ),
    },
    person_ids=(
        "jairus",
        "mary-magdalene",
        "joanna",
        "susanna",
        "matthew",
    ),
    event_ids=(
        "hijo-de-un-funcionario-real",
        "hijo-de-la-viuda-de-nain",
        "tempestad-calmada",
        "hija-de-jairo",
        "multiplicacion-para-cinco-mil",
        "jesus-camina-sobre-el-mar",
    ),
    place_ids=("nain", "genesaret", "corozain"),
    after=(infancia.BATCH, ministerio.BATCH),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
