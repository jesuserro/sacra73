// SPDX-License-Identifier: Apache-2.0
// Use an existing Playwright installation and a private loopback static server.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';
const { chromium } = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const base = process.env.S73_TEST_URL;
const output = process.env.S73_SCREENSHOTS;
const browser = await chromium.launch({ headless: true });
const canonical = '/indice-profundo/juan/1/';
const ranges = ['Jn 1:1–18', 'Jn 1:19–34', 'Jn 1:35–51'];
const starts = [1, 19, 35];
try {
  for (const [width, height] of [[1440, 900], [375, 812]]) {
    const page = await browser.newPage({ viewport: { width, height }, javaScriptEnabled: false });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const noOverflow = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    const capture = async name => {
      await noOverflow();
      if (output) await page.screenshot({ path: join(output, `${name}-${width}.png`) });
    };
    await page.goto(base + '/deep/torres/');
    await capture('index');
    const row = page.locator('[data-deep-chapter="JHN.1"]');
    assert.equal(await page.locator('.deep-chapter').count(), 1334);
    assert.equal(await page.locator('#book-jhn [data-deep-chapter]').count(), 21);
    const summary = row.locator('summary');
    assert.equal(await row.locator('details').getAttribute('open'), null);
    await summary.focus();
    await summary.press('Enter');
    assert(await row.locator('details').evaluate(el => el.open));
    const indexParts = row.locator('.deep-parts a');
    assert.deepEqual(await indexParts.locator('.part-range').allTextContents(), ranges);
    const indexTexts = await indexParts.allTextContents();
    await row.scrollIntoViewIfNeeded();
    await capture('juan-index');
    for (const [i, start] of starts.entries()) {
      await indexParts.nth(i).click();
      await page.waitForURL(base + `/read/torres/jhn/#JHN.1.${start}`);
      assert.equal(await page.locator(':target').getAttribute('id'), `JHN.1.${start}`);
      await page.goBack();
      if (!(await row.locator('details').evaluate(el => el.open))) await summary.press('Enter');
    }
    await row.getByRole('link', { name: 'Leer capítulo completo' }).click();
    await page.waitForURL(base + '/read/torres/jhn/#chapter-1');
    await page.goBack();
    if (!(await row.locator('details').evaluate(el => el.open))) await summary.press('Enter');
    await row.getByRole('link', { name: 'Ficha disponible' }).click();
    await page.waitForURL(base + canonical);
    const fichaParts = page.locator('.deep-parts a');
    assert.deepEqual(await fichaParts.allTextContents(), indexTexts);
    await capture('juan-ficha');
    const sources = page.locator('.ficha-sources');
    assert.equal(await sources.getAttribute('open'), null);
    await sources.locator('summary').focus();
    await sources.locator('summary').press('Space');
    assert(await sources.evaluate(el => el.open));
    assert(await sources.locator('[data-layer-kind="printed_chapter_argument"]').isVisible());
    await capture('juan-fuentes');
    await sources.locator('summary').press('Enter');
    for (const [i, start] of starts.entries()) {
      await fichaParts.nth(i).click();
      await page.waitForURL(base + `/read/torres/jhn/#JHN.1.${start}`);
      assert.equal(await page.locator(':target').getAttribute('id'), `JHN.1.${start}`);
      await page.goBack();
    }
    await page.getByRole('link', { name: 'Leer capítulo nativo' }).click();
    await page.waitForURL(base + '/read/torres/jhn/#chapter-1');
    await page.goto(base + '/deep/jhn/1/');
    await page.waitForURL(base + canonical);
    await page.getByRole('link', { name: 'Índice profundo · Juan' }).click();
    await page.waitForURL(base + '/deep/torres/#book-jhn');
    await page.goto(base + '/');
    await capture('home');
    assert.deepEqual(errors, []);
    await page.close();
    console.log(`Juan 1: ${width}x${height}, keyboard, static compatibility, both structures, native anchors and full reading passed.`);
  }
} finally {
  await browser.close();
}
