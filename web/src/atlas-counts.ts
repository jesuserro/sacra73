// SPDX-License-Identifier: Apache-2.0
// Approved Atlas totals live once, in profiles.json. Data never supplies its own expectation.
export type AtlasCounts = Record<
  'people' | 'events' | 'places' | 'ranges' | 'roles' | 'citations', number>;

export function requireCounts(approved: Partial<AtlasCounts> | undefined, actual: Partial<AtlasCounts>) {
  if (!approved) throw new Error('The profile pins no Atlas counts.');
  for (const [key, count] of Object.entries(actual)) {
    const expected = approved[key as keyof AtlasCounts];
    if (!Number.isInteger(expected) || expected !== count) {
      throw new Error(`Unexpected Atlas count: ${key} ${count}, approved ${expected}.`);
    }
  }
}
