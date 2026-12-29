// SPDX-License-Identifier: Apache-2.0
// Public-only loader for the tracked sanitized Torres Amat native chapter index.
// Private and synthetic profiles must never import or evaluate this module.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { publicMode } from './profile';
import { bookUrl, catalogue, witnesses } from './study';

export const TORRES_INDEX_SHA256 = 'ae15b224ba87c82d7660e8067d84175142adb838daa8e1f3d6a455d07bafc117';
export const TORRES_PDM = 'https://creativecommons.org/publicdomain/mark/1.0/';
export const torresSourceUrl = (identifier: string) => `https://archive.org/details/${identifier}`;

const TOP_KEYS = ['schema', 'edition', 'source', 'omissions', 'general_paratexts', 'books'] as const;
const SOURCE_KEYS = ['author', 'publisher', 'holding_institution', 'public_domain_mark', 'volumes'] as const;
const VOLUME_KEYS = ['volume', 'identifier', 'title', 'year'] as const;
const GENERAL_KEYS = ['id', 'before', 'heading', 'paragraphs'] as const;
const BOOK_KEYS = ['code', 'native', 'volume', 'printed_title', 'paratexts', 'chapters'] as const;
const PARATEXT_KEYS = ['kind', 'heading', 'paragraphs', 'covers'] as const;
const CHAPTER_KEYS = ['locator', 'heading', 'argument', 'first', 'last', 'parts'] as const;
const PART_KEYS = ['kind', 'label', 'text', 'anchor', 'end', 'position'] as const;
const VOLUMES = 'I:AI156:1883,II:AI157:1884,III:AI158:1884,IV:AI159:1884';
const NULL_HEADINGS = 'PHM.1,2JN.1,3JN.1,JUD.1';
const NULL_ARGUMENTS = 'SNG.1,SNG.2,SNG.4';

export type TorresVolume = { volume: string; identifier: string; title: string; year: string };
export type TorresParatext = {
  kind: 'advertencia' | 'prologue' | 'colophon';
  heading: string[];
  paragraphs: string[];
  covers: string[] | null;
};
export type TorresPart = {
  kind: 'section' | 'rubric' | 'interior_heading';
  label: string | null;
  text: string;
  anchor: string;
  end: string | null;
  position: 'span' | 'before' | 'after';
};
type SourceChapter = {
  locator: string; heading: string | null; argument: string | null;
  first: string; last: string; parts: TorresPart[];
};
type SourceBook = {
  code: string; native: string; volume: string; printed_title: string[] | null;
  paratexts: TorresParatext[]; chapters: SourceChapter[];
};
type General = { id: string; before: string; heading: string[]; paragraphs: string[] };

function fail(message: string): never {
  throw new Error(message);
}

function exactKeys(value: unknown, keys: readonly string[], label: string) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) fail(`Invalid ${label}.`);
  const actual = Object.keys(value as object);
  if (actual.length !== keys.length || keys.some(key => !Object.hasOwn(value as object, key))) {
    fail(`Unexpected ${label} keys.`);
  }
}

const text = (value: unknown): value is string => typeof value === 'string' && value.trim().length > 0;
const textOrNull = (value: unknown) => value === null || text(value);
const textList = (value: unknown): value is string[] => Array.isArray(value) && value.length > 0 && value.every(text);

