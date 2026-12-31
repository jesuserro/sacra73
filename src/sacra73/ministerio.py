# SPDX-License-Identifier: Apache-2.0
"""Append the pinned early-ministry Atlas identities after the childhood batch."""

from sacra73 import atlas_append, infancia

BATCH = atlas_append.Batch(
    name="ministerio",
    source=("s73.ministerio", "1"),
    schema="s73.ministerio/1",
    approval_schema="s73.ministerio-approval/1",
    approval_format="postgis-ministerio",
    proposal_sha256="1a311364aa68020e07b8c13d563f3379231bcab8e4d0a5aec82119aabf7d71fb",
    rows_sha256="f1f39607ba97402ec8a907d3669e5b46dea8680b4b57ffa7ae455666b7893f86",
    scope_path="releases/v0.14.2-ministerio-scope.json",
    prior={
        "characters_sha256": (
            "df6d3132833099b86dcfa3aee350ce242e9bf589357945e53dd6827e9896b8b7"
        ),
        "events_sha256": (
            "d15b437e768c3cbad0c3d3a78baa8130a363706afde03dc1044651815ba0420c"
        ),
        "places_sha256": (
            "88d3e6cdc1bfc37b8fed12b408d69c0704722db89045d32ea5e9725ea175a2f2"
        ),
    },
    person_ids=(
        "andrew",
        "james-zebedee",
        "john-zebedee",
        "philip",
        "nathanael",
        "nicodemus",
    ),
    event_ids=(
        "tentaciones-de-jesus",
        "llamada-junto-al-mar",
        "primeros-discipulos-segun-juan",
        "bodas-de-cana",
        "dialogo-con-nicodemo",
    ),
    place_ids=("cana", "betsaida", "sicar"),
    after=(infancia.BATCH,),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
