// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
const context = {};
vm.runInNewContext(readFileSync(new URL('../src/public-site/assets/similarity-ranking.js', import.meta.url), 'utf8'), context);
const { nearest } = context.s73Similarity;
const codes = Array.from({ length: 73 }, (_, i) => 'B' + String(i).padStart(2, '0'));
// Many exact ties, plus values that differ far below the displayed decimal.
const scores = new Map(codes.map((code, i) => [code, i === 70 ? 6 + 1e-12 : i % 7]));
for (const a of codes) {
  const rows = nearest(codes, a, code => scores.get(code));
  const expected = codes.filter(code => code !== a)
    .sort((x, y) => scores.get(y) - scores.get(x) || codes.indexOf(x) - codes.indexOf(y)).slice(0, 10);
  assert.deepEqual([...rows.map(row => row.code)], expected, a);
  assert.equal(rows.length, 10);
  assert.ok(rows.every(row => row.code !== a && row.score === scores.get(row.code)));
}
assert.equal(nearest(codes, 'B00', code => scores.get(code))[0].code, 'B70');
// A diagonal above every other score is still excluded.
assert.ok(!nearest(codes, 'B03', code => code === 'B03' ? 100 : 1).some(row => row.code === 'B03'));
console.log('Neighbour ranking: 73 books, unrounded order, canonical ties and self exclusion passed.');
