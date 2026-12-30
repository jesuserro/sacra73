// SPDX-License-Identifier: Apache-2.0
import { pinnedJson } from './profile';
import { characters, readVerses, readerLinks } from './public-characters';
import { groups } from './public-events';
import { places } from './public-places';
import { connections } from './public-connections';
import type { Edition } from './study';

type Kind = 'person' | 'event' | 'place';
type Range = [Kind, string, number, 'webc' | 'es-torres-amat-1884', string, string, string[]];
type Role = ['event' | 'place' | 'place-event', string, number, string, string];
type Citation = [string, string[], string[] | null, string, string | null];
type Projection = { ranges: Range[]; roles: Role[]; links: Citation[] };
type Link = { href: string; label: string };
type Evidence = Link & { role: string; references: ReturnType<typeof readerLinks>[] };

const projection: Projection = pinnedJson('S73_PUBLIC_RELATIONS');
const routes = { person: 'personajes', event: 'acontecimientos', place: 'lugares' };
const events = groups.flatMap(group => group.events);
const citations = connections.flatMap(group => group.rows);
const entities = new Map<string, Link>();
const reader = new Map<string, Map<string, Link>>();
export const related = new Map<string, Evidence[]>();
export const eventLinks = new Map<string, Link>();

function index<T>(rows: T[], key: (row: T) => string) {
  const values = new Map(rows.map(row => [key(row), row]));
  if (values.size !== rows.length) throw new Error('Duplicate navigation evidence.');
  return values;
}
function take<T>(rows: Map<string, T>, key: string): T {
  const row = rows.get(key);
  if (!row) throw new Error('Navigation differs from the approved input.');
  rows.delete(key);
  return row;
}
const ranges = index(projection.ranges, row => JSON.stringify(row.slice(0, 6)));
const roles = index(projection.roles, row => JSON.stringify(row));
const links = index(projection.links, row => row[0]);

function attach(edition: Edition, locators: string[], link: Link) {
  for (const locator of locators) {
    const key = edition + '/' + locator;
    const entries = reader.get(key) ?? new Map<string, Link>();
    entries.set(link.href, link);
    reader.set(key, entries);
  }
}

function register(kind: Kind, entity: { id: string; passages: { references: ReturnType<typeof readerLinks>[] }[] }, label: string) {
  const link = { href: '/atlas/' + routes[kind] + '/#' + entity.id, label };
  if (entities.has(entity.id)) throw new Error('Duplicate Atlas identity.');
  entities.set(entity.id, link);
  for (const [position, row] of entity.passages.entries()) {
    for (const { native: ref } of row.references) {
      const { edition, first, last } = ref;
      const key = JSON.stringify([kind, entity.id, position + 1, edition, first, last]);
      const locators = take(ranges, key)[6];
      const [book, chapter] = first.split('.');
      const order = readVerses(edition, book, chapter)!.map(unit => unit.locator);
      const start = order.indexOf(first), end = order.indexOf(last);
      if (start < 0 || end < start || JSON.stringify(order.slice(start, end + 1)) !== JSON.stringify(locators)) {
        throw new Error('Invalid native Atlas span.');
      }
      attach(edition === 'webc' ? 'webc' : 'torres', locators, link);
    }
  }
}

for (const person of characters) register('person', person, person.name);
for (const event of events) register('event', event, event.title);
for (const place of places) register('place', place, place.name);

function reverse(role: Role, references: Evidence['references']) {
  const [, id, , target, description] = take(roles, JSON.stringify(role));
  const evidence = related.get(target) ?? [];
  evidence.push({ ...entities.get(id)!, role: description, references });
  related.set(target, evidence);
}
for (const event of events) {
  for (const [position, row] of event.passages.entries()) {
    for (const person of row.people) {
      reverse(['event', event.id, position + 1, person.id, person.role], row.references);
    }
    if (row.connection) eventLinks.set(row.connection, entities.get(event.id)!);
  }
}
for (const place of places) {
  for (const [position, row] of place.passages.entries()) {
    for (const person of row.people) {
      reverse(['place', place.id, position + 1, person.id, person.role], row.references);
    }
    if (row.event) reverse(['place-event', place.id, position + 1, row.event, row.role], row.references);
  }
}
for (const row of citations) {
  const [, source, target, relation, confidence] = take(links, row.id);
  if (JSON.stringify([source, target, relation, confidence]) !==
      JSON.stringify([row.source.locators, row.target?.locators ?? null, row.relation, row.confidence])) {
    throw new Error('Invalid native citation span.');
  }
  const href = '/atlas/conexiones/#' + row.id;
  const direction = row.relation === 'explicit-quotation' ? 'Cita a' : 'Referencia a';
  attach('webc', source, { href, label: row.target ? direction + ' ' + row.target.label : 'Conexión sin resolver' });
  if (target && row.target) {
    const inverse = row.relation === 'explicit-quotation' ? 'Citado por' : 'Mencionado por';
    attach('webc', target, { href, label: inverse + ' ' + row.source.label });
  }
}
if (ranges.size || roles.size || links.size) throw new Error('Unapproved navigation evidence.');

export function verseLinks(edition: Edition, native: string) {
  const result: Record<string, Link[]> = {};
  for (const [key, entries] of reader) {
    if (key.startsWith(edition + '/' + native + '.')) {
      result[key.split('/')[1]] = [...entries.values()];
    }
  }
  return result;
}
