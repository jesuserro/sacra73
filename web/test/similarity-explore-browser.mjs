// SPDX-License-Identifier: Apache-2.0
// Called by public-browser.mjs with its page and loopback base URL.
import assert from 'node:assert/strict';

// Independent expectation, read from the matrix cells: unrounded score, then canonical order.
const sweep = ({ table, a, list }) => {
  const select = document.querySelector(a);
  const cells = [...document.querySelectorAll(table + ' td[data-score]')];
  const names = new Map([...document.querySelectorAll(table + ' th[data-book]')].map(th => [th.dataset.book, th.dataset.name]));
  const codes = [...names.keys()];
  const failures = [];
  for (const code of codes) {
    select.value = code;
    select.dispatchEvent(new Event('change'));
    const row = cells.filter(cell => cell.dataset.a === code && cell.dataset.b !== code)
      .map(cell => ({ b: cell.dataset.b, score: Number(cell.dataset.score) }))
      .sort((x, y) => y.score - x.score || codes.indexOf(x.b) - codes.indexOf(y.b)).slice(0, 10);
    const buttons = [...document.querySelectorAll(list + ' button')];
    const actual = buttons.map(button => [button.dataset.neighbor, button.firstChild.textContent, button.lastChild.textContent]);
    const expected = row.map(({ b, score }) =>
      [b, names.get(b), (table.startsWith('#text') ? 100 * score : score).toFixed(1).replace('.', ',')]);
    if (JSON.stringify(actual) !== JSON.stringify(expected)) failures.push({ code, actual, expected });
  }
  select.value = codes[0];
  select.dispatchEvent(new Event('change'));
  return { books: codes.length, failures };
};

