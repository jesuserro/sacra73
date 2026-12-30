// SPDX-License-Identifier: Apache-2.0
import { pinnedJson } from './profile';
import { bookUrl, catalogue, witnesses, canonicalCode } from './study';

const sources = [
  { code: 'MAT', release: 'v0.5.0', decision: 'S73-20261218-CONNECTIONS-01', count: 24, mapped: 23 },
  { code: 'MRK', release: 'v0.5.3', decision: 'S73-20261218-CONNECTIONS-02', count: 25, mapped: 20 },
  { code: 'LUK', release: 'v0.6.5', decision: 'S73-20261219-CONNECTIONS-03', count: 30, mapped: 28 },
  { code: 'JHN', release: 'v0.6.5', decision: 'S73-20261219-CONNECTIONS-04', count: 23, mapped: 16 },
  { code: 'ACT', release: 'v0.12.0', decision: 'S73-20261229-CONNECTIONS-05', count: 11, mapped: 10 },
];
type Passage = { passage: string; range: [string, string]; native_locators: string[] };
type Connection = {
  id: string; direction: string; relation: 'explicit-quotation' | 'explicit-reference';
  resolution: 'mapped' | 'unresolved'; confidence: 'high' | 'medium' | null;
  source: Passage; target: Passage | null; target_key: string;
  unresolved: { book: string | null; claim: string } | null;
  evidence: { formula_locator: string; formula: string; correspondence: string; uncertainty: string };
};
const ids = new Set<string>();
const name = (code: string) => catalogue.find(book => book.code === code)!.es;
function passage(value: Passage) {
  const [first, last] = value.range;
  const code = canonicalCode(first.split('.')[0]);
  const book = witnesses.webc.get(code);
  const order = book?.chapters.flatMap(chapter => chapter.order!) ?? [];
  const start = order.indexOf(first), end = order.indexOf(last);
  const complete = order.slice(start, end + 1);
  if (value.range.length !== 2 || start < 0 || end < start ||
      value.passage !== `s73.range/eng-web-c/2026-12-07/${first}..${last}` ||
      JSON.stringify(complete) !== JSON.stringify(value.native_locators)) {
    throw new Error('Invalid published connection range.');
  }
  return { code, first, last, locators: complete, label: `${name(code)} · ${first}${first === last ? '' : '–' + last}`,
    href: bookUrl('webc', code) };
}
export const connections = sources.map(group => {
  const rows: Connection[] = pinnedJson('S73_PUBLIC_CONNECTIONS_' + group.code);
  if (!Array.isArray(rows) || rows.length !== group.count ||
      rows.filter(row => row.resolution === 'mapped').length !== group.mapped) {
    throw new Error('Unexpected published connection coverage.');
  }
  return { ...group, name: name(group.code),
    rows: rows.map(row => {
      if (!new RegExp(`^s73\\.xref\\.${group.code.toLowerCase()}\\.[a-f0-9]{16}$`).test(row.id) ||
          ids.has(row.id) || row.direction !== 'source-to-target' ||
          !['explicit-quotation', 'explicit-reference'].includes(row.relation)) {
        throw new Error('Invalid published connection identity.');
      }
      ids.add(row.id);
      const source = passage(row.source);
      if (source.code !== group.code || !row.source.native_locators.includes(row.evidence.formula_locator) ||
          !['formula', 'correspondence', 'uncertainty'].every(key => typeof row.evidence[key as keyof Connection['evidence']] === 'string')) {
        throw new Error('Invalid connection source or evidence.');
      }
      let target = null;
      if (row.resolution === 'mapped') {
        if (!row.target || row.unresolved !== null || !['high', 'medium'].includes(row.confidence!) ||
            row.target_key !== row.target.passage) throw new Error('Invalid mapped connection.');
        target = passage(row.target);
      } else {
        const unresolved = row.unresolved;
        if (row.resolution !== 'unresolved' || row.target !== null || row.confidence !== null || !unresolved ||
            (unresolved.book !== null && !witnesses.webc.has(unresolved.book)) ||
            !unresolved.claim || row.target_key !== `unresolved:${unresolved.book ?? 'canon'}:${unresolved.claim}` ||
            !row.evidence.uncertainty) throw new Error('Invalid unresolved connection.');
      }
      return { ...row, source, target, namedBook: row.unresolved?.book ? name(row.unresolved.book) : null };
    }) };
});
const all = connections.flatMap(group => group.rows);
export const connectionTotals = {
  count: ids.size,
  mapped: all.filter(row => row.resolution === 'mapped').length,
  quotations: all.filter(row => row.relation === 'explicit-quotation').length,
  high: all.filter(row => row.confidence === 'high').length,
  medium: all.filter(row => row.confidence === 'medium').length,
};
const { count, mapped, quotations, high, medium } = connectionTotals;
if (count !== 113 || mapped !== 97 || quotations !== 80 || high !== 74 || medium !== 23) {
  throw new Error('Unexpected connection totals.');
}
