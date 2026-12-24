// SPDX-License-Identifier: Apache-2.0
(() => {
  const edition = document.querySelector('#text-edition');
  const selectors = ['A', 'B'].map(side => document.querySelector('#text-book-' + side));
  const links = ['A', 'B'].map(side => document.querySelector('#text-reader-' + side));
  const score = document.querySelector('#text-score');
  const tables = new Map(Array.from(document.querySelectorAll('table[data-edition]'), table => [
    table.dataset.edition, {
      region: table.parentElement,
      books: new Map(Array.from(table.querySelectorAll('th[data-book]'), heading => [
        heading.dataset.book, { name: heading.dataset.name, link: heading.firstElementChild.getAttribute('href') },
      ])),
      cells: new Map(Array.from(table.querySelectorAll('td[data-score]'), cell => [
        cell.dataset.a + ':' + cell.dataset.b, cell,
      ])),
    },
  ]));
  let selected;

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
  switchEdition();
})();
