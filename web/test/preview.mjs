// SPDX-License-Identifier: Apache-2.0
// Focused offline test of the shared preview-identity parser (Node >=22.18 strips types).
import assert from 'node:assert/strict';
import { parsePreview, versionBody, markerContent } from '../src/preview.ts';

const commit = 'b27458cb0a87b7b44250f56fa56ff2b338d94c6c';
const ok = { S73_PREVIEW_COMMIT: commit, S73_PREVIEW_BUILD_ID: '20261220T101500Z-synthetic.1' };

assert.equal(parsePreview({}), null);
assert.equal(versionBody(null), '{"schema":"s73-preview-identity/1","preview":null}');
const identity = parsePreview(ok);
assert.deepEqual(identity, { commit, build_id: ok.S73_PREVIEW_BUILD_ID });
assert.deepEqual(JSON.parse(versionBody(identity)).preview, identity);
assert.equal(markerContent(identity), `${commit} ${ok.S73_PREVIEW_BUILD_ID}`);

const rejected = [
  { S73_PREVIEW_COMMIT: commit },
  { S73_PREVIEW_BUILD_ID: 'b1' },
  { ...ok, S73_PREVIEW_COMMIT: '' },
  { ...ok, S73_PREVIEW_COMMIT: commit.slice(0, 12) },
  { ...ok, S73_PREVIEW_COMMIT: commit.toUpperCase() },
  { ...ok, S73_PREVIEW_COMMIT: `${commit}\n` },
  { ...ok, S73_PREVIEW_COMMIT: 'HEAD' },
  { ...ok, S73_PREVIEW_BUILD_ID: '' },
  { ...ok, S73_PREVIEW_BUILD_ID: '-lead' },
  { ...ok, S73_PREVIEW_BUILD_ID: 'a b' },
  { ...ok, S73_PREVIEW_BUILD_ID: 'a/b' },
  { ...ok, S73_PREVIEW_BUILD_ID: '"><x' },
  { ...ok, S73_PREVIEW_BUILD_ID: 'x'.repeat(65) },
];
for (const env of rejected) assert.throws(() => parsePreview(env), /S73_PREVIEW/, JSON.stringify(env));
console.log(`preview identity parser: 3 accepted shapes, ${rejected.length} partial/malformed configs rejected.`);
