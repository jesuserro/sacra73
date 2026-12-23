// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';
const { chromium } = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const browser = await chromium.launch();
const base = process.env.S73_TEST_URL;
try {
  for (const javaScriptEnabled of [false, true]) {
    const page = await browser.newPage({ javaScriptEnabled });
    await page.goto(base + '/read/torres/act/');
    assert.equal(await page.locator('html').getAttribute('data-s73-mode'), 'synthetic');
    assert.equal(await page.locator('.site-nav a[href="/deep/"]').count(), 1);
    await page.locator('.actions a[href="/deep/torres/#book-act"]').click();
    await page.waitForURL(base + '/deep/torres/#book-act');
    assert.equal(await page.locator(':target').getAttribute('id'), 'book-act');
    const john = page.locator('[data-deep-chapter="JHN.1"]');
    await john.locator('.deep-chapter > summary').click();
    assert.match(await john.locator('[data-native-kind="printed_chapter_argument"]').innerText(), /\[SINTÉTICO\]/);
    await page.goto(base + '/explore/');
    const first = page.locator('.comparison-card').first();
    const second = page.locator('.comparison-card').last();
    assert.equal(await first.locator('select option').count(), 73);
    if (javaScriptEnabled) {
      await first.locator('select').selectOption('ACT');
      assert.equal(await first.locator('[data-book-link]').getAttribute('href'), '/read/torres/act/');
      assert(await second.locator('option[value="ACT"]').isDisabled());
      await first.locator('[data-passage="minLocator"]').click();
      assert.match(await page.locator(':target').getAttribute('id'), /^ACT\./);
    } else {
      assert(await first.locator('select').isDisabled());
      assert.equal(await first.locator('[data-book-link]').getAttribute('href'), '/read/torres/sng/');
    }
    await page.goto(pathToFileURL(join(process.env.S73_FIXTURE_SITE, 'index.html')).href);
    const parent = page.locator('.deep-parts > li').first();
    assert.equal(await parent.locator(':scope > a .part-range').innerText(), 'Act 1:1–4');
    await parent.locator(':scope > details > summary').click();
    const child = parent.locator(':scope > details > ol > li');
    assert.equal(await child.locator(':scope > a .part-range').innerText(), 'Act 1:2–3');
    await child.locator(':scope > details > summary').click();
    const grandchild = child.locator(':scope > details > ol > li');
    assert.equal(await grandchild.locator(':scope > a .part-range').innerText(), 'Act 1:3');
    await grandchild.locator('a').click();
    assert.equal(await page.locator(':target').getAttribute('id'), 'c');
    await page.close();
  }
  console.log('Synthetic navigation, native headings, comparison and nested Acts citations passed');
} finally {
  await browser.close();
}
