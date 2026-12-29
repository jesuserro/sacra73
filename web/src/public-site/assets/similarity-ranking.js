// SPDX-License-Identifier: Apache-2.0
// Shared by both similarity pages. It only reorders scores already in the page.
(() => {
  const limit = 10;
  // Unrounded score, descending. Ties keep the canonical order of `codes`.
  const nearest = (codes, a, score) => codes
    .map((code, order) => ({ code, order, score: score(code) }))
    .filter(row => row.code !== a)
    .sort((x, y) => y.score - x.score || x.order - y.order)
    .slice(0, limit);

  function create({ section, detail, back, pick }) {
    const list = section.querySelector('ol');
    const heading = detail.querySelector('h3');
    let shown;
    list.addEventListener('click', event => {
      const button = event.target.closest('button[data-neighbor]');
      if (!button) return;
      pick(button.dataset.neighbor);
      // Bring the explanation into view when the list has pushed it away. Side by
      // side, focus stays on the row; stacked, it follows to the explanation.
      const stacked = !matchMedia('(min-width: 48rem)').matches;
      const { top } = heading.getBoundingClientRect();
      if (top >= 0 && top <= innerHeight * (stacked ? .6 : .9)) return;
      if (stacked) heading.focus({ preventScroll: true });
      heading.scrollIntoView({ block: 'start' });
    });
    back.addEventListener('click', () => {
      const button = list.querySelector('[aria-pressed="true"]') ?? list.querySelector('button');
      button.focus();
      button.scrollIntoView({ block: 'center' });
    });
    // Rows are rebuilt only when `key` changes, so the focused row survives a selection.
    return ({ key, title, codes, a, b, score, name, format }) => {
      if (key !== shown) {
        shown = key;
        section.querySelector('h3').textContent = title;
        list.replaceChildren(...nearest(codes, a, score).map(row => {
          const item = document.createElement('li');
          const button = item.appendChild(document.createElement('button'));
          button.type = 'button';
          button.dataset.neighbor = row.code;
          button.appendChild(document.createElement('span')).textContent = name(row.code);
          button.appendChild(document.createElement('span')).textContent = format(row.score, row.code);
          return item;
        }));
      }
      for (const button of list.querySelectorAll('button')) {
        button.setAttribute('aria-pressed', String(button.dataset.neighbor === b));
      }
      section.hidden = false;
    };
  }

  // `#par=GEN:EXO` carries a pair between the two views. It never leaves the browser.
  function takePair(codes) {
    const match = /^#par=([A-Z0-9]{3}):([A-Z0-9]{3})$/.exec(location.hash);
    if (!match || !codes.includes(match[1]) || !codes.includes(match[2])) return null;
    history.replaceState(history.state, '', location.pathname);
    return [match[1], match[2]];
  }

  globalThis.s73Similarity = { nearest, create, takePair };
})();
