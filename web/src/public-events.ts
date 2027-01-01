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

// Later batches follow the original events in the approved input. The page keeps the biblical order.
const foundations = ['creacion', 'diluvio', 'sacrificio-de-isaac', 'zarza-ardiente', 'pascua-de-egipto', 'cruce-del-mar',
  'alianza-y-ley-en-el-sinai', 'serpiente-de-bronce', 'uncion-de-david', 'combate-de-david-y-goliat', 'jonas-y-el-pez'];
const apostolic = ['pentecostes'];
const pick = (ids: string[]) => ids.map(id => events.find(event => event.id === id)!);
export const groups = [
  { id: 'fundamentos', title: 'Fundamentos del Antiguo Testamento', events: pick(foundations) },
  { id: 'vida-de-cristo', title: 'Vida de Cristo', events: events.filter(event => ![...foundations, ...apostolic].includes(event.id)) },
  { id: 'iglesia-apostolica', title: 'Iglesia apostólica', events: pick(apostolic) },
];
