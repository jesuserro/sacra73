// SPDX-License-Identifier: Apache-2.0
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { pinnedJson, synthetic, publicMode } from './profile';
import { publicCorpus, publicTorres } from './public-corpus';

export const editions = {
  torres: { name: 'Torres Amat', revision: 'Barcelona 1883–1884 · Emendatio 1.0.0', lang: 'es', versification: 'Vulgate 1.0.0' },
  webc: { name: 'World English Bible Catholic', revision: 'eBible.org · 2026-12-07', lang: 'en', versification: 'WEBC USFM 2026-12-07' },
} as const;
export type Edition = keyof typeof editions;
type Verse = { label: string; locator: string; wording: string };
type Structural = { locator: string; kind: string; marker: string; wording: string };
type Chapter = { label: string; verses: Verse[]; structural: Structural[]; order?: string[] };
type Book = { code: string; native: string; title: string; chapters: Chapter[] };
type SourceChapter = Omit<Chapter, 'structural'> & { structural?: Structural[] };
type SourceBook = { code: string; native_usfm?: string; title_usfm_h?: string; chapters: SourceChapter[] };

const source = publicMode ? null : pinnedJson('S73_PAYLOAD');
if (source && source.reader_schema_version !== 1) throw new Error('Unexpected reader schema.');
if (source && Boolean(source.synthetic) !== synthetic) throw new Error('Payload and build profile disagree.');

const catalogueBytes = readFileSync('../src/sacra73/books.tsv');
if (publicMode && createHash('sha256').update(catalogueBytes).digest('hex') !==
    'f1a5d4dae1dc3d08f010111683182b32c878933b133fe2a14da84eaca78dc5bd') {
  throw new Error('Public factual catalogue checksum mismatch.');
}
export const catalogue = catalogueBytes.toString('utf8').trim().split('\n').map(line => {
    const [code, en, es] = line.split('\t');
    return { code, en, es };
  });
// Catholic presentation order, matching reference_presentation.py.
const maccabees = catalogue.filter(book => ['1MA', '2MA'].includes(book.code));
catalogue.splice(catalogue.findIndex(book => book.code === '1MA'), 2);
catalogue.splice(catalogue.findIndex(book => book.code === 'EST') + 1, 0, ...maccabees);
if (catalogue.length !== 73 || new Set(catalogue.map(book => book.code)).size !== 73) {
  throw new Error('Expected 73 distinct canonical books.');
}

const canonicalAliases: Record<string, string> = { ESG: 'EST', DAG: 'DAN' };
export const canonicalCode = (code: string) => canonicalAliases[code] ?? code;

function project(edition: Edition): Map<string, Book> {
  const books: SourceBook[] = source.witnesses[edition].corpus.books;
  const result = new Map<string, Book>();
  for (const book of books) {
    const code = canonicalCode(book.code);
    const meta = catalogue.find(item => item.code === code);
    if (!meta || result.has(code)) throw new Error('Unexpected or duplicate canonical book.');
    result.set(code, {
      code,
      native: book.native_usfm ?? book.code,
      title: book.title_usfm_h ?? meta.en,
      chapters: book.chapters.map(chapter => ({
        label: chapter.label,
        verses: chapter.verses.map(({ label, locator, wording }) => ({ label, locator, wording })),
        structural: (chapter.structural ?? []).map(({ locator, kind, marker, wording }) => ({ locator, kind, marker, wording })),
      })),
    });
  }
  if (result.size !== catalogue.length) throw new Error('Incomplete witness.');
  return result;
}

function publishedWitness(): Map<string, Book> {
  return new Map(publicCorpus().map(book => {
    const meta = catalogue.find(meta => meta.code === book.code);
    if (!meta) throw new Error('Unknown published book.');
    return [book.code, { ...book, title: meta.en }];
  }));
}

// Torres keeps its own native book titles; ESG and DAG map to canonical codes only.
function publishedTorres(): Map<string, Book> {
  const books = new Map(publicTorres().map(book => [book.code, book]));
  if (catalogue.some(meta => !books.has(meta.code))) throw new Error('Incomplete Torres witness.');
  return books;
}

export const witnesses = publicMode
  ? { torres: publishedTorres(), webc: publishedWitness() }
  : { torres: project('torres'), webc: project('webc') };
export const editionKeys: Edition[] = ['torres', 'webc'];
export const bookUrl = (edition: Edition, code: string) => `/read/${edition}/${code.toLowerCase()}/`;
export const chapterId = (label: string) => `chapter-${label}`;

export function metrics(code: string) {
  const book = witnesses.torres.get(code)!;
  const verses = book.chapters.flatMap(chapter => chapter.verses);
  const lengths = verses.map(verse => Array.from(verse.wording).length);
  const min = Math.min(...lengths);
  const max = Math.max(...lengths);
  return {
    chapters: book.chapters.length,
    verses: verses.length,
    mean: (lengths.reduce((sum, length) => sum + length, 0) / lengths.length).toFixed(1),
    min,
    max,
    minLocator: verses[lengths.indexOf(min)].locator,
    maxLocator: verses[lengths.indexOf(max)].locator,
  };
}
