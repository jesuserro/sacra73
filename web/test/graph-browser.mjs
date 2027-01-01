// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const imported = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const chromium = imported.chromium ?? imported.default?.chromium;
const approved = JSON.parse(readFileSync(new URL('../profiles.json', import.meta.url), 'utf8')).public.atlas_counts;
const identities = approved.people + approved.events + approved.places;
const base = process.env.S73_TEST_URL;
const browser = await chromium.launch({ args: ['--disable-background-networking'] });
const person = id => '/atlas/personajes/' + id + '/';
const event = id => '/atlas/acontecimientos/' + id + '/';
const place = id => '/atlas/lugares/' + id + '/';

try {
  for (const width of [375, 1440]) {
    const page = await browser.newPage({ viewport: { width, height: 900 }, serviceWorkers: 'block' });
    const outside = [];
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*', route => {
      if (new URL(route.request().url()).origin === base) return route.continue();
      outside.push(route.request().url());
      return route.abort();
    });
    const overflow = async path => assert.ok(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), path);
    async function visit(path) {
      await page.goto(base + path);
      if (path.includes('#')) {
        await page.waitForURL(url => url.pathname + url.hash === path || url.href === base + path);
        await page.locator(':target').waitFor({ state: 'visible' });
      } else {
        await page.waitForURL(base + path);
      }
      await overflow(path);
    }

    await visit('/atlas/');
    await page.getByRole('link', { name: 'Explorar el grafo del Atlas' }).click();
    await page.waitForURL(base + '/atlas/grafo/');
    await page.locator('[data-atlas-graph="jesus-christ"]').waitFor();
    await overflow('/atlas/grafo/');
    assert.equal(await page.locator('.atlas-graph-index a[href$="#grafo"]').count(), identities);
    assert.ok(await page.getByText('Selección visual compacta').count() || await page.getByText('Se dibujan los').count());

    await page.locator('.atlas-graph-index a[href="' + person('abraham') + '#grafo"]').click();
    await page.waitForURL(base + person('abraham') + '#grafo');
    await page.locator('#grafo').waitFor({ state: 'visible' });
    await overflow(person('abraham'));
    await visit(person('moses') + '#grafo');
    await visit(person('jesus-christ') + '#grafo');
    const neighbor = page.locator('#grafo svg a[data-graph-kind="event"], #grafo svg a[data-graph-kind="place"]').first();
    const href = await neighbor.getAttribute('href');
    await neighbor.click();
    await page.waitForURL(base + href);
    await page.locator('#grafo').waitFor({ state: 'visible' });

    await visit(event('pentecostes') + '#grafo');
    assert.ok(await page.locator('#grafo a[href="' + person('jesus-christ') + '#grafo"]').count());
    const citation = page.locator('#grafo [data-graph-citations] a').first();
    assert.ok(await citation.count());
    const citeHref = await citation.getAttribute('href');
    await citation.click();
    await page.waitForURL(base + citeHref);
    await page.locator(':target').waitFor();
    assert.ok(await page.locator(':target [data-connection-graph]').count());

    await visit(place('nazaret') + '#grafo');
    await visit(place('rio-jordan') + '#grafo');
    const passage = page.locator('#grafo svg a[data-graph-kind="passage"]').first();
    await passage.click();
    await page.locator(':target').waitFor({ state: 'visible' });
    const reader = page.locator(':target a[href^="/read/"]').first();
    const readerHref = await reader.getAttribute('href');
    await reader.click();
    await page.waitForURL(base + readerHref);
    await overflow(readerHref);

    const ids = [
      ...['melchizedek', 'abraham', 'moses', 'david', 'adam', 'noah', 'isaac', 'jacob', 'joseph-egypt', 'elijah', 'isaiah', 'jonah', 'daniel', 'mary-mother', 'john-baptist', 'peter', 'paul', 'jesus-christ', 'joseph-husband', 'elizabeth', 'zacharias', 'simeon', 'anna', 'herod-great', 'andrew', 'james-zebedee', 'john-zebedee', 'philip', 'nathanael', 'nicodemus', 'jairus', 'mary-magdalene', 'joanna', 'susanna', 'matthew', 'lazarus-bethany', 'martha', 'mary-bethany', 'thomas', 'zacchaeus', 'bartimaeus', 'aaron', 'samuel', 'saul', 'goliath'].map(person),
      ...['creacion', 'diluvio', 'sacrificio-de-isaac', 'pascua-de-egipto', 'cruce-del-mar', 'serpiente-de-bronce', 'jonas-y-el-pez', 'anunciacion', 'nacimiento', 'bautismo', 'transfiguracion', 'crucifixion', 'resurreccion', 'pentecostes', 'visitacion', 'visita-de-los-magos', 'presentacion-en-el-templo', 'huida-a-egipto', 'hallazgo-en-el-templo', 'tentaciones-de-jesus', 'llamada-junto-al-mar', 'primeros-discipulos-segun-juan', 'bodas-de-cana', 'dialogo-con-nicodemo', 'hijo-de-un-funcionario-real', 'hijo-de-la-viuda-de-nain', 'tempestad-calmada', 'hija-de-jairo', 'multiplicacion-para-cinco-mil', 'jesus-camina-sobre-el-mar', 'resurreccion-de-lazaro', 'uncion-en-betania', 'encuentro-con-zaqueo', 'curacion-de-bartimeo', 'entrada-en-jerusalen', 'encuentro-con-la-samaritana', 'curacion-en-la-piscina-de-jerusalen', 'curacion-del-ciego-de-nacimiento', 'confesion-de-pedro', 'curacion-de-diez-leprosos', 'zarza-ardiente', 'alianza-y-ley-en-el-sinai', 'uncion-de-david', 'combate-de-david-y-goliat'].map(event),
      ...['belen', 'nazaret', 'jerusalen', 'cafarnaum', 'betania-cerca-de-jerusalen', 'betania-al-otro-lado-del-jordan', 'rio-jordan', 'mar-de-galilea', 'judea', 'samaria', 'cedron', 'hermon', 'egipto', 'templo-de-jerusalen', 'cana', 'betsaida', 'sicar', 'nain', 'genesaret', 'corozain', 'jerico', 'efrain', 'betfage', 'horeb', 'monte-sinai', 'valle-de-ela'].map(place),
    ];
    assert.equal(new Set(ids).size, identities);
    assert.equal(ids.length, identities);
    for (const path of ids) {
      await visit(path + '#grafo');
      assert.equal(await page.locator('#grafo[data-atlas-graph]').count(), 1);
      assert.ok(await page.locator('#grafo [data-graph-range]').count());
    }
    if (process.env.S73_SCREENSHOTS) {
      await visit('/atlas/grafo/');
      await page.screenshot({ path: process.env.S73_SCREENSHOTS + '/grafo-' + width + '.png', fullPage: true });
      await visit(person('jesus-christ') + '#grafo');
      await page.screenshot({ path: process.env.S73_SCREENSHOTS + '/grafo-jesus-' + width + '.png', fullPage: true });
    }
    assert.deepEqual(outside, []);
    assert.deepEqual(errors, []);
    console.log(width, `graph landing, ${identities} fichas, citation access and no external requests passed`);
    await page.close();
  }
} finally {
  await browser.close();
}
