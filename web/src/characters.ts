// SPDX-License-Identifier: Apache-2.0
const editions = ['es-torres-amat-1884', 'webc'] as const;
const identities = [
  { id: 'melchizedek', name: 'Melquisedec', aliases: [['Melchisedech'], ['Melchizedek']] },
  { id: 'abraham', name: 'Abraham', aliases: [['Abram', 'Abraham'], ['Abram', 'Abraham']] },
  { id: 'moses', name: 'Moisés', aliases: [['Moysés'], ['Moses']] },
  { id: 'david', name: 'David', aliases: [['David'], ['David']] },
  { id: 'adam', name: 'Adán', aliases: [['Adam'], ['Adam']] },
  { id: 'noah', name: 'Noé', aliases: [['Noé'], ['Noah']] },
  { id: 'isaac', name: 'Isaac', aliases: [['Isaac'], ['Isaac']] },
  { id: 'jacob', name: 'Jacob', aliases: [['Jacob', 'Israél'], ['Jacob', 'Israel']] },
  { id: 'joseph-egypt', name: 'José de Egipto', aliases: [['Joseph'], ['Joseph']] },
  { id: 'elijah', name: 'Elías', aliases: [['Elías'], ['Elijah']] },
  { id: 'isaiah', name: 'Isaías', aliases: [['Isaías'], ['Isaiah']] },
  { id: 'jonah', name: 'Jonás', aliases: [['Jonás'], ['Jonah']] },
  { id: 'daniel', name: 'Daniel', aliases: [['Daniel', 'Baltassar'], ['Daniel', 'Belteshazzar']] },
  { id: 'mary-mother', name: 'María, madre de Jesús', aliases: [['María'], ['Mary']] },
  { id: 'john-baptist', name: 'Juan Bautista', aliases: [['Juan'], ['John']] },
  { id: 'peter', name: 'Pedro', aliases: [['Simon', 'Pedro'], ['Simon', 'Peter']] },
  { id: 'paul', name: 'Pablo', aliases: [['Saulo', 'Pablo'], ['Saul', 'Paul']] },
  { id: 'jesus-christ', name: 'Jesucristo', aliases: [['Jesu-Christo', 'Jesus', 'Christo'], ['Jesus', 'Christ']] },
  { id: 'joseph-husband', name: 'José, esposo de María', aliases: [['Joseph'], ['Joseph']] },
  { id: 'elizabeth', name: 'Isabel', aliases: [['Elisabeth'], ['Elizabeth']] },
  { id: 'zacharias', name: 'Zacarías', aliases: [['Zacharías'], ['Zacharias']] },
  { id: 'simeon', name: 'Simeón', aliases: [['Simeon'], ['Simeon']] },
  { id: 'anna', name: 'Ana', aliases: [['Anna'], ['Anna']] },
  { id: 'herod-great', name: 'Herodes el Grande', aliases: [['Herodes'], ['Herod']] },
  { id: 'andrew', name: 'Andrés', aliases: [['Andrés'], ['Andrew']] },
  { id: 'james-zebedee', name: 'Santiago, hijo de Zebedeo', aliases: [['Santiago'], ['James']] },
  { id: 'john-zebedee', name: 'Juan, hijo de Zebedeo', aliases: [['Juan'], ['John']] },
  { id: 'philip', name: 'Felipe', aliases: [['Phelipe'], ['Philip']] },
  { id: 'nathanael', name: 'Natanael', aliases: [['Nathanael'], ['Nathanael']] },
  { id: 'nicodemus', name: 'Nicodemo', aliases: [['Nicodemo'], ['Nicodemus']] },
  { id: 'jairus', name: 'Jairo', aliases: [['Jairo'], ['Jairus']] },
  { id: 'mary-magdalene', name: 'María Magdalena', aliases: [['Magdalena'], ['Magdalene']] },
  { id: 'joanna', name: 'Juana, esposa de Cusa', aliases: [['Juana'], ['Joanna']] },
  { id: 'susanna', name: 'Susana', aliases: [['Susanna'], ['Susanna']] },
  { id: 'matthew', name: 'Mateo', aliases: [['Matheo'], ['Matthew']] },
  { id: 'lazarus-bethany', name: 'Lázaro de Betania', aliases: [['Lázaro'], ['Lazarus']] },
  { id: 'martha', name: 'Marta', aliases: [['Martha'], ['Martha']] },
  { id: 'mary-bethany', name: 'María de Betania', aliases: [['María'], ['Mary']] },
  { id: 'thomas', name: 'Tomás', aliases: [['Thomás'], ['Thomas']] },
  { id: 'zacchaeus', name: 'Zaqueo', aliases: [['Zacheo'], ['Zacchaeus']] },
  { id: 'bartimaeus', name: 'Bartimeo', aliases: [['Bartiméo'], ['Bartimaeus']] },
  { id: 'aaron', name: 'Aarón', aliases: [['Aaron'], ['Aaron']] },
  { id: 'samuel', name: 'Samuel', aliases: [['Samuel'], ['Samuel']] },
  { id: 'saul', name: 'Saúl', aliases: [['Saul'], ['Saul']] },
  { id: 'goliath', name: 'Goliat', aliases: [['Goliath'], ['Goliath']] },
];
const originalPeople = 18;
// A shared name alone cannot identify the person in another episode.
const contexts: Record<string, string[]> = {
  'joseph-egypt': ['GEN.37', 'GEN.41', 'GEN.45', 'ACT.7'],
  'mary-mother': ['LUK.1', 'LUK.2', 'MAT.1', 'ACT.1'],
  'john-baptist': ['LUK.1', 'LUK.3', 'MAT.3', 'MAT.14'],
  daniel: ['DAG.1', 'DAG.2', 'DAG.6', 'DAG.7', 'MAT.24'],
  paul: ['ACT.9', 'ACT.13', 'ACT.16', 'ROM.1'],
  'joseph-husband': ['MAT.1', 'MAT.2', 'LUK.2'],
  elizabeth: ['LUK.1'],
  zacharias: ['LUK.1'],
  simeon: ['LUK.2'],
  anna: ['LUK.2'],
  'herod-great': ['MAT.2'],
  andrew: ['MAT.4', 'JHN.1', 'JHN.6', 'JHN.12'],
  'james-zebedee': ['MAT.4', 'MRK.3', 'MRK.10', 'ACT.12'],
  'john-zebedee': ['MAT.4', 'MRK.3', 'MRK.10', 'MAT.17'],
  philip: ['JHN.1', 'JHN.6', 'JHN.12', 'JHN.14'],
  nathanael: ['JHN.1', 'JHN.21'],
  nicodemus: ['JHN.3', 'JHN.7', 'JHN.19'],
  jairus: ['MRK.5', 'LUK.8'],
  'mary-magdalene': ['LUK.8', 'MRK.15', 'LUK.24', 'JHN.19', 'JHN.20'],
  joanna: ['LUK.8', 'LUK.24'],
  susanna: ['LUK.8'],
  matthew: ['MAT.9', 'MAT.10', 'MRK.3', 'LUK.6', 'ACT.1'],
  'lazarus-bethany': ['JHN.11', 'JHN.12'],
  martha: ['JHN.11', 'JHN.12', 'LUK.10'],
  'mary-bethany': ['JHN.11', 'JHN.12', 'LUK.10'],
  thomas: ['JHN.11', 'JHN.14', 'JHN.20', 'JHN.21', 'MAT.10', 'MRK.3', 'LUK.6', 'ACT.1'],
  zacchaeus: ['LUK.19'],
  bartimaeus: ['MRK.10'],
  aaron: ['EXO.4', 'EXO.19', 'EXO.24'],
  samuel: ['1SA.16'],
  // King Saul, not the Saul of Acts whom WEBC also calls Paul.
  saul: ['1SA.16', '1SA.17'],
  // Torres Amat gives the name to another fight in 2 Samuel 21:19.
  goliath: ['1SA.17', '1SA.21'],
};
// Each pair of names must occur together in the verse that establishes the identity.
const nameLinks: Record<string, string> = {
  jacob: 'GEN.35.10', daniel: 'DAG.2.26', peter: 'MAT.4.18', paul: 'ACT.13.9',
};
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
    const minimum = index < originalPeople ? 4 : 1;
    check(Array.isArray(person.passages) && person.passages.length >= minimum && person.passages.length <= 8);
    if (person.id === 'jesus-christ') check(person.passages.length >= 5 && person.passages.length <= 7);
    const used = new Set<string>();
    const linked = new Set<Edition>();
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
        const context = contexts[person.id];
        if (context) check(context.includes(book + '.' + chapter));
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
          span.some(v => v.wording.match(/\p{L}+(?:-\p{L}+)*/gu)?.includes(ref.alias!)));
        const link = nameLinks[person.id];
        if (link) {
          const names = span.find(v => v.locator === link)?.wording.match(/\p{L}+/gu);
          if (names && identity.aliases[i].every(alias => names.includes(alias))) linked.add(ref.edition);
          if (person.id === 'daniel' && ref.alias !== 'Daniel') check(names);
        }
        aliases.get(ref.edition)!.add(ref.alias);
      }
    }
    check(editions.every((edition, i) => identity.aliases[i].every(alias => aliases.get(edition)!.has(alias))));
    if (nameLinks[person.id]) check(linked.size === editions.length);
    return { ...person, aliases };
  });
}
