// SPDX-License-Identifier: Apache-2.0
export const editions = ['es-torres-amat-1884', 'webc'] as const;
type Edition = typeof editions[number];
export type Reference = { edition: Edition; first: string; last: string };
type Row = {
  kind: string; description: string; references: Reference[];
  people: { id: string; role: string }[]; connection?: string;
};
type Event = { id: string; title: string; summary: string; passages: Row[] };
type Pins = { sources: Record<Edition, string>; characters_sha256: string };
export type Reader = (edition: Edition, book: string, chapter: string) =>
  { locator: string; wording: string }[] | undefined;
type Range = { first: string; last: string };
type Connection = { id: string; source: Range; target: Range | null };

function contains(span: string[], range: Range) {
  return span.includes(range.first) && span.includes(range.last);
}

// Bind each editorial role to its own passage, including roles in later readings.
type Context = [kind: string, chapter: string, ...people: string[]];
const selection: Record<string, Context[]> = {
  creacion: [['narrative', 'GEN.1'], ['theology', 'JHN.1'], ['theology', 'HEB.11']],
  diluvio: [['narrative', 'GEN.7', 'noah'], ['comparison', '1PE.3', 'noah', 'jesus-christ']],
  'sacrificio-de-isaac': [['narrative', 'GEN.22', 'abraham', 'isaac'], ['retelling', 'HEB.11', 'abraham', 'isaac']],
  'pascua-de-egipto': [['narrative', 'EXO.12', 'moses'], ['comparison', '1CO.5', 'jesus-christ']],
  'cruce-del-mar': [['narrative', 'EXO.14', 'moses'], ['retelling', '1CO.10', 'moses', 'jesus-christ']],
  'serpiente-de-bronce': [['narrative', 'NUM.21', 'moses'], ['comparison', 'JHN.3', 'moses']],
  'jonas-y-el-pez': [['narrative', 'JON.2', 'jonah'], ['comparison', 'MAT.12', 'jonah']],
  anunciacion: [['narrative', 'LUK.1', 'mary-mother', 'jesus-christ']],
  nacimiento: [['narrative', 'LUK.2', 'mary-mother'], ['parallel', 'MAT.1', 'jesus-christ']],
  bautismo: [['narrative', 'MAT.3', 'john-baptist', 'jesus-christ'], ['parallel', 'MRK.1', 'john-baptist', 'jesus-christ']],
  transfiguracion: [['narrative', 'MAT.17', 'jesus-christ', 'peter', 'moses', 'elijah'], ['parallel', 'LUK.9', 'peter', 'jesus-christ']],
  crucifixion: [['narrative', 'JHN.19', 'jesus-christ'], ['parallel', 'MAT.27', 'jesus-christ']],
  resurreccion: [['narrative', 'LUK.24', 'jesus-christ'], ['parallel', 'MAT.28', 'jesus-christ'], ['retelling', '1CO.15', 'jesus-christ']],
  pentecostes: [['narrative', 'ACT.2'], ['quotation', 'ACT.2', 'peter'], ['retelling', 'ACT.2', 'jesus-christ']],
  visitacion: [['narrative', 'LUK.1', 'mary-mother', 'elizabeth', 'zacharias']],
  'visita-de-los-magos': [['narrative', 'MAT.2', 'jesus-christ', 'mary-mother'], ['parallel', 'MAT.2', 'herod-great']],
  'presentacion-en-el-templo': [
    ['narrative', 'LUK.2', 'jesus-christ', 'mary-mother', 'joseph-husband'],
    ['narrative', 'LUK.2', 'simeon', 'jesus-christ'],
    ['narrative', 'LUK.2', 'anna'],
  ],
  'huida-a-egipto': [['narrative', 'MAT.2', 'joseph-husband', 'jesus-christ', 'mary-mother', 'herod-great']],
  'hallazgo-en-el-templo': [['narrative', 'LUK.2', 'jesus-christ', 'joseph-husband', 'mary-mother']],
  'tentaciones-de-jesus': [
    ['narrative', 'MAT.4', 'jesus-christ'], ['narrative', 'MAT.4', 'jesus-christ'], ['parallel', 'MRK.1', 'jesus-christ'],
    ['parallel', 'LUK.4', 'jesus-christ'], ['parallel', 'LUK.4', 'jesus-christ'],
  ],
  'llamada-junto-al-mar': [
    ['narrative', 'MAT.4', 'jesus-christ', 'peter', 'andrew', 'james-zebedee', 'john-zebedee'],
    ['parallel', 'MRK.1', 'jesus-christ', 'peter', 'andrew', 'james-zebedee', 'john-zebedee'],
  ],
  // John's meeting with the first disciples stays separate from the call by the sea.
  'primeros-discipulos-segun-juan': [
    ['narrative', 'JHN.1', 'john-baptist', 'jesus-christ', 'andrew', 'peter'],
    ['narrative', 'JHN.1', 'jesus-christ', 'philip', 'nathanael'],
  ],
  'bodas-de-cana': [['narrative', 'JHN.2', 'mary-mother', 'jesus-christ'], ['narrative', 'JHN.2', 'jesus-christ']],
  'dialogo-con-nicodemo': [['narrative', 'JHN.3', 'nicodemus', 'jesus-christ']],
  'hijo-de-un-funcionario-real': [
    ['narrative', 'JHN.4', 'jesus-christ'],
    ['narrative', 'JHN.4', 'jesus-christ'],
  ],
  'hijo-de-la-viuda-de-nain': [
    ['narrative', 'LUK.7', 'jesus-christ'],
    ['narrative', 'LUK.7', 'jesus-christ'],
  ],
  'tempestad-calmada': [
    ['narrative', 'MAT.8', 'jesus-christ'],
    ['parallel', 'MRK.4', 'jesus-christ'],
    ['parallel', 'LUK.8', 'jesus-christ'],
  ],
  'hija-de-jairo': [
    ['narrative', 'MRK.5', 'jairus', 'jesus-christ'],
    ['narrative', 'MRK.5', 'jairus', 'jesus-christ', 'peter', 'james-zebedee', 'john-zebedee'],
    ['parallel', 'LUK.8', 'jairus', 'jesus-christ'],
    ['parallel', 'LUK.8', 'jairus', 'jesus-christ', 'peter', 'james-zebedee', 'john-zebedee'],
    ['parallel', 'MAT.9', 'jesus-christ'],
    ['parallel', 'MAT.9', 'jesus-christ'],
  ],
  'multiplicacion-para-cinco-mil': [
    ['narrative', 'MAT.14', 'jesus-christ'],
    ['parallel', 'MRK.6', 'jesus-christ'],
    ['parallel', 'LUK.9', 'jesus-christ'],
    ['parallel', 'JHN.6', 'philip', 'andrew', 'jesus-christ'],
  ],
  'jesus-camina-sobre-el-mar': [
    ['narrative', 'MAT.14', 'jesus-christ'],
    ['narrative', 'MAT.14', 'peter', 'jesus-christ'],
    ['parallel', 'MRK.6', 'jesus-christ'],
    ['parallel', 'JHN.6', 'jesus-christ'],
  ],
  'resurreccion-de-lazaro': [
    ['narrative', 'JHN.11', 'lazarus-bethany', 'martha', 'mary-bethany', 'jesus-christ'],
    ['narrative', 'JHN.11', 'jesus-christ', 'lazarus-bethany', 'thomas'],
    ['narrative', 'JHN.11', 'martha', 'jesus-christ'],
    ['narrative', 'JHN.11', 'martha', 'mary-bethany', 'jesus-christ'],
    ['narrative', 'JHN.11', 'jesus-christ', 'martha', 'lazarus-bethany'],
  ],
  'uncion-en-betania': [
    ['narrative', 'JHN.12', 'jesus-christ', 'lazarus-bethany', 'martha', 'mary-bethany'],
    ['narrative', 'JHN.12', 'mary-bethany', 'jesus-christ'],
  ],
  'encuentro-con-zaqueo': [
    ['narrative', 'LUK.19', 'jesus-christ', 'zacchaeus'],
    ['narrative', 'LUK.19', 'zacchaeus', 'jesus-christ'],
  ],
  'curacion-de-bartimeo': [
    ['narrative', 'MRK.10', 'bartimaeus', 'jesus-christ'],
  ],
  'entrada-en-jerusalen': [
    ['narrative', 'MAT.21', 'jesus-christ'],
    ['narrative', 'MAT.21', 'jesus-christ'],
    ['parallel', 'MRK.11', 'jesus-christ'],
    ['parallel', 'LUK.19', 'jesus-christ'],
    ['parallel', 'LUK.19', 'jesus-christ'],
    ['parallel', 'JHN.12', 'jesus-christ', 'lazarus-bethany'],
  ],
  // The woman, the sick, the blind man and the lepers have no name, so no ficha.
  'encuentro-con-la-samaritana': [
    ['narrative', 'JHN.4', 'jesus-christ'],
    ['narrative', 'JHN.4', 'jesus-christ'],
    ['narrative', 'JHN.4', 'jesus-christ'],
    ['narrative', 'JHN.4', 'jesus-christ'],
    ['narrative', 'JHN.4', 'jesus-christ'],
    ['narrative', 'JHN.4', 'jesus-christ'],
  ],
  'curacion-en-la-piscina-de-jerusalen': [
    ['narrative', 'JHN.5', 'jesus-christ'],
    ['narrative', 'JHN.5', 'jesus-christ'],
  ],
  'curacion-del-ciego-de-nacimiento': [
    ['narrative', 'JHN.9', 'jesus-christ'],
    ['narrative', 'JHN.9', 'jesus-christ'],
    ['narrative', 'JHN.9', 'jesus-christ'],
    ['narrative', 'JHN.9'],
    ['narrative', 'JHN.9'],
    ['narrative', 'JHN.9'],
    ['narrative', 'JHN.9', 'jesus-christ'],
  ],
  'confesion-de-pedro': [
    ['narrative', 'MAT.16', 'jesus-christ', 'peter'],
    ['parallel', 'MRK.8', 'jesus-christ', 'peter'],
    ['parallel', 'LUK.9', 'jesus-christ', 'peter'],
  ],
  'curacion-de-diez-leprosos': [
    ['narrative', 'LUK.17', 'jesus-christ'],
    ['narrative', 'LUK.17', 'jesus-christ'],
  ],
  // The patriarchs appear only because Exodus 3:6 names them.
  'zarza-ardiente': [['narrative', 'EXO.3', 'moses', 'abraham', 'isaac', 'jacob']],
  'alianza-y-ley-en-el-sinai': [
    ['narrative', 'EXO.19', 'moses', 'aaron'],
    ['narrative', 'EXO.20'],
    ['narrative', 'EXO.20'],
    ['narrative', 'EXO.24', 'moses'],
    ['narrative', 'EXO.24', 'moses', 'aaron'],
  ],
  'uncion-de-david': [['narrative', '1SA.16', 'samuel', 'saul'], ['narrative', '1SA.16', 'samuel', 'david']],
  // Saul watches the fight; only David and Goliath take part.
  'combate-de-david-y-goliat': [
    ['narrative', '1SA.17', 'goliath', 'saul'],
    ['narrative', '1SA.17', 'david', 'saul'],
    ['narrative', '1SA.17', 'david', 'goliath'],
  ],
};

