# SPDX-License-Identifier: Apache-2.0
"""Append the reviewed OpenBible.info settlement points to existing Atlas places."""

from sacra73 import geography

SCOPE = geography.Scope(
    source="openbible-poblaciones",
    proposal=("s73.openbible-poblaciones", "1"),
    checksum="976f2f3d16128a86a0e0c4195736101c07d7edac2d4f1feea9480e9bd13e46fe",
    path="releases/v0.14.14-openbible-poblaciones-scope.json",
    license="CC BY 4.0",
    approval_schema="s73.openbible-poblaciones-approval/1",
    projection_schema="s73.openbible-poblaciones-projection/1",
    order=("belen", "jerico", "sicar", "cana"),
)
ROWS_SHA256 = "f52c51bff3b62c2fb67779fcaac12ee38769e43ef2135b804c8a4cff3c4a8089"
REVISIONS_SHA256 = "943ac15eaf5d330b1ef6158f4de82ec63c343ef14a120ad95d80efb3d507dc2d"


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
        raise ValueError(
            "stored OpenBible settlement geography conflicts with the exact revision"
        )
    return True


if __name__ == "__main__":
    geography.main(SCOPE)
