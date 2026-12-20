// SPDX-License-Identifier: Apache-2.0
// Playwright is supplied by the operator. This test uses no project dependency.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';
const { chromium } = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const browser = await chromium.launch({ headless: true });
const base = process.env.S73_TEST_URL;
const examples = [
  ['SNG.1', 'sng', 'cantar-de-los-cantares', 3, '1'],
  ['SNG.6', 'sng', 'cantar-de-los-cantares', 1, '1'],
  ['SNG.8', 'sng', 'cantar-de-los-cantares', 3, '1'],
  ['PRO.14', 'pro', 'proverbios', 0],
  ['PSA.22', 'psa', 'salmos', 0],
  ['ESG.16', 'est', 'ester', 0],
];
try {
  for (const [width, height] of [[1440, 900], [375, 812]]) {
    for (const javaScriptEnabled of [false, true]) {
      const page = await browser.newPage({ viewport: { width, height }, javaScriptEnabled });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      const noOverflow = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      for (const [key, code, slug, count, first] of examples) {
        const label = key.split('.')[1];
        await page.goto(base + '/deep/torres/');
        const row = page.locator(`[data-deep-chapter="${key}"]`);
        const details = row.locator('.deep-chapter');
        await details.locator('summary').focus();
        await details.locator('summary').press('Enter');
        assert(await details.evaluate(el => el.open));
        assert.equal(await row.locator('.deep-parts > li').count(), count);
        assert.equal(await row.locator('summary a').count(), 0);
        const texts = await row.locator('.deep-parts a').allTextContents();
        await noOverflow();
        await row.getByRole('link', { name: 'Ficha disponible' }).click();
        const canonical = `/indice-profundo/${slug}/${label}/`;
        await page.waitForURL(base + canonical);
        assert.deepEqual(await page.locator('.deep-parts a').allTextContents(), texts);
        if (!count) assert(await page.getByText('Sin estructura interna documentada.').isVisible());
        await noOverflow();
        const sources = page.locator('.ficha-sources');
        await sources.locator('summary').press('Space');
        assert(await sources.evaluate(el => el.open));
        assert(await sources.locator('.ficha-layer').count() > 0);
        if (key === 'SNG.6') assert(await sources.getByText(/pendiente de revisión independiente Dot/).first().isVisible());
        if (process.env.S73_SCREENSHOTS && !javaScriptEnabled) {
          await page.screenshot({path: join(process.env.S73_SCREENSHOTS, `${key}-${width}.png`)});
        }
        if (count) {
          await page.locator('.deep-parts a').first().click();
          await page.waitForURL(base + `/read/torres/${code}/#${key}.${first}`);
          assert.equal(await page.locator(':target').getAttribute('id'), `${key}.${first}`);
        }
        await page.goto(base + `/deep/${code}/${label}/`);
        await page.waitForURL(base + canonical);
        await page.getByRole('link', { name: 'Leer capítulo nativo' }).click();
        await page.waitForURL(base + `/read/torres/${code}/#chapter-${label}`);
        assert.equal(await page.locator(':target').getAttribute('id'), `chapter-${label}`);
      }
      await page.goto(base + '/deep/torres/');
      const genesis = page.locator('#book-gen');
      await genesis.locator(':scope > summary').press('Enter');
      const plain = genesis.locator('[data-deep-chapter="GEN.1"]');
      const plainDetails = plain.locator('.deep-chapter');
      assert.equal(await plainDetails.getAttribute('open'), null);
      assert.match(await plainDetails.locator('summary').innerText(), /Cap. 1 · vv. 1–31/);
      await plainDetails.locator('summary').press('Enter');
      assert(await plainDetails.evaluate(el => el.open));
      assert(await plain.getByText(/Sin estructura interna documentada/).isVisible());
      await plain.getByRole('link').click();
      await page.waitForURL(base + '/read/torres/gen/#chapter-1');
      await page.goto(pathToFileURL(join(process.env.S73_FIXTURE_SITE, 'index.html')).href);
      const parent = page.locator('.deep-parts > li').first();
      const child = parent.locator(':scope > details > ol > li');
      assert.equal(await child.isVisible(), false);
      await parent.locator(':scope > details > summary').press('Enter');
      assert(await child.isVisible());
      const grandchild = child.locator(':scope > details > ol > li');
      assert.equal(await grandchild.isVisible(), false);
      await child.locator(':scope > details > summary').press('Space');
      assert(await grandchild.isVisible());
      await grandchild.getByRole('link').click();
      assert.equal(await page.locator(':target').getAttribute('id'), 'c');
      await noOverflow();
      assert.deepEqual(errors, []);
      await page.close();
      console.log(`Deep index: ${width}x${height}, JS=${javaScriptEnabled}, native navigation, sources, compatibility, recursive fixture passed`);
    }
  }
} finally {
  await browser.close();
}
