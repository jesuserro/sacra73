// SPDX-License-Identifier: Apache-2.0
export const METHOD = 's73.lexical/1';

// A word starts with a letter; combining marks may continue it.
export function tokens(wording: string): string[] {
  return wording.normalize('NFC').toLowerCase().normalize('NFC').match(/\p{L}[\p{L}\p{M}]*/gu) ?? [];
}

type Book = { code: string; chapters: { verses: { wording: string }[] }[] };

export function frequencies(book: Book) {
  const forms = new Map<string, number>();
  let total = 0, numbered = 0, empty = 0;
  for (const chapter of book.chapters) {
    for (const { wording } of chapter.verses) {
      numbered++;
      if (wording === '') empty++;
      for (const word of tokens(wording)) {
        forms.set(word, (forms.get(word) ?? 0) + 1);
        total++;
      }
    }
  }
  return { code: book.code, forms, total, numbered, empty };
}

const order = (a: string, b: string) => a < b ? -1 : a > b ? 1 : 0;

export function fingerprints(books: Book[]) {
  const rows = books.map(frequencies);
  const corpus = new Map<string, number>();
  let total = 0;
  for (const row of rows) {
    total += row.total;
    for (const [form, count] of row.forms) corpus.set(form, (corpus.get(form) ?? 0) + count);
  }
  return rows.map(({ forms, ...row }) => {
    const terms = [...forms].map(([form, count]) => {
      const rest = corpus.get(form)! - count;
      return { form, count, perThousand: 1000 * count / row.total, rest,
        score: (count / row.total) / ((rest + 1) / (total - row.total + 1)) };
    });
    const top = [...terms].sort((a, b) => b.count - a.count || order(a.form, b.form)).slice(0, 8);
    const distinctive = terms.filter(term => term.count >= 3 && term.score > 1)
      .sort((a, b) => b.count * (a.rest + 1) - a.count * (b.rest + 1) || order(a.form, b.form)).slice(0, 8);
    return { ...row, distinct: forms.size, percent: row.total ? 100 * forms.size / row.total : 0, top, distinctive };
  });
}
