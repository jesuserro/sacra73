// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { METHOD, textSimilarity } from '../src/text-similarity.ts';

const counts = entries => new Map(Object.entries(entries));
const close = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-14, `${actual} ≠ ${expected}`);
assert.equal(METHOD, 's73.sim.text/1');
const documents = [
  counts({ x: 1 }), counts({ x: 1 }), counts({ y: 1 }),
  counts({ x: 1, y: 1 }), counts({ x: 3, y: 1 }), counts({}),
];
const scores = textSimilarity(documents);
close(scores[0][1], 1);
assert.equal(scores[0][2], 0);
assert.deepEqual(scores[5], Array(6).fill(0));
assert.deepEqual(scores.map((row, i) => row[i]), [1, 1, 1, 1, 1, 0]);
scores.forEach((row, i) => row.forEach((score, j) => assert.equal(score, scores[j][i])));

const x = 1 + Math.log(7 / 5); // x appears in four of six books.
const y = 1 + Math.log(7 / 4); // y appears in three.
close(scores[0][3], x / Math.hypot(x, y));
close(scores[2][3], y / Math.hypot(x, y));
const weightedX = x * (1 + Math.log(3));
close(scores[0][4], weightedX / Math.hypot(weightedX, y));
assert.ok(scores[0][1] > scores[0][4] && scores[0][4] > scores[0][3]);
assert.notEqual(scores[0][4], Number(scores[0][4].toFixed(3)));
close(textSimilarity([counts({ x: 1 }), counts({ y: 1 }), counts({ x: 1, y: 1 })])[0][2], Math.SQRT1_2);
console.log('Textual similarity invented TF, DF, cosine, precision, ranking, symmetry, identical, disjoint and empty cases passed.');
