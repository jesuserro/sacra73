// SPDX-License-Identifier: Apache-2.0
const comparison = document.getElementById('comparison');
const books = new Map(JSON.parse(comparison.dataset.books).map(book => [book.code, book]));
const cards = [...comparison.querySelectorAll('.comparison-card')];
const selects = cards.map(card => card.querySelector('select'));

function update() {
  cards.forEach((card, index) => {
    const select = selects[index];
    const book = books.get(select.value);
    for (const option of select.options) {
      option.disabled = option.value === selects[1 - index].value;
    }
    for (const field of card.querySelectorAll('[data-field]')) {
      const key = field.dataset.field;
      field.textContent = key === 'mean' ? book.mean.replace('.', ',') : book[key];
    }
    for (const link of card.querySelectorAll('[data-passage]')) {
      const locator = book[link.dataset.passage];
      link.textContent = locator;
      link.href = book.url + '#' + locator;
    }
    card.querySelector('[data-book-link]').href = book.url;
  });
}

update();
for (const select of selects) {
  select.disabled = false;
  select.addEventListener('change', update);
}
