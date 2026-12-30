// SPDX-License-Identifier: Apache-2.0
import { pinnedBytes, profile } from './profile';
import { characters, pins, readVerses, readerLinks } from './public-characters';
import { groups } from './public-events';
import { validatePlaces } from './places';

const people = new Map(characters.map(person => [person.id, person.name]));
const events = new Map(groups.flatMap(group => group.events).map(event => [event.id, event.title]));
const sha = profile.sha256;
export const places = validatePlaces(
  pinnedBytes('S73_PUBLIC_PLACES').toString('utf8'),
  { sources: pins, characters_sha256: sha.S73_PUBLIC_CHARACTERS, events_sha256: sha.S73_PUBLIC_EVENTS },
  readVerses, new Set(people.keys()), new Set(events.keys()),
).map(place => ({
  ...place,
  passages: place.passages.map(row => ({
    ...row,
    references: row.references.map(readerLinks),
    people: row.people.map(person => ({ ...person, name: people.get(person.id)! })),
    episode: row.event && events.get(row.event),
  })),
}));
