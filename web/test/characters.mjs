// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { validateCharacters } from '../src/characters.ts';

const sources = { 'es-torres-amat-1884': 'a'.repeat(64), webc: 'b'.repeat(64) };
const data = {
  schema: 's73.characters/1', coverage: 'partial', sources,
  characters: [{ id: 'melchizedek', name: 'Melquisedec', passages: [1, 2, 3, 4].map(n => ({
    type: 'mention', description: 'Prueba', uncertainty: null,
    references: Object.keys(sources).map((edition, i) => ({
      edition, first: 'TST.1.' + n, last: 'TST.1.' + n, alias: i ? 'Melchizedek' : 'Melchisedech',
    })),
  })) }],
};
const read = (edition, book, chapter) => book === 'TST' && chapter === '1' ? [1, 2, 3, 4].map(n => ({
  locator: 'TST.1.' + n, wording: edition === 'webc' ? 'Melchizedek' : 'Melchisedech',
})) : undefined;
const validate = value => validateCharacters(JSON.stringify(value) + '\n', sources, read, true);
assert.equal(validate(data).length, 1);
assert.throws(() => validateCharacters(JSON.stringify(data) + '\n', sources, read));
assert.throws(() => validateCharacters('missing', sources, read, true));
for (const mutate of [
  d => { d.sources.webc = 'c'.repeat(64); },
  d => { d.coverage = 'complete'; },
  d => { d.characters.push(d.characters[0]); },
  d => { d.characters[0].passages.pop(); },
  d => { d.characters[0].passages[1] = d.characters[0].passages[0]; },
  (_, row) => { row.type = 'unknown'; },
  (_, row) => { row.extra = true; },
  (_, row) => { row.description = ''; },
  (_, row) => { row.references.pop(); },
  (_, row, ref) => { ref.edition = 'webc'; },
  (_, row, ref) => { ref.alias = 'Melchizedek'; },
  (_, row, ref) => { ref.alias = null; },
  (_, row, ref) => { ref.last = 'TST.1.1'; },
  (_, row, ref) => { ref.last = 'TST.2.2'; },
  (_, row, ref) => { ref.last = 'TST.1.9'; },
]) {
  const copy = structuredClone(data);
  const row = copy.characters[0].passages[1];
  mutate(copy, row, row.references[0]);
  assert.throws(() => validate(copy));
}
console.log('Character pilot and invalid proposals verified.');
