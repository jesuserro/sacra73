// SPDX-License-Identifier: Apache-2.0
// Structural atlas: strict loader for the published structural observatory v1 CSV
// (v0.6.17 structure bundle, audited in v0.6.18). Values are displayed as published;
// this module only validates them. Fingerprint v1 is never recalculated here.
import { pinnedBytes, publicMode } from './profile.ts';

/** Exact CSV decimal string with six fractional digits, e.g. "14.250000". */
export type Decimal6 = string;

export type LeafUnits = { min: number; q1: Decimal6; median: Decimal6; q3: Decimal6; max: number };

export type ObservatoryRow = {
  outline: string;
  type: 'reference' | 'alternative';
  /** Canonical book code (upper case), derived from the outline ID. */
  code: string;
  witnessUnits: number;
  coveredUnits: number;
  leafCount: number;
  leavesPer100: Decimal6;
  maxDepth: number;
  leafUnits: LeafUnits;
};

/** Native WEBC counts per canonical book, in canonical order. */
export type NativeBook = { code: string; es: string; en: string; chapters: number; numbered: number; structural: number };

export type AtlasBook = NativeBook & {
  testament: 'AT' | 'NT';
  /** Native positions: numbered plus structural WEBC units. */
  positions: number;
  reference: ObservatoryRow;
};

export type Atlas = {
  books: AtlasBook[];
  totals: { books: number; ot: number; nt: number; positions: number; numbered: number; structural: number; leaves: number; alternatives: number };
};

export type AtlasExpectation = { references: number; alternatives: number; ot: number; positions: number; numbered: number; structural: number; leaves: number };

// Published v0.6.18 audit totals for the 73 reference outlines.
export const PUBLISHED: AtlasExpectation = {
  references: 73, alternatives: 3, ot: 46, positions: 35547, numbered: 35408, structural: 139, leaves: 2768,
};

export const HEADER = [
  'outline', 'outline_type', 'witness_units', 'covered_units', 'leaf_count', 'leaves_per_100_witness_units',
  'max_depth', 'leaf_units_min', 'leaf_units_q1', 'leaf_units_median', 'leaf_units_q3', 'leaf_units_max',
] as const;

const INTEGER = /^(0|[1-9][0-9]*)$/;
const DECIMAL6 = /^(0|[1-9][0-9]*)\.[0-9]{6}$/;
const REFERENCE = /^s73\.ref\.([a-z0-9]{3})$/;
const ALTERNATIVE = /^s73\.alt\.([a-z0-9]{3})\.[a-z0-9]+(?:-[a-z0-9]+)*$/;

const fail = (message: string): never => { throw new Error(`Observatory CSV: ${message}`); };

function integer(value: string, field: string) {
  if (!INTEGER.test(value)) fail(`${field} is not an integer`);
  const result = Number(value);
  if (!Number.isSafeInteger(result)) fail(`${field} is out of range`);
  return result;
}

function decimal6(value: string, field: string) {
  if (!DECIMAL6.test(value)) fail(`${field} is not a six-place decimal`);
  return value;
}

/** Millionths of a Decimal6 as an exact integer. */
const micros = (value: Decimal6) => BigInt(value.replace('.', ''));

/** leaves × 100 / units, rounded to six places with ties to even (fingerprint v1 convention). */
export function density(leaves: number, units: number): Decimal6 {
  const numerator = BigInt(leaves) * 100_000_000n, denominator = BigInt(units);
  let quotient = numerator / denominator;
  const twice = 2n * (numerator % denominator);
  if (twice > denominator || (twice === denominator && quotient % 2n === 1n)) quotient++;
  const digits = quotient.toString().padStart(7, '0');
  return `${digits.slice(0, -6)}.${digits.slice(-6)}`;
}

/** Parse one CSV row strictly and check its internal factual consistency. */
function row(line: string, index: number): ObservatoryRow {
  const cells = line.split(',');
  if (cells.length !== HEADER.length) fail(`row ${index} has ${cells.length} fields`);
  const [outline, type, ...values] = cells;
  const where = `row ${index}`;
  let code: string;
  if (type === 'reference') {
    code = (REFERENCE.exec(outline) ?? fail(`${where} has an invalid reference ID`))[1].toUpperCase();
  } else if (type === 'alternative') {
    code = (ALTERNATIVE.exec(outline) ?? fail(`${where} has an invalid alternative ID`))[1].toUpperCase();
  } else {
    return fail(`${where} has an unknown outline type`);
  }
  const [witness, covered, leaves, per100, depth, min, q1, median, q3, max] = values;
  const result: ObservatoryRow = {
    outline, type, code,
    witnessUnits: integer(witness, `${where} witness_units`),
    coveredUnits: integer(covered, `${where} covered_units`),
    leafCount: integer(leaves, `${where} leaf_count`),
    leavesPer100: decimal6(per100, `${where} leaves_per_100_witness_units`),
    maxDepth: integer(depth, `${where} max_depth`),
    leafUnits: {
      min: integer(min, `${where} leaf_units_min`),
      q1: decimal6(q1, `${where} leaf_units_q1`),
      median: decimal6(median, `${where} leaf_units_median`),
      q3: decimal6(q3, `${where} leaf_units_q3`),
      max: integer(max, `${where} leaf_units_max`),
    },
  };
  const { witnessUnits, coveredUnits, leafCount, maxDepth, leafUnits: l } = result;
  if (witnessUnits < 1 || coveredUnits < 1 || coveredUnits > witnessUnits) fail(`${where} has inconsistent coverage`);
  if (leafCount < 1 || maxDepth < 1) fail(`${where} has no terminal leaves below the root`);
  if (result.leavesPer100 !== density(leafCount, witnessUnits)) fail(`${where} density disagrees with its leaves and units`);
  // Quartiles interpolate integer leaf sizes at p × (n − 1) with p in quarters, so
  // they are exact quarters; the five-number summary must be ordered and bounded.
  const five = [BigInt(l.min) * 1_000_000n, micros(l.q1), micros(l.median), micros(l.q3), BigInt(l.max) * 1_000_000n];
  if (five.some(value => value % 250_000n !== 0n)) fail(`${where} quantile is not an exact quarter`);
  if (l.min < 1 || five.some((value, i) => i > 0 && value < five[i - 1]) || l.max > coveredUnits) {
    fail(`${where} has an inconsistent leaf size distribution`);
  }
  if (leafCount === 1 && five.some(value => value !== five[0])) fail(`${where} has a single leaf with spread`);
  // Every covered unit lies in at least one leaf.
  if (BigInt(l.max) * BigInt(leafCount) < BigInt(coveredUnits)) fail(`${where} leaves cannot cover its units`);
  return result;
}

