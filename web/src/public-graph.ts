// SPDX-License-Identifier: Apache-2.0
import { atlasFicha, type AtlasKind } from './atlas-href';
import { requireCounts } from './atlas-counts';
import { pinnedJson, profile } from './profile';
import { characters, readerLinks } from './public-characters';
import { connections, connectionTotals } from './public-connections';
import { groups } from './public-events';
import { places } from './public-places';
import './public-relations';

type Range = ['person' | 'event' | 'place', string, number, 'webc' | 'es-torres-amat-1884', string, string, string[]];
type Role = ['event' | 'place' | 'place-event', string, number, string, string];
type Citation = [string, string[], string[] | null, string, string | null];
type Projection = { ranges: Range[]; roles: Role[]; links: Citation[] };

export type GraphKind = AtlasKind;
export type GraphRef = ReturnType<typeof readerLinks>;
export type GraphEntity = { kind: GraphKind; id: string; name: string; href: string; graph: string };
export type GraphNeighbor = GraphEntity & { role: string; origin: string; target: string; position: number; roleKind: Role[0] };
export type GraphPassage = {
  position: number; references: GraphRef[]; ranges: Range[]; citations: GraphCitation[];
};
export type GraphCitation = {
  id: string; href: string; relation: string; resolution: 'mapped' | 'unresolved';
  source: string; target: string | null;
};
export type GraphView = {
  entity: GraphEntity;
  neighbors: GraphNeighbor[];
  passages: GraphPassage[];
  /** Distinct neighbor identities; `neighbors` keeps every documented role. */
  identities: GraphEntity[];
  visualNeighbors: GraphEntity[];
  visualPassages: GraphPassage[];
  compact: boolean;
};

const projection: Projection = pinnedJson('S73_PUBLIC_RELATIONS');
const events = groups.flatMap(group => group.events);
const citations = connections.flatMap(group => group.rows);
const kindLabel = { person: 'Personaje', event: 'Acontecimiento', place: 'Lugar' } as const;
const visualLimit = 6;

function entity(kind: GraphKind, id: string, name: string): GraphEntity {
  const href = atlasFicha(kind, id);
  return { kind, id, name, href, graph: href + '#grafo' };
}

export const graphGroups: { kind: GraphKind; title: string; entities: GraphEntity[] }[] = [
  { kind: 'person', title: 'Personajes', entities: characters.map(person => entity('person', person.id, person.name)) },
  { kind: 'event', title: 'Acontecimientos', entities: events.map(row => entity('event', row.id, row.title)) },
  { kind: 'place', title: 'Lugares', entities: places.map(place => entity('place', place.id, place.name)) },
];
export const graphEntities = graphGroups.flatMap(group => group.entities);
const byId = new Map(graphEntities.map(row => [row.id, row]));
if (byId.size !== graphEntities.length) throw new Error('Duplicate Atlas identity.');

const rangesBy = new Map<string, Range[]>();
for (const row of projection.ranges) {
  const key = row[0] + '/' + row[1];
  const list = rangesBy.get(key) ?? [];
  list.push(row);
  rangesBy.set(key, list);
}
requireCounts(profile.atlas_counts, {
  people: characters.length, events: events.length, places: places.length,
  ranges: projection.ranges.length, roles: projection.roles.length, citations: projection.links.length,
});

const citationsById = new Map(citations.map(row => [row.id, row]));
if (citationsById.size !== projection.links.length || citations.length !== projection.links.length) throw new Error('Duplicate citation identity.');

function passagesOf(kind: GraphKind, id: string): { position: number; references: GraphRef[]; locators: string[] }[] {
  const source = kind === 'person' ? characters.find(row => row.id === id)
    : kind === 'event' ? events.find(row => row.id === id)
    : places.find(row => row.id === id);
  if (!source) throw new Error('Unknown Atlas identity.');
  return source.passages.map((row, index) => ({
    position: index + 1,
    references: row.references,
    locators: row.references.filter(ref => ref.native.edition === 'webc').flatMap(ref => {
      const match = (rangesBy.get(kind + '/' + id) ?? []).find(item =>
        item[2] === index + 1 && item[3] === 'webc' && item[4] === ref.native.first && item[5] === ref.native.last);
      if (!match) throw new Error('Missing native WEBC range.');
      return match[6];
    }),
  }));
}

