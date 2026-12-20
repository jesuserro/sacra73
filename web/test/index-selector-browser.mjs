// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const { chromium } = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const browser = await chromium.launch();
const base = process.env.S73_TEST_URL;
try {
  for (const viewport of [{ width: 1440, height: 900 }, { width: 375, height: 812 }]) {
    for (const javaScriptEnabled of [false, true]) {
      const page = await browser.newPage({ viewport, javaScriptEnabled });
      const overflow = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      const selector = page.locator('.index-selector');
      const active = async href => assert.equal(await selector.locator('[aria-current="page"]').getAttribute('href'), href);
      await page.goto(base + '/deep/');
      await active('/deep/');
      await overflow();
      await page.goto(base + '/deep/#book-jhn');
      assert.equal(await page.locator(':target').getAttribute('id'), 'book-jhn');
      await page.goto(base + '/deep/');
      for (const code of ['gen', 'jhn']) {
        const book = page.locator('#book-' + code);
        assert(await book.locator(':scope > summary .index-range').isVisible());
        await book.locator(':scope > summary').press('Enter');
        let node = book.locator(':scope > ul > li').first();
        while (await node.locator(':scope > details').count()) {
          await node.locator(':scope > details > summary').press('Space');
          node = node.locator(':scope > details > ul > li').first();
        }
        const leaf = node.locator(':scope > a.index-reading');
        const href = await leaf.getAttribute('href');
        await overflow();
        await leaf.click();
        await page.waitForURL(base + href);
        assert(await page.locator(':target').count());
        await page.goBack();
      }
      await selector.getByText('WEBC · English').click();
      await active('/deep/webc/');
      const psalms = page.locator('#book-psa');
      await psalms.locator(':scope > details > summary').press('Enter');
      await psalms.locator('details details > summary').first().press('Enter');
      const anchor = psalms.locator('[data-index-node^="PSA:d:"] > a').first();
      const href = await anchor.getAttribute('href');
      await overflow();
      await anchor.click();
      await page.waitForURL(base + href);
      assert(await page.locator(':target.structural').count());
      await page.goBack();
      await selector.getByText('Torres Amat · Español').click();
      await active('/deep/torres/');
      const cantar = page.locator('#book-sng');
      await cantar.locator('[data-deep-chapter="SNG.2"] summary').first().press('Enter');
      await cantar.locator('[data-deep-chapter="SNG.2"]').getByText('Ficha disponible').click();
      await page.locator('.ficha .back').click();
      await page.waitForURL(base + '/deep/torres/#book-sng');
      await active('/deep/torres/');
      await overflow();
      await selector.getByText('Sacra73 · Índice canónico').click();
      await active('/deep/');
      await page.close();
      console.log(`Three views: ${viewport.width}x${viewport.height}, JS=${javaScriptEnabled} passed`);
    }
  }
} finally {
  await browser.close();
}
