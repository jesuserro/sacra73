// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { checkContinuity } from './continuity.mjs';
import { checkSimilarityExplore } from './similarity-explore-browser.mjs';
import { pathToFileURL } from 'node:url';
const imported = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const chromium = imported.chromium ?? imported.default?.chromium;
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
// Home-only direct links to immutable published release assets.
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
const browser = await chromium.launch({
  args: ['--disable-background-networking'],
});
const intercept = page => page.route('**/*', route =>
  route.request().url().startsWith(base + '/') ? route.continue() : route.abort());
try {
  for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
    const page = await browser.newPage({ viewport, serviceWorkers: 'block' });
    await intercept(page);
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
    await page.goto(base + '/deep/');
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
    // /read/ is only a compatibility alias: it lands on the canonical index.
    await page.goto(base + '/read/');
    await page.waitForURL(base + '/deep/');
    await page.locator('[data-index-node]').first().waitFor();
    const navLinks = async () => page.getByRole('navigation', { name: 'Navegación principal' }).locator('a')
      .evaluateAll(anchors => anchors.map(a => [a.getAttribute('href'), a.textContent.trim()]));
    assert.deepEqual(await navLinks(), [['/', 'Sacra73'], ['/deep/', 'Índice canónico'], ['/atlas/', 'Atlas']]);

    // Canonical index: two whole-book edition links on each of the 73 roots only, unchanged WEBC reading links.
    await page.goto(base + '/atlas/');
    await page.getByRole('link', { name: 'Índice canónico' }).click();
    await page.waitForURL(base + '/deep/');
    assert.equal(await page.locator('[data-index-node]').count(), 3401);
    assert.deepEqual(await page.locator('.index-editions a').evaluateAll(anchors => anchors.map(a => a.getAttribute('href'))),
      assets.torres.index.flatMap(item => ['torres', 'webc'].map(edition => `/read/${edition}/${item.code.toLowerCase()}/`)));
    assert.equal(await page.locator('[data-level="1"] > details > .index-editions a').count(), 146);
    assert.equal(await page.locator('[data-level]:not([data-level="1"]) .index-editions').count(), 0);
    for (const [code, name, edition, label] of [['gen', 'Génesis', 'torres', 'Torres Amat (ES)'], ['jhn', 'Juan', 'webc', 'WEBC (EN)'], ['rev', 'Apocalipsis', 'torres', 'Torres Amat (ES)']]) {
      const book = page.locator(`#book-${code}`);
      await book.locator(':scope > summary').click();
      const link = book.getByRole('link', { name: `${name} completo · ${label}`, exact: true });
      assert.equal(await link.isVisible(), true, code);
      await noOverflow();
      await link.click();
      await page.waitForURL(`${base}/read/${edition}/${code}/`);
      assert.equal(await page.locator('article.reader').getAttribute('lang'), edition === 'torres' ? 'es' : 'en');
      assert.equal(await page.getByRole('navigation', { name: 'Navegación principal' })
        .getByRole('link', { name: 'Índice canónico' }).getAttribute('aria-current'), 'location');
      await page.locator('a.back').click();
      await page.waitForURL(`${base}/deep/#book-${code}`);
      await page.locator(`#book-${code} .index-editions`).waitFor();
    }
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

    await checkContinuity(page, base);
    await checkSimilarityExplore(page, base);

    // Structural atlas: one shared nav link, 73 compact cards in canonical order, no extra requests.
    await page.goto(base + '/deep/');
    const nav = page.getByRole('navigation', { name: 'Navegación principal' });
    assert.equal(await nav.getByRole('link', { name: 'Atlas', exact: true }).count(), 1);
    await nav.getByRole('link', { name: 'Atlas', exact: true }).click();
    await page.waitForURL(base + '/atlas/');
    assert.equal(await nav.getByRole('link', { name: 'Atlas', exact: true }).getAttribute('aria-current'), 'page');
    const cards = page.locator('[data-atlas-book]');
    assert.deepEqual(await cards.evaluateAll(items => items.map(item => item.dataset.atlasBook)),
      assets.webc.index.map(item => item.code));
    assert.equal(await page.locator('[data-atlas-book] data[data-metric]').count(), 73 * 12);
    assert.deepEqual(await page.locator('data[data-total]').evaluateAll(items => items.map(item => [item.dataset.total, item.value])),
      [['books', '73'], ['ot', '46'], ['nt', '27'], ['positions', '35547'], ['numbered', '35408'], ['structural', '139'], ['leaves', '2768']]);
    await noOverflow();
    const columns = await page.locator('.atlas-grid').evaluateAll(grids =>
      grids.map(grid => getComputedStyle(grid).gridTemplateColumns.split(' ').length));
    assert.deepEqual(columns, viewport.width > 1000 ? [3, 3] : [1, 1]);
    assert.equal(await cards.evaluateAll(items => items.filter(item =>
      item.scrollWidth > item.clientWidth + 1 || item.getBoundingClientRect().right > innerWidth).length), 0);
    // Every box plot stays inside its track: whisker, box and median.
    assert.equal(await page.locator('.atlas-box .track').evaluateAll(tracks => tracks.filter(track => {
      const outer = track.getBoundingClientRect();
      return [...track.children].some(mark => {
        const box = mark.getBoundingClientRect();
        return box.left < outer.left - 1 || box.right > outer.right + 1;
      });
    }).length), 0);
    // Closed "Ir a un libro" jump list with 73 canonical anchors.
    const jump = page.locator('details.atlas-jump');
    assert.equal(await jump.evaluate(details => details.open), false);
    assert.deepEqual(await jump.locator('a').evaluateAll(links => links.map(link => link.getAttribute('href'))),
      assets.webc.index.map(item => '#' + item.code.toLowerCase()));
    await jump.locator('summary').click();
    await jump.getByRole('link', { name: 'Apocalipsis', exact: true }).click();
    await page.waitForURL(base + '/atlas/#rev');
    const target = await page.locator('#rev').boundingBox();
    assert.ok(target.y >= 0 && target.y < viewport.height);
    if (process.env.S73_SCREENSHOTS) {
      await page.screenshot({ path: `${process.env.S73_SCREENSHOTS}/atlas-${viewport.width}-rev.png` });
      await page.goto(base + '/atlas/');
      await page.screenshot({ path: `${process.env.S73_SCREENSHOTS}/atlas-${viewport.width}.png` });
    }
    await page.goto(base + '/atlas/#jhn');
    await page.locator('#jhn').getByRole('link', { name: 'Leer Juan en WEBC · inglés' }).click();
    await page.waitForURL(base + '/read/webc/jhn/');
    await page.goto(base + '/atlas/#jhn');
    await page.locator('#jhn').getByRole('link', { name: 'Leer Juan en Torres Amat · español (libro completo)' }).click();
    await page.waitForURL(base + '/read/torres/jhn/');
    await page.goto(base + '/atlas/');
    await page.getByRole('link', {name: 'Explorar similitud estructural entre libros'}).click();
    await page.waitForURL(base + '/atlas/similitud/');
    assert.equal(await page.locator('#similarity-matrix td').count(), 5329);
    assert.equal(await page.locator('#similarity-matrix td[tabindex]').count(), 0);
    await page.locator('#similarity-A').selectOption('MAT');
    await page.locator('#similarity-B').selectOption('MRK');
    assert.equal(await page.locator('#similarity-score').textContent(), '72,8');
    assert.equal(await page.locator('[data-detail]').count(), 4);
    await page.locator('#similarity-matrix td[data-a="GEN"][data-b="EXO"]').click();
    assert.equal(await page.locator('#similarity-A').inputValue(), 'GEN');
    assert.equal(await page.locator('#similarity-B').inputValue(), 'EXO');
    assert.equal(await page.locator('#similarity-score').textContent(), '82,9');
    await noOverflow();
    assert(await page.locator('.similarity-scroll').evaluate(el => el.scrollWidth > el.clientWidth));
    if (process.env.S73_SCREENSHOTS) await page.screenshot({path: `${process.env.S73_SCREENSHOTS}/similarity-${viewport.width}.png`});
    await page.getByRole('link', {name: '← Atlas estructural'}).click();
    await page.waitForURL(base + '/atlas/');
    await page.getByRole('link', {name: 'Explorar conexiones bíblicas'}).click();
    await page.waitForURL(base + '/atlas/conexiones/');
    assert.equal(await page.locator('[data-connection]').count(), 113);
    assert.equal(await page.locator('[data-resolution=unresolved]').count(), 16);
    assert.equal(await page.locator('[data-resolution=unresolved] [data-endpoint^=target]').count(), 0);
    await noOverflow();
    if (process.env.S73_SCREENSHOTS) await page.screenshot({path: `${process.env.S73_SCREENSHOTS}/connections-${viewport.width}.png`});
    const books = page.getByRole('navigation', {name: 'Ir a un libro'});
    await books.getByRole('link', {name: 'Hechos de los Apóstoles'}).click();
    await page.waitForURL(base + '/atlas/conexiones/#connections-ACT');
    const acts = page.locator('#connections-ACT');
    await acts.getByRole('heading', {name: 'Hechos de los Apóstoles · Piloto'}).waitFor();
    assert.equal(await acts.locator('[data-connection]').count(), 11);
    await acts.locator('[data-resolution=unresolved] summary').click();
    assert(await acts.locator('[data-resolution=unresolved] [data-evidence=uncertainty]').isVisible());
    await acts.locator('summary').first().click();
    await acts.locator('[data-evidence=correspondence]').first().waitFor();
    await noOverflow();
    if (process.env.S73_SCREENSHOTS) await page.screenshot({path: `${process.env.S73_SCREENSHOTS}/acts-${viewport.width}.png`});
    for (const [side, target] of Object.entries({
      'source-start': 'act/#ACT.2.16', 'source-end': 'act/#ACT.2.21',
      'target-start': 'jol/#JOL.2.28', 'target-end': 'jol/#JOL.2.32',
    })) {
      await acts.locator(`[data-endpoint="${side}"]`).first().click();
      await page.waitForURL(base + '/read/webc/' + target);
      await page.locator(`[id="${target.split('#')[1]}"]`).waitFor();
      await page.goBack();
      await page.waitForURL(base + '/atlas/conexiones/#connections-ACT');
      await acts.locator('[data-connection]').last().waitFor();
    }
    await books.getByRole('link', {name: 'Juan'}).click();
    await page.waitForURL(base + '/atlas/conexiones/#connections-JHN');
    const unresolved = page.locator('#connections-JHN [data-resolution=unresolved]').first();
    await unresolved.locator('summary').click();
    assert(await unresolved.locator('[data-evidence=uncertainty]').isVisible());
    const endpoint = page.locator('#connections-JHN [data-endpoint=source-start]').first();
    const connectionHref = await endpoint.getAttribute('href');
    await endpoint.click();
    await page.waitForURL(base + connectionHref);
    assert(await page.locator('[id="' + connectionHref.split('#')[1] + '"]').count());
    await page.goto(base + '/atlas/');
    await page.getByRole('link', {name: 'Explorar huellas léxicas por edición'}).click();
    await page.waitForURL(base + '/atlas/huellas-lexicas/');
    assert.equal(await page.locator('#lexical-torres article').count(), 73);
    assert.equal(await page.locator('#lexical-webc article').count(), 73);
    assert(await page.locator('#lexical-torres article').first().isVisible());
    assert(!(await page.locator('#lexical-webc article').first().isVisible()));
    await noOverflow();
    await page.getByRole('navigation', {name: 'Ediciones léxicas'}).getByRole('link', {name: 'WEBC'}).click();
    await page.locator('#lexical-webc summary').click();
    assert(await page.locator('#lexical-webc article').first().isVisible());
    assert(!(await page.locator('#lexical-torres article').first().isVisible()));
    await noOverflow();
    await page.locator('#lexical-webc article a').first().click();
    await page.waitForURL(base + '/read/webc/gen/');
    console.log(`Lexical desktop/mobile ${viewport.width}: TA default, edition switch, 146 cards, WEBC reader, no overflow passed.`);
    await page.goto(base + '/atlas/');
    await page.getByRole('link', {name: 'Explorar similitud textual entre libros'}).click();
    await page.waitForURL(base + '/atlas/similitud-textual/');
    const textEdition = page.getByRole('combobox', {name: 'Edición', exact: true});
    const textA = page.getByRole('combobox', {name: 'Libro A', exact: true});
    const textB = page.getByRole('combobox', {name: 'Libro B', exact: true});
    const table = edition => page.locator('#text-matrix-' + edition);
    const cell = (edition, a, b) => table(edition).locator(`td[data-a="${a}"][data-b="${b}"]`);
    const matchScore = async expected => {
      assert.equal(await page.locator('#text-score').textContent(), await expected.textContent());
      assert.equal(await expected.evaluate(node => node.classList.contains('similarity-selected')), true);
    };
    assert.equal(await textEdition.inputValue(), 'torres');
    assert(await table('torres').isVisible());
    assert(!(await table('webc').isVisible()));
    assert.equal(await table('torres').locator('td').count(), 5329);
    assert.equal(await textA.locator('option').count(), 73);
    assert.equal(await textB.locator('option').count(), 73);
    await page.locator('#text-shared th[scope=row]').first().waitFor();
    await matchScore(cell('torres', 'GEN', 'EXO'));
    await textB.press('Home');
    assert.equal(await textB.inputValue(), 'GEN');
    await matchScore(cell('torres', 'GEN', 'GEN'));
    await textA.selectOption('EST');
    assert.equal(await page.locator('#text-reader-A').getAttribute('href'), '/read/torres/est/');
    await noOverflow();

    await textEdition.selectOption('webc');
    assert(await table('webc').isVisible());
    assert(!(await table('torres').isVisible()));
    assert.equal(await table('webc').locator('td').count(), 5329);
    assert.equal(await textA.inputValue(), 'EST');
    await matchScore(cell('webc', 'EST', 'GEN'));
    await page.locator('#text-shared th[scope=row]').first().waitFor();
    const textTarget = cell('webc', 'EXO', 'LEV');
    await textTarget.scrollIntoViewIfNeeded();
    const scrollPosition = () => textTarget.evaluate(node => {
      const region = node.closest('.similarity-scroll');
      assertScrollable(region);
      return [window.scrollY, region.scrollTop, region.scrollLeft];
      function assertScrollable(element) {
        if (element.scrollWidth <= element.clientWidth) throw new Error('Matrix must scroll horizontally');
      }
    });
    const beforeClick = await scrollPosition();
    await textTarget.click();
    assert.deepEqual(await scrollPosition(), beforeClick);
    assert.deepEqual([await textA.inputValue(), await textB.inputValue()], ['EXO', 'LEV']);
    await matchScore(textTarget);
    assert.equal(await page.locator('#text-reader-A').getAttribute('href'), '/read/webc/exo/');
    assert.equal(await page.locator('#text-reader-B').getAttribute('href'), '/read/webc/lev/');
    await noOverflow();
    await textEdition.selectOption('torres');
    await matchScore(cell('torres', 'EXO', 'LEV'));
    await page.locator('#text-reader-B').click();
    await page.waitForURL(base + '/read/torres/lev/');
    console.log(`Textual desktop/mobile ${viewport.width}: editions, keyboard, selectors, matrix click, scores, native links, scroll position and overflow passed.`);

    // Public Torres Amat native index: selector from the canonical tree, 73 books, printed parts and same-edition links.
    await page.goto(base + '/deep/');
    assert.equal(await page.locator('[data-index-node]').count(), 3401);
    const indexNav = page.getByRole('navigation', { name: 'Vistas de índices' });
    assert.deepEqual(await indexNav.locator('a').evaluateAll(anchors => anchors.map(a => [a.getAttribute('href'), a.textContent.trim()])),
      [['/deep/', 'Sacra73 · Índice canónico'], ['/deep/torres/', 'Torres Amat']]);
    await indexNav.getByRole('link', { name: 'Torres Amat', exact: true }).click();
    await page.waitForURL(base + '/deep/torres/');
    await page.getByRole('heading', { name: 'Índice nativo de Torres Amat' }).waitFor();
    assert.equal(await page.locator('[data-torres-book]').count(), 73);
    assert.equal(await page.locator('[data-torres-chapter]').count(), 1334);
    assert.equal(await page.locator('[data-null-heading]').count(), 4);
    assert.equal(await page.locator('[data-null-argument]').count(), 3);
    assert.equal(await page.locator('[data-part]').count(), 53);
    assert.equal(await page.locator('[data-general-paratext]').count(), 2);
    assert.match(await page.locator('body').innerText(), /1334\/1334/);
    assert.match(await page.locator('body').innerText(), /no es una licencia ni una garantía/);
    assert.equal(await page.locator('#book-col').evaluate(node => node.open), false);
    for (const identifier of ['AI156', 'AI157', 'AI158', 'AI159']) {
      assert.equal(await page.locator(`[data-torres-attribution] a[href="https://archive.org/details/${identifier}"]`).count(), 1);
    }
    assert.equal(await page.getByRole('link', { name: 'Public Domain Mark 1.0' }).getAttribute('href'), 'https://creativecommons.org/publicdomain/mark/1.0/');
    const shots = process.env.S73_SCREENSHOTS;
    if (shots) await page.screenshot({ path: `${shots}/torres-index-collapsed-${viewport.width}.png`, fullPage: true });
    await page.locator('#book-sng > summary').focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.locator('#book-sng').evaluate(node => node.open), true);
    const sng2 = page.locator('[data-torres-chapter="SNG.2"]');
    await sng2.locator('summary').click();
    assert.match(await sng2.innerText(), /Sin argumento general impreso/);
    assert.equal(await sng2.locator('[data-part="section"]').count(), 3);
    await noOverflow();
    if (shots) await page.screenshot({ path: `${shots}/torres-index-chapter-open-${viewport.width}.png`, fullPage: false });
    await sng2.getByRole('link', { name: 'Desde SNG.2.8' }).click();
    await page.waitForURL(base + '/read/torres/sng/#SNG.2.8');
    assert.equal(await page.evaluate(() => Boolean(document.getElementById('SNG.2.8'))), true);
    await page.getByRole('link', { name: 'Índice nativo →' }).click();
    await page.waitForURL(base + '/deep/torres/#book-sng');
    await page.locator('#book-sng').waitFor();
    assert.equal(await page.locator('#book-sng').evaluate(node => node.open), true);
    // Preserved and special cases: Psalms, Greek Esther and Daniel, Ecclesiasticus 29 and Colossians 4.
    for (const [book, locator, expected] of [['psa', 'PSA.9', /SALMO IX/], ['est', 'ESG.16', /CAPITULO XVI/],
      ['dan', 'DAG.3', /Theodocion/], ['sir', 'SIR.29', /Capítulo 29/], ['col', 'COL.4', /CAPITULO VI/]]) {
      await page.locator(`#book-${book} > summary`).click();
      const chapter = page.locator(`[data-torres-chapter="${locator}"]`);
      await chapter.locator('summary').click();
      assert.match(await chapter.innerText(), expected);
      await noOverflow();
    }
    assert.equal(await page.locator('[data-omissions]').count(), 0);
    for (const [book, title, opening, closing] of [
      ['sng', /EL CANTAR DE CANTARES DE SALOMON/, /El Cantar de Cantares, llamado así/, /las obras de la carne\./],
      ['jhn', /SEGUN SAN JUAN/, /SAN JUAN era natural de Bethsaida/, /asegura San Gerónimo\./],
      ['act', /LOS HECHOS DE LOS APÓSTOLES/, /EL título de este libro/, /desechado todos los demás\./],
      ['rom', /A LOS ROMANOS/, /AUNQUE esta carta/, /la tradujo al latin\./]]) {
      if (!await page.locator(`#book-${book}`).evaluate(node => node.open)) await page.locator(`#book-${book} > summary`).click();
      assert.match(await page.locator(`[data-printed-title="${book.toUpperCase()}"]`).innerText(), title);
      const item = page.locator(`#book-${book} [data-paratext="advertencia"]`);
      await item.locator('summary').click();
      assert.match(await item.innerText(), opening);
      assert.match(await item.innerText(), closing);
      await noOverflow();
      if (shots) await item.screenshot({ path: `${shots}/torres-advertencia-${book}-${viewport.width}.png` });
    }
    const general = page.locator('[data-general-paratext="general_prophets"]');
    await general.locator('summary').click();
    assert.match(await general.innerText(), /LA PALABRA DE LOS PROFETAS/);
    await page.locator('#book-gen > summary').click();
    await page.locator('#book-gen [data-paratext="advertencia"] > summary').click();
    assert.match(await page.locator('#book-gen [data-paratext="advertencia"]').innerText(), /Πεντάτευχος/);
    await noOverflow();
    await page.locator('[data-torres-chapter="COL.4"]').getByRole('link', { name: 'Inicio COL.4.1' }).click();
    await page.waitForURL(base + '/read/torres/col/#COL.4.1');
    assert.equal(await page.evaluate(() => Boolean(document.getElementById('COL.4.1'))), true);
    console.log(`Torres Amat index desktop/mobile ${viewport.width}: selector, 73 books, 1334 chapters, printed parts, paratexts, special cases and same-edition links passed.`);
    assert.deepEqual(external, []);
    assert.deepEqual(errors, []);
    await page.close();
    // Without JavaScript: the no-script home link, the /read/ alias and the whole-book links still work.
    const noScript = await browser.newPage({ viewport, javaScriptEnabled: false, serviceWorkers: 'block' });
    await intercept(noScript);
    await noScript.goto(base + '/');
    await noScript.getByRole('link', { name: 'leer por libro y edición' }).click();
    await noScript.waitForURL(base + '/deep/');
    await noScript.goto(base + '/read/');
    await noScript.waitForURL(base + '/deep/');
    await noScript.locator('#book-psa > summary').click();
    await noScript.getByRole('link', { name: 'Salmos completo · WEBC (EN)', exact: true }).click();
    await noScript.waitForURL(base + '/read/webc/psa/');
    await noScript.goto(base + '/read/webc/psa/#chapter-4');
    await noScript.locator('a.back').click();
    await noScript.waitForURL(base + '/deep/#book-psa');
    await noScript.locator('#book-psa > summary').press('Enter');
    assert(await noScript.locator('#book-psa .index-editions').isVisible());
    await noScript.close();
    console.log(`Public browser ${viewport.width}x${viewport.height}: download links, Spanish default, Spanish/English references and phrases, Psalms, Esther, Daniel, book switch, selectors, /read/ alias, 73x2 root edition links and back anchors, no-JS paths, 4-level WEBC index and anchors, structural atlas, similarity and 113 connections (Acts and Gospels) (jump, evidence, WEBC anchor, no overflow) passed.`);
  }
} finally {
  await browser.close();
}
