// SPDX-License-Identifier: Apache-2.0
import { catalogue, witnesses, bookUrl, chapterId } from './study';
import { chapterCitation } from './citation';
import { pinnedJson, profile, synthetic } from './profile';

export const tierLabels = {
  facsimile_visual: 'Cotejo visual',
  ocr_concordant: 'OCR concordante',
  pending: 'Pendiente',
} as const;
type Tier = keyof typeof tierLabels;
type Layer = {
  kind: string;
  label: string;
  transcription?: string;
  scope?: string;
  crosschecked?: string;
  in_digital_usfm: boolean;
  source?: string;
  locator?: string;
  locator_end?: string;
  verse_range?: string;
  description?: string;
  facsimile?: string;
  note_body_facsimile?: string;
};
type EditorialRange = { title: string; start: string; end: string; children?: EditorialRange[] };
type Ficha = {
  native_locator: string;
  paratext: Layer[];
  printed_references: string[];
  observations: string;
  editorial_parts?: EditorialRange[];
};
type Coverage = {
  chapter_key: string;
  coverage_tier: Tier;
  deep_reader_ficha: boolean;
};
type Projection = {
  schema_version: number;
  synthetic?: boolean;
  chapters: Coverage[];
  fichas: Record<string, Ficha>;
};
type Editorial = {
  citation: string;
  intro: string;
  note: string;
  ranges: { start: number; end: number; title: string }[];
};

