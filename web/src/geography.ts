// SPDX-License-Identifier: Apache-2.0
// Strict reader for geography projected from PostGIS.
import type { Bounds, Pair, Shape } from './atlas-map.ts';
import { fields, text } from './events.ts';

export type Observation = {
  place_id: string; source_id: string; source_version: string; locator: string;
  role: 'course' | 'extent' | 'modern_representative' | 'ancient_site'; status: 'located' | 'uncertain'; period_label: string | null;
  attribution: string; license: string; accuracy_m: number | null; source_revision: string;
  retrieved: string; uri: string; sha256: string; geometry: Shape;
};

const TYPES = {
  ancient_site: ['Point'],
  course: ['LineString', 'MultiLineString'],
  extent: ['Polygon', 'MultiPolygon'],
  modern_representative: ['Point'],
};

function check(valid: unknown): asserts valid {
  if (!valid) throw new Error('Invalid geography projection.');
}

function positions(value: unknown, depth: number, bounds: Bounds): void {
  check(Array.isArray(value) && value.length > 0);
  if (depth === 0) {
    const [lon, lat] = value as Pair;
    check(value.length === 2 && value.every(Number.isFinite));
    check(lon >= bounds[0] && lon <= bounds[2] && lat >= bounds[1] && lat <= bounds[3]);
  } else {
    for (const item of value) positions(item, depth - 1, bounds);
  }
}

export const horebBounds: Bounds = [32, 27, 36, 31];
const DEPTH = { Point: 0, LineString: 1, MultiLineString: 2, Polygon: 2, MultiPolygon: 3 };

export function validateGeography(raw: string, proposal: string, places: Set<string>, bounds: Bounds,
  pilot?: { revision: string; uri: string }): Observation[] {
  const data = JSON.parse(raw);
  check(raw.endsWith('}\n'));
  fields(data, 'coverage observations proposal_sha256 schema');
  check(data.schema === (pilot ? 's73.openbible-projection/1' : 's73.geography-projection/1') && data.coverage === 'partial');
  check(data.proposal_sha256 === proposal && Array.isArray(data.observations) && data.observations.length > 0);
  const seen = new Set<string>();
  const counts = { judea: 0, samaria: 0, horeb: 0 };
  for (const row of data.observations as Observation[]) {
    fields(row, 'accuracy_m attribution geometry license locator period_label place_id retrieved role sha256 source_id source_revision source_version status uri');
    const key = pilot ? row.locator : row.place_id;
    check(places.has(row.place_id) && !seen.has(key));
    seen.add(key);
    for (const value of [row.source_version, row.locator, row.attribution, row.source_revision]) text(value);
    check(/^\d{4}-\d\d-\d\d$/.test(row.retrieved) && /^[a-f0-9]{64}$/.test(row.sha256));
    if (pilot) {
      check(row.source_id === 'openbible-geography' && row.status === 'uncertain');
      check(row.attribution === 'OpenBible.info' && row.license === 'CC BY 4.0');
      check(row.source_revision === pilot.revision && row.uri.startsWith(pilot.uri + '/geometry/'));
      check(row.source_version === pilot.revision + '/geometry/' + row.uri.split('/').at(-1));
      check(Object.hasOwn(counts, row.place_id));
      const id = row.place_id as keyof typeof counts;
      counts[id]++;
      check(row.period_label === (id === 'judea' ? 'Roman province' : null));
      check(row.role === (id === 'horeb' ? 'ancient_site' : 'extent'));
      check(row.accuracy_m === (id === 'horeb' ? 1000 : null));
      if (id === 'samaria') check(row.locator.endsWith(' ' + counts.samaria * 10 + ' %'));
      if (id === 'horeb') check(row.locator.includes('a9bb03e → abfba2a →'));
    } else {
      check(row.source_id === 'natural-earth' && row.status === 'located' && row.accuracy_m === null);
      check(row.license === 'Natural Earth public domain' && row.role !== 'ancient_site');
      text(row.period_label);
      check(row.uri.startsWith('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/'));
    }
    check(Object.hasOwn(TYPES, row.role));
    fields(row.geometry, 'coordinates type');
    check(TYPES[row.role].includes(row.geometry.type));
    if (pilot && row.place_id !== 'horeb') check(row.geometry.type === 'Polygon');
    positions(row.geometry.coordinates, DEPTH[row.geometry.type], pilot && row.place_id === 'horeb' ? horebBounds : bounds);
  }
  if (pilot) check(counts.judea === 1 && counts.samaria === 9 && counts.horeb === 14);
  return data.observations;
}
