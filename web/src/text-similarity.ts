// SPDX-License-Identifier: Apache-2.0
export const METHOD = 's73.sim.text/1';

export function textSimilarity(documents: ReadonlyMap<string, number>[]) {
  const df = new Map<string, number>();
  for (const counts of documents) {
    for (const term of counts.keys()) df.set(term, (df.get(term) ?? 0) + 1);
  }
  const idf = new Map([...df].map(([term, count]) => [term, Math.log((1 + documents.length) / (1 + count)) + 1]));
  const vectors = documents.map(counts => {
    const weights = new Map([...counts].map(([term, count]) => [term, (1 + Math.log(count)) * idf.get(term)!]));
    let squares = 0;
    for (const weight of weights.values()) squares += weight * weight;
    const norm = Math.sqrt(squares);
    for (const [term, weight] of weights) weights.set(term, weight / norm);
    return weights;
  });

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
