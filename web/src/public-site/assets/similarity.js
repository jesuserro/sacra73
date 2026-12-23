// SPDX-License-Identifier: Apache-2.0
(() => {
  const table = document.querySelector('#similarity-matrix');
  const a = document.querySelector('#similarity-A');
  const b = document.querySelector('#similarity-B');
  const rows = new Map(Array.from(table.querySelectorAll('th[data-book]'), row => [row.dataset.book, row.dataset]));
  const cells = new Map(Array.from(table.querySelectorAll('td[data-score]'), cell => [cell.dataset.a + cell.dataset.b, cell]));
  const details = document.querySelectorAll('[data-detail]');
  const number = (value, digits = 2) => Number(value).toLocaleString('es-ES', { maximumFractionDigits: digits });
  let selected;
  function show() {
    const left = rows.get(a.value), right = rows.get(b.value);
    const cell = cells.get(a.value + b.value);
    selected?.classList.remove('similarity-selected');
    cell.classList.add('similarity-selected');
    selected = cell;
    document.querySelector('#similarity-names').textContent = left.name + ' · ' + right.name;
    document.querySelector('#similarity-score').textContent = Number(cell.dataset.score).toFixed(1).replace('.', ',');
    const x = JSON.parse(left.metrics), y = JSON.parse(right.metrics);
    const components = JSON.parse(cell.dataset.components);
    details.forEach((detail, i) => {
      const raw = i === 3
        ? `Q1/Q3: ${number(left.q1)} / ${number(left.q3)} (D ${number(x[i], 4)}) · ${number(right.q1)} / ${number(right.q3)} (D ${number(y[i], 4)})`
        : `${number(x[i], 6)} · ${number(y[i], 6)}`;
      detail.textContent = raw + ' → ' + number(components[i] * 100, 1) + ' / 100';
    });
  }
  a.addEventListener('change', show);
  b.addEventListener('change', show);
  table.addEventListener('click', event => {
    const cell = event.target.closest('td[data-score]');
    if (!cell) return;
    a.value = cell.dataset.a;
    b.value = cell.dataset.b;
    show();
    document.querySelector('#similarity-detail').scrollIntoView({ block: 'start' });
  });
  show();
})();
