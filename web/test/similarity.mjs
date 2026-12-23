// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { ratio, dispersion, similarity } from '../src/similarity.ts';
assert.equal(ratio(0, 0), 1);
assert.equal(ratio(0, 5), 0);
assert.equal(dispersion(0, 0), 0);
assert.equal(dispersion(1, 3), .5);
const a = [10, 4, 2, .5], b = [20, 2, 1, 0];
assert.deepEqual(similarity(a, b), {components: [.5, .5, .5, .5], score: 50});
assert.deepEqual(similarity(a, b), similarity(b, a));
assert.equal(similarity(a, a).score, 100);
console.log('Similarity zero cases, equal weights and symmetry passed.');
