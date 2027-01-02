// SPDX-License-Identifier: Apache-2.0
import { editions, fields, span, text, type Reader, type Reference } from './events.ts';

type Location = {
  role: string;
  geometry: { type: string; coordinates: [number, number] };
  place_id: string; location_id: string; uri: string; revision: string; retrieved: string;
  sha256: string; accuracy_m: number; attribution: string; license: string;
};
type Passage = {
  role: string; references: Reference[]; people: { id: string; role: string }[]; event: string | null;
};
type Place = {
  id: string; name: string; kind: string; summary: string; status: string;
  reason: string | null; location: Location | null; passages: Passage[];
};
type Pins = {
  sources: Record<Reference['edition'], string>; characters_sha256: string; events_sha256: string;
};
type Context = [range: string, event: string | null, ...people: string[]];
type Selection = { kind: string; rows: Context[]; record?: string; disputed?: boolean };

// Keep homonyms and roles bound to their own native passages.
const selection: Record<string, Selection> = {
  belen: { kind: 'Ciudad', rows: [
    ['LUK.2.4-7', 'nacimiento', 'mary-mother'], ['MAT.2.1', null, 'jesus-christ'],
    ['1SA.16.4-5', 'uncion-de-david', 'samuel'],
  ] },
  nazaret: { kind: 'Ciudad', record: '678299/darmc-location-13888', rows: [
    ['LUK.1.26-31', 'anunciacion', 'mary-mother'], ['MRK.1.9', null, 'jesus-christ'],
    ['MAT.4.13', null, 'jesus-christ'],
    ['LUK.2.51', 'hallazgo-en-el-templo', 'jesus-christ', 'mary-mother'],
    ['JHN.1.45-46', 'primeros-discipulos-segun-juan', 'philip', 'nathanael'],
  ] },
  jerusalen: { kind: 'Ciudad', record: '687928/darmc-location-18044', rows: [
    ['ACT.2.5-6', 'pentecostes'], ['MAT.2.1', null],
    ['MAT.21.10-11', 'entrada-en-jerusalen', 'jesus-christ'],
    ['MRK.11.11', 'entrada-en-jerusalen', 'jesus-christ'],
    ['JHN.12.12-13', 'entrada-en-jerusalen', 'jesus-christ'],
    ['JHN.5.1-2', 'curacion-en-la-piscina-de-jerusalen', 'jesus-christ'],
    ['LUK.18.31-33', null, 'jesus-christ'],
    ['LUK.23.27-28', 'crucifixion', 'jesus-christ'],
    ['LUK.24.33-35', 'resurreccion'],
    ['LUK.24.46-49', null, 'jesus-christ'],
    ['ACT.2.14-15', 'pentecostes', 'peter'],
    ['ACT.9.26-27', null, 'paul'],
  ] },
  cafarnaum: { kind: 'Ciudad', record: '678231/darmc-location-13090', rows: [
    ['MRK.1.21-22', null, 'jesus-christ'],
    ['JHN.4.46-47', 'hijo-de-un-funcionario-real'],
    ['MAT.4.13', null, 'jesus-christ'],
    ['JHN.6.16-17', 'jesus-camina-sobre-el-mar'],
  ] },
  'betania-cerca-de-jerusalen': { kind: 'Aldea', rows: [
    ['JHN.11.1', null], ['JHN.11.18', null],
    ['JHN.11.1-3', 'resurreccion-de-lazaro', 'lazarus-bethany', 'martha', 'mary-bethany'],
    ['JHN.11.18-20', 'resurreccion-de-lazaro', 'martha', 'mary-bethany'],
    ['JHN.12.1-3', 'uncion-en-betania', 'jesus-christ', 'lazarus-bethany', 'martha', 'mary-bethany'],
    ['LUK.19.29', 'entrada-en-jerusalen', 'jesus-christ'],
    ['MRK.11.11', 'entrada-en-jerusalen', 'jesus-christ'],
  ] },
  'betania-al-otro-lado-del-jordan': { kind: 'Lugar de bautismo', disputed: true, rows: [
    ['JHN.1.28', null, 'john-baptist'],
  ] },
  'rio-jordan': { kind: 'Río', rows: [
    ['MRK.1.9-10', 'bautismo', 'john-baptist', 'jesus-christ'], ['JHN.1.28', null],
  ] },
  'mar-de-galilea': { kind: 'Lago', rows: [
    ['JHN.6.1', null, 'jesus-christ'],
    ['MAT.4.18-20', 'llamada-junto-al-mar', 'jesus-christ', 'peter', 'andrew'],
    ['MRK.1.16-18', 'llamada-junto-al-mar', 'jesus-christ', 'peter', 'andrew'],
    ['JHN.21.1-2', null, 'jesus-christ', 'peter', 'thomas', 'nathanael'],
  ] },
  judea: { kind: 'Territorio', rows: [
    ['LUK.1.5', null], ['LUK.2.4', null],
    ['MAT.2.21-23', null, 'joseph-husband'],
    ['MAT.3.5-6', null, 'john-baptist'],
    ['JHN.4.3-4', null, 'jesus-christ'],
    ['JHN.11.7-8', null, 'jesus-christ'],
    ['ACT.1.8', null, 'jesus-christ'],
    ['ACT.8.1', null],
  ] },
  samaria: { kind: 'Región', rows: [
    ['JHN.4.3-4', null], ['JHN.4.5-7', null, 'jesus-christ'],
    ['LUK.17.11', 'curacion-de-diez-leprosos', 'jesus-christ'],
    ['ACT.1.8', null],
    ['ACT.8.1', null],
    ['ACT.9.31', null],
  ] },
  cedron: { kind: 'Torrente', rows: [['JHN.18.1', null, 'jesus-christ']] },
  hermon: { kind: 'Monte', rows: [['DEU.3.8-9', null]] },
  egipto: { kind: 'Territorio', rows: [
    ['MAT.2.13-15', 'huida-a-egipto', 'joseph-husband', 'jesus-christ', 'mary-mother'],
    ['GEN.12.10-13', null, 'abraham'],
    ['GEN.41.39-43', null, 'joseph-egypt'],
    ['GEN.46.5-7', null, 'jacob'],
    ['EXO.12.1-3', 'pascua-de-egipto', 'moses', 'aaron'],
    ['EXO.12.21-23', 'pascua-de-egipto', 'moses'],
    ['EXO.13.3', null, 'moses'],
    ['HOS.11.1', null],
    ['MAT.2.19-21', null, 'joseph-husband', 'jesus-christ', 'mary-mother'],
    ['ACT.7.9-10', null, 'joseph-egypt'],
    ['ACT.7.12-15', null, 'jacob', 'joseph-egypt'],
  ] },
  'templo-de-jerusalen': { kind: 'templo', rows: [
    ['LUK.1.9', null, 'zacharias'],
    ['LUK.2.27-28', 'presentacion-en-el-templo', 'simeon', 'jesus-christ'],
    ['LUK.2.46', 'hallazgo-en-el-templo', 'jesus-christ'],
    ['JHN.5.14', 'curacion-en-la-piscina-de-jerusalen', 'jesus-christ'],
    ['LUK.2.36-38', 'presentacion-en-el-templo', 'anna'],
    ['LUK.19.45-48', null, 'jesus-christ'],
    ['LUK.24.52-53', null],
    ['JHN.2.13-17', null, 'jesus-christ'],
    ['ACT.3.1-3', null, 'peter'],
    ['ACT.21.26-27', null, 'paul'],
  ] },
  cana: { kind: 'Aldea', rows: [
    ['JHN.2.1-2', 'bodas-de-cana', 'mary-mother', 'jesus-christ'],
    ['JHN.4.46', null, 'jesus-christ'], ['JHN.21.2', null, 'nathanael'],
    ['JHN.4.46-50', 'hijo-de-un-funcionario-real', 'jesus-christ'],
  ] },
  betsaida: { kind: 'Ciudad', rows: [
    ['JHN.1.44', 'primeros-discipulos-segun-juan', 'philip', 'andrew', 'peter'], ['JHN.12.21', null, 'philip'],
  ] },
  sicar: { kind: 'Ciudad', rows: [
    ['JHN.4.5-7', null, 'jesus-christ'], ['JHN.4.39-40', null, 'jesus-christ'],
    ['JHN.4.5-6', null, 'jacob', 'joseph-egypt'], ['JHN.4.39-42', null, 'jesus-christ'],
    ['JHN.4.28-30', 'encuentro-con-la-samaritana', 'jesus-christ'],
  ] },
  nain: { kind: 'Ciudad', rows: [
    ['LUK.7.11-12', 'hijo-de-la-viuda-de-nain', 'jesus-christ'],
  ] },
  genesaret: { kind: 'Territorio', rows: [
    ['MAT.14.34-36', null, 'jesus-christ'],
    ['MRK.6.53-56', null, 'jesus-christ'],
  ] },
  corozain: { kind: 'Ciudad', rows: [
    ['MAT.11.20-21', null, 'jesus-christ'],
    ['LUK.10.13', null, 'jesus-christ'],
  ] },
  jerico: { kind: 'Ciudad', rows: [
    ['LUK.19.1-2', 'encuentro-con-zaqueo', 'jesus-christ', 'zacchaeus'],
    ['MRK.10.46', 'curacion-de-bartimeo', 'jesus-christ', 'bartimaeus'],
    ['LUK.18.35-43', null, 'jesus-christ'],
    ['MAT.20.29-34', null, 'jesus-christ'],
  ] },
  efrain: { kind: 'Ciudad', rows: [
    ['JHN.11.54', null, 'jesus-christ'],
  ] },
  betfage: { kind: 'Aldea', rows: [
    ['MAT.21.1', 'entrada-en-jerusalen', 'jesus-christ'],
    ['LUK.19.29', 'entrada-en-jerusalen', 'jesus-christ'],
  ] },
  // Two fichas: the passages do not say that Horeb and Sinai are the same mountain.
  horeb: { kind: 'Monte', rows: [
    ['EXO.3.1-6', 'zarza-ardiente', 'moses'], ['1KI.19.8-9', null, 'elijah'],
    ['DEU.1.6-8', null, 'moses'],
    ['DEU.4.10-13', null, 'moses'],
    ['DEU.9.8-10', null, 'moses'],
  ] },
  'monte-sinai': { kind: 'Monte', rows: [
    ['EXO.19.16-24', 'alianza-y-ley-en-el-sinai', 'moses', 'aaron'],
    ['EXO.24.15-18', 'alianza-y-ley-en-el-sinai', 'moses'],
  ] },
  // Torres Amat names the valley of the terebinth where WEBC names Elah. 1 Samuel 21:9 puts the fight there.
  'valle-de-ela': { kind: 'valle', rows: [
    ['1SA.17.2-3', 'combate-de-david-y-goliat', 'saul'],
    ['1SA.21.9', 'combate-de-david-y-goliat', 'david', 'goliath'],
  ] },
};