/**
 * Parse the exact observatory CSV and join its reference rows to the native WEBC
 * counts of the canonical books (given in canonical order). Alternatives are
 * validated and counted, then excluded.
 */
export function parseObservatory(text: string, natives: NativeBook[], expect: AtlasExpectation = PUBLISHED): Atlas {
  if (!text.endsWith('\n') || text.includes('\r') || text.endsWith('\n\n')) fail('expected LF line endings and one final LF');
  const [header, ...lines] = text.slice(0, -1).split('\n');
  if (header !== HEADER.join(',')) fail('unexpected header');
  const rows = lines.map((line, i) => row(line, i + 1));
  const outlines = new Set(rows.map(r => r.outline));
  if (outlines.size !== rows.length) fail('duplicate outline');
  const references = rows.filter(r => r.type === 'reference');
  const alternatives = rows.filter(r => r.type === 'alternative');
  if (rows.length !== expect.references + expect.alternatives || references.length !== expect.references ||
      alternatives.length !== expect.alternatives) {
    fail('unexpected row counts');
  }
  if (natives.length !== expect.references || new Set(natives.map(b => b.code)).size !== natives.length) {
    fail('unexpected canonical catalogue');
  }
  const byCode = new Map(references.map(r => [r.code, r]));
  if (byCode.size !== references.length || natives.some(b => !byCode.has(b.code))) {
    fail('reference outlines and canonical catalogue differ');
  }
  const positions = new Map(natives.map(b => [b.code, b.numbered + b.structural]));
  for (const r of rows) {
    const units = positions.get(r.code) ?? fail(`${r.outline} names a book outside the catalogue`);
    if (r.witnessUnits !== units) fail(`${r.outline} witness units differ from the WEBC native positions`);
    if (r.type === 'reference' && r.coveredUnits !== r.witnessUnits) fail(`${r.outline} does not cover its book`);
  }
  const books: AtlasBook[] = natives.map((native, i) => ({
    ...native,
    testament: i < expect.ot ? 'AT' : 'NT',
    positions: native.numbered + native.structural,
    reference: byCode.get(native.code)!,
  }));
  const sum = (pick: (b: AtlasBook) => number) => books.reduce((total, b) => total + pick(b), 0);
  const totals = {
    books: books.length, ot: expect.ot, nt: books.length - expect.ot,
    positions: sum(b => b.positions), numbered: sum(b => b.numbered), structural: sum(b => b.structural),
    leaves: sum(b => b.reference.leafCount), alternatives: alternatives.length,
  };
  if (totals.positions !== expect.positions || totals.numbered !== expect.numbered ||
      totals.structural !== expect.structural || totals.leaves !== expect.leaves ||
      sum(b => b.reference.coveredUnits) !== expect.positions) {
    fail('totals differ from the published audit');
  }
  return { books, totals };
}

/** Spanish integer display: "35.547". */
export const formatInteger = (value: number) => String(value).replace(/\B(?=(\d{3})+$)/g, '.');

/** Spanish decimal display of a Decimal6, rounded half to even to `places`: "4,83"; `trim` drops trailing zeros: "20,5". */
export function formatDecimal(value: Decimal6, places: number, trim = true) {
  const scale = 10n ** BigInt(6 - places);
  const exact = micros(value);
  let quotient = exact / scale;
  const twice = 2n * (exact % scale);
  if (twice > scale || (twice === scale && quotient % 2n === 1n)) quotient++;
  const digits = quotient.toString().padStart(places + 1, '0');
  const whole = formatInteger(Number(digits.slice(0, digits.length - places)));
  const fraction = places ? (trim ? digits.slice(-places).replace(/0+$/, '') : digits.slice(-places)) : '';
  return fraction ? `${whole},${fraction}` : whole;
}

/** Public build only: read the checksum-pinned CSV named by S73_PUBLIC_OBSERVATORY. */
export function loadAtlas(natives: NativeBook[]): Atlas {
  if (!publicMode) throw new Error('The structural atlas is public-only.');
  const bytes = pinnedBytes('S73_PUBLIC_OBSERVATORY');
  if (bytes.some(byte => byte > 0x7e || (byte < 0x20 && byte !== 0x0a))) fail('expected printable ASCII');
  return parseObservatory(bytes.toString('ascii'), natives);
}
