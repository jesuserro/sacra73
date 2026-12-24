// SPDX-License-Identifier: Apache-2.0
// All requests are intercepted. The tracker is an operator-supplied public
// script snapshot; the collector and GitHub downloads are simulated locally.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const imported = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const chromium = imported.chromium ?? imported.default?.chromium;
const site = process.env.S73_TEST_SITE;
const tracker = await readFile(process.env.S73_UMAMI_TRACKER);
const prod = 'https://sacra73.com';
const analytics = 'https://analytics.jesuserro.com';
const key = 's73.analytics.consent.v1';
const website = '01dd6984-379a-4bc1-9ba0-a63e914a459a';
const canary = 'PRIVATE_CANARY_987';
const browser = await chromium.launch();

async function setup(viewport, options = {}) {
  const context = await browser.newContext({ viewport, serviceWorkers: 'block' });
  const requests = [];
  const events = [];
  let release;
  const delay = options.delay ? new Promise(resolve => { release = resolve; }) : null;
  if (options.saved !== undefined) await context.addInitScript(({ key, saved }) => {
    try { localStorage.setItem(key, saved); } catch {}
  }, { key, saved: options.saved });
  if (options.init) await context.addInitScript(options.init);
  await context.route('**/*', async route => {
    const req = route.request();
    const url = new URL(req.url());
    if (url.origin === analytics) {
      assert.equal(url.search + url.hash, '');
      requests.push(url.pathname);
      assert.equal(req.headers().referer, undefined);
      assert.equal(req.headers().cookie, undefined);
      if (url.pathname === '/script.js') {
        if (delay) await delay;
        if (options.block) return route.abort();
        return route.fulfill({ contentType: 'application/javascript', body: tracker, headers: { 'access-control-allow-origin': '*' } });
      }
      assert.equal(url.pathname, '/api/send');
      if (req.method() === 'OPTIONS') return route.fulfill({
        headers: {
          'access-control-allow-origin': '*',
          'access-control-allow-methods': 'POST',
          'access-control-allow-headers': req.headers()['access-control-request-headers'],
        },
      });
      assert.equal(req.method(), 'POST');
      const body = req.postDataJSON();
      assert(!JSON.stringify(body).includes(canary));
      events.push(body);
      return route.fulfill({ json: {}, headers: { 'access-control-allow-origin': '*' } });
    }
    if (url.origin === 'https://github.com') return route.fulfill({
      body: 'mock download', headers: { 'content-disposition': 'attachment; filename="mock.json"' },
    });
    if (url.origin !== prod && !options.hosts?.includes(url.origin)) return route.abort();
    const path = options.unknown && req.isNavigationRequest() ? '/index.html'
      : url.pathname.endsWith('/') ? url.pathname + 'index.html' : url.pathname;
    const type = path.endsWith('.html') ? 'text/html' : path.endsWith('.js') ? 'application/javascript'
      : path.endsWith('.css') ? 'text/css' : 'application/json';
    try {
      let body = await readFile(join(site, path));
      if (options.mode && path.endsWith('.html')) {
        // Exercise the runtime profile guard even if the script were included.
        body = body.toString().replace('data-s73-mode="public"', 'data-s73-mode="' + options.mode + '"');
      }
      return route.fulfill({ contentType: type, body });
    } catch {
      return route.fulfill({ status: 404, body: '' });
    }
  });
  const page = await context.newPage();
  const open = async (target = '/', tab = page, host = prod) => {
    await tab.goto(host + target, { referer: 'https://private.example/' + canary });
    await tab.waitForLoadState('networkidle');
  };
  const settle = () => page.waitForTimeout(300);
  const none = async () => { await settle(); assert.deepEqual(requests, []); };
  const accept = (tab = page) => tab.locator('#analytics-accept').click();
  const reject = (tab = page) => tab.locator('#analytics-decline').click();
  const change = (tab = page) => tab.locator('#analytics-change').click();
  const expectEvents = async expected => {
    await settle();
    assert.deepEqual(events, expected);
  };
  return { context, page, requests, events, open, none, accept, reject, change, expectEvents, release, settle };
}

function event(url, title, material) {
  return { type: 'event', payload: {
    website, hostname: 'sacra73.com', url, title,
    ...(material ? { name: 'download', data: { material } } : {}),
  } };
}

