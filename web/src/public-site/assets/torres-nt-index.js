// SPDX-License-Identifier: Apache-2.0
(() => {
  function update() {
    let id;
    try {
      id = decodeURIComponent(location.hash.slice(1));
    } catch {
      id = '';
    }
    const target = id && document.getElementById(id);
    if (!target) return;
    const book = target.matches('details[data-nt-book]') ? target : target.closest('details[data-nt-book]');
    if (book) book.open = true;
    const chapter = target.closest('[data-nt-chapter]')?.querySelector('details');
    if (chapter) chapter.open = true;
    target.scrollIntoView();
  }

  update();
  window.addEventListener('hashchange', update);
})();
