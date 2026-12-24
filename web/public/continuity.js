// SPDX-License-Identifier: Apache-2.0
(() => {
  const back = document.querySelector('a.back');
  const book = back?.getAttribute('href');

  function update() {
    let id;
    try {
      id = decodeURIComponent(location.hash.slice(1));
    } catch {
      id = '';
    }
    const target = document.getElementById(id);
    if (back) {
      const node = target?.dataset.indexTarget;
      back.href = node ? '/deep/#' + node : book;
      return;
    }
    if (!target?.matches('.index-tree > li > details[id], .index-tree li[data-index-node]')) return;
    const section = target.matches('details') ? target : target.querySelector(':scope > details');
    if (section) section.open = true;
    for (let parent = target.parentElement.closest('details'); parent; parent = parent.parentElement.closest('details')) {
      parent.open = true;
    }
    target.scrollIntoView();
  }

  update();
  window.addEventListener('hashchange', update);
})();
