// SPDX-License-Identifier: Apache-2.0
import { execFileSync } from 'node:child_process';
import { catalogue, witnesses, bookUrl, chapterId } from './study';
import { pinnedJson, profile, publicMode } from './profile';

export type IndexNode = {
  id: string;
  title: string;
  range?: string;
  href?: string;
  note?: string;
  children: IndexNode[];
  book?: string;
};

const units = new Map<string, { href: string; wording: string; label: string }>();
for (const [code, book] of witnesses.webc) {
  for (const chapter of book.chapters) {
    for (const unit of [...chapter.verses, ...chapter.structural]) {
      units.set(unit.locator, { href: bookUrl('webc', code) + '#' + unit.locator, wording: unit.wording, label: 'label' in unit ? unit.label : 'Cap. ' + unit.locator.split('.')[1] + ' · encabezado / heading' });
    }
  }
}

function unit(locator: string) {
  const value = units.get(locator);
  if (!value) throw new Error(`Missing WEBC locator: ${locator}`);
  return value;
}

function range(locators: string[]) {
  const first = locators[0];
  const last = locators.at(-1)!;
  const citation = (locator: string) => {
    const [, chapter, verse] = locator.split('.');
    return verse.startsWith('u') ? unit(locator).label : `${chapter}:${unit(locator).label}`;
  };
  return first === last ? citation(first) : `${citation(first)}–${citation(last)}`;
}

type Reference = { id: string; parent: string | null; titles: { es: string }; native_locators: string[] };
function canonicalRows(): Reference[] {
  return pinnedJson(publicMode ? 'S73_PUBLIC_REFERENCE' : 'S73_CANONICAL_OUTLINE');
}

export function canonicalIndex(): IndexNode[] {
  const rows = canonicalRows();
  const nodes = new Map<string, IndexNode>();
  const roots: IndexNode[] = [];
  for (const row of rows) {
    const locators = row.native_locators;
    locators.forEach(unit);
    const node: IndexNode = {
      id: row.id, title: row.titles.es, range: range(locators),
      href: unit(locators[0]).href, children: [],
    };
    if (nodes.has(row.id)) throw new Error('Duplicate canonical node');
    nodes.set(row.id, node);
    if (row.parent) {
      const parent = nodes.get(row.parent);
      if (!parent) throw new Error('Missing canonical parent');
      parent.children.push(node);
    } else {
      node.book = row.id.split('.').at(-1)!.toUpperCase();
      roots.push(node);
    }
  }
  if (nodes.size !== profile.canonical.nodes || roots.map(node => node.book).join() !== catalogue.map(book => book.code).join()) {
    throw new Error('Unexpected canonical outline');
  }
  return roots;
}

export function canonicalTargets() {
  const targets = new Map<string, string | undefined>();
  const ranges = new Map<string, string | undefined>();
  const setKey = (locators: string[]) => JSON.stringify([...new Set(locators)].sort());
  for (const row of canonicalRows()) {
    const href = unit(row.native_locators[0]).href;
    const key = setKey(row.native_locators);
    // Shared starts and duplicate complete ranges cannot identify one node.
    targets.set(href, targets.has(href) ? undefined : row.id);
    ranges.set(key, ranges.has(key) ? undefined : row.id);
  }
  for (const [code, book] of witnesses.webc) {
    for (const chapter of book.chapters) {
      const locators = [...chapter.verses, ...chapter.structural].map(unit => unit.locator);
      targets.set(bookUrl('webc', code) + '#' + chapterId(chapter.label), ranges.get(setKey(locators)));
    }
  }
  return targets;
}

type NativeSection = { id: string; kind: string; position: number; parent_position: number | null };
type NativeLink = { section_id: string; passage_id: string; start_basis: string; end_basis: string };
type NativePassage = { id: string; spans: { locator: string }[] };
export function nativeIndex(): IndexNode[] {
  const outline = pinnedJson('S73_WEBC_OUTLINE');
  const titles: Record<string, string> = JSON.parse(execFileSync('python3', ['scripts/webc_titles.py'], { encoding: 'utf8' }));
  const links = new Map<string, NativeLink>(outline.links.map((link: NativeLink) => [link.section_id, link]));
  const passages = new Map<string, NativePassage>(outline.passages.map((passage: NativePassage) => [passage.id, passage]));
  const books = new Map<string, IndexNode>(catalogue.map(book => [book.code, {
    id: 'book-' + book.code.toLowerCase(), book: book.code, title: book.en,
    href: bookUrl('webc', book.code), children: [],
  }]));
  const nodes = new Map<number, IndexNode>();
  for (const row of outline.sections as NativeSection[]) {
    const native = row.id.split(':')[0];
    const code = native === 'ESG' ? 'EST' : native === 'DAG' ? 'DAN' : native;
    const link = links.get(row.id);
    const locators = link ? passages.get(link.passage_id)!.spans.map(span => span.locator) : [];
    locators.forEach(unit);
    const start = locators[0];
    const title = row.kind === 'structural-anchor' ? unit(start).wording : titles[row.id];
    const node: IndexNode = {
      id: row.id, title: title || (row.kind === 'introduction' ? 'Introduction' : 'Heading (title unavailable)'),
      range: start ? range(locators) : undefined, href: start ? unit(start).href : undefined,
      note: !link ? 'Introduction · no reading anchor' :
        link.start_basis === 'inferred' || link.end_basis === 'inferred' ? 'Inferred range' : undefined,
      children: [],
    };
    nodes.set(row.position, node);
    const parent = row.parent_position ? nodes.get(row.parent_position) : books.get(code);
    if (!parent) throw new Error('Missing native parent');
    parent.children.push(node);
  }
  for (const book of books.values()) {
    if (!book.children.length) book.note = 'No native outline sections recorded.';
  }
  if (nodes.size !== profile.native.sections || links.size !== profile.native.links || outline.markers.length !== profile.native.markers) throw new Error('Unexpected native outline');
  return [...books.values()];
}
