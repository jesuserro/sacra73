// SPDX-License-Identifier: Apache-2.0
// Equirectangular map with its standard parallel at the middle of the frame, so
// that distances near the centre keep their proportions. Labels are placed by a
// deterministic greedy search; no place has its own layout.
export type Bounds = [west: number, south: number, east: number, north: number];
export type Pair = [lon: number, lat: number];
export type Shape =
  | { type: 'Point'; coordinates: Pair }
  | { type: 'LineString'; coordinates: Pair[] }
  | { type: 'MultiLineString' | 'Polygon'; coordinates: Pair[][] }
  | { type: 'MultiPolygon'; coordinates: Pair[][][] };
type Box = [x1: number, y1: number, x2: number, y2: number];
export type Label = { x: number; y: number; anchor: 'start' | 'end' | 'middle'; leader: [number, number, number, number] | null };

const WIDTH = 360;
const KM_PER_DEGREE = 111.195;
const round = (value: number) => Number(value.toFixed(2));

export function frame([west, south, east, north]: Bounds) {
  const squeeze = Math.cos((south + north) / 2 * Math.PI / 180);
  const scale = WIDTH / ((east - west) * squeeze);
  const project = ([lon, lat]: Pair): [number, number] =>
    [round((lon - west) * squeeze * scale), round((north - lat) * scale)];
  return {
    width: WIDTH,
    height: round((north - south) * scale),
    project,
    kilometres: (km: number) => round(km / KM_PER_DEGREE * scale),
  };
}

export type Frame = ReturnType<typeof frame>;

const line = (map: Frame, points: Pair[]) => 'M' + points.map(point => map.project(point).join(' ')).join('L');

export function path(map: Frame, shape: Shape): string {
  switch (shape.type) {
    case 'LineString': return line(map, shape.coordinates);
    case 'MultiLineString': return shape.coordinates.map(part => line(map, part)).join('');
    case 'Polygon': return shape.coordinates.map(ring => line(map, ring) + 'Z').join('');
    case 'MultiPolygon': return shape.coordinates.map(part => path(map, { type: 'Polygon', coordinates: part })).join('');
    default: return '';
  }
}

/** Where a label attaches, and the area around it that labels must not cover. */
export function anchor(map: Frame, shape: Shape): { point: [number, number]; box: Box } {
  if (shape.type === 'Point') {
    const [x, y] = map.project(shape.coordinates);
    return { point: [x, y], box: [x - 6, y - 6, x + 6, y + 6] };
  }
  if (shape.type === 'LineString' || shape.type === 'MultiLineString') {
    const parts = shape.type === 'LineString' ? [shape.coordinates] : shape.coordinates;
    const longest = parts.reduce((a, b) => (b.length > a.length ? b : a));
    const [x, y] = map.project(longest[Math.floor(longest.length / 2)]);
    return { point: [x, y], box: [x - 3, y - 3, x + 3, y + 3] };
  }
  const rings = shape.type === 'Polygon' ? shape.coordinates : shape.coordinates.flat();
  const points = rings.flat().map(point => map.project(point));
  const xs = points.map(point => point[0]), ys = points.map(point => point[1]);
  const box: Box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  return { point: [round((box[0] + box[2]) / 2), round((box[1] + box[3]) / 2)], box };
}

const overlap = (a: Box, b: Box) =>
  Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));

export const labelBox = (x: number, y: number, text: string, side: Label['anchor']): Box => {
  const width = text.length * 6.4;
  const left = side === 'start' ? x : side === 'end' ? x - width : x - width / 2;
  return [left, y - 10, left + width, y + 3];
};

export function placeLabels(map: Frame, items: { text: string; shape: Shape }[], reserved: Box[] = []): Label[] {
  const anchors = items.map(item => anchor(map, item.shape));
  const taken: Box[] = [...reserved, ...anchors.map(item => item.box)];
  return items.map((item, index) => {
    const { point: [px, py], box: [x1, y1, x2, y2] } = anchors[index];
    let best: (Label & { box: Box; cost: number }) | undefined;
    for (const gap of [4, 14, 28, 46]) {
      const candidates: [number, number, Label['anchor']][] = [
        [x2 + gap, py + 4, 'start'], [x1 - gap, py + 4, 'end'],
        [x2 + gap, y1 - gap, 'start'], [x2 + gap, y2 + gap + 8, 'start'],
        [x1 - gap, y1 - gap, 'end'], [x1 - gap, y2 + gap + 8, 'end'],
        [px, y1 - gap - 2, 'middle'], [px, y2 + gap + 10, 'middle'],
      ];
      for (const [x, y, side] of candidates) {
        const box = labelBox(x, y, item.text, side);
        const outside = box[0] < 2 || box[1] < 2 || box[2] > map.width - 2 || box[3] > map.height - 2;
        const cost = taken.reduce((sum, other) => sum + overlap(box, other), 0) + (outside ? 1e6 : 0);
        if (!best || cost < best.cost) {
          best = {
            x: round(x), y: round(y), anchor: side, box, cost,
            leader: gap > 4 ? [px, py, round(x), round(y - 4)] : null,
          };
        }
      }
      if (best!.cost === 0) break;
    }
    taken.push(best!.box);
    const { x, y, anchor: side, leader } = best!;
    return { x, y, anchor: side, leader };
  });
}
