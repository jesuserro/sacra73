// SPDX-License-Identifier: Apache-2.0
// Equirectangular plate carrée: one degree of longitude and one of latitude
// occupy the same SVG length. Bounds frame the three approved representative
// points with a margin. No coastline, borders or inferred geometry.
export const atlasMap = {
  lonMin: 34.9,
  lonMax: 35.9,
  latMin: 31.5,
  latMax: 33.2,
  scale: 220,
  pad: 36,
} as const;

const round = (value: number) => Number(value.toFixed(6));

export function projectPoint(lon: number, lat: number) {
  return {
    x: round(atlasMap.pad + (lon - atlasMap.lonMin) * atlasMap.scale),
    y: round(atlasMap.pad + (atlasMap.latMax - lat) * atlasMap.scale),
  };
}

export function atlasMapSize() {
  return {
    width: round(atlasMap.pad * 2 + (atlasMap.lonMax - atlasMap.lonMin) * atlasMap.scale),
    height: round(atlasMap.pad * 2 + (atlasMap.latMax - atlasMap.latMin) * atlasMap.scale),
  };
}

export function atlasMapGrid() {
  const lons: number[] = [];
  const lats: number[] = [];
  for (let lon = 35; lon <= 35.5; lon += 0.5) lons.push(lon);
  for (let lat = 32; lat <= 33; lat += 0.5) lats.push(lat);
  return { lons, lats };
}

export const atlasMapLabels: Record<string, { dx: number; dy: number; anchor: 'start' | 'end' }> = {
  cafarnaum: { dx: 8, dy: -8, anchor: 'start' },
  nazaret: { dx: -8, dy: 4, anchor: 'end' },
  jerusalen: { dx: 8, dy: 14, anchor: 'start' },
};
