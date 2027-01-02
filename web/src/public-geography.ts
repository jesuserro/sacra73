// SPDX-License-Identifier: Apache-2.0
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import scope from '../../releases/v0.13.2-geography-scope.json';
import pilot from '../../releases/v0.14.12-openbible-scope.json';
import settlements from '../../releases/v0.14.14-openbible-poblaciones-scope.json';
import type { Bounds, Pair } from './atlas-map';
import { validateGeography, validateSettlements } from './geography';
import { pinnedBytes } from './profile';
import { places } from './public-places';

// The cropped basemap is tracked; the release scope pins its bytes.
const raw = readFileSync('src/levant-basemap.json');
if (createHash('sha256').update(raw).digest('hex') !== scope.basemap.sha256) {
  throw new Error('Basemap checksum mismatch.');
}
export const basemap: {
  credit: string; terms: string; bounds: Bounds;
  land: Pair[][][]; water: Pair[][][]; rivers: Pair[][];
} = JSON.parse(raw.toString('utf8'));

export const observations = validateGeography(
  pinnedBytes('S73_PUBLIC_GEOGRAPHY').toString('utf8'),
  scope.proposal_sha256, new Set(places.map(place => place.id)), basemap.bounds,
);

export const hypotheses = [
  ...validateGeography(
    pinnedBytes('S73_PUBLIC_OPENBIBLE').toString('utf8'),
    pilot.proposal_sha256, new Set(places.map(place => place.id)), basemap.bounds, pilot.source,
  ),
  ...validateSettlements(
    pinnedBytes('S73_PUBLIC_POBLACIONES').toString('utf8'),
    settlements.proposal_sha256, new Set(places.map(place => place.id)), basemap.bounds, settlements.source.revision,
  ),
];

export const observationLabels = {
  ancient_site: 'Hipótesis de localización',
  modern_representative: 'Punto de referencia actual',
  course: 'Curso contemporáneo',
  extent: 'Extensión contemporánea',
} as const;

export const mapped = places.map(place => {
  const own = observations.filter(row => row.place_id === place.id);
  const shapes = [
    ...(place.location
      ? [{ role: 'modern_representative' as const, geometry: { type: 'Point' as const, coordinates: place.location.geometry.coordinates } }]
      : []),
    ...own,
  ];
  return { ...place, observations: own, shapes, hypotheses: hypotheses.filter(row => row.place_id === place.id) };
});