try {
  for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
    const s = await setup(viewport);
    const { page, context } = s;
    await s.open('/?q=' + canary + '#' + canary);
    await page.locator('#query:enabled').waitFor();
    await page.locator('#query').fill(canary);
    await page.locator('#search-button').click();
    await s.none();
    assert(await page.locator('#analytics-notice').isVisible());
    const notice = page.getByRole('region', { name: 'Estadísticas opcionales' });
    assert(await notice.isVisible());
    assert.equal(await page.locator('dialog[open], [aria-modal=true], [inert]').count(), 0);
    assert(await page.evaluate(() => !document.activeElement.closest('#analytics-notice')));
    const card = await notice.boundingBox();
    assert.equal(await notice.evaluate(el => getComputedStyle(el).position), 'fixed');
    assert(card.x >= 0 && card.x + card.width <= viewport.width);
    assert(card.y > 0 && viewport.height - card.y - card.height <= 16);
    assert(card.height < viewport.height / 3);
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    assert.deepEqual(await notice.boundingBox(), card);
    assert(await page.locator('footer > p > a[href="/privacidad/"]').isVisible());
    await notice.getByRole('link').focus();
    await page.keyboard.press('Enter');
    await page.waitForURL(prod + '/privacidad/');
    await page.getByRole('heading', { name: 'Privacidad y estadísticas' }).waitFor();
    assert(await page.locator('#privacy a[href="mailto:hello@jesuserro.com"]').isVisible());
    assert(await notice.isVisible());
    assert.equal(await notice.evaluate(el => getComputedStyle(el).position), 'static');
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await s.none();
    await page.locator('#analytics-accept').focus();
    await page.keyboard.press('Tab');
    assert(await page.locator('#analytics-decline:focus').isVisible());
    await page.keyboard.press('Tab');
    assert(await page.evaluate(() => !document.activeElement.closest('#analytics-notice')));
    await s.reject();
    assert(await page.locator('#analytics-change:focus').isVisible());
    await page.keyboard.press('Enter');
    assert(await page.locator('#analytics-accept:focus').isVisible());
    await page.keyboard.press('Enter');
    assert(await page.locator('#analytics-change:focus').isVisible());
    assert.equal(await page.locator('#analytics-change').innerText(), 'Retirar consentimiento');
    await s.none();
    await s.change();
    await s.none();
    await s.open('/');
    assert(await notice.isHidden());
    await s.change();
    assert(await page.locator('#analytics-accept:focus').isVisible());
    await page.keyboard.press('Tab');
    assert(await page.locator('#analytics-decline:focus').isVisible());
    await page.keyboard.press('Tab');
    assert(await page.evaluate(() => !document.activeElement.closest('#analytics-notice')));
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.locator('#query').focus();
    await page.keyboard.type('x');
    assert((await page.locator('#query').inputValue()).endsWith('x'));
    await s.none();
    assert.deepEqual(await notice.getByRole('button').allTextContents(), ['Aceptar', 'Rechazar']);
    const sizes = await page.locator('#analytics-notice button').evaluateAll(buttons =>
      buttons.map(button => [button.clientWidth, button.clientHeight, getComputedStyle(button).backgroundColor]));
    assert.deepEqual(sizes[0], sizes[1]);
    assert((await page.locator('#analytics-accept').boundingBox()).height >= 44);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await s.open('/atlas/conexiones/');
    await page.locator('[data-connection] summary').first().click();
    await s.none();
    await s.open('/atlas/similitud/');
    await page.locator('#similarity-A').selectOption('MAT');
    await page.locator('#similarity-B').selectOption('MRK');
    await s.none();
    for (const path of ['/atlas/huellas-lexicas/', '/atlas/similitud-textual/']) {
      await page.evaluate(key => localStorage.removeItem(key), key);
      await s.open(path);
      assert(await notice.isVisible());
      await s.none();
      await s.reject();
      await page.reload();
      await s.none();
      assert(await notice.isHidden());
    }
    await s.open('/');
    await page.reload();
    await s.none();
    assert(await page.locator('#analytics-notice').isHidden());
    await s.change();
    await s.accept();
    const expected = [event('/', 'Inicio')];
    await s.expectEvents(expected);
    assert.equal(s.requests.filter(path => path === '/script.js').length, 1);
    // No implicit events, even when the exposed tracker API is called.
    await page.evaluate(async () => {
      location.hash = 'PRIVATE_CANARY_987';
      await window.umami.track('download', { material: 'torres-amat-es' });
      await window.umami.identify('PRIVATE_CANARY_987');
      await window.umami.track({ website: 'PRIVATE_CANARY_987', url: location.href });
    });
    await s.expectEvents(expected);
    for (const slug of ['torres-amat-es', 'webc-en', 'reference-outline-es']) {
      const downloaded = page.waitForEvent('download');
      await page.locator('[data-s73-download="' + slug + '"]').click();
      await downloaded;
      expected.push(event('/', 'Inicio', slug));
      await s.expectEvents(expected);
    }
    const extra = page.waitForEvent('download');
    await page.locator('[data-s73-download="torres-amat-es-manifest"]').click();
    await extra;
    await s.expectEvents(expected);
    for (const [path, url, title] of [
      // The /read/ alias has no analytics of its own: only the canonical index visit is counted.
      ['/read/', '/deep/', 'Índice canónico'],
      ['/read/torres/jhn/', '/read/torres/', 'Torres Amat'],
      ['/read/webc/jhn/', '/read/webc/', 'WEBC'],
      ['/deep/', '/deep/', 'Índice canónico'],
      ['/atlas/', '/atlas/', 'Atlas estructural'],
      ['/atlas/similitud/', '/atlas/similitud/', 'Similitud estructural'],
      ['/atlas/conexiones/', '/atlas/conexiones/', 'Conexiones bíblicas'],
      ['/atlas/huellas-lexicas/', '/atlas/huellas-lexicas/', 'Huellas léxicas'],
      ['/atlas/similitud-textual/', '/atlas/similitud-textual/', 'Similitud textual'],
    ]) {
      await s.open(path + '?q=' + canary + '#chapter-3');
      if (path === '/read/') {
        await page.waitForURL(prod + '/deep/');
        await page.waitForLoadState('networkidle');
      }
      expected.push(event(url, title));
      await s.expectEvents(expected);
      if (path === '/atlas/huellas-lexicas/') {
        await page.locator('#lexical-webc summary').click();
        assert(await page.locator('#lexical-webc[open]').isVisible());
      }
      if (path === '/atlas/similitud-textual/') {
        await page.locator('#text-edition').selectOption('webc');
        await page.locator('#text-book-A').selectOption('MAT');
        await page.locator('#text-book-B').selectOption('MRK');
        await page.locator('#text-matrix-webc [data-a=GEN][data-b=EXO]').click();
        await page.locator('#text-explanation:not([hidden])').waitFor();
      }
      if (path === '/atlas/similitud/') {
        await page.locator('#similarity-A').selectOption('MAT');
        await page.locator('#similarity-B').selectOption('MRK');
        await page.locator('td[data-a=GEN][data-b=EXO]').click();
        await s.expectEvents(expected);
      }
      if (path === '/atlas/conexiones/') {
        await page.locator('[data-connection] summary').first().click();
        await page.locator('a[href="#connections-JHN"]').click();
        await s.expectEvents(expected);
      }
      await page.evaluate(() => { location.hash = 'chapter-1'; });
      await s.expectEvents(expected);
    }
    await s.open('/');
    expected.push(event('/', 'Inicio'));
    await s.expectEvents(expected);
    const other = await context.newPage();
    await s.open('/', other);
    expected.push(event('/', 'Inicio'));
    await s.expectEvents(expected);
    const beforePrivacy = s.requests.length;
    await other.locator('footer > p > a[href="/privacidad/"]').click();
    await other.waitForURL(prod + '/privacidad/');
    await other.locator('#analytics-change:visible').waitFor();
    assert.equal(await other.locator('#analytics-change').innerText(), 'Retirar consentimiento');
    await s.change(other);
    assert.equal(s.requests.length, beforePrivacy);
    await page.waitForFunction(() => document.getElementById('analytics-status').textContent.includes('desactivadas'));
    const before = s.requests.length;
    const revokedDownload = page.waitForEvent('download');
    await page.locator('[data-s73-download="webc-en"]').click();
    await revokedDownload;
    await s.expectEvents(expected);
    await s.open('/');
    await s.expectEvents(expected);
    await s.open('/atlas/similitud/');
    await page.locator('#similarity-A').selectOption('GEN');
    await page.locator('#similarity-B').selectOption('EXO');
    await s.expectEvents(expected);
    await s.open('/atlas/conexiones/');
    await page.locator('[data-connection] summary').first().click();
    await s.expectEvents(expected);
    await s.open('/atlas/huellas-lexicas/');
    await s.open('/atlas/similitud-textual/');
    await s.expectEvents(expected);
    assert.equal(s.requests.length, before);
    await context.close();
    console.log('Consent, keyboard, three materials, nine sections, /read/ alias, canaries, cross-tab withdrawal:', viewport);
  }

  const valid = JSON.stringify({ version: 1, choice: 'accepted', timestamp: Date.now() });
  for (const choice of ['accepted', 'declined']) {
    const saved = JSON.stringify({ version: 1, choice, timestamp: Date.now() - 179 * 86400000 });
    const s = await setup({ width: 390, height: 844 }, { saved });
    await s.open('/privacidad/');
    assert(await s.page.locator('#analytics-notice').isHidden());
    assert(await s.page.locator('#analytics-change').isVisible());
    await s.none();
    await s.open('/');
    assert(await s.page.locator('#analytics-notice').isHidden());
    assert.equal(await s.page.evaluate(key => localStorage.getItem(key), key), saved);
    if (choice === 'accepted') await s.expectEvents([event('/', 'Inicio')]);
    else await s.none();
    await s.context.close();
  }
  const unknown = await setup({ width: 390, height: 844 }, { saved: valid, unknown: true });
  for (const path of ['/atlas/huellas-lexicas', '/atlas/similitud-textual']) {
    for (const suffix of ['', '/GEN/', '-extra/']) {
      await unknown.open(path + suffix);
      assert(await unknown.page.locator('#analytics-notice').isHidden());
      await unknown.none();
    }
  }
  for (const path of ['/privacidad', '/privacidad/extra/', '/unknown/']) {
    await unknown.open(path);
    assert(await unknown.page.locator('#analytics-notice').isHidden());
    assert(await unknown.page.locator('#analytics-change').isHidden());
    await unknown.none();
  }
  await unknown.context.close();
  for (const [host, options] of [
    ['http://localhost:8000', {}],
    ['https://sacra73-preview.vercel.app', {}],
    ['https://www.sacra73.com', {}],
    [prod, { mode: 'private' }],
    [prod, { mode: 'synthetic' }],
    [prod, { init: () => Object.defineProperty(navigator, 'globalPrivacyControl', { value: true }) }],
    [prod, { init: () => Object.defineProperty(navigator, 'doNotTrack', { value: '1' }) }],
    [prod, { init: () => { Storage.prototype.setItem = () => { throw Error('unavailable'); }; } }],
    [prod, { init: () => { Storage.prototype.getItem = () => { throw Error('unavailable'); }; } }],
  ]) {
    const s = await setup({ width: 390, height: 844 }, { saved: valid, hosts: [host], ...options });
    await s.open('/atlas/similitud-textual/', s.page, host);
    assert(await s.page.locator('#analytics-notice').isHidden());
    await s.none();
    await s.open('/privacidad/', s.page, host);
    assert(await s.page.locator('#analytics-notice').isHidden());
    assert(await s.page.locator('#analytics-change').isHidden());
    await s.none();
    await s.context.close();
  }

  for (const saved of [
    'accepted',
    '{broken',
    JSON.stringify({ version: 2, choice: 'accepted', timestamp: Date.now() }),
    JSON.stringify({ version: 1, choice: 'accepted', timestamp: Date.now() + 86400000 }),
    ...['accepted', 'declined'].map(choice => JSON.stringify({
      version: 1, choice, timestamp: Date.now() - 181 * 86400000,
    })),
  ]) {
    const s = await setup({ width: 390, height: 844 }, { saved });
    await s.open();
    assert(await s.page.locator('#analytics-notice').isVisible());
    await s.none();
    await s.context.close();
  }
  const expiry = await setup({ width: 390, height: 844 });
  await expiry.open();
  await expiry.accept();
  await expiry.expectEvents([event('/', 'Inicio')]);
  await expiry.page.evaluate(key => {
    const original = JSON.parse(localStorage.getItem(key));
    assertStored(original);
    function assertStored(value) {
      if (value.version !== 1 || value.choice !== 'accepted' || !Number.isSafeInteger(value.timestamp)) throw Error('Invalid stored choice');
    }
    const now = Date.now();
    Date.now = () => now + 181 * 86400000;
  }, key);
  const expiredDownload = expiry.page.waitForEvent('download');
  await expiry.page.locator('[data-s73-download="webc-en"]').click();
  await expiredDownload;
  await expiry.expectEvents([event('/', 'Inicio')]);
  await expiry.context.close();

  const delayed = await setup({ width: 390, height: 844 }, { delay: true });
  await delayed.open();
  await delayed.accept();
  await delayed.page.waitForFunction(() => Boolean(document.querySelector('script[data-website-id]')));
  await delayed.change();
  delayed.release();
  await delayed.page.waitForLoadState('networkidle');
  await delayed.expectEvents([]);
  assert.deepEqual(delayed.requests, ['/script.js']);
  await delayed.context.close();

  const blocked = await setup({ width: 390, height: 844 }, { block: true });
  await blocked.open();
  await blocked.accept();
  await blocked.expectEvents([]);
  const download = blocked.page.waitForEvent('download');
  await blocked.page.locator('[data-s73-download="webc-en"]').click();
  await download;
  await blocked.expectEvents([]);
  await blocked.context.close();
  console.log('Non-production, private/synthetic, DNT/GPC, storage failure, delayed and blocked tracker passed.');
} finally {
  await browser.close();
}
