# SPDX-License-Identifier: Apache-2.0
"""Append the reviewed OpenBible.info geography pilot to existing Atlas places."""

from sacra73 import geography

SCOPE = geography.Scope(
    source="openbible-geography",
    proposal=("s73.openbible", "1"),
    checksum="a38e92e1b99e920bb420f25f28f1ab46870acc15a5b61e7930525693e5d39812",
    path="releases/v0.14.12-openbible-scope.json",
    license="CC BY 4.0",
    approval_schema="s73.openbible-approval/1",
    projection_schema="s73.openbible-projection/1",
    order=("judea", "samaria", "horeb"),
)
ROWS_SHA256 = "ac45f794216cc00d7f7ee6a23ceac695da2e93e04d8d80c106252686bd00eb2e"
REVISIONS_SHA256 = "20054172e45885e6b0e6c9c1904b400d5ba79d55fc8da16034a6f8c2f9315496"


def present(conn: geography.Connection) -> bool:
    """Only exempt the complete, scoped append from earlier layer comparisons."""
    locations, revisions, approvals = geography.state(conn, SCOPE)
    if not (locations or revisions or approvals):
        return False
    if (
        geography.rows_digest(locations) != ROWS_SHA256
        or geography.rows_digest(revisions) != REVISIONS_SHA256
        or len(approvals) != 1
        or approvals[0][:4] != (*SCOPE.proposal, "postgis-geography", SCOPE.license)
        or not str(approvals[0][4]).strip()
        or not str(approvals[0][6]).endswith(" " + SCOPE.checksum)
        or not str(approvals[0][6]).removesuffix(SCOPE.checksum).strip()
    ):
        raise ValueError("stored OpenBible geography conflicts with the exact revision")
    return True


if __name__ == "__main__":
    geography.main(SCOPE)
