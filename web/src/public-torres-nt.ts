// SPDX-License-Identifier: Apache-2.0
// Public-only loader for the tracked sanitized Torres Amat NT native chapter index.
// Private and synthetic profiles must never import or evaluate this module.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { publicMode } from './profile';
import { bookUrl, catalogue } from './study';
import { publicTorres } from './public-corpus';

export const TORRES_NT_SHA256 = '38de865ee10e24e084d695a15718ffe3f5fcc61c65845950a5871ab3f9897658';
export const TORRES_NT_APPROVAL_SHA256 = 'ec062c3a0250ceda46a659e21f2d58a10627927f08e6c1b6390e38555368e926';
export const TORRES_NT_SOURCE = 'https://archive.org/details/AI159';
export const TORRES_NT_PDM = 'https://creativecommons.org/publicdomain/mark/1.0/';

const CHAPTER_KEYS = ['locator', 'heading', 'argument', 'first', 'last'] as const;
const SOURCE_KEYS = ['title', 'author', 'publication', 'holding_institution', 'identifier', 'public_domain_mark'] as const;
const NULL_HEADINGS = ['PHM.1', '2JN.1', '3JN.1', 'JUD.1'] as const;
const NT_CODES = [
  'MAT', 'MRK', 'LUK', 'JHN', 'ACT', 'ROM', '1CO', '2CO', 'GAL', 'EPH', 'PHP', 'COL',
  '1TH', '2TH', '1TI', '2TI', 'TIT', 'PHM', 'HEB', 'JAS', '1PE', '2PE', '1JN', '2JN', '3JN', 'JUD', 'REV',
] as const;

export type TorresNtChapter = {
  locator: string;
  heading: string | null;
  argument: string;
  first: string;
  last: string;
  label: string;
  chapterHref: string;
  firstHref: string;
  lastHref: string;
};

export type TorresNtBook = {
  code: string;
  native: string;
  es: string;
  title: string;
  reader: string;
  chapters: TorresNtChapter[];
};

export type TorresNtIndex = {
  schema: string;
  edition: string;
  source: {
    title: string;
    author: string;
    publication: string;
    holding_institution: string;
    identifier: string;
    public_domain_mark: string;
  };
  books: TorresNtBook[];
  chapters: number;
};

function fail(message: string): never {
  throw new Error(message);
}

function exactKeys(value: object, keys: readonly string[], label: string) {
  const actual = Object.keys(value);
  if (actual.length !== keys.length || keys.some(key => !Object.hasOwn(value, key))) {
    fail(`Unexpected ${label} keys.`);
  }
}

export function loadTorresNtIndex(): TorresNtIndex {
  if (!publicMode) fail('Torres NT native index is public-only.');
  const raw = readFileSync('data/torres-nt-index.json');
  if (createHash('sha256').update(raw).digest('hex') !== TORRES_NT_SHA256) {
    fail('Torres NT native index checksum mismatch.');
  }
  const data = JSON.parse(raw.toString('utf8')) as Record<string, unknown>;
  exactKeys(data, ['schema', 'edition', 'source', 'chapters'], 'index');
  if (data.schema !== 's73.torres.nt-native-index/1' || data.edition !== 'es-torres-amat-1884') {
    fail('Unexpected Torres NT native index identity.');
  }
  const source = data.source as Record<string, unknown>;
  if (!source || typeof source !== 'object') fail('Missing Torres NT source.');
  exactKeys(source, SOURCE_KEYS, 'source');
  if (source.title !== 'La Sagrada Biblia, tomo IV' || source.author !== 'Félix Torres Amat (1772–1847)' ||
      source.publication !== 'Barcelona, Montaner y Simón, 1884' ||
      source.holding_institution !== 'Biblioteca de la Universidad de Sevilla' ||
      source.identifier !== 'AI159' || source.public_domain_mark !== 'PDM-1.0') {
    fail('Unexpected Torres NT source attribution.');
  }
  if (!Array.isArray(data.chapters) || data.chapters.length !== 260) fail('Unexpected Torres NT chapter count.');

  const corpus = new Map(publicTorres().map(book => [book.code, book]));
  const ntCatalogue = catalogue.filter(book => (NT_CODES as readonly string[]).includes(book.code));
  if (ntCatalogue.map(book => book.code).join() !== NT_CODES.join() || ntCatalogue.length !== 27) {
    fail('Unexpected New Testament catalogue order.');
  }

  const books: TorresNtBook[] = [];
  const seen = new Set<string>();
  const nullHeadings: string[] = [];
  let expectedBook = 0;
  let expectedChapter = 1;
  for (const row of data.chapters) {
    if (!row || typeof row !== 'object') fail('Invalid Torres NT chapter.');
    exactKeys(row as object, CHAPTER_KEYS, 'chapter');
    const chapter = row as Record<(typeof CHAPTER_KEYS)[number], unknown>;
    if (typeof chapter.locator !== 'string' || typeof chapter.argument !== 'string' ||
        typeof chapter.first !== 'string' || typeof chapter.last !== 'string' ||
        !(typeof chapter.heading === 'string' || chapter.heading === null) ||
        !chapter.argument || seen.has(chapter.locator)) {
      fail('Invalid Torres NT chapter fields.');
    }
    seen.add(chapter.locator);
    const [native, label, extra] = chapter.locator.split('.');
    if (!native || !label || extra) fail('Unexpected Torres NT locator.');
    const meta = ntCatalogue[expectedBook];
    const witness = corpus.get(meta.code);
    if (!witness || witness.native !== native) fail('Torres NT book order or native mapping mismatch.');
    if (label !== String(expectedChapter) || expectedChapter > witness.chapters.length) {
      fail('Torres NT chapter navigation does not follow native numbering.');
    }
    const corpusChapter = witness.chapters[expectedChapter - 1];
    const locators = corpusChapter.verses.map(verse => verse.locator);
    if (corpusChapter.label !== label || chapter.first !== locators[0] || chapter.last !== locators.at(-1) ||
        !locators.includes(chapter.first) || !locators.includes(chapter.last)) {
      fail('Torres NT native range does not match the published corpus.');
    }
    if (chapter.heading === null) nullHeadings.push(chapter.locator);
    if (chapter.locator === 'COL.4' && chapter.heading !== 'CAPITULO VI') {
      fail('COL.4 printed heading must remain CAPITULO VI.');
    }
    if (!books.length || books.at(-1)!.code !== meta.code) {
      books.push({
        code: meta.code, native: witness.native, es: meta.es, title: witness.title,
        reader: bookUrl('torres', meta.code), chapters: [],
      });
    }
    const reader = bookUrl('torres', meta.code);
    books.at(-1)!.chapters.push({
      locator: chapter.locator, heading: chapter.heading, argument: chapter.argument,
      first: chapter.first, last: chapter.last, label,
      chapterHref: `${reader}#chapter-${label}`,
      firstHref: `${reader}#${chapter.first}`,
      lastHref: `${reader}#${chapter.last}`,
    });
    if (expectedChapter === witness.chapters.length) {
      expectedBook += 1;
      expectedChapter = 1;
    } else {
      expectedChapter += 1;
    }
  }
  if (books.length !== 27 || books.reduce((sum, book) => sum + book.chapters.length, 0) !== 260 ||
      expectedBook !== 27 || nullHeadings.join() !== NULL_HEADINGS.join()) {
    fail('Unexpected Torres NT coverage.');
  }
  return {
    schema: data.schema, edition: data.edition,
    source: source as TorresNtIndex['source'], books, chapters: 260,
  };
}

export const publicTorresNt = publicMode ? loadTorresNtIndex() : null;
