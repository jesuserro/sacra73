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

const infancia = new Set([
  'visitacion', 'visita-de-los-magos', 'presentacion-en-el-templo',
  'huida-a-egipto', 'hallazgo-en-el-templo',
]);
const original = events.filter(event => !infancia.has(event.id));
const childhood = events.filter(event => infancia.has(event.id));
export const groups = [
  { id: 'fundamentos', title: 'Fundamentos del Antiguo Testamento', events: original.slice(0, 7) },
  { id: 'vida-de-cristo', title: 'Vida de Cristo', events: [...original.slice(7, 13), ...childhood] },
  { id: 'iglesia-apostolica', title: 'Iglesia apostólica', events: original.slice(13) },
];