function check(valid: unknown): asserts valid {
  if (!valid) throw new Error('Invalid place proposal.');
}

function geography(place: Place, expected: Selection) {
  const loc = place.location;
  if (!expected.record) {
    check(loc === null && place.status === (expected.disputed ? 'uncertain' : 'unlocated'));
    check(place.reason !== null);
    text(place.reason);
    return;
  }
  check(loc && place.reason === null && place.status === 'located');
  fields(loc, 'accuracy_m attribution geometry license location_id place_id retrieved revision role sha256 uri');
  check(loc.role === 'modern_representative' && loc.license === 'CC-BY-3.0' && loc.accuracy_m === 10);
  check(loc.place_id + '/' + loc.location_id === expected.record &&
    loc.uri === 'https://pleiades.stoa.org/places/' + expected.record);
  check(loc.retrieved === '2026-12-30' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(loc.revision) &&
    /^[a-f0-9]{64}$/.test(loc.sha256));
  text(loc.attribution);
  fields(loc.geometry, 'coordinates type');
  const pair = loc.geometry.coordinates;
  check(loc.geometry.type === 'Point' && Array.isArray(pair) && pair.length === 2 && pair.every(Number.isFinite));
  const [lon, lat] = pair;
  check(Math.abs(lon) <= 180 && Math.abs(lat) <= 90 && (lon !== 0 || lat !== 0));
}