const projection: Projection = pinnedJson('S73_DEEP_INDEX');
if (projection.schema_version !== 1) throw new Error('Unexpected deep-index schema.');
if (Boolean(projection.synthetic) !== synthetic) throw new Error('Deep index and build profile disagree.');
const coverage = new Map(projection.chapters.map(row => [row.chapter_key, row]));
// Editorial ranges and notes kept outside Git (private) or invented (synthetic).
const editorialInput: { schema_version: number; fichas: Record<string, Editorial> } = pinnedJson('S73_DEEP_EDITORIAL');
if (editorialInput.schema_version !== 1 ||
  Object.keys(editorialInput.fichas).join() !== profile.deep.editorial.join() ||
  profile.deep.editorial.some(key => !projection.fichas[key])) {
  throw new Error('Unexpected editorial sidecar inventory.');
}
export const editorialFor = (key: string): Editorial | undefined => editorialInput.fichas[key];
// The optional private batch is pinned independently of the frozen P2 input.
const extensionPath = process.env.S73_DEEP_EXTENSION;
const extension = new Map<string, Ficha>();
if (extensionPath && profile.extension) {
  const batch: { schema_version: number; fichas: Ficha[] } = pinnedJson('S73_DEEP_EXTENSION', profile.extension.sha256);
  if (batch.schema_version !== 1 || batch.fichas.length !== profile.extension.fichas.length) throw new Error('Unexpected Cumulative extension inventory.');
  for (const ficha of batch.fichas) {
    const key = ficha.native_locator;
    if (!profile.extension.fichas.includes(key) || extension.has(key) || projection.fichas[key] || coverage.get(key)?.deep_reader_ficha) {
      throw new Error(`Invalid or colliding extension chapter: ${key}`);
    }
    extension.set(key, ficha);
  }
}
export const extensionCount = extension.size;
export const tierCounts = { facsimile_visual: 0, ocr_concordant: 0, pending: 0 };
export const bookSlug = (name: string) =>
  name.normalize('NFD').replace(/\p{Mark}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
export const fichaUrl = (code: string, label: string) =>
  `/indice-profundo/${bookSlug(catalogue.find(book => book.code === code)!.es)}/${label}/`;

export type Part = {
  title: string;
  kind: string;
  start: string;
  end?: string;
  range: string;
  href: string;
  children?: Part[];
  evidence?: string;
};
export const deepBookId = (code: string) => `book-${code.toLowerCase()}`;

export const deepBooks = catalogue.map(meta => {
  const book = witnesses.torres.get(meta.code)!;
  const reader = bookUrl('torres', meta.code);
  const chapters = book.chapters.map(chapter => {
    const key = `${book.native}.${chapter.label}`;
    const row = coverage.get(key);
    const baseFicha = projection.fichas[key];
    const extraFicha = extension.get(key);
    const ficha = baseFicha ?? extraFicha;
    if (!row || row.deep_reader_ficha !== Boolean(baseFicha) || (ficha && ficha.native_locator !== key)) {
      throw new Error('Coverage and native chapter disagree.');
    }
    tierCounts[row.coverage_tier]++;
    const locators = new Set(chapter.verses.map(verse => verse.locator));
    const chapterUrl = `${reader}#${chapterId(chapter.label)}`;
    const marker = (locator: string) => ({
      label: locator,
      href: locators.has(locator) ? `${reader}#${locator}` : undefined,
    });
    if (extraFicha && extraFicha.paratext.some(layer =>
      [layer.locator, layer.locator_end].some(locator => locator !== undefined && !locators.has(locator)))) {
      throw new Error(`Invalid extension layer anchor in ${key}`);
    }
    const layers = ficha?.paratext.map(layer => ({
      ...layer,
      start: layer.locator ? marker(layer.locator) : undefined,
      end: layer.locator_end ? marker(layer.locator_end) : undefined,
    }));
    const first = chapter.verses[0];
    const last = chapter.verses.at(-1)!;
    const nativeRange = first === last ? first.label : `${first.label}–${last.label}`;
    const part = (title: string, kind: string, start: string, end?: string): Part => {
      const firstIndex = chapter.verses.findIndex(verse => verse.locator === start);
      const lastIndex = end ? chapter.verses.findIndex(verse => verse.locator === end) : firstIndex;
      if (firstIndex < 0 || lastIndex < firstIndex) throw new Error(`Invalid section in ${key}`);
      const from = chapter.verses[firstIndex].label;
      const to = chapter.verses[lastIndex].label;
      return {
        title, kind, start, end,
        range: end ? (from === to ? from : `${from}–${to}`) : `Ancla: v. ${from}`,
        href: `${reader}#${start}`,
      };
    };
    const parts: Part[] = (ficha?.paratext ?? [])
      .filter(layer => ['printed_internal_section', 'printed_section_heading'].includes(layer.kind) && layer.locator)
      .map(layer => ({
        ...part(`${layer.label} · ${layer.transcription ?? ''}`, layer.kind, layer.locator!, layer.locator_end),
        evidence: layer.crosschecked,
      }));
    const editorial = editorialFor(key);
    if (editorial) {
      const expected = editorial.ranges.flatMap(({ start, end }) =>
        Array.from({ length: end - start + 1 }, (_, index) => `${key}.${start + index}`));
      if (expected.join(',') !== chapter.verses.map(verse => verse.locator).join(',')) {
        throw new Error(`${key} editorial ranges must cover the native chapter in order.`);
      }
      parts.push(...editorial.ranges.map(({ start, end, title }) => ({
        ...part(title, 'editorial', `${key}.${start}`, `${key}.${end}`),
        range: `${editorial.citation} ${chapter.label}:${start}–${end}`,
      })));
    }
    if (extraFicha?.editorial_parts) {
      const editorialParts = (ranges: EditorialRange[], parentStart: number, parentEnd: number): Part[] => {
        let next = parentStart;
        const result = ranges.map(range => {
          const start = chapter.verses.findIndex(verse => verse.locator === range.start);
          const end = chapter.verses.findIndex(verse => verse.locator === range.end);
          if (start !== next || end < start || end > parentEnd) throw new Error(`Invalid editorial partition in ${key}`);
          next = end + 1;
          return {
            ...part(range.title, 'editorial', range.start, range.end),
            range: chapterCitation(book.native, chapter.label, chapter.verses[start].label, chapter.verses[end].label),
            children: range.children ? editorialParts(range.children, start, end) : undefined,
          };
        });
        if (next !== parentEnd + 1) throw new Error(`Incomplete editorial partition in ${key}`);
        return result;
      };
      parts.push(...editorialParts(extraFicha.editorial_parts, 0, chapter.verses.length - 1));
    }
    return {
      nativeRange, parts, editorial,
      key,
      label: chapter.label,
      tier: row.coverage_tier,
      chapterUrl,
      ficha,
      layers,
      fichaUrl: ficha ? fichaUrl(meta.code, chapter.label) : undefined,
    };
  });
  return { ...meta, native: book.native, reader, chapters, ficheCount: chapters.filter(chapter => chapter.ficha).length };
});

export const detailedChapters = deepBooks.flatMap(book =>
  book.chapters.filter(chapter => chapter.ficha).map(chapter => ({ book, chapter }))
);
const expected = profile.deep;
if (
  coverage.size !== expected.chapters || deepBooks.reduce((sum, book) => sum + book.chapters.length, 0) !== expected.chapters ||
  detailedChapters.length !== expected.fichas.length + extensionCount ||
  Object.keys(projection.fichas).sort().join() !== [...expected.fichas].sort().join() ||
  Object.entries(expected.tiers).some(([tier, count]) => tierCounts[tier as Tier] !== count)
) throw new Error('Unexpected deep-index inventory.');