function check(valid: unknown): asserts valid {
  if (!valid) throw new Error('Invalid event proposal.');
}
export function fields(value: object, keys: string) {
  check(value && !Array.isArray(value) && Object.keys(value).sort().join(' ') === keys);
}
export function text(value: string) {
  check(typeof value === 'string' && value.trim() === value && value.length > 0 &&
    value.length <= 280 && !/[<>\p{C}]/u.test(value));
}
export function span(ref: Reference, edition: Edition, context: string, read: Reader) {
  fields(ref, 'edition first last');
  check(ref.edition === edition);
  text(ref.first);
  text(ref.last);
  const [book, chapter] = context.split('.');
  const verses = read(edition, book, chapter);
  check(verses);
  const start = verses.findIndex(v => v.locator === ref.first);
  const end = verses.findIndex(v => v.locator === ref.last);
  check(start >= 0 && end >= start && end - start < 10);
  const first = Number(ref.first.split('.')[2]);
  const range = verses.slice(start, end + 1);
  check(range.every((v, i) => v.wording && v.locator === context + '.' + (first + i)));
  return range.map(v => v.locator);
}

export function validateEvents(raw: string, pins: Pins, read: Reader,
  profiles: Set<string>, connections: Connection[]) {
  const data: Pins & { schema: string; coverage: string; events: Event[] } = JSON.parse(raw);
  check(raw === JSON.stringify(data) + '\n');
  fields(data, 'characters_sha256 coverage events schema sources');
  check(data.schema === 's73.events/1' && data.coverage === 'partial');
  fields(data.sources, 'es-torres-amat-1884 webc');
  for (const edition of editions) {
    check(/^[a-f0-9]{64}$/.test(pins.sources[edition]) && data.sources[edition] === pins.sources[edition]);
  }
  check(/^[a-f0-9]{64}$/.test(pins.characters_sha256) && data.characters_sha256 === pins.characters_sha256);
  const ids = Object.keys(selection);
  check(Array.isArray(data.events) && data.events.length === ids.length);
  const used = new Set<string>();
  for (const [index, event] of data.events.entries()) {
    fields(event, 'id passages summary title');
    check(event.id === ids[index]);
    text(event.title);
    text(event.summary);
    const contexts = selection[event.id];
    check(Array.isArray(event.passages) && event.passages.length === contexts.length);
    let narrative: string[] = [];
    for (const [i, row] of event.passages.entries()) {
      fields(row, row.connection === undefined ? 'description kind people references' : 'connection description kind people references');
      const [kind, chapter, ...roles] = contexts[i];
      check(row.kind === kind);
      text(row.description);
      check(Array.isArray(row.people) && row.people.length === roles.length);
      for (const [j, person] of row.people.entries()) {
        fields(person, 'id role');
        check(person.id === roles[j] && profiles.has(person.id));
        text(person.role);
      }
      check(Array.isArray(row.references) && row.references.length === editions.length);
      const [ta, webc] = row.references;
      const spanish = span(ta, editions[0], chapter, read);
      const english = span(webc, editions[1], chapter === 'JON.2' ? 'JON.1' : chapter, read);
      if (chapter === 'JON.2') {
        check(ta.first === 'JON.2.1' && webc.first === 'JON.1.17' && spanish.length === 1 && english.length === 1);
      } else {
        check(ta.first === webc.first && ta.last === webc.last);
      }
      for (const locator of english) {
        check(!used.has(locator));
        used.add(locator);
      }
      if (kind === 'narrative') narrative = english;
      if (row.connection !== undefined) {
        const link = connections.find(c => c.id === row.connection);
        check(link?.target && contains(english, link.source));
        check(kind === 'quotation' || (kind === 'comparison' && contains(narrative, link.target)));
      }
    }
  }
  return data.events;
}
