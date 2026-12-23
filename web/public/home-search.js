const byId = id => document.getElementById(id);
const edition = byId('edition');
const book = byId('book');
const chapter = byId('chapter');
const verse = byId('verse');
const query = byId('query');
const status = byId('search-status');
const results = byId('search-results');
const searchButton = byId('search-button');
const passageButton = byId('passage-button');

const normalize = value => value.normalize('NFD').replace(/\p{M}/gu, '')
  .toLowerCase().trim().replace(/\s+/g, ' ');
const normalizeName = value => normalize(value).replace(/[.]/g, '').replace(/^(\d)\s*/, '$1 ');
const aliases = {
  GEN: 'Gn Ge', EXO: 'Ex Exod', LEV: 'Lv Lev', NUM: 'Nm Num', DEU: 'Dt Deut',
  JOS: 'Jos Josh', JDG: 'Jue Judg', RUT: 'Rt', TOB: 'Tob Tb', JDT: 'Jdt',
  EST: 'Est ESG', PSA: 'Sal Salmo Ps Psalm Psa', PRO: 'Prov Pr', ECC: 'Ecl Eccl',
  SNG: 'Cant Cantar Song', WIS: 'Sab Wis', SIR: 'Eclo Sir', ISA: 'Is Isa',
  JER: 'Jer Jr', LAM: 'Lam Lm', BAR: 'Bar Ba', EZK: 'Ez Ezek', DAN: 'Dn Dan DAG',
  HOS: 'Os Hos', JOL: 'Jl', AMO: 'Am', OBA: 'Abd Ob', JON: 'Jon',
  MIC: 'Miq Mic', NAM: 'Nah Na', HAB: 'Hab', ZEP: 'Sof Zeph', HAG: 'Ag Hag',
  ZEC: 'Zac Zech', MAL: 'Mal', MAT: 'Mt Matt', MRK: 'Mc Mk Mar',
  LUK: 'Lc Lk', JHN: 'Jn Jn. Jhn', ACT: 'Hch Acts', ROM: 'Rom Rm',
  GAL: 'Gal', EPH: 'Ef Eph', PHP: 'Flp Phil', COL: 'Col', TIT: 'Tit',
  PHM: 'Flm Phlm', HEB: 'Heb', JAS: 'Sant Stg Jas', JUD: 'Jud Jude', REV: 'Ap Rev',
};
const numberedAliases = {
  SA: 'Sam S', KI: 'Rey Re Kgs Ki', CH: 'Cr Chr', MA: 'Mac Macc',
  CO: 'Cor Co', TH: 'Tes Thess Th', TI: 'Tim Ti', PE: 'Pe Pet P', JN: 'Jn Jhn',
};

let index = [];
let revision = 0;
const cache = new Map();

async function asset(key, kind) {
  const url = '/search/' + key + '/' + kind + '.json';
  if (!cache.has(url)) {
    cache.set(url, fetch(url).then(response => {
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return response.json();
    }).catch(error => {
      cache.delete(url);
      throw error;
    }));
  }
  return cache.get(url);
}

function options(select, choices, previous) {
  select.replaceChildren(...choices.map(([value, label]) => new Option(label, value)));
  if (choices.some(([value]) => value === previous)) select.value = previous;
}

const selectedBook = () => index.find(item => item.code === book.value);
const selectedChapter = () => selectedBook()?.chapters.find(item => item.label === chapter.value);
const editionLanguage = () => edition.selectedOptions[0].dataset.lang;
const publicMode = document.documentElement.dataset.s73Mode === 'public';
const displayName = item => publicMode || editionLanguage() === 'es' ? item.es : item.en;
const urlFor = (item, anchor) => item.url + '#' + anchor;

function fillVerses(previous = '') {
  options(verse, [['', 'Todo el capítulo'], ...selectedChapter().verses.map(([label, locator]) => [locator, label])], previous);
}

function fillChapters(previousChapter = '', previousVerse = '') {
  options(chapter, selectedBook().chapters.map(item => [item.label, item.label]), previousChapter);
  fillVerses(previousVerse);
}

function clearResults(message = '') {
  results.replaceChildren();
  status.textContent = message;
}

