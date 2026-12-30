// SPDX-License-Identifier: Apache-2.0
import { pinnedBytes, profile } from './profile';
import { bookUrl, canonicalCode, catalogue, witnesses } from './study';
import { validateCharacters } from './characters';

const routes = { 'es-torres-amat-1884': 'torres', webc: 'webc' } as const;
const pins = {
  'es-torres-amat-1884': profile.sha256.S73_PUBLIC_TORRES,
  webc: profile.sha256.S73_PUBLIC_WEBC,
};
const people = validateCharacters(pinnedBytes('S73_PUBLIC_CHARACTERS').toString('utf8'), pins,
  (edition, book, chapter) => witnesses[routes[edition]].get(canonicalCode(book))?.chapters
    .find(c => c.label === chapter)?.verses);

export const characters = people.map(person => ({
  ...person,
  passages: person.passages.map(row => ({
    ...row,
    references: row.references.map(ref => {
      const [native, chapter, first] = ref.first.split('.');
      const code = canonicalCode(native);
      const last = ref.last.split('.')[2];
      const book = catalogue.find(b => b.code === code)!.es;
      const href = bookUrl(routes[ref.edition], code);
      return {
        label: `${book} ${chapter}:${first}${first === last ? '' : '–' + last}`,
        start: href + '#' + ref.first,
        end: first === last ? null : href + '#' + ref.last,
        edition: ref.edition === 'webc' ? 'WEBC' : 'Torres Amat',
      };
    }),
  })),
}));
