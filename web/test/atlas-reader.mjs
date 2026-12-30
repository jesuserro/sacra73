// SPDX-License-Identifier: Apache-2.0
import { pinnedBytes } from '../src/profile.ts';
import { gunzipSync } from 'node:zlib';

const chapters = new Map();
for (const book of JSON.parse(gunzipSync(pinnedBytes('S73_PUBLIC_TORRES'))).books) {
  for (const chapter of book.chapters) {
    const key = 'es-torres-amat-1884.' + book.native + '.' + chapter.label;
    chapters.set(key, chapter.verses.map(([n, wording]) => ({
      locator: book.native + '.' + chapter.label + '.' + n, wording,
    })));
  }
}
for (const row of JSON.parse(gunzipSync(pinnedBytes('S73_PUBLIC_WEBC'))).native_units) {
  if (row.unit_type !== 'numbered-verse') continue;
  const key = 'webc.' + row.native_book + '.' + row.chapter;
  if (!chapters.has(key)) chapters.set(key, []);
  chapters.get(key).push(row);
}
export const read = (...parts) => chapters.get(parts.join('.'));