export async function checkSimilarityExplore(page, base) {
  const viewport = page.viewportSize();
  const narrow = viewport.width < 768;
  const shot = name => process.env.S73_SCREENSHOTS &&
    page.screenshot({ path: `${process.env.S73_SCREENSHOTS}/${name}-${viewport.width}.png` });
  const noOverflow = async () => assert.equal(
    await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  const inViewport = async locator => {
    const box = await locator.boundingBox();
    return box.y >= -1 && box.y + box.height <= viewport.height + 1;
  };
  // Every ranking label stays readable, pressed or not (WCAG AA, 4.5:1).
  const readable = list => page.locator(list + ' button').evaluateAll(buttons => buttons.every(button => {
    const light = color => color.match(/\d+/g).slice(0, 3).map(Number)
      .map(v => v / 255 <= .04045 ? v / 255 / 12.92 : ((v / 255 + .055) / 1.055) ** 2.4)
      .reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
    const style = getComputedStyle(button);
    const [low, high] = [light(style.color), light(style.backgroundColor)].sort((a, b) => a - b);
    return (high + .05) / (low + .05) >= 4.5;
  }));
  const pressed = list => page.locator(list + ' button[aria-pressed="true"]').evaluateAll(
    buttons => buttons.map(button => button.dataset.neighbor));

  // Structural view, reached from the Atlas.
  await page.goto(base + '/atlas/');
  await page.getByRole('link', { name: 'Explorar similitud estructural entre libros' }).click();
  await page.waitForURL(base + '/atlas/similitud/');
  const list = '#similarity-neighbors';
  const rows = page.locator(list + ' button');
  await rows.first().waitFor();
  assert.equal(await page.getByRole('region', { name: 'Estructura más parecida a Génesis' }).count(), 1);
  assert.deepEqual(await page.evaluate(sweep, { table: '#similarity-matrix', a: '#similarity-A', list }), { books: 73, failures: [] });
  assert.equal(await rows.count(), 10);
  // Native buttons only: ten tab stops, none in the matrix.
  assert.equal(await page.locator('#similarity-matrix td[tabindex]').count(), 0);
  await rows.first().focus();
  await page.keyboard.press('Tab');
  assert.equal(await rows.nth(1).evaluate(node => node === document.activeElement), true);
  const third = await rows.nth(2).getAttribute('data-neighbor');
  await rows.nth(2).focus();
  await page.keyboard.press('Enter');
  assert.equal(await page.locator('#similarity-B').inputValue(), third);
  assert.deepEqual(await pressed(list), [third]);
  const cell = page.locator(`#similarity-matrix td[data-a="GEN"][data-b="${third}"]`);
  assert.equal(await cell.evaluate(node => node.classList.contains('similarity-selected')), true);
  assert.equal(await page.locator('.similarity-selected').count(), 1);
  assert.equal(await page.locator('#similarity-score').textContent(), await rows.nth(2).locator('span').last().textContent());
  assert.equal(await inViewport(page.locator('#similarity-names')), true);
  assert.equal(await readable(list), true);
  if (narrow) {
    await page.getByRole('button', { name: 'Volver al ranking' }).click();
  } else {
    assert.equal(await page.getByRole('button', { name: 'Volver al ranking' }).count(), 0);
  }
  assert.equal(await rows.nth(2).evaluate(node => node === document.activeElement), true);
  const slug = third.toLowerCase();
  assert.deepEqual(await page.locator('.similarity-links li').nth(1).locator('a').evaluateAll(
    links => links.map(link => link.getAttribute('href'))), [`/read/torres/${slug}/`, `/read/webc/${slug}/`, `/deep/#book-${slug}`]);
  await noOverflow();
  await page.locator('#similarity-detail').scrollIntoViewIfNeeded();
  await shot('explore-structural');

  // The pair travels to the textual view and back, without mixing scores.
  await page.getByRole('link', { name: 'Ver este par en similitud textual (otra medida)' }).click();
  await page.waitForURL(base + '/atlas/similitud-textual/');
  assert.deepEqual([await page.locator('#text-book-A').inputValue(), await page.locator('#text-book-B').inputValue()], ['GEN', third]);
  const textList = '#text-neighbors';
  const textRows = page.locator(textList + ' button');
  const status = page.locator('#text-explanation-status');
  const updated = () => status.filter({ hasText: 'actualizados' }).waitFor();
  await updated();

  for (const edition of ['torres', 'webc']) {
    await page.locator('#text-edition').selectOption(edition);
    assert.deepEqual([await page.locator('#text-book-A').inputValue(), await page.locator('#text-book-B').inputValue()], ['GEN', third]);
    assert.deepEqual(await page.evaluate(sweep, { table: '#text-matrix-' + edition, a: '#text-book-A', list: textList }), { books: 73, failures: [] });
    await page.locator('#text-book-B').selectOption(third);
    assert.equal(await textRows.count(), 10);
  }
  // Switching edition keeps both books and recomputes the ranking.
  const ranked = () => textRows.evaluateAll(buttons => buttons.map(button => button.textContent));
  await page.locator('#text-book-A').selectOption('MAT');
  const english = await ranked();
  await page.locator('#text-edition').selectOption('torres');
  assert.equal(await page.locator('#text-book-A').inputValue(), 'MAT');
  assert.notDeepEqual(await ranked(), english);

  const choice = await textRows.nth(1).getAttribute('data-neighbor');
  await textRows.nth(1).focus();
  await page.keyboard.press('Space');
  assert.equal(await page.locator('#text-book-B').inputValue(), choice);
  assert.deepEqual(await pressed(textList), [choice]);
  assert.equal(await page.locator(`#text-matrix-torres td[data-a="MAT"][data-b="${choice}"]`)
    .evaluate(node => node.classList.contains('similarity-selected')), true);
  await updated();
  assert.ok(await page.locator('#text-shared tr').count());
  assert.equal(await page.locator('#text-reader-B').getAttribute('href'), `/read/torres/${choice.toLowerCase()}/`);
  assert.equal(await inViewport(page.locator('#text-names')), true);
  assert.equal(await readable(textList), true);
  await noOverflow();
  await shot('explore-textual');

  // A late response for an abandoned edition must not replace the current explanation.
  await page.reload();
  await updated();
  await page.locator('#text-book-A').selectOption('MAT');
  await updated();
  const expected = await page.locator('#text-shared').textContent();
  let release, requested;
  const held = new Promise(resolve => { release = resolve; });
  const seen = new Promise(resolve => { requested = resolve; });
  await page.route('**/similitud-textual/webc.json', async route => {
    requested();
    await held;
    await route.continue();
  });
  await page.locator('#text-edition').selectOption('webc');
  await seen;
  await page.locator('#text-edition').selectOption('torres');
  await updated();
  const late = page.waitForResponse(response => response.url().endsWith('/webc.json'));
  release();
  await (await late).finished();
  await page.evaluate(() => new Promise(resolve => setTimeout(resolve, 250)));
  assert.equal(await page.locator('#text-shared').textContent(), expected);
  await page.unroute('**/similitud-textual/webc.json');

  await page.getByRole('link', { name: 'Ver este par en similitud estructural (otra medida)' }).click();
  await page.waitForURL(base + '/atlas/similitud/');
  assert.equal(await page.locator('#similarity-A').inputValue(), 'MAT');
  await page.locator(list + ' button').first().click();
  await page.locator('#similarity-index-A').click();
  await page.waitForURL(base + '/deep/#book-mat');

  // Without JavaScript the ranking stays hidden and both pages say so.
  const context = await page.context().browser().newContext({ viewport, javaScriptEnabled: false, serviceWorkers: 'block' });
  await context.route('**/*', route => route.request().url().startsWith(base + '/') ? route.continue() : route.abort());
  const plain = await context.newPage();
  for (const [path, list] of [['/atlas/similitud/', '#similarity-neighbors'], ['/atlas/similitud-textual/', '#text-neighbors']]) {
    await plain.goto(base + path);
    assert.equal(await plain.locator(list).isVisible(), false);
    const notice = plain.locator('#main noscript');
    assert.equal(await notice.isVisible(), true);
    assert.match(await notice.textContent(), /Sin JavaScript no hay ranking/);
  }
  await context.close();
  console.log(`Similarity explorer ${viewport.width}: 73 rankings in three views, selection, keyboard, links, pair hand-off, late response and no-JS passed.`);
}
