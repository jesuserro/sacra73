// SPDX-License-Identifier: Apache-2.0
(() => {
  const edition = document.querySelector('#text-edition');
  const selectors = ['A', 'B'].map(side => document.querySelector('#text-book-' + side));
  const links = ['A', 'B'].map(side => document.querySelector('#text-reader-' + side));
  const score = document.querySelector('#text-score');
  const tables = new Map(Array.from(document.querySelectorAll('table[data-edition]'), table => [
    table.dataset.edition, {
      region: table.parentElement,
      source: table.dataset.sourceSha256,
      method: table.dataset.method,
      books: new Map(Array.from(table.querySelectorAll('th[data-book]'), heading => [
        heading.dataset.book, { name: heading.dataset.name, link: heading.firstElementChild.getAttribute('href') },
      ])),
      cells: new Map(Array.from(table.querySelectorAll('td[data-score]'), cell => [
        cell.dataset.a + ':' + cell.dataset.b, cell,
      ])),
    },
  ]));
  const status = document.querySelector('#text-explanation-status');
  const explanation = document.querySelector('#text-explanation');
  const sharedBody = document.querySelector('#text-shared');
  const remainder = document.querySelector('#text-remainder');
  const exclusive = ['A', 'B'].map(side => document.querySelector('#text-only-' + side));
  const cache = new Map();
  const points = new Intl.NumberFormat('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const tolerance = 1e-10;
  const other = document.querySelector('#text-other');
  const ranking = s73Similarity.create({
    section: document.querySelector('#text-neighbors'),
    detail: document.querySelector('#text-result'),
    back: document.querySelector('#text-back'),
    pick: code => {
      selectors[1].value = code;
      show();
    },
  });
  let selected;
  let selection = 0;

  const tuple = (value, length) => Array.isArray(value) && value.length === length;
  const form = value => typeof value === 'string' && /^\p{L}[\p{L}\p{M}]*$/u.test(value);
  const count = value => Number.isSafeInteger(value) && value > 0;
  const exclusiveList = rows => Array.isArray(rows) && rows.length <= 3 &&
    rows.every(row => tuple(row, 2) && form(row[0]) && count(row[1])) &&
    new Set(rows.map(row => row[0])).size === rows.length;

  function validPair(pair, expected, diagonal) {
    if (!tuple(pair, 5)) return false;
    const [total, rest, shared, onlyA, onlyB] = pair;
    if (total !== expected || !Number.isFinite(rest) || rest < -tolerance ||
        !Array.isArray(shared) || shared.length > 6 || !exclusiveList(onlyA) || !exclusiveList(onlyB)) return false;
    if (!shared.every((row, i) => {
      if (!tuple(row, 4)) return false;
      const [word, a, b, points] = row;
      const previous = shared[i - 1];
      return form(word) && count(a) && count(b) && (!diagonal || a === b) &&
        Number.isFinite(points) && points > 0 &&
        (!previous || previous[3] > points || (previous[3] === points && previous[0] < word));
    })) return false;
    const words = [...shared, ...onlyA, ...onlyB].map(row => row[0]);
    return new Set(words).size === words.length && (!diagonal || !(onlyA.length + onlyB.length)) &&
      (total === 0) === (shared.length === 0) &&
      Math.abs(rest - (total - shared.reduce((sum, row) => sum + row[3], 0))) <= tolerance;
  }

  async function load(key) {
    const response = await fetch('/atlas/similitud-textual/' + key + '.json');
    if (!response.ok) throw new Error('Explanation unavailable');
    const data = await response.json();
    const { books, cells, method, source } = tables.get(key);
    if (data?.schema !== 's73.sim.text.explanation/1' || data.edition !== key ||
        data.method !== method || data.source !== source || !data.pairs) throw new Error('Invalid explanation metadata');
    const codes = [...books.keys()];
    if (Object.keys(data.pairs).length !== codes.length * (codes.length + 1) / 2) throw new Error('Invalid pair count');
    for (const [i, a] of codes.entries()) {
      for (const b of codes.slice(i)) {
        const pair = a + ':' + b;
        if (!Object.hasOwn(data.pairs, pair) || !validPair(data.pairs[pair], Number(cells.get(pair).dataset.score) * 100, a === b)) {
          throw new Error('Invalid pair');
        }
      }
    }
    return data.pairs;
  }

  function render(pair, reversed) {
    const [, rest, words, onlyA, onlyB] = pair;
    const rows = words.map(([word, a, b, contribution]) => {
      const row = document.createElement('tr');
      const heading = document.createElement('th');
      heading.scope = 'row';
      heading.textContent = word;
      row.append(heading);
      for (const value of [...(reversed ? [b, a] : [a, b]), points.format(contribution)]) {
        row.appendChild(document.createElement('td')).textContent = value;
      }
      return row;
    });
    if (!rows.length) {
      const row = document.createElement('tr');
      const cell = row.insertCell();
      cell.colSpan = 4;
      cell.textContent = 'Sin palabras compartidas.';
      rows.push(row);
    }
    sharedBody.replaceChildren(...rows);
    remainder.textContent = points.format(Math.max(0, rest));
    (reversed ? [onlyB, onlyA] : [onlyA, onlyB]).forEach((list, i) => {
      exclusive[i].textContent = list.map(([word, n]) => word + ' (' + n + ')').join(', ') || 'Ninguna.';
    });
    explanation.hidden = false;
  }

  async function explain(key, a, b) {
    const request = ++selection;
    let data = cache.get(key);
    if (!data) {
      data = load(key).catch(() => {
        cache.delete(key);
        return null;
      });
      cache.set(key, data);
    }
    // A cached result resolves before the next paint.
    explanation.hidden = true;
    status.textContent = 'Cargando aportes de las palabras…';
    const pairs = await data;
    if (request !== selection) return;
    if (!pairs) {
      status.textContent = 'La explicación del par no está disponible.';
      return;
    }
    const reversed = !Object.hasOwn(pairs, a + ':' + b);
    render(pairs[reversed ? b + ':' + a : a + ':' + b], reversed);
    status.textContent = 'Aportes de las palabras actualizados.';
  }

  function show() {
    const { books, cells } = tables.get(edition.value);
    const [a, b] = selectors.map(select => select.value);
    selected?.classList.remove('similarity-selected');
    selected = cells.get(a + ':' + b);
    selected.classList.add('similarity-selected');
    score.textContent = selected.textContent;
    [a, b].forEach((code, index) => {
      const book = books.get(code);
      links[index].textContent = book.name;
      links[index].href = book.link;
    });
    document.querySelector('#text-names').textContent = books.get(a).name + ' · ' + books.get(b).name;
    const editionName = edition.value === 'torres' ? 'Torres Amat' : 'WEBC';
    ranking({
      key: edition.value + ':' + a, title: `Mayor afinidad léxica con ${books.get(a).name} · ${editionName}`,
      codes: [...books.keys()], a, b,
      score: code => Number(cells.get(a + ':' + code).dataset.score),
      name: code => books.get(code).name,
      format: (_, code) => cells.get(a + ':' + code).textContent,
    });
    other.href = `/atlas/similitud/#par=${a}:${b}`;
    void explain(edition.value, a, b);
  }

  function switchEdition() {
    for (const [key, { region }] of tables) region.hidden = key !== edition.value;
    const { books } = tables.get(edition.value);
    for (const select of selectors) {
      const code = select.value;
      select.replaceChildren(...Array.from(books, ([value, book]) => new Option(book.name, value)));
      select.value = code;
    }
    show();
  }

  edition.addEventListener('change', switchEdition);
  for (const select of selectors) select.addEventListener('change', show);
  for (const { region } of tables.values()) {
    region.addEventListener('click', event => {
      const cell = event.target.closest('td[data-score]');
      if (!cell) return;
      selectors[0].value = cell.dataset.a;
      selectors[1].value = cell.dataset.b;
      show();
    });
  }
  const pair = s73Similarity.takePair([...tables.get('torres').books.keys()]);
  // Options are rebuilt by switchEdition, which keeps the selected codes.
  if (pair) selectors.forEach((select, i) => { select.value = pair[i]; });
  switchEdition();
})();
