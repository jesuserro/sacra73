// SPDX-License-Identifier: Apache-2.0
import { catalogue, witnesses } from './study';
import { loadAtlas } from './atlas';

export const publicAtlas = loadAtlas(catalogue.map(({ code, es, en }) => {
  const book = witnesses.webc.get(code)!;
  return {
    code, es, en,
    chapters: book.chapters.length,
    numbered: book.chapters.reduce((sum, chapter) => sum + chapter.verses.length, 0),
    structural: book.chapters.reduce((sum, chapter) => sum + chapter.structural.length, 0),
  };
}));