export function loadTorresIndex() {
  if (!publicMode) fail('Torres native index is public-only.');
  const raw = readFileSync('data/torres-native-index.json');
  if (createHash('sha256').update(raw).digest('hex') !== TORRES_INDEX_SHA256) {
    fail('Torres native index checksum mismatch.');
  }
  const data = JSON.parse(raw.toString('utf8'));
  exactKeys(data, TOP_KEYS, 'index');
  if (data.schema !== 's73.torres.native-index/2' || data.edition !== 'es-torres-amat-1884') {
    fail('Unexpected Torres native index identity.');
  }
  exactKeys(data.source, SOURCE_KEYS, 'source');
  data.source.volumes.forEach((volume: unknown) => exactKeys(volume, VOLUME_KEYS, 'volume'));
  const volumes = data.source.volumes as TorresVolume[];
  if (data.source.author !== 'Félix Torres Amat (1772–1847)' || data.source.publisher !== 'Barcelona, Montaner y Simón' ||
      data.source.holding_institution !== 'Biblioteca de la Universidad de Sevilla' ||
      data.source.public_domain_mark !== 'PDM-1.0' ||
      volumes.map(v => `${v.volume}:${v.identifier}:${v.year}`).join() !== VOLUMES) {
    fail('Unexpected Torres source attribution.');
  }
  exactKeys(data.omissions, ['printed_title', 'book_paratext'], 'omissions');
  const general = data.general_paratexts as General[];
  general.forEach(item => {
    exactKeys(item, GENERAL_KEYS, 'general paratext');
    if (!textList(item.heading) || !textList(item.paragraphs)) fail('Invalid Torres general paratext.');
  });
  if (general.map(item => `${item.id}:${item.before}`).join() !== 'general_prophets:ISA,minor_prophets:HOS') {
    fail('Unexpected Torres general paratexts.');
  }

  const corpus = witnesses.torres;
  const source = data.books as SourceBook[];
  if (!Array.isArray(source) || source.length !== 73 || catalogue.length !== 73) fail('Unexpected Torres book count.');
  const nullHeadings: string[] = [];
  const nullArguments: string[] = [];
  let chapterCount = 0;
  const books = source.map((book, index) => {
    exactKeys(book, BOOK_KEYS, 'book');
    const meta = catalogue[index];
    const witness = corpus.get(meta.code);
    if (!witness || book.code !== meta.code || book.native !== witness.native) {
      fail('Torres book order or native mapping mismatch.');
    }
    const volume = volumes.find(item => item.volume === book.volume);
    if (!volume || !(book.printed_title === null || textList(book.printed_title))) fail('Invalid Torres book fields.');
    book.paratexts.forEach(item => {
      exactKeys(item, PARATEXT_KEYS, 'paratext');
      if (!['advertencia', 'prologue', 'colophon'].includes(item.kind) || !Array.isArray(item.heading) ||
          !item.heading.every(text) || !textList(item.paragraphs) ||
          !(item.covers === null || (textList(item.covers) && item.covers[0] === book.code))) {
        fail('Invalid Torres book paratext.');
      }
    });
    if (book.chapters.length !== witness.chapters.length) fail(`Torres chapter coverage mismatch: ${book.code}.`);
    const reader = bookUrl('torres', meta.code);
    const chapters = book.chapters.map((chapter, position) => {
      exactKeys(chapter, CHAPTER_KEYS, 'chapter');
      const released = witness.chapters[position];
      const locators = released.verses.map(verse => verse.locator);
      if (chapter.locator !== `${witness.native}.${released.label}` ||
          chapter.first !== locators[0] || chapter.last !== locators.at(-1)) {
        fail(`Torres native range does not match the published corpus: ${chapter.locator}.`);
      }
      if (!textOrNull(chapter.heading) || !textOrNull(chapter.argument)) fail('Invalid Torres chapter fields.');
      if (chapter.heading === null) nullHeadings.push(chapter.locator);
      if (chapter.argument === null) nullArguments.push(chapter.locator);
      if (chapter.locator === 'COL.4' && chapter.heading !== 'CAPITULO VI') {
        fail('COL.4 printed heading must remain CAPITULO VI.');
      }
      const parts = chapter.parts.map(part => {
        exactKeys(part, PART_KEYS, 'part');
        const span = part.position === 'span';
        if (!['section', 'rubric', 'interior_heading'].includes(part.kind) || !textOrNull(part.label) ||
            !text(part.text) || !['span', 'before', 'after'].includes(part.position) || !locators.includes(part.anchor) ||
            (span ? part.end === null || locators.indexOf(part.end) < locators.indexOf(part.anchor) : part.end !== null)) {
          fail(`Invalid Torres printed part: ${chapter.locator}.`);
        }
        return { ...part, anchorHref: `${reader}#${part.anchor}`, endHref: part.end && `${reader}#${part.end}` };
      });
      chapterCount += 1;
      return {
        ...chapter, parts, label: released.label,
        chapterHref: `${reader}#chapter-${released.label}`,
        firstHref: `${reader}#${chapter.first}`,
        lastHref: `${reader}#${chapter.last}`,
      };
    });
    return {
      code: meta.code, native: witness.native, es: meta.es, title: witness.title, volume,
      printedTitle: book.printed_title, paratexts: book.paratexts, reader, chapters,
    };
  });
  if (chapterCount !== 1334 || nullHeadings.join() !== NULL_HEADINGS || nullArguments.join() !== NULL_ARGUMENTS) {
    fail('Unexpected Torres coverage.');
  }
  const spanishName = (code: string) => books.find(book => book.code === code)?.es ?? fail('Unknown Torres book.');
  return {
    source: data.source as { author: string; publisher: string; holding_institution: string; volumes: TorresVolume[] },
    omissions: {
      printedTitle: (data.omissions.printed_title as string[]).map(spanishName),
      bookParatext: (data.omissions.book_paratext as string[]).map(spanishName),
    },
    general, books, chapters: chapterCount,
  };
}

export const publicTorresIndex = publicMode ? loadTorresIndex() : null;
