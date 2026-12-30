// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const imported = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const chromium = imported.chromium ?? imported.default?.chromium;
const base = process.env.S73_TEST_URL;
const browser = await chromium.launch();
const citation = '/atlas/conexiones/#s73.xref.act.fcf29ec3c82986df';
const person = id => '/atlas/personajes/#' + id;
const event = id => '/atlas/acontecimientos/#' + id;
const place = id => '/atlas/lugares/#' + id;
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
    async function check(path) {
      await page.waitForURL(base + path);
      const target = page.locator(':target');
      await target.waitFor({ state: 'visible' });
      assert.equal(await target.getAttribute('id'), path.split('#')[1]);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), path);
    }
    async function visit(path) {
      await page.goto(base + path);
      await check(path);
    }
    async function follow(scope, href, prefix) {
      const link = scope.locator('a[href="' + href + '"]').first();
      if (prefix) assert.ok((await link.innerText()).startsWith(prefix));
      await link.click();
      await check(href);
    }
    async function verse(edition, locator, href, prefix) {
      await visit(reader(edition, locator));
      const details = page.locator('[data-passage="' + locator + '"]');
      await details.locator('summary').click();
      await follow(details, href, prefix);
    }
    for (const edition of ['torres', 'webc']) {
      await verse(edition, 'LUK.16.23', person('abraham'));
      await verse(edition, 'NUM.21.9', event('serpiente-de-bronce'));
      await follow(page.locator(':target'), person('moses'));
      await page.locator(':target [data-related] summary').click();
      await follow(page.locator(':target [data-related]'), event('serpiente-de-bronce'));
      await verse(edition, 'LUK.1.30', event('anunciacion'));
      await page.locator(':target [data-related] summary').click();
      await follow(page.locator(':target [data-related]'), place('nazaret'));
      await follow(page.locator(':target'), event('anunciacion'));
      await follow(page.locator(':target'), person('jesus-christ'));
      for (const [locator, id] of [['JHN.11.1', 'betania-cerca-de-jerusalen'], ['JHN.1.28', 'betania-al-otro-lado-del-jordan']]) {
        await verse(edition, locator, place(id));
        await follow(page.locator(':target'), reader(edition, locator));
        assert.equal(await page.locator('[data-passage="' + locator + '"] a[href*="betania-"]').count(), 1);
      }
    }
    await verse('torres', 'PSA.109.4', person('melchizedek'));
    await verse('webc', 'PSA.110.4', person('melchizedek'));
    await verse('webc', 'ACT.2.18', citation, 'Cita a');
    await follow(page.locator(':target'), event('pentecostes'));
    await follow(page.locator(':target'), citation);
    await follow(page.locator(':target'), reader('webc', 'JOL.2.28'));
    await verse('webc', 'JOL.2.30', citation, 'Citado por');
    await follow(page.locator(':target'), reader('webc', 'ACT.2.16'));
    await verse('webc', 'ACT.3.25', '/atlas/conexiones/#s73.xref.act.c3333bf8356080ea', 'Conexión sin resolver');
    assert.equal(await page.locator(':target [data-endpoint^="target"]').count(), 0);
    await visit(reader('torres', 'ACT.2.18'));
    assert.equal(await page.locator('[data-passage="ACT.2.18"] a[href*="conexiones"]').count(), 0);
    await visit(reader('webc', 'LUK.16.21'));
    assert.equal(await page.locator('[data-passage="LUK.16.21"] a[href$="#abraham"]').count(), 0);
    assert.deepEqual(outside, []);
    assert.deepEqual(errors, []);
    console.log(width, 'native anchors, reciprocal cards, citations, unresolved evidence and no external requests passed');
    await page.close();
  }
} finally {
  await browser.close();
}
