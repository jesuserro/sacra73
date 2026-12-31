// SPDX-License-Identifier: Apache-2.0
// Offline test with invented totals (Node >=22.18 strips types).
import assert from 'node:assert/strict';
import { requireCounts } from '../src/atlas-counts.ts';

const approved = { people: 2, events: 1, places: 3, ranges: 12, roles: 4, citations: 0 };
requireCounts(approved, { ...approved });
requireCounts(approved, { ranges: 12, roles: 4 });
for (const key of Object.keys(approved)) {
  assert.throws(() => requireCounts(approved, { ...approved, [key]: approved[key] + 1 }), /Unexpected Atlas count/, key);
  const missing = { ...approved };
  delete missing[key];
  assert.throws(() => requireCounts(missing, approved), /Unexpected Atlas count/, key);
}
assert.throws(() => requireCounts({ ...approved, people: '2' }, approved), /Unexpected Atlas count/);
assert.throws(() => requireCounts(undefined, approved), /pins no Atlas counts/);
console.log('Atlas count pins and refusals verified.');
