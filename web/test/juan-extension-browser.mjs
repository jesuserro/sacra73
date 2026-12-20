// SPDX-License-Identifier: Apache-2.0
// Private batch checks at the two approved viewport sizes.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const { chromium } = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const browser = await chromium.launch({ headless: true });
const base = process.env.S73_TEST_URL;
try {
  for (const [width, height] of [[1440, 900], [375, 812]]) {
    for (const javaScriptEnabled of [false, true]) {
      const page = await browser.newPage({ viewport: { width, height }, javaScriptEnabled });
      const noOverflow = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      for (const [chapter, starts] of [[2, [1, 13]], [3, [1, 22]], [4, [1, 1, 27, 31, 39, 43]]]) {
        await page.goto(base + '/deep/torres/');
        const row = page.locator(`[data-deep-chapter="JHN.${chapter}"]`);
        assert.equal(await row.getAttribute('data-tier'), 'ocr_concordant');
        await row.locator('.deep-chapter > summary').press('Enter');
        await row.getByRole('link', {name: 'Ficha disponible'}).click();
        const canonical = `/indice-profundo/juan/${chapter}/`;
        await page.waitForURL(base + canonical);
        assert(await page.locator('.chapter-structure').getByText(/Los rangos no figuran en el argumento impreso/).isVisible());
        await page.locator('.ficha-sources > summary').press('Space');
        assert.equal(await page.locator('.ficha-layer').count(), 4);
        assert(await page.getByText(/Cotejo puntual de rúbrica/).isVisible());
        await noOverflow();
        const links = page.locator('.deep-parts a');
        assert.equal(await links.count(), starts.length);
        for (const [index, start] of starts.entries()) {
          await page.goto(base + canonical);
          if (chapter === 4) await page.getByText('Subdivisiones (4)', {exact: true}).click();
          await noOverflow();
          await links.nth(index).click();
          await page.waitForURL(base + `/read/torres/jhn/#JHN.${chapter}.${start}`);
          assert.equal(await page.locator(':target').getAttribute('id'), `JHN.${chapter}.${start}`);
        }
      }
      await page.close();
      console.log(`Juan 2–4: ${width}x${height}, JS=${javaScriptEnabled}, all part links and sources passed`);
    }
  }
} finally {
  await browser.close();
}
