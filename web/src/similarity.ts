// SPDX-License-Identifier: Apache-2.0
import type { ObservatoryRow } from './atlas.ts';

export const METHOD = 's73.sim.structure/1';
export const ratio = (a: number, b: number) => Math.max(a, b) === 0 ? 1 : Math.min(a, b) / Math.max(a, b);
export const dispersion = (q1: number, q3: number) => q1 + q3 === 0 ? 0 : (q3 - q1) / (q3 + q1);

export function features(row: ObservatoryRow) {
  const q1 = Number(row.leafUnits.q1), q3 = Number(row.leafUnits.q3);
  return [row.witnessUnits, Number(row.leavesPer100), row.maxDepth, dispersion(q1, q3)];
}

export function similarity(a: number[], b: number[]) {
  const components = [ratio(a[0], b[0]), ratio(a[1], b[1]), ratio(a[2], b[2]), 1 - Math.abs(a[3] - b[3])];
  return { components, score: components.reduce((sum, value) => sum + value, 0) * 25 };
}
