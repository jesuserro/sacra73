// SPDX-License-Identifier: Apache-2.0
// Opt-in preview identity. Both values must be supplied explicitly; nothing is
// derived from Git, the clock or paths, so the default build stays reproducible.
export type PreviewIdentity = { commit: string; build_id: string };

export const COMMIT = /^[0-9a-f]{40}$/;
export const BUILD_ID = /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/;

export function parsePreview(env: Record<string, string | undefined>): PreviewIdentity | null {
  const commit = env.S73_PREVIEW_COMMIT;
  const build = env.S73_PREVIEW_BUILD_ID;
  if (commit === undefined && build === undefined) return null;
  if (commit === undefined || build === undefined) {
    throw new Error('Set both S73_PREVIEW_COMMIT and S73_PREVIEW_BUILD_ID, or neither.');
  }
  if (!COMMIT.test(commit)) throw new Error('S73_PREVIEW_COMMIT must be a full 40-character lowercase hex commit.');
  if (!BUILD_ID.test(build)) throw new Error('S73_PREVIEW_BUILD_ID must be 1-64 characters of [A-Za-z0-9._-], starting alphanumeric.');
  return { commit, build_id: build };
}

// Body of /version.json: identity when opted in, an explicit unmarked record otherwise.
export const versionBody = (identity: PreviewIdentity | null) =>
  JSON.stringify({ schema: 's73-preview-identity/1', preview: identity });

// Content of the home-page marker; must equal the served /version.json identity.
export const markerContent = (identity: PreviewIdentity) => `${identity.commit} ${identity.build_id}`;

export const preview = parsePreview(process.env);