function overlapping(locators: string[]): GraphCitation[] {
  const span = new Set(locators);
  const found: GraphCitation[] = [];
  for (const [id, source, target, relation] of projection.links) {
    const row = citationsById.get(id);
    if (!row) throw new Error('Unknown citation identity.');
    if (JSON.stringify([source, target, relation]) !==
        JSON.stringify([row.source.locators, row.target?.locators ?? null, row.relation])) {
      throw new Error('Citation projection differs from the published connection.');
    }
    if (![...source, ...(target ?? [])].some(locator => span.has(locator))) continue;
    found.push({
      id, href: '/atlas/conexiones/#' + id, relation,
      resolution: row.resolution, source: row.source.label, target: row.target?.label ?? null,
    });
  }
  return found;
}

function neighborsOf(kind: GraphKind, id: string): GraphNeighbor[] {
  const rows: GraphNeighbor[] = [];
  for (const [roleKind, origin, position, target, role] of projection.roles) {
    const originKind: GraphKind = roleKind === 'event' ? 'event' : 'place';
    const targetKind: GraphKind = roleKind === 'place-event' ? 'event' : 'person';
    let other: GraphEntity | undefined;
    if (kind === originKind && id === origin) other = byId.get(target);
    else if (kind === targetKind && id === target) other = byId.get(origin);
    if (!other) continue;
    if (kind === 'person' && other.kind === 'person') throw new Error('Unsupported person-person edge.');
    rows.push({ ...other, role, origin, target, position, roleKind });
  }
  return rows;
}

export function graphOf(kind: GraphKind, id: string): GraphView {
  const current = byId.get(id);
  if (!current || current.kind !== kind) throw new Error('Unknown Atlas identity.');
  const neighbors = neighborsOf(kind, id);
  const ranges = rangesBy.get(kind + '/' + id) ?? [];
  const passages = passagesOf(kind, id).map(row => {
    const owned = ranges.filter(item => item[2] === row.position);
    if (owned.length !== row.references.length) throw new Error('Passage ranges differ from the approved input.');
    return { position: row.position, references: row.references, ranges: owned, citations: overlapping(row.locators) };
  });
  if (passages.reduce((sum, row) => sum + row.ranges.length, 0) !== ranges.length) {
    throw new Error('Native ranges omitted from the graph.');
  }
  // Several roles with one identity share a drawn node; the evidence list keeps them all.
  const identities = [...new Set(neighbors.map(row => row.id))].map(other => byId.get(other)!);
  const compact = identities.length > visualLimit || passages.length > visualLimit;
  return {
    entity: current, neighbors, passages, compact, identities,
    visualNeighbors: compact ? identities.slice(0, visualLimit) : identities,
    visualPassages: compact ? passages.slice(0, visualLimit) : passages,
  };
}

export const graphDefault = graphOf('person', 'jesus-christ');
export const graphTotals = {
  entities: graphEntities.length,
  people: characters.length,
  events: events.length,
  places: places.length,
  ranges: projection.ranges.length,
  roles: projection.roles.length,
  citations: connectionTotals.count,
  mapped: connectionTotals.mapped,
  unresolved: connectionTotals.count - connectionTotals.mapped,
};
export const graphKindLabel = kindLabel;

export function graphViews() {
  return graphEntities.map(row => graphOf(row.kind, row.id));
}

const coveredRanges = new Set(graphViews().flatMap(view => view.passages.flatMap(row => row.ranges.map(item => JSON.stringify(item.slice(0, 6))))));
const coveredRoles = new Set(graphViews().flatMap(view => view.neighbors.map(row => JSON.stringify([row.roleKind, row.origin, row.position, row.target, row.role]))));
requireCounts(profile.atlas_counts, { ranges: coveredRanges.size, roles: coveredRoles.size });
for (const view of graphViews()) {
  if (view.neighbors.some(row => row.kind === 'person' && view.entity.kind === 'person')) {
    throw new Error('Unsupported person-person edge.');
  }
}
