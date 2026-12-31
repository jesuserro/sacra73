// SPDX-License-Identifier: Apache-2.0
import { pinnedBytes, profile } from './profile';
import { characters, pins, readVerses, readerLinks } from './public-characters';
import { connections } from './public-connections';
import { validateEvents } from './events';

const people = new Map(characters.map(person => [person.id, person.name]));
const events = validateEvents(
  pinnedBytes('S73_PUBLIC_EVENTS').toString('utf8'),
  { sources: pins, characters_sha256: profile.sha256.S73_PUBLIC_CHARACTERS },
  readVerses, new Set(people.keys()), connections.flatMap(group => group.rows),
).map(event => ({
  ...event,
  passages: event.passages.map(row => ({
    ...row,
    references: row.references.map(readerLinks),
    people: row.people.map(person => ({ ...person, name: people.get(person.id)! })),
  })),
}));

// Later reviewed batches follow the original events in the approved input.
const later = events.slice(14);
export const groups = [
  { id: 'fundamentos', title: 'Fundamentos del Antiguo Testamento', events: events.slice(0, 7) },
  { id: 'vida-de-cristo', title: 'Vida de Cristo', events: [...events.slice(7, 13), ...later] },
  { id: 'iglesia-apostolica', title: 'Iglesia apostólica', events: events.slice(13, 14) },
];
