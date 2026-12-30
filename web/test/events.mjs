// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { pinnedJson, profile, pinnedBytes } from '../src/profile.ts';
import { validateEvents } from '../src/events.ts';
import { gunzipSync } from 'node:zlib';

const sha = profile.sha256;
const pins = {
  sources: { 'es-torres-amat-1884': sha.S73_PUBLIC_TORRES, webc: sha.S73_PUBLIC_WEBC },
  characters_sha256: sha.S73_PUBLIC_CHARACTERS,
};
const people = new Set(pinnedJson('S73_PUBLIC_CHARACTERS').characters.map(p => p.id));
const range = passage => passage && { first: passage.range[0], last: passage.range[1] };
const links = Object.keys(sha).filter(k => k.startsWith('S73_PUBLIC_CONNECTIONS_'))
  .flatMap(k => pinnedJson(k).map(row => ({ id: row.id, source: range(row.source), target: range(row.target) })));
const chapters = new Map();
for (const book of JSON.parse(gunzipSync(pinnedBytes('S73_PUBLIC_TORRES'))).books) {
  for (const chapter of book.chapters) {
    const key = 'es-torres-amat-1884.' + book.native + '.' + chapter.label;
    chapters.set(key, chapter.verses.map(([n, wording]) => ({
      locator: book.native + '.' + chapter.label + '.' + n, wording,
    })));
  }
}
for (const row of JSON.parse(gunzipSync(pinnedBytes('S73_PUBLIC_WEBC'))).native_units) {
  if (row.unit_type !== 'numbered-verse') continue;
  const key = 'webc.' + row.native_book + '.' + row.chapter;
  if (!chapters.has(key)) chapters.set(key, []);
  chapters.get(key).push(row);
}
const read = (...parts) => chapters.get(parts.join('.'));
const raw = pinnedBytes('S73_PUBLIC_EVENTS').toString('utf8');
const validate = (value, input = pins) => validateEvents(value, input, read, people, links);
assert.equal(validate(raw).length, 14);
assert.throws(() => validate(raw, { ...pins, characters_sha256: '' }));
assert.throws(() => validate(raw, { ...pins, sources: { webc: sha.S73_PUBLIC_WEBC } }));
for (const mutate of [
  d => delete d.sources.webc,
  d => { d.sources.webc = sha.S73_PUBLIC_TORRES; },
  d => { d.characters_sha256 = sha.S73_PUBLIC_WEBC; },
  d => { d.events[1].id = d.events[0].id; },
  d => d.events.pop(),
  d => d.events[0].passages.pop(),
  d => { d.events[0].passages[0].references.reverse(); },
  d => { d.events[0].passages[0].references[0].first = 'GEN.1.0'; },
  d => { d.events[0].passages[0].references[1].last = 'GEN.1.99'; },
  d => { d.events[0].passages[0].references[0].last = 'GEN.1.2'; },
  d => { d.events[1].passages[0].references[0].first = 'GEN.7.11'; },
  d => { d.events[6].passages[0].references[1].first = 'JON.2.1'; },
  d => { d.events[5].passages[1].connection = d.events[6].passages[1].connection; },
  d => { d.events[6].passages[1].connection = '#bad'; },
  d => { d.events[9].passages[0].people[0].id = 'peter'; },
  d => { d.events[13].passages[0].people.push({ id: 'mary-mother', role: 'Presente' }); },
  d => { d.events[1].passages[0].people[0].id = 'unknown'; },
  d => { d.events[1].passages[0].people[0].role = ''; },
  d => { d.events[0].passages[0].href = 'https://example.org'; },
  d => { d.events[10].passages[1].kind = 'retelling'; },
]) {
  const data = JSON.parse(raw);
  mutate(data);
  assert.throws(() => validate(JSON.stringify(data) + '\n'), /Invalid event proposal/, String(mutate));
}
people.delete('noah');
assert.throws(() => validate(raw), /Invalid event proposal/);
console.log('Event proposal and negative cases verified.');
