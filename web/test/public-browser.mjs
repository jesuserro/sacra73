// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const { chromium } = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const base = process.env.S73_TEST_URL;
// Phrases are derived at run time from the served assets; no wording is stored here.
const assets = {};
for (const edition of ['torres', 'webc']) {
  const [index, text] = await Promise.all(['index', 'text'].map(async kind =>
    (await fetch(`${base}/search/${edition}/${kind}.json`)).json()));
  assets[edition] = { index, text };
}
function phrase(edition, code, chapterLabel, verseLabel) {
  const { index, text } = assets[edition];
  const book = index.findIndex(item => item.code === code);
  const chapter = index[book].chapters.findIndex(ch => ch.label === chapterLabel);
  const verse = index[book].chapters[chapter].verses.findIndex(([label]) => label === verseLabel);
  return text[book][chapter][verse].split(/\s+/).slice(0, 7).join(' ');
}
// Home-only direct links to immutable published release assets (no tracking in v0.8.1).
const releases = 'https://github.com/jesuserro/sacra73/releases/download/';
const downloads = {
  'torres-amat-es': 'v0.8.0/torres-amat-public.json.gz',
  'torres-amat-es-manifest': 'v0.8.0/torres-amat-public-manifest.json',
  'torres-amat-es-notice': 'v0.8.0/NOTICE.txt',
  'torres-amat-es-sha256sums': 'v0.8.0/SHA256SUMS',
  'webc-en': 'v0.3.0/webc.json.gz',
  'webc-en-manifest': 'v0.3.0/manifest.json',
  'webc-en-notice': 'v0.3.0/NOTICE.txt',
  'webc-en-sha256sums': 'v0.3.0/SHA256SUMS',
  'reference-outline-es': 'v0.6.19/reference-outline.json',
  'reference-outline-es-sha256sums': 'v0.6.19/v0.6.19-reference-SHA256SUMS',
};
const browser = await chromium.launch();
try {
  for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
    const page = await browser.newPage({ viewport });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const noOverflow = async () => assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    async function home(edition = 'torres') {
      await page.goto(base + '/');
      await page.locator('#query:enabled').waitFor();
      assert.deepEqual(await page.locator('#edition option').evaluateAll(options => options.map(o => o.value)), ['torres', 'webc']);
      assert.equal(await page.locator('#edition').inputValue(), 'torres');
      assert.equal(await page.locator('html').getAttribute('data-s73-mode'), 'public');
      if (edition !== 'torres') {
        await page.locator('#edition').selectOption(edition);
        await page.locator('#query:enabled').waitFor();
      }
      assert.equal(await page.locator('#book option').count(), 73);
      await noOverflow();
    }
    async function search(value) {
      await page.locator('#query').fill(value);
      await page.getByRole('button', { name: 'Buscar' }).click();
    }
    async function reference(edition, value, target) {
      await home(edition);
      await search(value);
      await page.waitForURL(base + target);
      const hash = new URL(page.url()).hash.slice(1);
      assert.equal(await page.evaluate(id => Boolean(document.getElementById(id)), hash), true, target);
      assert.equal(await page.locator('article.reader').getAttribute('lang'), edition === 'torres' ? 'es' : 'en');
    }
    async function phraseResult(edition, value, label, href) {
      await home(edition);
      await search(value);
      const result = page.locator('#search-results a').filter({ hasText: label });
      await result.first().waitFor();
      assert.equal(await result.first().getAttribute('href'), href);
      await result.first().click();
      await page.waitForURL(base + href);
    }

    // Downloads: below the search, visible, exact hrefs, and no request on page load.
    const external = [];
    page.on('request', request => { if (!request.url().startsWith(base)) external.push(request.url()); });
    await home();
    const section = page.getByRole('region', { name: 'Descargas' });
    await section.waitFor();
    const searchBox = await page.locator('#passage-form').boundingBox();
    const sectionBox = await section.boundingBox();
    assert.ok(sectionBox.y > searchBox.y + searchBox.height);
    const links = await page.locator('[data-s73-download]').evaluateAll(anchors =>
      anchors.map(a => [a.dataset.s73Download, a.href, a.checkVisibility()]));
    assert.deepEqual(links.map(([slug]) => slug).sort(), Object.keys(downloads).sort());
    for (const [slug, href, visible] of links) {
      assert.equal(href, releases + downloads[slug], slug);
      assert.equal(visible, true, slug);
    }
    for (const name of ['Torres Amat · Español', 'World English Bible Catholic · Inglés', 'Índice canónico Sacra73 · Español']) {
      assert.equal(await section.getByRole('link', { name, exact: true }).count(), 1, name);
    }
    assert.deepEqual(external, []);
    await page.goto(base + '/read/');
    assert.equal(await page.locator('[data-s73-download]').count(), 0);

    // Spanish default edition: references and phrases with Torres native numbering.
    await reference('torres', 'Juan 3:16', '/read/torres/jhn/#JHN.3.16');
    await phraseResult('torres', phrase('torres', 'JHN', '1', '14'), 'Juan 1:14', '/read/torres/jhn/#JHN.1.14');
    await reference('torres', 'Salmo 22', '/read/torres/psa/#chapter-22');
    await reference('torres', 'Salmo 22:1', '/read/torres/psa/#PSA.22.1');
    await reference('torres', 'Ester 10:4', '/read/torres/est/#ESG.10.4');
    await reference('torres', 'Daniel 13:1', '/read/torres/dan/#DAG.13.1');
    // English edition: WEBC native numbering is independent.
    await reference('webc', 'John 3:16', '/read/webc/jhn/#JHN.3.16');
    await phraseResult('webc', phrase('webc', 'JHN', '1', '14'), 'Juan 1:14', '/read/webc/jhn/#JHN.1.14');
    await reference('webc', 'Psalm 23:1', '/read/webc/psa/#PSA.23.1');
    await reference('webc', 'Daniel 3:1', '/read/webc/dan/#DAG.3.1');

    // Selector: switching edition keeps the book only, never the chapter or verse.
    await home();
    await page.locator('#book').selectOption('PSA');
    await page.locator('#chapter').selectOption('22');
    await page.locator('#verse').selectOption({ label: '1' });
    await page.getByRole('button', { name: 'Ir al pasaje' }).click();
    await page.waitForURL(base + '/read/torres/psa/#PSA.22.1');
    await home();
    await page.locator('#book').selectOption('PSA');
    await page.locator('#chapter').selectOption('22');
    await page.locator('#edition').selectOption('webc');
    await page.locator('#query:enabled').waitFor();
    assert.equal(await page.locator('#book').inputValue(), 'PSA');
    assert.equal(await page.locator('#chapter').inputValue(), '1');
    assert.equal(await page.locator('#verse').inputValue(), '');
    await page.locator('#book').selectOption('EST');
    await page.locator('#chapter').selectOption('1');
    await page.locator('#verse').selectOption({ label: '1' });
    await page.getByRole('button', { name: 'Ir al pasaje' }).click();
    await page.waitForURL(base + '/read/webc/est/#ESG.1.1');

    // Book-level switch between editions, with numbering notices.
    for (const [code, name] of [['psa', 'Salmos'], ['est', 'Ester'], ['dan', 'Daniel']]) {
      await page.goto(`${base}/read/torres/${code}/`);
      assert.equal(await page.locator('aside.notice').count(), 1);
      await page.getByRole('link', { name: `Abrir ${name} en World English Bible Catholic · inglés →` }).click();
      await page.waitForURL(`${base}/read/webc/${code}/`);
      assert.equal(await page.locator('article.reader').getAttribute('lang'), 'en');
      await page.getByRole('link', { name: `Abrir ${name} en Torres Amat · español →` }).click();
      await page.waitForURL(`${base}/read/torres/${code}/`);
      await noOverflow();
    }
    await page.goto(base + '/read/');
    assert.equal(await page.locator('.edition-links a').count(), 146);

    // Canonical index: unchanged WEBC reading links.
    await page.getByRole('link', { name: 'Índice canónico' }).click();
    await page.waitForURL(base + '/deep/');
    assert.equal(await page.locator('[data-index-node]').count(), 3401);
    assert.equal(await page.locator('.index-reading[href^="/read/torres/"]').count(), 0);
    const root = page.locator('[data-index-node="s73.ref.gen"]');
    await root.locator(':scope > details > summary').click();
    await root.locator('[data-level="2"] > details > summary').first().click();
    await root.locator('[data-level="3"] > details > summary').first().click();
    const level4 = root.locator('[data-level="4"] .index-reading').first();
    await level4.waitFor();
    const href = await level4.getAttribute('href');
    assert.ok(href.startsWith('/read/webc/'));
    await level4.click();
    await page.waitForURL(base + href);
    assert.equal(await page.evaluate(() => Boolean(document.getElementById(location.hash.slice(1)))), true);
    await noOverflow();
    assert.deepEqual(errors, []);
    await page.close();
    console.log(`Public browser ${viewport.width}x${viewport.height}: download links, Spanish default, Spanish/English references and phrases, Psalms, Esther, Daniel, book switch, selectors, 4-level WEBC index and anchors passed.`);
  }
} finally {
  await browser.close();
}
