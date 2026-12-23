// SPDX-License-Identifier: Apache-2.0
import { gunzipSync } from 'node:zlib';
import { pinnedBytes, pinnedJson, profile } from './profile';

type ReleasedUnit = {
  book: string; native_book: string; chapter: string; label: string | null;
  locator: string; wording: string; unit_type: string; marker: string;
};

export function publicCorpus() {
  const manifest = pinnedJson('S73_PUBLIC_MANIFEST');
  if (manifest.artifacts['webc.json.gz'].sha256 !== profile.sha256.S73_PUBLIC_WEBC) {
    throw new Error('WEBC manifest and corpus pin disagree.');
  }
  const source = JSON.parse(gunzipSync(pinnedBytes('S73_PUBLIC_WEBC')).toString('utf8'));
  if (source.edition.edition_id !== 'webc' || source.edition.revision !== '2026-12-07') {
    throw new Error('Unexpected published edition.');
  }
  const books = new Map<string, { code: string; native: string; chapters: Map<string, {
    label: string; verses: { label: string; locator: string; wording: string }[];
    structural: { locator: string; kind: string; marker: string; wording: string }[];
    order: string[];
  }> }>();
  const locators = new Set<string>();
  let numbered = 0, structural = 0, empty = 0, ranges = 0;
  // The release array itself is in source order. Structural positions have no
  // numbered position, so sorting by that field would displace acrostic titles.
  for (const row of source.native_units as ReleasedUnit[]) {
    const { book, native_book, chapter, label, locator, wording, unit_type, marker } = row;
    if (locators.has(locator)) throw new Error('Duplicate released locator.');
    locators.add(locator);
    if (!books.has(book)) books.set(book, { code: book, native: native_book, chapters: new Map() });
    const entry = books.get(book)!;
    if (entry.native !== native_book) throw new Error('Inconsistent native book.');
    if (!entry.chapters.has(chapter)) entry.chapters.set(chapter, { label: chapter, verses: [], structural: [], order: [] });
    const part = entry.chapters.get(chapter)!;
    part.order.push(locator);
    if (unit_type === 'numbered-verse') {
      if (label === null) throw new Error('Missing released verse label.');
      part.verses.push({ label, locator, wording });
      numbered++;
      if (wording === '') empty++;
      if (label.includes('-')) ranges++;
    } else {
      part.structural.push({ locator, kind: unit_type, marker, wording });
      structural++;
    }
  }
  const chapters = [...books.values()].reduce((sum, book) => sum + book.chapters.size, 0);
  if (books.size !== 73 || chapters !== 1328 || numbered !== 35408 || structural !== 139 || empty !== 29 || ranges !== 5) {
    throw new Error('Unexpected released corpus coverage.');
  }
  return [...books.values()].map(book => ({ ...book, chapters: [...book.chapters.values()] }));
}