export function validatePlaces(raw: string, pins: Pins, read: Reader, people: Set<string>, events: Set<string>) {
  const data: Pins & { schema: string; coverage: string; places: Place[] } = JSON.parse(raw);
  check(raw === JSON.stringify(data) + '\n');
  fields(data, 'characters_sha256 coverage events_sha256 places schema sources');
  check(data.schema === 's73.places/1' && data.coverage === 'partial');
  fields(data.sources, 'es-torres-amat-1884 webc');
  for (const edition of editions) {
    check(/^[a-f0-9]{64}$/.test(pins.sources[edition]) && data.sources[edition] === pins.sources[edition]);
  }
  for (const key of ['characters_sha256', 'events_sha256'] as const) {
    check(/^[a-f0-9]{64}$/.test(pins[key]) && data[key] === pins[key]);
  }
  const ids = Object.keys(selection);
  check(Array.isArray(data.places) && data.places.length === ids.length);
  for (const [i, place] of data.places.entries()) {
    fields(place, 'id kind location name passages reason status summary');
    check(place.id === ids[i]);
    const expected = selection[place.id];
    check(place.kind === expected.kind);
    text(place.name);
    text(place.summary);
    geography(place, expected);
    check(Array.isArray(place.passages) && place.passages.length === expected.rows.length);
    for (const [j, row] of place.passages.entries()) {
      fields(row, 'event people references role');
      text(row.role);
      const [range, event, ...roles] = expected.rows[j];
      check(row.event === event && (event === null || events.has(event)));
      check(Array.isArray(row.people) && row.people.length === roles.length);
      for (const [k, person] of row.people.entries()) {
        fields(person, 'id role');
        check(person.id === roles[k] && people.has(person.id));
        text(person.role);
      }
      check(Array.isArray(row.references) && row.references.length === editions.length);
      const [first, end] = range.split('-');
      const chapter = first.slice(0, first.lastIndexOf('.'));
      for (const [k, ref] of row.references.entries()) {
        check(ref.first === first && ref.last === (end ? chapter + '.' + end : first));
        span(ref, editions[k], chapter, read);
      }
    }
  }
  return data.places;
}
