# SPDX-License-Identifier: Apache-2.0
"""Append the pinned Bethany and Jericho Atlas identities after the Galilee batch."""

from sacra73 import atlas_append, galilea, infancia, ministerio

BATCH = atlas_append.Batch(
    name="betania",
    source=("s73.betania", "1"),
    schema="s73.betania/1",
    approval_schema="s73.betania-approval/1",
    approval_format="postgis-betania",
    proposal_sha256="6735dbac174e867d1239ead01eb6d620c0b640bdaf9de12b7bbeb28e4ac1a0d5",
    rows_sha256="61705cbb131d47ad6cbabbd7e88cd5115eab5c213c9ea4960a3f9cc9dc9e37d2",
    scope_path="releases/v0.14.4-betania-scope.json",
    prior={
        "characters_sha256": (
            "8a8bd656ea88807364febaf3580ec08c35d262bc4a4ec203801c5167d36cd4d3"
        ),
        "events_sha256": (
            "7276fd65c27703ad52b2914d2a9e0153a414b1c00c617cffbc711a9c0a91e661"
        ),
        "places_sha256": (
            "8cf3984e9bf7dc6a2964274e44075c68fc0fc2691bf20ca88a9b1f7cf595bd30"
        ),
    },
    person_ids=(
        "lazarus-bethany",
        "martha",
        "mary-bethany",
        "thomas",
        "zacchaeus",
        "bartimaeus",
    ),
    event_ids=(
        "resurreccion-de-lazaro",
        "uncion-en-betania",
        "encuentro-con-zaqueo",
        "curacion-de-bartimeo",
        "entrada-en-jerusalen",
    ),
    place_ids=("jerico", "efrain", "betfage"),
    after=(infancia.BATCH, ministerio.BATCH, galilea.BATCH),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
