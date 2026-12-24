// SPDX-License-Identifier: Apache-2.0
import type { APIRoute } from 'astro';
import { catalogue, editionKeys, witnesses } from './study';
import { frequencies } from './lexical';
import { explainSimilarity, METHOD } from './text-similarity';
import scope from '../../releases/v0.10.1-text-similarity-scope.json';

export function getStaticPaths() {
  return editionKeys.map((edition, index) => {
    const books = catalogue.map(({ code }) => ({ code, counts: frequencies(witnesses[edition].get(code)!).forms }));
    return {
      params: { edition },
      props: { data: {
        schema: 's73.sim.text.explanation/1', edition, method: METHOD,
        source: scope.sources[index].sha256, pairs: explainSimilarity(books),
      } },
    };
  });
}

export const GET: APIRoute = ({ props }) => new Response(JSON.stringify(props.data), {
  headers: { 'Content-Type': 'application/json; charset=utf-8' },
});
