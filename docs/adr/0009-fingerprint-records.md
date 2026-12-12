# 0009. Keep structural fingerprint records in private files

Status: Accepted for the v0.4.3 prototype

The fingerprint uses the validated tree, the outline proposal's content
digest and the pinned native witness. These inputs already support
deterministic recomputation and the prototype needs local lookup by identity.

Store the method definition and result as canonical JSON under the ignored
`.webc/` workspace. Key the method by algorithm ID and version. Key the
result by a digest of its input identity. Install each record once and
compare exact bytes on subsequent writes. Keep the definition digest in
the result record so reuse verifies the actual method content.

This keeps migration 003 as the database boundary for outlines. A new
owner-only table and database ACL would add a second persistence path without
a current database consumer. Local file permissions and the operator's
private workspace govern these prototype files. Application writes are
immutable by convention and verified on rerun. A future database consumer
would need a decision covering managed ACLs, queries and lifecycle.
