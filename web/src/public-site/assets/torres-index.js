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
    const book = target.matches('details[data-torres-book]') ? target : target.closest('details[data-torres-book]');
    if (book) book.open = true;
    for (let node = target.closest('details'); node; node = node.parentElement?.closest('details')) node.open = true;
    const chapter = target.closest('[data-torres-chapter]')?.querySelector('details');
    if (chapter) chapter.open = true;
    target.scrollIntoView();
  }

  update();
  window.addEventListener('hashchange', update);
})();
