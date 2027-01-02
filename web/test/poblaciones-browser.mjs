// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const imported = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const chromium = imported.chromium ?? imported.default?.chromium;
const base = process.env.S73_TEST_URL;
const browser = await chromium.launch();
const place = id => '/atlas/lugares/' + id + '/';
const expected = { belen: 1, jerico: 1, sicar: 2, cana: 3 };

try {
  for (const width of [375, 1440]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    const outside = [];
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin === base) return route.continue();
      outside.push(url.href);
      return route.abort();
    });
    const visit = async path => {
      const response = await page.goto(base + path, { waitUntil: 'load' });
      assert.equal(response?.status(), 200, path);
    };
    await visit('/atlas/lugares/');
    assert.equal(await page.locator('.atlas-map svg').count(), 1);
    assert.ok(await page.getByText('Belén, Jericó, Sicar y Caná').count()
      || await page.getByText('Las fichas de Judea, Samaría, Horeb, Belén, Jericó, Sicar y Caná').count());
    const markers = await page.locator('[data-marker]').evaluateAll(nodes => nodes.map(node => node.dataset.marker));
    assert.deepEqual([...markers].sort(), ['cafarnaum', 'hermon', 'jerusalen', 'mar-de-galilea', 'nazaret', 'rio-jordan']);
    for (const [id, count] of Object.entries(expected)) {
      await visit(place(id));
      assert.ok(await page.getByText('Localización sin determinar').count(), id);
      const hypotheses = page.locator('.atlas-hypotheses');
      assert.equal(await hypotheses.locator('[data-hypothesis="point"]').count(), count, id);
      assert.equal(await hypotheses.locator('svg circle.atlas-uncertain-point').count(), count, id);
      assert.equal(await hypotheses.getByRole('link', { name: 'CC BY 4.0' }).count(), 1, id);
      assert.match(await hypotheses.innerText(), /precisión en metros corresponde al punto moderno/);
      if (id === 'cana') assert.match(await hypotheses.innerText(), /No hay un punto definido de Caná/);
      if (id === 'jerico') assert.match(await hypotheses.innerText(), /Tell es Sultan/);
      if (id === 'belen') assert.match(await hypotheses.innerText(), /no fija el lugar exacto del nacimiento/);
      if (process.env.S73_SCREENSHOTS) {
        await page.screenshot({ path: process.env.S73_SCREENSHOTS + '/' + id + '-' + width + '.png', fullPage: true });
      }
    }
    await visit('/atlas/lugares/judea/');
    assert.equal(await page.locator('.atlas-hypotheses [data-hypothesis]').count(), 1);
    await visit('/atlas/lugares/horeb/');
    assert.equal(await page.locator('.atlas-hypotheses [data-hypothesis]').count(), 14);
    assert.deepEqual(errors, []);
    assert.deepEqual(outside, []);
    console.log('PASS', width, 'Belén, Jericó, Sicar, Caná');
    await page.close();
  }
} finally {
  await browser.close();
}
