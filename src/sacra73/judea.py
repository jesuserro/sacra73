# SPDX-License-Identifier: Apache-2.0
"""Append pinned Judea, Samaria and Horeb passages to existing Atlas places."""

from sacra73 import atlas_append, jerusalen

BATCH = atlas_append.Batch(
    name="judea",
    source=("s73.judea", "1"),
    schema="s73.judea/1",
    approval_schema="s73.judea-approval/1",
    approval_format="postgis-judea",
    proposal_sha256="8cb95199e495d9e99e84bf7094513c5902a7f330f21988f43b56bd0455d3a14b",
    rows_sha256="315d096b65ba3d2f9ca4adc78efcc6ec16ed70fcb3a71adb28981ea3dca86453",
    scope_path="releases/v0.14.13-judea-scope.json",
    prior={
        "characters_sha256": (
            "e9c4a34ce3f626972b0aeaf7d75538edc2d3646141ec78d41afdc1a9db67efab"
        ),
        "events_sha256": (
            "aec61f2bbd21f649bd885db149879e903b9d635bcbd1f7630abad217dbb4db41"
        ),
        "places_sha256": (
            "63f46780c2656a1f7e5c94c1f33586a21b61724a6b89a9e81c580ad5ae7749fa"
        ),
    },
    person_ids=(),
    event_ids=(),
    place_ids=(),
    after=(*jerusalen.BATCH.after, jerusalen.BATCH),
    passages=(
        ("judea", 3),
        ("judea", 4),
        ("judea", 5),
        ("judea", 6),
        ("judea", 7),
        ("judea", 8),
        ("samaria", 4),
        ("samaria", 5),
        ("samaria", 6),
        ("horeb", 3),
        ("horeb", 4),
        ("horeb", 5),
    ),
)

if __name__ == "__main__":
    atlas_append.main(BATCH, __doc__)
