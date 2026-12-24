// SPDX-License-Identifier: Apache-2.0
export const METHOD = 's73.sim.text/1';

function normalizedWeights(documents: ReadonlyMap<string, number>[]) {
  const df = new Map<string, number>();
  for (const counts of documents) {
    for (const term of counts.keys()) df.set(term, (df.get(term) ?? 0) + 1);
  }
  const idf = new Map([...df].map(([term, count]) => [term, Math.log((1 + documents.length) / (1 + count)) + 1]));
  return documents.map(counts => {
    const weights = new Map([...counts].map(([term, count]) => [term, (1 + Math.log(count)) * idf.get(term)!]));
    let squares = 0;
    for (const weight of weights.values()) squares += weight * weight;
    const norm = Math.sqrt(squares);
    for (const [term, weight] of weights) weights.set(term, weight / norm);
    return weights;
  });

}

function cosineMatrix(vectors: Map<string, number>[]) {
  const matrix = vectors.map(() => Array<number>(vectors.length).fill(0));
  for (const [i, left] of vectors.entries()) {
    matrix[i][i] = left.size ? 1 : 0;
    for (let j = i + 1; j < vectors.length; j++) {
      const right = vectors[j];
      let dot = 0;
      for (const [term, weight] of left) dot += weight * (right.get(term) ?? 0);
      matrix[i][j] = matrix[j][i] = Math.min(1, Math.max(0, dot));
    }
  }
  return matrix;
}

export function textSimilarity(documents: ReadonlyMap<string, number>[]) {
  return cosineMatrix(normalizedWeights(documents));
}

type Shared = [form: string, countA: number, countB: number, points: number];
type Exclusive = [form: string, count: number];
type Pair = [score: number, remainder: number, shared: Shared[], onlyA: Exclusive[], onlyB: Exclusive[]];

function rank(a: string, b: string, weightA: number, weightB: number) {
  return weightB - weightA || (a < b ? -1 : a > b ? 1 : 0);
}

export function explainSimilarity(books: { code: string; counts: ReadonlyMap<string, number> }[]) {
  const vectors = normalizedWeights(books.map(book => book.counts));
  const matrix = cosineMatrix(vectors);
  const pairs: Record<string, Pair> = {};
  const ranked = vectors.map(vector => [...vector.keys()].sort((a, b) => rank(a, b, vector.get(a)!, vector.get(b)!)));
  for (const [i, left] of vectors.entries()) {
    for (let j = i; j < vectors.length; j++) {
      const right = vectors[j];
      const a = books[i], b = books[j];
      const shared: Shared[] = [];
      for (const [term, weight] of left) {
        const other = right.get(term);
        if (other !== undefined) shared.push([term, a.counts.get(term)!, b.counts.get(term)!, weight * other * 100]);
      }
      shared.sort((a, b) => rank(a[0], b[0], a[3], b[3]));
      shared.length = Math.min(shared.length, 6);
      const points = matrix[i][j] * 100;
      const remainder = points - shared.reduce((sum, term) => sum + term[3], 0);
      const exclusive = (index: number, other: Map<string, number>): Exclusive[] => {
        const terms: Exclusive[] = [];
        for (const term of ranked[index]) {
          if (!other.has(term)) terms.push([term, books[index].counts.get(term)!]);
          if (terms.length === 3) break;
        }
        return terms;
      };
      pairs[a.code + ':' + b.code] = [points, remainder, shared,
        i === j ? [] : exclusive(i, right), i === j ? [] : exclusive(j, left)];
    }
  }
  return pairs;
}
