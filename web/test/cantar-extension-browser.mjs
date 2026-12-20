// SPDX-License-Identifier: Apache-2.0
// Verify the completed Cantar inventory and its native structural links.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const { chromium } = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const browser = await chromium.launch({ headless: true });
const base = process.env.S73_TEST_URL;
const chapters = [
  [2, 'facsimile_visual', 'printed_internal_section', [[1, 7], [8, 15], [16, 17]]],
  [3, 'ocr_concordant', 'editorial', [[1, 5], [6, 11]]],
  [7, 'ocr_concordant', 'printed_section_heading', [[1, 13]]],
];
try {
  for (const [width, height] of [[1440, 900], [375, 812]]) {
    for (const javaScriptEnabled of [false, true]) {
      const page = await browser.newPage({ viewport: { width, height }, javaScriptEnabled });
      const noOverflow = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      for (const [chapter, tier, kind, ranges] of chapters) {
        await page.goto(base + '/deep/torres/');
        const book = page.locator('#book-sng');
        assert.match(await book.locator('summary').first().innerText(), /8 cap\. · 8 fichas/);
        assert.equal(await book.locator('[data-ficha="true"]').count(), 8);
        const row = book.locator(`[data-deep-chapter="SNG.${chapter}"]`);
        assert.equal(await row.getAttribute('data-tier'), tier);
        await row.locator('.deep-chapter > summary').press('Enter');
        await row.getByRole('link', {name: 'Ficha disponible'}).click();
        const canonical = new URL(page.url()).pathname;
        assert.match(canonical, new RegExp(`/indice-profundo/[^/]+/${chapter}/$`));
        await page.locator('.ficha-sources > summary').press('Space');
        assert(await page.locator('.ficha-sources [data-layer-kind="chapter_label"]').first().isVisible());
        await noOverflow();
        const parts = page.locator('.deep-parts li');
        assert.equal(await parts.count(), ranges.length);
        for (const [index, [start, end]] of ranges.entries()) {
          await page.goto(base + canonical);
          const part = parts.nth(index);
          assert.equal(await part.getAttribute('data-part-kind'), kind);
          assert.equal(await part.getAttribute('data-start'), `SNG.${chapter}.${start}`);
          assert.equal(await part.getAttribute('data-end'), `SNG.${chapter}.${end}`);
          await noOverflow();
          await part.locator('a').click();
          await page.waitForURL(base + `/read/torres/sng/#SNG.${chapter}.${start}`);
          assert.equal(await page.locator(':target').getAttribute('id'), `SNG.${chapter}.${start}`);
        }
      }
      await page.close();
      console.log(`Cantar 2, 3, 7: ${width}x${height}, JS=${javaScriptEnabled}, all part links and sources passed`);
    }
  }
} finally {
  await browser.close();
}
