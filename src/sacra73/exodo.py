# SPDX-License-Identifier: Apache-2.0
"""Append the pinned Exodus identities: Aaron, Horeb, Mount Sinai and two events."""

from sacra73 import atlas_append, encuentros

BATCH = atlas_append.Batch(
    name="exodo",
    source=("s73.exodo", "1"),
    schema="s73.exodo/1",
    approval_schema="s73.exodo-approval/1",
    approval_format="postgis-exodo",
    proposal_sha256="bdc1dcf6b2fb7c6aba968d37f81ebc77bac837ba326f0e27c4433cb83a064f27",
    rows_sha256="b302f0fc05fedc8de5619da009fcd4fe0adef7bc9ed04aec695e470a9450e7fd",
    scope_path="releases/v0.14.8-exodo-scope.json",
    prior={
        "characters_sha256": (
            "f480bdc3121f7dc59b10104a3085b82c409fb697dd63b00a9336ee5f1f3ecb2f"
        ),
        "events_sha256": (
            "ed470c4afcce41f403c84bc9893adfe98be1e2a66d480523821ea0589dd4f60b"
        ),
        "places_sha256": (
            "2654a10edc3bcdcb490010791a01c40c9a67613294e5a3e0c4177d05cc30eecf"
        ),
    },
    person_ids=("aaron",),
    event_ids=("zarza-ardiente", "alianza-y-ley-en-el-sinai"),
    place_ids=("horeb", "monte-sinai"),
    after=(*encuentros.BATCH.after, encuentros.BATCH),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
