// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const { chromium } = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const base = process.env.S73_TEST_URL;
const [index, text] = await Promise.all(['index', 'text'].map(async kind =>
  (await fetch(`${base}/search/webc/${kind}.json`)).json()));
const john = index.findIndex(book => book.code === 'JHN');
const chapter = index[john].chapters.findIndex(ch => ch.label === '1');
const verse = index[john].chapters[chapter].verses.findIndex(([label]) => label === '14');
const phrase = text[john][chapter][verse].split(/\s+/).slice(0, 7).join(' ');
const browser = await chromium.launch();
try {
  for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
    const page = await browser.newPage({ viewport });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    async function home() {
      await page.goto(base + '/');
      await page.locator('#query:enabled').waitFor();
      assert.equal(await page.locator('#edition option').count(), 1);
      assert.equal(await page.locator('#book option').count(), 73);
      assert.equal(await page.locator('html').getAttribute('data-s73-mode'), 'public');
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    }
    async function search(value) {
      await page.locator('#query').fill(value);
      await page.getByRole('button', { name: 'Buscar' }).click();
    }
    await home();
    await search('Juan 3:16');
    await page.waitForURL(base + '/read/webc/jhn/#JHN.3.16');
    assert.equal(await page.locator('[id="JHN.3.16"]').count(), 1);
    assert.equal(await page.locator('article.reader').getAttribute('lang'), 'en');
    await home();
    await search(phrase);
    const result = page.locator('#search-results a').filter({ hasText: 'Juan 1:14' });
    await result.waitFor();
    assert.equal(await result.getAttribute('href'), '/read/webc/jhn/#JHN.1.14');
    await result.click();
    await page.waitForURL(base + '/read/webc/jhn/#JHN.1.14');
    await home();
    await page.locator('#book').selectOption('EST');
    await page.locator('#chapter').selectOption('1');
    await page.locator('#verse').selectOption({ label: '1' });
    await page.getByRole('button', { name: 'Ir al pasaje' }).click();
    await page.waitForURL(base + '/read/webc/est/#ESG.1.1');
    await page.getByRole('link', { name: 'Índice canónico' }).click();
    await page.waitForURL(base + '/deep/');
    assert.equal(await page.locator('[data-index-node]').count(), 3401);
    const root = page.locator('[data-index-node="s73.ref.gen"]');
    await root.locator(':scope > details > summary').click();
    const level2 = root.locator('[data-level="2"] > details > summary').first();
    await level2.click();
    const level3 = root.locator('[data-level="3"] > details > summary').first();
    await level3.click();
    const level4 = root.locator('[data-level="4"] .index-reading').first();
    await level4.waitFor();
    const href = await level4.getAttribute('href');
    await level4.click();
    await page.waitForURL(base + href);
    assert.equal(await page.evaluate(() => Boolean(document.getElementById(location.hash.slice(1)))), true);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    assert.deepEqual(errors, []);
    await page.close();
    console.log(`Public browser ${viewport.width}x${viewport.height}: reference, phrase, selectors, 4-level index and anchors passed.`);
  }
} finally {
  await browser.close();
}