async function changeEdition() {
  const token = ++revision;
  const key = edition.value;
  // Public switches keep only the book: native chapter and verse numbers differ by edition.
  const previous = publicMode ? [book.value] : [book.value, chapter.value, verse.selectedOptions[0]?.textContent];
  clearResults('Cargando libros…');
  for (const control of [query, book, chapter, verse, searchButton, passageButton]) control.disabled = true;
  try {
    const data = await asset(key, 'index');
    if (token !== revision) return;
    index = data;
    options(book, index.map(item => [item.code, displayName(item)]), previous[0]);
    fillChapters(previous[1]);
    const nativeVerse = selectedChapter().verses.find(([label]) => label === previous[2]);
    if (nativeVerse) verse.value = nativeVerse[1];
    for (const control of [query, book, chapter, verse, searchButton, passageButton]) control.disabled = false;
    clearResults();
  } catch {
    if (token === revision) clearResults(publicMode ? 'No se pudieron cargar los libros. Recarga la página.' : 'No se pudieron cargar los libros. Cambia de edición o recarga la página.');
  }
}

function names(item) {
  const numbered = item.code.match(/^(\d)([A-Z]+)$/);
  const extra = numbered ? (numberedAliases[numbered[2]] || '').split(' ')
    .filter(Boolean).map(name => numbered[1] + ' ' + name) : [];
  return [item.code, item.native, item.es, item.en, ...(aliases[item.code] || '').split(' '), ...extra]
    .map(normalizeName).filter(Boolean);
}

function nativeVerse(ch, number) {
  return ch.verses.find(([label]) => {
    const [start, end = start] = label.split('-').map(Number);
    return Number(number) >= start && Number(number) <= end;
  });
}

function reference(value) {
  const match = value.match(/^(.+?)\s*(\d+)\s*(?::\s*(\d+)(?:\s*[-–]\s*(\d+))?)?$/);
  if (!match) return null;
  const [, name, chapterNumber, start, end] = match;
  const item = index.find(item => names(item).includes(normalizeName(name)));
  if (!item) return null;
  const ch = item.chapters.find(ch => ch.label === String(Number(chapterNumber)));
  if (!ch) return { error: true };
  if (!start) return { url: urlFor(item, ch.anchor) };
  const unit = nativeVerse(ch, start);
  if (!unit || (end && (Number(end) < Number(start) || !nativeVerse(ch, end)))) return { error: true };
  return { url: urlFor(item, unit[1]) };
}

function addResult(item, ch, unit, wording, needle) {
  const li = document.createElement('li');
  li.lang = editionLanguage();
  const link = document.createElement('a');
  link.href = urlFor(item, unit[1]);
  if (publicMode) link.lang = 'es';
  link.textContent = displayName(item) + ' ' + ch.label + ':' + unit[0];
  const snippet = document.createElement('p');
  wording = wording.trim().replace(/\s+/g, ' ');
  const match = normalize(wording).indexOf(needle);
  const start = Math.max(0, match - 70);
  const end = Math.min(wording.length, Math.max(match + needle.length + 100, start + 300));
  snippet.textContent = (start ? '…' : '') + wording.slice(start, end) + (end < wording.length ? '…' : '');
  li.append(link, snippet);
  results.append(li);
}

byId('search-form').addEventListener('submit', async event => {
  event.preventDefault();
  const token = ++revision;
  const value = query.value.trim();
  clearResults();
  if (!normalize(value)) {
    status.textContent = 'Escribe un versículo o una frase.';
    query.focus();
    return;
  }
  const exact = reference(value);
  if (exact) {
    if (exact.error) status.textContent = 'Ese pasaje no existe en la edición seleccionada.';
    else location.assign(exact.url);
    return;
  }
  const key = edition.value;
  const needle = normalize(value);
  status.textContent = 'Buscando en la edición seleccionada…';
  try {
    const text = await asset(key, 'text');
    if (token !== revision) return;
    let count = 0;
    for (const [i, item] of index.entries()) {
      for (const [j, ch] of item.chapters.entries()) {
        for (const [k, unit] of ch.verses.entries()) {
          const wording = text[i][j][k];
          if (normalize(wording).includes(needle)) {
            count++;
            if (count <= 50) addResult(item, ch, unit, wording, needle);
          }
        }
      }
    }
    status.textContent = count === 0 ? 'No se encontraron coincidencias.' :
      count > 50 ? 'Primeros 50 de ' + count + ' versículos coincidentes.' : count + ' versículos coincidentes.';
  } catch {
    if (token === revision) clearResults('No se pudo cargar el texto de la edición. Inténtalo de nuevo.');
  }
});

byId('passage-form').addEventListener('submit', event => {
  event.preventDefault();
  location.assign(urlFor(selectedBook(), verse.value || selectedChapter().anchor));
});
book.addEventListener('change', () => fillChapters());
chapter.addEventListener('change', () => fillVerses());
edition.addEventListener('change', changeEdition);
edition.disabled = false;
changeEdition();
