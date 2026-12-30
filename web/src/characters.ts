// SPDX-License-Identifier: Apache-2.0
const editions = ['es-torres-amat-1884', 'webc'] as const;
const identities = [
  { id: 'melchizedek', name: 'Melquisedec', aliases: [['Melchisedech'], ['Melchizedek']] },
  { id: 'abraham', name: 'Abraham', aliases: [['Abram', 'Abraham'], ['Abram', 'Abraham']] },
  { id: 'moses', name: 'Moisés', aliases: [['Moysés'], ['Moses']] },
  { id: 'david', name: 'David', aliases: [['David'], ['David']] },
];
const types = ['narrative', 'mention', 'retelling', 'quotation'];
type Edition = typeof editions[number];
type Verse = { locator: string; wording: string };
type Reference = { edition: Edition; first: string; last: string; alias: string | null };
type Passage = { type: string; description: string; uncertainty: string | null; references: Reference[] };
type Character = { id: string; name: string; passages: Passage[] };
type Proposal = {
  schema: string; coverage: string; sources: Record<Edition, string>; characters: Character[];
};
type Reader = (edition: Edition, book: string, chapter: string) => Verse[] | undefined;

function check(valid: unknown): asserts valid {
  if (!valid) throw new Error('Invalid character proposal.');
}
function fields(value: object, keys: string) {
  check(value && !Array.isArray(value) && Object.keys(value).sort().join(' ') === keys);
}
function text(value: string) {
  check(typeof value === 'string' && value.trim() === value && value.length > 0 &&
    value.length <= 280 && !/[<>\p{C}]/u.test(value));
}

export function validateCharacters(raw: string, pins: Record<Edition, string>, read: Reader, pilot = false) {
  const data: Proposal = JSON.parse(raw);
  check(raw === JSON.stringify(data) + '\n');
  fields(data, 'characters coverage schema sources');
  check(data.schema === 's73.characters/1' && data.coverage === 'partial');
  fields(data.sources, 'es-torres-amat-1884 webc');
  for (const edition of editions) {
    check(/^[a-f0-9]{64}$/.test(pins[edition]) && data.sources[edition] === pins[edition]);
  }
  check(Array.isArray(data.characters) && data.characters.length === (pilot ? 1 : identities.length));
  return data.characters.map((person, index) => {
    fields(person, 'id name passages');
    const identity = identities[index];
    check(person.id === identity.id && person.name === identity.name);
    check(Array.isArray(person.passages) && person.passages.length >= 4 && person.passages.length <= 8);
    const used = new Set<string>();
    const aliases = new Map<Edition, Set<string>>(editions.map(edition => [edition, new Set()]));
    for (const row of person.passages) {
      fields(row, 'description references type uncertainty');
      check(types.includes(row.type));
      text(row.description);
      if (row.uncertainty !== null) text(row.uncertainty);
      check(Array.isArray(row.references) && row.references.length === editions.length);
      for (const [i, ref] of row.references.entries()) {
        fields(ref, 'alias edition first last');
        check(ref.edition === editions[i]);
        text(ref.first);
        text(ref.last);
        const match = /^([A-Z0-9]{3})\.([1-9]\d*)\.([1-9]\d*)$/.exec(ref.first);
        check(match);
        const [, book, chapter, first] = match;
        const verses = read(ref.edition, book, chapter);
        check(verses);
        const start = verses.findIndex(v => v.locator === ref.first);
        const end = verses.findIndex(v => v.locator === ref.last);
        check(start >= 0 && end >= start);
        const span = verses.slice(start, end + 1);
        for (const [offset, verse] of span.entries()) {
          const key = ref.edition + '/' + verse.locator;
          check(verse.locator === `${book}.${chapter}.${Number(first) + offset}` && verse.wording && !used.has(key));
          used.add(key);
        }
        if (ref.alias === null) {
          check(person.id === 'melchizedek' && ref.edition === 'es-torres-amat-1884' &&
            ref.first === 'HEB.7.21' && ref.last === ref.first && row.type === 'quotation' && row.uncertainty);
          continue;
        }
        text(ref.alias);
        check(identity.aliases[i].includes(ref.alias) &&
          span.some(v => v.wording.split(/[^\p{L}]+/u).includes(ref.alias!)));
        aliases.get(ref.edition)!.add(ref.alias);
      }
    }
    check(editions.every((edition, i) => identity.aliases[i].every(alias => aliases.get(edition)!.has(alias))));
    return { ...person, aliases };
  });
}
