// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';

const imported = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const chromium = imported.chromium ?? imported.default?.chromium;
const base = process.env.S73_TEST_URL;
const url = base + '/atlas/similitud-textual/';
const browser = await chromium.launch();
const format = new Intl.NumberFormat('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    const requested = [];
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*', route => {
      const target = route.request().url();
      if (!target.startsWith(base + '/')) return route.abort();
      if (target.startsWith(url) && target.endsWith('.json')) requested.push(target.slice(url.length));
      return route.continue();
    });
    const [torres, webc] = await Promise.all(['torres', 'webc'].map(async edition =>
      (await page.request.get(url + edition + '.json')).json()));
    const choose = id => page.locator('#text-' + id);
    const status = choose('explanation-status');
    const cell = (edition, a, b) => page.locator(`#text-matrix-${edition} [data-a="${a}"][data-b="${b}"]`);
    async function check(edition, [a, b], data) {
      const reversed = !(a + ':' + b in data.pairs);
      const [, remainder, shared, onlyA, onlyB] = data.pairs[reversed ? b + ':' + a : a + ':' + b];
      await page.waitForFunction(() => document.querySelector('#text-explanation-status').textContent ===
        'Aportes de las palabras actualizados.');
      await choose('shared').getByRole('rowheader', { name: shared[0][0], exact: true }).waitFor();
      const rows = await choose('shared').locator('tr').evaluateAll(rows =>
        rows.map(row => [...row.cells].map(cell => cell.textContent)));
      assert.deepEqual(rows, shared.map(([word, a, b, points]) =>
        [word, ...(reversed ? [b, a] : [a, b]).map(String), format.format(points)]));
      assert.equal(await choose('remainder').textContent(), format.format(Math.max(0, remainder)));
      for (const [i, list] of (reversed ? [onlyB, onlyA] : [onlyA, onlyB]).entries()) {
        assert.equal(await choose(i === 0 ? 'only-A' : 'only-B').textContent(),
          list.map(([term, n]) => `${term} (${n})`).join(', ') || 'Ninguna.');
      }
      assert.equal(await choose('score').textContent(), await cell(edition, a, b).textContent());
      for (const [i, book] of [a, b].entries()) {
        assert.equal(await choose(i === 0 ? 'reader-A' : 'reader-B').getAttribute('href'),
          `/read/${edition}/${book.toLowerCase()}/`);
      }
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    }

    await page.goto(url);
    await check('torres', ['GEN', 'EXO'], torres);
    assert.deepEqual(requested, ['torres.json']);
    const reversedCell = cell('torres', 'EXO', 'GEN');
    const scroll = () => reversedCell.evaluate(node => {
      const region = node.closest('.similarity-scroll');
      return [window.scrollY, region.scrollTop, region.scrollLeft];
    });
    await reversedCell.scrollIntoViewIfNeeded();
    const before = await scroll();
    await reversedCell.click();
    await check('torres', ['EXO', 'GEN'], torres);
    assert.deepEqual(await scroll(), before);
    await choose('book-B').selectOption('EXO');
    await check('torres', ['EXO', 'EXO'], torres);
    await choose('edition').selectOption('webc');
    await check('webc', ['EXO', 'EXO'], webc);
    assert.deepEqual(requested, ['torres.json', 'webc.json']);
    await choose('edition').selectOption('torres');
    await check('torres', ['EXO', 'EXO'], torres);
    assert.deepEqual(requested, ['torres.json', 'webc.json']);
    await choose('reader-B').click();
    await page.waitForURL(base + '/read/torres/exo/');
    await page.getByRole('heading', { level: 1, name: 'Éxodo' }).waitFor();

    let releaseTorres;
    const delayed = new Promise(resolve => { releaseTorres = resolve; });
    await page.route(url + 'torres.json', async route => {
      await delayed;
      await route.fulfill({ json: torres });
    });
    await page.goto(url);
    assert.equal(await status.textContent(), 'Cargando aportes de las palabras…');
    await choose('edition').selectOption('webc');
    await check('webc', ['GEN', 'EXO'], webc);
    const response = page.waitForResponse(url + 'torres.json');
    releaseTorres();
    assert.equal(await (await response).finished(), null);
    await check('webc', ['GEN', 'EXO'], webc);
    await choose('edition').selectOption('torres');
    await check('torres', ['GEN', 'EXO'], torres);

    await page.route(url + 'webc.json', route => route.fulfill({ json: { ...webc, pairs: {} } }));
    await page.goto(url);
    await choose('edition').selectOption('webc');
    await page.waitForFunction(() => document.querySelector('#text-explanation-status').textContent.includes('no está disponible'));
    assert(await choose('explanation').isHidden());
    await page.unroute(url + 'webc.json');
    await choose('edition').selectOption('torres');
    await check('torres', ['GEN', 'EXO'], torres);
    await choose('edition').selectOption('webc');
    await check('webc', ['GEN', 'EXO'], webc);
    assert.deepEqual(errors, []);
    await page.close();
    console.log(`Explanation ${width}px: lazy cache, reverse, diagonal, score, reader, scroll, overflow, malformed retry and slow edition switch passed.`);
  }
} finally {
  await browser.close();
}
