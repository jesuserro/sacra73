// SPDX-License-Identifier: Apache-2.0
// Strict reader for the contemporary geography projected from PostGIS.
import type { Bounds, Pair, Shape } from './atlas-map.ts';
import { fields, text } from './events.ts';

export type Observation = {
  place_id: string; source_id: string; source_version: string; locator: string;
  role: 'course' | 'extent' | 'modern_representative'; status: 'located'; period_label: string;
  attribution: string; license: string; accuracy_m: null; source_revision: string;
  retrieved: string; uri: string; sha256: string; geometry: Shape;
};

const TYPES = {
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

const DEPTH = { Point: 0, LineString: 1, MultiLineString: 2, Polygon: 2, MultiPolygon: 3 };

export function validateGeography(raw: string, proposal: string, places: Set<string>, bounds: Bounds): Observation[] {
  const data = JSON.parse(raw);
  check(raw.endsWith('}\n'));
  fields(data, 'coverage observations proposal_sha256 schema');
  check(data.schema === 's73.geography-projection/1' && data.coverage === 'partial');
  check(data.proposal_sha256 === proposal && Array.isArray(data.observations) && data.observations.length > 0);
  const seen = new Set<string>();
  for (const row of data.observations as Observation[]) {
    fields(row, 'accuracy_m attribution geometry license locator period_label place_id retrieved role sha256 source_id source_revision source_version status uri');
    check(places.has(row.place_id) && !seen.has(row.place_id));
    seen.add(row.place_id);
    check(row.source_id === 'natural-earth' && row.status === 'located' && row.accuracy_m === null);
    check(row.license === 'Natural Earth public domain');
    for (const value of [row.source_version, row.locator, row.period_label, row.attribution, row.source_revision]) text(value);
    check(/^\d{4}-\d\d-\d\d$/.test(row.retrieved) && /^[a-f0-9]{64}$/.test(row.sha256));
    check(row.uri.startsWith('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/'));
    check(Object.hasOwn(TYPES, row.role));
    fields(row.geometry, 'coordinates type');
    check(TYPES[row.role].includes(row.geometry.type));
    positions(row.geometry.coordinates, DEPTH[row.geometry.type], bounds);
  }
  return data.observations;
}
