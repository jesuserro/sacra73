import type { APIRoute } from 'astro';
import { catalogue, editionKeys, witnesses, bookUrl, chapterId } from '../../../study';

export function getStaticPaths() {
  return editionKeys.flatMap(edition => {
    const books = catalogue.map(meta => witnesses[edition].get(meta.code)!);
    const index = books.map((book, i) => ({
      ...catalogue[i],
      native: book.native,
      url: bookUrl(edition, book.code),
      chapters: book.chapters.map(chapter => ({
        label: chapter.label,
        anchor: chapterId(chapter.label),
        verses: chapter.verses.map(verse => [verse.label, verse.locator]),
      })),
    }));
    const text = books.map(book => book.chapters.map(chapter =>
      chapter.verses.map(verse => verse.wording)));
    return [
      { params: { edition, kind: 'index' }, props: { data: index } },
      { params: { edition, kind: 'text' }, props: { data: text } },
    ];
  });
}

export const GET: APIRoute = ({ props }) => new Response(JSON.stringify(props.data), {
  headers: { 'Content-Type': 'application/json; charset=utf-8' },
});
