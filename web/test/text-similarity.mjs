// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { METHOD, explainSimilarity, textSimilarity } from '../src/text-similarity.ts';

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

const books = documents.map((counts, i) => ({ code: String(i), counts }));
const pairs = explainSimilarity(books);
assert.equal(Object.keys(pairs).length, 21);
assert.deepEqual(pairs['0:2'], [0, 0, [], [['x', 1]], [['y', 1]]]);
assert.deepEqual(pairs['5:5'], [0, 0, [], [], []]);
assert.deepEqual(pairs['0:0'], [100, 0, [['x', 1, 1, 100]], [], []]);
assert.deepEqual(pairs['0:5'], [0, 0, [], [['x', 1]], []]);
assert.equal(pairs['4:0'], undefined);
const normalized = [x / Math.hypot(x, y), y / Math.hypot(x, y)];
const weighted = [weightedX / Math.hypot(weightedX, y), y / Math.hypot(weightedX, y)];
const [total, remainder, shared] = pairs['3:4'];
assert.deepEqual(shared.map(row => row.slice(0, 3)), [['x', 1, 3], ['y', 1, 1]]);
shared.forEach((row, i) => close(row[3] / 100, normalized[i] * weighted[i]));
close(total / 100, normalized[0] * weighted[0] + normalized[1] * weighted[1]);
close(remainder / 100, 0);
const tied = counts({ z: 1, y: 1, x: 1, w: 1, v: 1, u: 1, '\u{10400}': 1, '\uFF21': 1 });
const tiedBooks = [{ code: 'A', counts: tied }, { code: 'B', counts: counts({}) }];
const tiedPairs = explainSimilarity(tiedBooks);
assert.deepEqual(tiedPairs['A:A'][2].map(row => row[0]), ['u', 'v', 'w', 'x', 'y', 'z']);
assert.deepEqual(tiedPairs['A:B'][3], [['u', 1], ['v', 1], ['w', 1]]);
close(tiedPairs['A:A'][2][0][3], 12.5);
close(tiedPairs['A:A'][1] / 100, .25);
const flip = explainSimilarity([books[4], books[3], ...books.slice(0, 3), books[5]])['4:3'];
assert.deepEqual(flip[2].map(row => row.slice(0, 3)), [['x', 3, 1], ['y', 1, 1]]);
close(flip[0] / 100, total / 100);
const unicodeTie = explainSimilarity([{ code: 'A', counts: counts({ '\uFF21': 1, '\u{10400}': 1 }) }]);
assert.deepEqual(unicodeTie['A:A'][2].map(row => row[0]), ['\u{10400}', '\uFF21']);
console.log('Explanations: exact normalized products, counts, empty/disjoint/self, flip, UTF-16 ties, limits and remainder passed.');
