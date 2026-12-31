// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { pinnedJson, profile, pinnedBytes } from '../src/profile.ts';
import { validatePlaces } from '../src/places.ts';
import { read } from './atlas-reader.mjs';

const sha = profile.sha256;
const pins = {
  sources: { 'es-torres-amat-1884': sha.S73_PUBLIC_TORRES, webc: sha.S73_PUBLIC_WEBC },
  characters_sha256: sha.S73_PUBLIC_CHARACTERS, events_sha256: sha.S73_PUBLIC_EVENTS,
};
const people = new Set(pinnedJson('S73_PUBLIC_CHARACTERS').characters.map(p => p.id));
const events = new Set(pinnedJson('S73_PUBLIC_EVENTS').events.map(e => e.id));
const raw = pinnedBytes('S73_PUBLIC_PLACES').toString('utf8');
const validate = (value, input = pins) => validatePlaces(value, input, read, people, events);
assert.equal(validate(raw).length, profile.atlas_counts.places);
assert.throws(() => validate(raw, { ...pins, events_sha256: '' }));
assert.throws(() => validate(raw.trim()));
for (const mutate of [
  d => { d.events_sha256 = d.characters_sha256; },
  d => { d.characters_sha256 = d.events_sha256; },
  d => { d.sources.webc = d.sources['es-torres-amat-1884']; },
  d => d.places.pop(),
  d => { d.places[5].id = d.places[4].id; },
  d => { d.places[5].passages = d.places[4].passages; },
  d => { d.places[5].status = 'located'; },
  d => { d.places[0].reason = ''; },
  d => { d.places[0].location = d.places[1].location; },
  d => { d.places[1].location = d.places[2].location; },
  d => { d.places[1].summary = '<script>'; },
  d => { d.places[1].location.license = 'CC0'; },
  d => { d.places[1].location.uri = 'https://example.com'; },
  d => { d.places[1].location.sha256 = ''; },
  d => { d.places[1].location.geometry.crs = {}; },
  d => { d.places[1].location.geometry.coordinates = [0, 0]; },
  d => { d.places[1].location.geometry.coordinates = [181, 1]; },
  d => { d.places[1].location.geometry.coordinates = [1, -91]; },
  d => { d.places[1].location.geometry.coordinates = [1, 2, 3]; },
  d => { d.places[1].location.geometry.coordinates = ['1', 2]; },
  d => { d.places[1].location.geometry.type = 'LineString'; },
  d => { d.places[0].passages[0].event = 'bautismo'; },
  d => { d.places[0].passages[0].people[0].id = 'peter'; },
  d => { d.places[0].passages[0].people[0].role = ''; },
  d => { d.places[0].passages[0].references[0].last = 'LUK.2.6'; },
  d => d.places[0].passages[0].references.reverse(),
  d => { d.places[0].passages[0].href = 'https://example.org'; },
]) {
  const data = JSON.parse(raw);
  mutate(data);
  assert.throws(() => validate(JSON.stringify(data) + '\n'), /Invalid (place|event) proposal/, String(mutate));
}
events.delete('bautismo');
assert.throws(() => validate(raw));
events.add('bautismo');
people.delete('mary-mother');
assert.throws(() => validate(raw));
console.log('Place proposal and negative cases verified.');
