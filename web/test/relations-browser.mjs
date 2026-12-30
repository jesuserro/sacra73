// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const imported = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const chromium = imported.chromium ?? imported.default?.chromium;
const base = process.env.S73_TEST_URL;
const browser = await chromium.launch();
const citation = '/atlas/conexiones/#s73.xref.act.fcf29ec3c82986df';
const person = id => '/atlas/personajes/' + id + '/';
const event = id => '/atlas/acontecimientos/' + id + '/';
const place = id => '/atlas/lugares/' + id + '/';
const reader = (edition, locator) => '/read/' + edition + '/' + locator.split('.')[0].toLowerCase() + '/#' + locator;

try {
  for (const width of [375, 1440]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    const outside = [];
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*', route => {
      if (new URL(route.request().url()).origin === base) return route.continue();
      outside.push(route.request().url());
      return route.abort();
    });
    async function overflow(path) {
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), path);
    }
    async function checkFicha(path) {
      await page.waitForURL(base + path);
      await page.locator('[data-atlas-ficha]').waitFor({ state: 'visible' });
      assert.equal(await page.locator('[data-atlas-ficha]').getAttribute('data-atlas-ficha'), path.split('/').filter(Boolean).at(-1));
      await overflow(path);
    }
    async function checkHash(path) {
      await page.waitForURL(url => url.pathname + url.hash === path || url.href === base + path);
      const target = page.locator(':target');
      await target.waitFor({ state: 'visible' });
      assert.equal(await target.getAttribute('id'), path.split('#')[1]);
      await overflow(path);
    }
    async function visit(path) {
      await page.goto(base + path);
      if (path.includes('#')) await checkHash(path);
      else {
        await page.waitForURL(base + path);
        await overflow(path);
      }
    }
    async function follow(scope, href, prefix) {
      const link = scope.locator('a[href="' + href + '"]').first();
      if (prefix) assert.ok((await link.innerText()).startsWith(prefix));
      await link.click();
      if (href.includes('#')) await checkHash(href);
      else if (href.startsWith('/atlas/') && href.split('/').filter(Boolean).length === 3) await checkFicha(href);
      else {
        await page.waitForURL(base + href);
        await overflow(href);
      }
    }
    async function verse(edition, locator, href, prefix) {
      await visit(reader(edition, locator));
      const details = page.locator('[data-passage="' + locator + '"]');
      await details.locator('summary').click();
      await follow(details, href, prefix);
    }

    await visit('/atlas/personajes/#abraham');
    await follow(page.locator('#abraham'), person('abraham'));
    await visit('/atlas/acontecimientos/#pentecostes');
    await follow(page.locator('#pentecostes'), event('pentecostes'));
    await visit('/atlas/lugares/#nazaret');
    await follow(page.locator('#nazaret'), place('nazaret'));

    await visit('/atlas/lugares/');
    assert.equal(await page.locator('[data-marker]').count(), 3);
    assert.equal(await page.locator('[data-marker="belen"]').count(), 0);
    await page.locator('[data-marker="nazaret"]').click();
    await checkFicha(place('nazaret'));
    await follow(page.locator('.atlas-crumb'), '/atlas/lugares/');
    await page.locator('[data-marker="jerusalen"]').click();
    await checkFicha(place('jerusalen'));
    await visit('/atlas/lugares/');
    await page.locator('[data-marker="cafarnaum"]').click();
    await checkFicha(place('cafarnaum'));

    await visit('/atlas/acontecimientos/');
    assert.equal(await page.locator('.atlas-timeline .atlas-card').count(), 14);
    assert.equal(await page.getByText('Sin fecha determinada').count(), 14);
    assert.ok(await page.getByText('14 acontecimientos con fecha indeterminada').count());

    for (const edition of ['torres', 'webc']) {
      await verse(edition, 'LUK.16.23', person('abraham'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'LUK.16.23').replace(/#.*/,'') + '#LUK.16.23');
      await verse(edition, 'LUK.3.2', person('john-baptist'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'LUK.3.2'));
      await verse(edition, 'EXO.3.4', person('moses'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'EXO.3.4'));
      await verse(edition, 'NUM.21.9', event('serpiente-de-bronce'));
      await follow(page.locator('[data-atlas-ficha]'), person('moses'));
      const related = page.locator('[data-related] summary');
      if (await related.count()) await related.click();
      await follow(page.locator('[data-related]'), event('serpiente-de-bronce'));
      await verse(edition, 'LUK.1.30', event('anunciacion'));
      if (await page.locator('[data-related] summary').count()) await page.locator('[data-related] summary').click();
      await follow(page.locator('[data-related]'), place('nazaret'));
      await follow(page.locator('[data-atlas-ficha]'), event('anunciacion'));
      await follow(page.locator('[data-atlas-ficha]'), person('jesus-christ'));
      for (const [locator, id] of [['JHN.11.1', 'betania-cerca-de-jerusalen'], ['JHN.1.28', 'betania-al-otro-lado-del-jordan']]) {
        await verse(edition, locator, place(id));
        await follow(page.locator('[data-atlas-ficha]'), reader(edition, locator));
        assert.equal(await page.locator('[data-passage="' + locator + '"] a[href*="betania-"]').count(), 1);
      }
    }
    await verse('torres', 'PSA.109.4', person('melchizedek'));
    await verse('webc', 'PSA.110.4', person('melchizedek'));
    await verse('webc', 'ACT.2.18', citation, 'Cita a');
    await follow(page.locator(':target'), event('pentecostes'));
    await follow(page.locator('[data-atlas-ficha]'), citation);
    await follow(page.locator(':target'), reader('webc', 'JOL.2.28'));
    await verse('webc', 'JOL.2.30', citation, 'Citado por');
    await follow(page.locator(':target'), reader('webc', 'ACT.2.16'));
    await verse('webc', 'ACT.3.25', '/atlas/conexiones/#s73.xref.act.c3333bf8356080ea', 'Conexión sin resolver');
    assert.equal(await page.locator(':target [data-endpoint^="target"]').count(), 0);
    await visit(reader('torres', 'ACT.2.18'));
    assert.equal(await page.locator('[data-passage="ACT.2.18"] a[href*="conexiones"]').count(), 0);
    await visit(reader('webc', 'LUK.16.21'));
    assert.equal(await page.locator('[data-passage="LUK.16.21"] a[href*="abraham"]').count(), 0);
    assert.deepEqual(outside, []);
    assert.deepEqual(errors, []);
    console.log(width, 'fichas, legacy anchors, map markers, reciprocal links, citations and no external requests passed');
    await page.close();
  }
} finally {
  await browser.close();
}
