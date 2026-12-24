// SPDX-License-Identifier: Apache-2.0
// Run with an existing Playwright installation, outside the locked web dependencies.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const { chromium } = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const base = process.env.S73_TEST_URL || 'http://127.0.0.1:8767';
// Phrase queries are derived at run time from the served private assets, so no
// edition wording is stored in Git. One keeps case variation, one drops accents.
const json = async path => (await fetch(base + path)).json();
const [torresIndex, torresText] = await Promise.all([json('/search/torres/index.json'), json('/search/torres/text.json')]);
const john = torresIndex.findIndex(book => book.code === 'JHN');
const john114 = torresText[john][0][torresIndex[john].chapters[0].verses.findIndex(([label]) => label === '14')];
const words = john114.split(/\s+/).filter(Boolean);
const casePhrase = words.slice(0, 7).map((word, i) => i === 4 ? word.toUpperCase() : word).join(' ');
const plainPhrase = words.slice(-6, -1).join(' ').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const browser = await chromium.launch({ headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const errors = [];
  const textRequests = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => {
    assert.equal(new URL(request.url()).origin, base);
    if (request.url().endsWith('/text.json')) textRequests.push(request.url());
  });
  const ready = () => page.waitForFunction(() => !document.querySelector('#query').disabled);
  const home = async () => { await page.goto(base); await ready(); };
  const search = async text => {
    await page.getByLabel('Versículo o frase').fill(text);
    await page.getByRole('button', { name: 'Buscar', exact: true }).click();
  };
  const reference = async (text, destination) => {
    await search(text);
    await page.waitForURL(base + destination);
    assert(await page.locator(':target').count());
    await home();
  };
  const switchEdition = async key => {
    await page.getByLabel('Edición').selectOption(key);
    await ready();
  };
  await home();
  assert.equal(await page.locator('.site-nav').count(), 1);
  assert.equal(await page.locator('.site-nav a').count(), 3);
  assert.equal(await page.locator('.site-nav [aria-current=page]').count(), 1);
  await reference('Juan 3:16', '/read/torres/jhn/#JHN.3.16');
  await reference('Jn 3:16-18', '/read/torres/jhn/#JHN.3.16');
  await reference('John 3:16', '/read/torres/jhn/#JHN.3.16');
  await reference('Salmo 22', '/read/torres/psa/#chapter-22');
  await reference('Sal 22', '/read/torres/psa/#chapter-22');
  await reference('ESG 16:1', '/read/torres/est/#ESG.16.1');
  assert.equal(textRequests.length, 0);
  await search(casePhrase);
  await page.getByRole('link', { name: 'Juan 1:14' }).waitFor();
  assert.equal(await page.getByRole('link', { name: 'Juan 1:14' }).getAttribute('href'), '/read/torres/jhn/#JHN.1.14');
  assert.equal(textRequests.length, 1);
  await search(plainPhrase);
  await page.getByRole('link', { name: 'Juan 1:14' }).waitFor();
  await switchEdition('webc');
  assert.equal(await page.locator('#search-results li').count(), 0);
  await search('Ps 23');
  await page.waitForURL(base + '/read/webc/psa/#chapter-23');
  await home();
  await switchEdition('webc');
  await reference('Sal 22', '/read/webc/psa/#chapter-22');
  await page.getByLabel('Libro', { exact: true }).selectOption('PSA');
  await page.getByLabel('Capítulo').selectOption('22');
  await page.getByLabel('Versículo', { exact: true }).selectOption({ label: '1' });
  assert.equal(await page.locator('#book option:checked').textContent(), 'Salmos');
  await switchEdition('webc');
  assert.equal(await page.locator('#book option:checked').textContent(), 'Psalms');
  assert.equal(await page.locator('#chapter').inputValue(), '22');
  assert.equal(await page.locator('#verse option:checked').textContent(), '1');
  await page.getByRole('button', { name: 'Ir al pasaje' }).click();
  await page.waitForURL(base + '/read/webc/psa/#PSA.22.1');
  assert.equal(await page.locator('.site-nav [aria-current=location]').textContent(), 'Leer');
  await home();
  await page.getByLabel('Libro', { exact: true }).selectOption('EST');
  await page.getByLabel('Capítulo').selectOption('16');
  await page.getByRole('button', { name: 'Ir al pasaje' }).click();
  await page.waitForURL(base + '/read/torres/est/#chapter-16');
  await home();
  await search('');
  await page.getByRole('status').filter({ hasText: 'Escribe un versículo' }).waitFor();
  await search('zzzznohaycoincidenciaszzzz');
  await page.getByRole('status').filter({ hasText: 'No se encontraron coincidencias' }).waitFor();
  await search('Juan 999:16');
  await page.getByRole('status').filter({ hasText: 'Ese pasaje no existe' }).waitFor();

  // An in-flight text response from the previous edition must never render.
  await home();
  let release;
  const delayed = new Promise(resolve => { release = resolve; });
  await page.route('**/search/torres/text.json', async route => { await delayed; await route.continue(); });
  await search('Verbo');
  await switchEdition('webc');
  release();
  await page.waitForResponse(response => response.url().endsWith('/torres/text.json'));
  assert.equal(await page.locator('#search-results li').count(), 0);
  await page.route('**/search/webc/text.json', route => route.abort());
  await search('Word became flesh');
  await page.getByRole('status').filter({ hasText: 'No se pudo cargar el texto' }).waitFor();
  await page.unroute('**/search/webc/text.json');
  await search('Word became flesh');
  await page.getByRole('link', { name: 'John 1:14' }).waitFor();

  await page.setViewportSize({ width: 375, height: 812 });
  await home();
  assert.equal(await page.locator('.site-nav').count(), 1);
  assert.equal(await page.locator('.site-nav a').count(), 3);
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.getByLabel('Versículo o frase').fill('Jn 3:16');
  await page.getByLabel('Versículo o frase').press('Enter');
  await page.waitForURL(base + '/read/torres/jhn/#JHN.3.16');
  const noScript = await browser.newPage({ javaScriptEnabled: false });
  await noScript.goto(base);
  await noScript.getByRole('link', { name: 'leer por libro y edición' }).click();
  await noScript.waitForURL(base + '/deep/');
  await noScript.goto(base + '/read/');
  await noScript.waitForURL(base + '/deep/');
  assert.deepEqual(errors, []);
  console.log('Browser checks passed: native references, ranges, selectors, lazy phrase search, edition race, errors, mobile, keyboard, and no-script fallback.');
} finally {
  await browser.close();
}
