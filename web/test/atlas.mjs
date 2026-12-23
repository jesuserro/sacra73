// SPDX-License-Identifier: Apache-2.0
// Offline strict-loader test with invented rows only; no published data is stored here.
// Run from web/: node --experimental-strip-types test/atlas.mjs
import assert from 'node:assert/strict';

process.env.S73_MODE = 'public'; // profile import only; no input is read.
const { parseObservatory, density, formatInteger, formatDecimal, HEADER } = await import('../src/atlas.ts');

// Invented catalogue: four books, two "OT" and two "NT".
const natives = [
  { code: 'AAA', es: 'Aa', en: 'Aa', chapters: 2, numbered: 40, structural: 2 },
  { code: 'BBB', es: 'Bb', en: 'Bb', chapters: 1, numbered: 10, structural: 0 },
  { code: 'CC1', es: 'Cc', en: 'Cc', chapters: 3, numbered: 25, structural: 0 },
  { code: 'DDD', es: 'Dd', en: 'Dd', chapters: 1, numbered: 7, structural: 0 },
];
const expect = { references: 4, alternatives: 1, ot: 2, positions: 84, numbered: 82, structural: 2, leaves: 12 };
const rows = [
  's73.ref.aaa,reference,42,42,5,11.904762,2,4,6.000000,8.000000,10.000000,14',
  's73.ref.bbb,reference,10,10,2,20.000000,1,4,4.500000,5.000000,5.500000,6',
  's73.ref.cc1,reference,25,25,4,16.000000,3,3,5.250000,6.000000,7.000000,10',
  's73.ref.ddd,reference,7,7,1,14.285714,1,7,7.000000,7.000000,7.000000,7',
  's73.alt.aaa.invented-path,alternative,42,9,2,4.761905,1,4,4.250000,4.500000,4.750000,5',
];
const csv = list => [HEADER.join(','), ...list].join('\n') + '\n';

const atlas = parseObservatory(csv(rows), natives, expect);
assert.deepEqual(atlas.books.map(book => [book.code, book.testament, book.positions]),
  [['AAA', 'AT', 42], ['BBB', 'AT', 10], ['CC1', 'NT', 25], ['DDD', 'NT', 7]]);
assert.deepEqual(atlas.totals, { books: 4, ot: 2, nt: 2, positions: 84, numbered: 82, structural: 2, leaves: 12, alternatives: 1 });
assert.deepEqual(atlas.books[0].reference.leafUnits, { min: 4, q1: '6.000000', median: '8.000000', q3: '10.000000', max: 14 });
assert.equal(atlas.books[3].reference.leavesPer100, '14.285714');

// Fingerprint v1 rounding (ties to even) and Spanish display.
assert.equal(density(1, 8), '12.500000');
assert.equal(density(74, 1533), '4.827136');
assert.equal(density(1, 3), '33.333333');
assert.equal(density(2, 3), '66.666667');
assert.equal(formatInteger(35547), '35.547');
assert.equal(formatInteger(139), '139');
assert.equal(formatDecimal('14.250000', 2), '14,25');
assert.equal(formatDecimal('20.500000', 2), '20,5');
assert.equal(formatDecimal('27.000000', 2), '27');
assert.equal(formatDecimal('6.501548', 2, false), '6,50');
assert.equal(formatDecimal('0.125000', 2, false), '0,12');
assert.equal(formatDecimal('0.135000', 2, false), '0,14');
assert.equal(formatDecimal('1234.999000', 2, false), '1.235,00');

const rejects = (text, list = natives, message) => assert.throws(() => parseObservatory(text, list, expect),
  error => error.message.startsWith('Observatory CSV:') && (!message || error.message.includes(message)), message);
const replace = (index, from, to) => rows.map((row, i) => i === index ? row.replace(from, to) : row);

rejects(csv(rows).replace('outline,', 'outlines,'), natives, 'header');
rejects(csv(rows).replaceAll('\n', '\r\n'), natives, 'LF');
rejects(csv(rows).slice(0, -1), natives, 'LF');
rejects(csv(rows) + '\n', natives, 'LF');
rejects(csv([...rows, rows[1]]), natives, 'duplicate');
rejects(csv(rows.slice(0, 3).concat(rows[4])), natives, 'row counts');
rejects(csv([...rows, 's73.alt.bbb.other,alternative,10,4,1,10.000000,1,4,4.000000,4.000000,4.000000,4']), natives, 'row counts');
rejects(csv(replace(1, 'reference', 'other')), natives, 'unknown outline type');
rejects(csv(replace(1, 's73.ref.bbb', 's73.ref.BBB')), natives, 'reference ID');
rejects(csv(replace(1, 's73.ref.bbb', 's73.ref.zzz')), natives, 'catalogue');
rejects(csv(replace(4, 's73.alt.aaa', 's73.alt.zzz')), natives, 'outside the catalogue');
rejects(csv(rows), natives.map(b => b.code === 'DDD' ? { ...b, code: 'EEE' } : b), 'catalogue');
rejects(csv(rows), natives.slice(0, 3), 'canonical catalogue');
rejects(csv(replace(0, ',6.000000,', ',6.000000,1,')), natives, 'fields');
rejects(csv(replace(1, ',10,10,2,', ',10,9,2,')), natives, 'cover');
rejects(csv(replace(1, ',10,10,2,', ',10,11,2,')), natives, 'coverage');
rejects(csv(rows), natives.map(b => b.code === 'BBB' ? { ...b, numbered: 11 } : b), 'WEBC native positions');
rejects(csv(replace(4, ',42,9,2,4.761905,', ',43,9,2,4.651163,')), natives, 'WEBC native positions');
rejects(csv(replace(1, '20.000000', '20.000001')), natives, 'density');
rejects(csv(replace(1, '20.000000', '20.0')), natives, 'six-place');
rejects(csv(replace(1, ',10,10,', ',010,10,')), natives, 'integer');
rejects(csv(replace(1, ',10,10,', ',1e1,10,')), natives, 'integer');
rejects(csv(replace(1, ',20.000000,1,', ',20.000000,0,')), natives, 'below the root');
rejects(csv(replace(1, '4.500000,5.000000', '5.500000,5.000000')), natives, 'distribution');
rejects(csv(replace(1, '4.500000', '4.600000')), natives, 'quarter');
rejects(csv(replace(3, '7,7.000000,7.000000,7.000000,7', '6,7.000000,7.000000,7.000000,7')), natives, 'spread');
rejects(csv(replace(3, '7,7.000000,7.000000,7.000000,7', '6,6.000000,6.000000,6.000000,6')), natives, 'cover its units');
// A consistent but different total must still fail against the expected audit totals.
assert.throws(() => parseObservatory(csv(rows), natives, { ...expect, leaves: 13 }), /totals/);
assert.throws(() => parseObservatory(csv(rows), natives, { ...expect, structural: 3 }), /totals/);
console.log('Atlas loader: invented valid CSV joined in canonical order; rounding, Spanish display and 29 malformed or inconsistent inputs rejected.');
