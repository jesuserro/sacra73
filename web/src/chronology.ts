// SPDX-License-Identifier: Apache-2.0
// Strict reader for the dated event assertions projected from PostGIS.
// Years are signed astronomical Gregorian years: 0 is 1 BC and -1 is 2 BC.
import { fields, text } from './events.ts';

export type Assertion = {
  event_id: string; source_id: string; source_version: string; locator: string;
  axis: 'astronomical_gregorian'; years: [number, number]; precision: 'year'; certainty: 'uncertain';
  uri: string; sha256: string; retrieved: string; kind: string; attribution: string; note: string;
};

export type Segment = { min: number; max: number; rows: Assertion[] };

function check(valid: unknown): asserts valid {
  if (!valid) throw new Error('Invalid chronology projection.');
}

export function validateChronology(raw: string, proposal: string, events: Set<string>): Assertion[] {
  const data = JSON.parse(raw);
  check(raw === JSON.stringify(data) + '\n');
  fields(data, 'assertions coverage proposal_sha256 schema');
  check(data.schema === 's73.chronology-projection/1' && data.coverage === 'partial');
  check(data.proposal_sha256 === proposal && Array.isArray(data.assertions) && data.assertions.length > 0);
  const seen = new Set<string>();
  for (const row of data.assertions as Assertion[]) {
    fields(row, 'attribution axis certainty event_id kind locator note precision retrieved sha256 source_id source_version uri years');
    check(events.has(row.event_id));
    check(row.axis === 'astronomical_gregorian' && row.precision === 'year' && row.certainty === 'uncertain');
    check(Array.isArray(row.years) && row.years.length === 2 && row.years.every(Number.isSafeInteger));
    check(row.years[0] <= row.years[1]);
    for (const value of [row.source_id, row.source_version, row.locator, row.kind, row.attribution, row.note]) text(value);
    check(/^\d{4}-\d\d-\d\d$/.test(row.retrieved) && /^[a-f0-9]{64}$/.test(row.sha256));
    check(/^https:\/\/[^\s"<>]+$/.test(row.uri));
    const key = [row.event_id, row.source_id, row.source_version, row.locator].join('|');
    check(!seen.has(key));
    seen.add(key);
  }
  return data.assertions;
}

// Human years have no year zero.
export const era = (year: number) => year <= 0 ? `${1 - year} a.C.` : `${year} d.C.`;

export function yearsLabel([first, last]: [number, number]): string {
  if (first === last) return era(first);
  if (last <= 0) return `${1 - first}–${1 - last} a.C.`;
  if (first > 0) return `${first}–${last} d.C.`;
  return `${era(first)}–${era(last)}`;
}

// Distant periods get separate scales; a shared one would flatten the first century.
export function segments(assertions: Assertion[], gap = 200): Segment[] {
  const out: Segment[] = [];
  for (const row of [...assertions].sort((a, b) => a.years[0] - b.years[0] || a.years[1] - b.years[1])) {
    const current = out.at(-1);
    if (current && row.years[0] - current.max <= gap) {
      current.max = Math.max(current.max, row.years[1]);
      current.rows.push(row);
    } else {
      out.push({ min: row.years[0], max: row.years[1], rows: [row] });
    }
  }
  return out;
}

// Percentages within one segment. Each year, first and last included, has one slot.
export function place({ min, max }: Segment, [first, last]: [number, number]) {
  const slots = max - min + 1;
  const percent = (value: number) => Number((100 * value / slots).toFixed(3));
  return { left: percent(first - min), width: percent(last - first + 1) };
}
