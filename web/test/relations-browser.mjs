// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const imported = await import(pathToFileURL(process.env.S73_PLAYWRIGHT).href);
const chromium = imported.chromium ?? imported.default?.chromium;
const approved = JSON.parse(readFileSync(new URL('../profiles.json', import.meta.url), 'utf8')).public.atlas_counts;
// Six events carry attributed dates; the rest stay undated.
const undated = approved.events - 6;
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
      const link = scope.locator('a[href="' + href + '"]:visible').first();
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
    for (const [id, count] of [['judea', 1], ['samaria', 9], ['horeb', 14]]) {
      await follow(page.locator('#' + id), place(id));
      const hypotheses = page.locator('.atlas-hypotheses');
      assert.equal(await hypotheses.locator('[data-hypothesis]').count(), count);
      assert.equal(await hypotheses.getByRole('link', { name: 'CC BY 4.0' }).count(), 1);
      if (id === 'horeb') {
        assert.match(await hypotheses.innerText(), /solo si se identifica/);
        assert.equal(await hypotheses.locator('svg circle').count(), count);
      } else {
        assert.equal(await hypotheses.locator('svg .atlas-uncertain').count(), count);
        if (id === 'samaria') {
          const captions = await hypotheses.locator('figcaption').allInnerTexts();
          for (const [i, caption] of captions.entries()) assert.ok(caption.endsWith((i + 1) * 10 + ' %'));
        }
      }
      await visit('/atlas/lugares/');
    }
    const markers = await page.locator('[data-marker]').evaluateAll(nodes => nodes.map(node => node.dataset.marker));
    assert.deepEqual([...markers].sort(), ['cafarnaum', 'hermon', 'jerusalen', 'mar-de-galilea', 'nazaret', 'rio-jordan']);
    // Rendered names are legible, inside the map and clear of one another.
    const layout = await page.locator('.atlas-map svg').evaluate(svg => ({
      frame: svg.getBoundingClientRect().toJSON(),
      names: [...svg.querySelectorAll('a text, .atlas-map-context')].map(node => ({ text: node.textContent, ...node.getBoundingClientRect().toJSON() })),
    }));
    for (const [index, name] of layout.names.entries()) {
      assert.ok(name.height >= 10, name.text);
      assert.ok(name.left >= layout.frame.left && name.right <= layout.frame.right
        && name.top >= layout.frame.top && name.bottom <= layout.frame.bottom, name.text);
      for (const other of layout.names.slice(index + 1)) {
        const width = Math.min(name.right, other.right) - Math.max(name.left, other.left);
        const height = Math.min(name.bottom, other.bottom) - Math.max(name.top, other.top);
        assert.ok(width <= 1 || height <= 1, name.text + ' overlaps ' + other.text);
      }
    }
    if (process.env.S73_SCREENSHOTS) {
      await page.screenshot({ path: process.env.S73_SCREENSHOTS + '/lugares-' + width + '.png', fullPage: true });
    }
    for (const id of markers) {
      await visit('/atlas/lugares/');
      await page.locator('[data-marker="' + id + '"] text').click();
      await checkFicha(place(id));
      await visit('/atlas/lugares/');
      await page.locator('[data-marker="' + id + '"]').focus();
      await page.keyboard.press('Enter');
      await checkFicha(place(id));
      await follow(page.locator('.atlas-crumb'), '/atlas/lugares/');
    }
    // The shapes themselves are targets, not only their names.
    for (const id of ['nazaret', 'jerusalen', 'cafarnaum', 'hermon']) {
      await visit('/atlas/lugares/');
      await page.locator('[data-marker="' + id + '"] .atlas-map-point').click();
      await checkFicha(place(id));
    }
    for (const [id, part, fraction] of [['mar-de-galilea', 'path.atlas-map-extent', null], ['rio-jordan', 'path.atlas-map-course', 0.6]]) {
      await visit('/atlas/lugares/');
      const shape = page.locator('[data-marker="' + id + '"] ' + part);
      await shape.scrollIntoViewIfNeeded();
      const at = await shape.evaluate((node, along) => {
        const local = along === null
          ? { x: node.getBBox().x + node.getBBox().width / 2, y: node.getBBox().y + node.getBBox().height / 2 }
          : node.getPointAtLength(node.getTotalLength() * along);
        const point = new DOMPoint(local.x, local.y).matrixTransform(node.getScreenCTM());
        return { x: point.x, y: point.y };
      }, fraction);
      await page.mouse.click(at.x, at.y);
      await checkFicha(place(id));
    }
    if (process.env.S73_SCREENSHOTS) {
      await visit(place('rio-jordan'));
      await page.screenshot({ path: process.env.S73_SCREENSHOTS + '/jordan-' + width + '.png', fullPage: true });
    }

    await visit('/atlas/acontecimientos/');
    assert.equal(await page.locator('.atlas-timeline .atlas-card').count(), approved.events);
    assert.equal(await page.getByText('Sin fecha determinada', { exact: true }).count(), undated);
    assert.ok(await page.getByText(undated + ' acontecimientos con fecha indeterminada').count());
    // Two independent scales, each row linked to its attributed ficha section.
    assert.deepEqual(await page.locator('.atlas-chrono-scale').allInnerTexts().then(t => t.map(v => v.split(/\n|\t/).filter(Boolean))),
      [['1300 a.C.', '1201 a.C.'], ['7 a.C.', '34 d.C.']]);
    const chrono = page.locator('.atlas-chrono li');
    assert.equal(await chrono.count(), 10);
    for (const [years, label] of [['-6 -4', '7–5 a.C.'], ['-4 -4', '5 a.C.'], ['29 34', '29–34 d.C.'], ['33 33', '33 d.C.']]) {
      assert.equal(await page.locator('.atlas-chrono li[data-years="' + years + '"] strong').first().innerText(), label);
    }
    const inside = await chrono.evaluateAll(rows => rows.every(row => {
      const track = row.querySelector('.atlas-chrono-track').getBoundingClientRect();
      const bar = row.querySelector('.atlas-chrono-track > span').getBoundingClientRect();
      return bar.width >= 4 && bar.left >= track.left - 0.5 && bar.right <= track.right + 0.5;
    }));
    assert.ok(inside);
    if (process.env.S73_SCREENSHOTS) {
      await page.screenshot({ path: process.env.S73_SCREENSHOTS + '/cronologia-' + width + '.png', fullPage: true });
    }
    for (let index = 0; index < 10; index++) {
      await visit('/atlas/acontecimientos/');
      const link = chrono.nth(index).locator('a');
      const href = await link.getAttribute('href');
      if (index % 2) { await link.focus(); await page.keyboard.press('Enter'); }
      else await link.click();
      await page.waitForURL(base + href);
      await page.locator('#cronologia').waitFor({ state: 'visible' });
      assert.ok(await page.getByText('Fecha no definitiva.').count());
      assert.match(await page.locator('a[href="#relato"]').innerText(), /^Torres Amat [A-Z0-9]{3}\.\d+\.\d+.* · WEBC /);
      assert.ok(await page.locator('.atlas-dates a[href^="https://"]').count());
      await overflow(href);
      await page.locator('a[href="#relato"]').click();
      await page.locator('#relato').waitFor({ state: 'visible' });
    }
    await visit(event('crucifixion'));
    assert.equal(await page.locator('.atlas-dates li').count(), 4);
    if (process.env.S73_SCREENSHOTS) {
      await page.screenshot({ path: process.env.S73_SCREENSHOTS + '/crucifixion-' + width + '.png', fullPage: true });
    }
    await visit(event('creacion'));
    assert.ok(await page.getByText('Sin fecha determinada', { exact: true }).count());
    await visit(event('huida-a-egipto'));
    assert.ok(await page.getByText('Sin fecha determinada', { exact: true }).count());
    await visit(place('egipto'));
    assert.ok(await page.getByText('Localización sin determinar').count());
    await visit(place('templo-de-jerusalen'));
    assert.ok(await page.getByText('Localización sin determinar').count());
    await visit(person('joseph-husband'));
    await visit(person('herod-great'));
    await visit(event('visitacion'));
    await visit('/atlas/personajes/#joseph-husband');
    await follow(page.locator('#joseph-husband'), person('joseph-husband'));
    await visit('/atlas/acontecimientos/#visitacion');
    await follow(page.locator('#visitacion'), event('visitacion'));
    await visit('/atlas/lugares/#egipto');
    await follow(page.locator('#egipto'), place('egipto'));
    await visit('/atlas/lugares/#templo-de-jerusalen');
    await follow(page.locator('#templo-de-jerusalen'), place('templo-de-jerusalen'));

    for (const [landing, id, href] of [
      ...['andrew', 'james-zebedee', 'john-zebedee', 'philip', 'nathanael', 'nicodemus', 'jairus', 'mary-magdalene', 'joanna', 'susanna', 'matthew',
        'lazarus-bethany', 'martha', 'mary-bethany', 'thomas', 'zacchaeus', 'bartimaeus', 'aaron', 'samuel', 'saul', 'goliath'].map(id => ['personajes', id, person(id)]),
      ...['tentaciones-de-jesus', 'llamada-junto-al-mar', 'primeros-discipulos-segun-juan', 'bodas-de-cana', 'dialogo-con-nicodemo',
        'hijo-de-un-funcionario-real', 'hijo-de-la-viuda-de-nain', 'tempestad-calmada', 'hija-de-jairo', 'multiplicacion-para-cinco-mil', 'jesus-camina-sobre-el-mar',
        'resurreccion-de-lazaro', 'uncion-en-betania', 'encuentro-con-zaqueo', 'curacion-de-bartimeo', 'entrada-en-jerusalen',
        'encuentro-con-la-samaritana', 'curacion-en-la-piscina-de-jerusalen', 'curacion-del-ciego-de-nacimiento', 'confesion-de-pedro', 'curacion-de-diez-leprosos',
        'zarza-ardiente', 'alianza-y-ley-en-el-sinai', 'uncion-de-david', 'combate-de-david-y-goliat'].map(id => ['acontecimientos', id, event(id)]),
      ...['cana', 'betsaida', 'sicar', 'nain', 'genesaret', 'corozain', 'jerico', 'efrain', 'betfage', 'horeb', 'monte-sinai', 'valle-de-ela'].map(id => ['lugares', id, place(id)]),
    ]) {
      await visit('/atlas/' + landing + '/#' + id);
      await follow(page.locator('#' + id), href);
      const unknown = { acontecimientos: 'Sin fecha determinada', lugares: 'Localización sin determinar' }[landing];
      if (unknown) assert.ok(await page.getByText(unknown).count(), id);
      if (process.env.S73_SCREENSHOTS && ['samuel', 'saul', 'goliath', 'uncion-de-david', 'combate-de-david-y-goliat', 'valle-de-ela'].includes(id)) {
        await page.screenshot({ path: process.env.S73_SCREENSHOTS + '/' + id + '-' + width + '.png', fullPage: true });
      }
    }

    // Roles repeated across passages share one drawn node; the list keeps each role.
    await visit(event('hija-de-jairo') + '#grafo');
    assert.equal(await page.locator('#grafo svg a[data-graph-node="jairus"]').count(), 1);
    assert.equal(await page.locator('#grafo svg [data-graph-edge="role"]').count(), 5);
    assert.equal(await page.locator('#grafo [data-graph-role*="|jairus|"]').count(), 4);
    assert.equal(await page.locator('#grafo [data-graph-role]').count(), 16);

    // Only fichas with a Pleiades point credit its coordinates; the map keeps the general credit.
    const credit = page.getByText('Coordenadas WGS84 de Pleiades');
    for (const [path, count] of [['/atlas/lugares/', 1], [place('jerusalen'), 1], [place('hermon'), 0], [place('jerico'), 0]]) {
      await visit(path);
      assert.equal(await credit.count(), count, path);
    }

    // Older places gained passages: evidence, people and the linked event in both directions.
    // Each list holds the linked events per added passage, from position `first`.
    for (const [id, first, events] of [['betania-cerca-de-jerusalen', 3, [1, 1, 1, 1, 1]], ['jerusalen', 3, [1, 1, 1, 1, 0, 1, 1, 0, 1, 0]], ['cana', 4, [1]],
      ['cafarnaum', 2, [1, 0, 1]], ['sicar', 3, [0, 0, 1]], ['samaria', 2, [0, 1, 0, 0, 0]],
      ['judea', 3, [0, 0, 0, 0, 0, 0]], ['horeb', 3, [0, 0, 0]], ['templo-de-jerusalen', 4, [1, 1, 0, 0, 0, 0, 0]], ['mar-de-galilea', 2, [1, 1, 0]], ['nazaret', 3, [0, 1, 1]], ['belen', 3, [1]]]) {
      const added = events.length;
      await visit(place(id));
      assert.equal(await page.locator('#grafo [data-graph-range^="place|' + id + '|"]').count(), 2 * (first + added - 1), id);
      for (let n = first; n < first + added; n++) {
        assert.equal(await page.locator('#grafo [data-graph-range^="place|' + id + '|' + n + '|"]').count(), 2, id + n);
        assert.equal(await page.locator('#grafo [data-graph-role^="place-event|' + id + '|' + n + '|"]').count(), events[n - first], id + n);
      }
      await overflow(place(id));
      if (process.env.S73_SCREENSHOTS) {
        await page.screenshot({ path: process.env.S73_SCREENSHOTS + '/' + id + '-' + width + '.png', fullPage: true });
      }
    }
    // A ficha lists the relations that other fichas document in a disclosure.
    async function reverse(href) {
      await page.locator('[data-related] > summary').click();
      await follow(page.locator('[data-related]'), href);
    }
    for (const [from, to] of [
      ['betania-cerca-de-jerusalen', 'resurreccion-de-lazaro'], ['betania-cerca-de-jerusalen', 'uncion-en-betania'],
      ['betania-cerca-de-jerusalen', 'entrada-en-jerusalen'], ['jerusalen', 'entrada-en-jerusalen'],
      ['cana', 'hijo-de-un-funcionario-real'], ['cafarnaum', 'hijo-de-un-funcionario-real'],
      ['mar-de-galilea', 'llamada-junto-al-mar'], ['cafarnaum', 'jesus-camina-sobre-el-mar'],
      ['nazaret', 'hallazgo-en-el-templo'], ['nazaret', 'primeros-discipulos-segun-juan'],
      ['sicar', 'encuentro-con-la-samaritana'], ['jerusalen', 'curacion-en-la-piscina-de-jerusalen'],
      ['templo-de-jerusalen', 'curacion-en-la-piscina-de-jerusalen'], ['samaria', 'curacion-de-diez-leprosos'],
      ['jerusalen', 'crucifixion'], ['jerusalen', 'resurreccion'], ['jerusalen', 'pentecostes'],
      ['templo-de-jerusalen', 'presentacion-en-el-templo'],
      ['egipto', 'pascua-de-egipto'], ['horeb', 'zarza-ardiente'], ['monte-sinai', 'alianza-y-ley-en-el-sinai'],
      ['belen', 'uncion-de-david'], ['valle-de-ela', 'combate-de-david-y-goliat']]) {
      await visit(place(from));
      await follow(page.locator('[data-atlas-ficha]'), event(to));
      await reverse(place(from));
    }
    for (const [id, from] of [...['lazarus-bethany', 'martha', 'mary-bethany'].map(id => [id, 'betania-cerca-de-jerusalen']),
      ...['jesus-christ', 'jacob', 'joseph-egypt'].map(id => [id, 'sicar']), ['jesus-christ', 'samaria'],
      ...['joseph-husband', 'john-baptist', 'jesus-christ'].map(id => [id, 'judea']),
      ...['jesus-christ', 'peter', 'andrew', 'thomas', 'nathanael'].map(id => [id, 'mar-de-galilea']),
      ['jesus-christ', 'cafarnaum'], ...['jesus-christ', 'mary-mother', 'philip', 'nathanael'].map(id => [id, 'nazaret']),
      ...['abraham', 'jacob', 'joseph-egypt', 'moses', 'aaron', 'joseph-husband', 'mary-mother', 'jesus-christ'].map(id => [id, 'egipto']),
      ...['peter', 'paul'].map(id => [id, 'jerusalen']),
      ...['anna', 'peter', 'paul'].map(id => [id, 'templo-de-jerusalen']),
      ['elijah', 'horeb'], ['moses', 'horeb'], ['moses', 'monte-sinai'], ['aaron', 'monte-sinai'],
      ['samuel', 'belen'], ...['saul', 'david', 'goliath'].map(id => [id, 'valle-de-ela'])]) {
      await visit(person(id));
      await reverse(place(from));
      await follow(page.locator('[data-atlas-ficha]'), person(id));
    }

    for (const [id, from] of [...['encuentro-con-la-samaritana', 'curacion-en-la-piscina-de-jerusalen', 'curacion-del-ciego-de-nacimiento',
      'confesion-de-pedro', 'curacion-de-diez-leprosos'].map(from => ['jesus-christ', from]), ['peter', 'confesion-de-pedro'],
      ...['moses', 'abraham', 'isaac', 'jacob'].map(id => [id, 'zarza-ardiente']), ...['moses', 'aaron'].map(id => [id, 'alianza-y-ley-en-el-sinai']),
      ...['samuel', 'saul', 'david'].map(id => [id, 'uncion-de-david']), ...['goliath', 'saul', 'david'].map(id => [id, 'combate-de-david-y-goliat'])]) {
      await visit(event(from));
      await follow(page.locator('[data-relation]'), person(id));
      await reverse(event(from));
    }

    // The two mountains stay apart, and a passage that only names the patriarchs does not place them on Horeb.
    for (const [path, other] of [[place('horeb'), place('monte-sinai')], [place('monte-sinai'), place('horeb')], [person('abraham'), place('horeb')],
      [person('aaron'), place('horeb')], [person('aaron'), event('zarza-ardiente')], [place('egipto'), event('alianza-y-ley-en-el-sinai')],
      // Nobody gains a link the passages do not give.
      [person('samuel'), event('combate-de-david-y-goliat')], [person('goliath'), event('uncion-de-david')], [person('david'), place('belen')], [person('saul'), place('belen')], [person('saul'), person('paul')]]) {
      for (const from of [[path, other], [other, path]]) {
        await visit(from[0]);
        assert.equal(await page.locator('[data-atlas-ficha] a[href^="' + from[1] + '"]').count(), 0, from.join(' '));
      }
    }

    for (const edition of ['torres', 'webc']) {
      for (const [id, first, last] of [
        ['judea', 'MAT.2.21', 'MAT.2.23'], ['judea', 'MAT.3.5', 'MAT.3.6'],
        ['judea', 'JHN.4.3', 'JHN.4.4'], ['judea', 'JHN.11.7', 'JHN.11.8'],
        ['judea', 'ACT.1.8', 'ACT.1.8'], ['judea', 'ACT.8.1', 'ACT.8.1'],
        ['samaria', 'ACT.1.8', 'ACT.1.8'], ['samaria', 'ACT.8.1', 'ACT.8.1'],
        ['samaria', 'ACT.9.31', 'ACT.9.31'],
        ['horeb', 'DEU.1.6', 'DEU.1.8'], ['horeb', 'DEU.4.10', 'DEU.4.13'], ['horeb', 'DEU.9.8', 'DEU.9.10'],
        ['jerusalen', 'LUK.18.31', 'LUK.18.33'], ['jerusalen', 'LUK.23.27', 'LUK.23.28'],
        ['jerusalen', 'LUK.24.33', 'LUK.24.35'], ['jerusalen', 'LUK.24.46', 'LUK.24.49'],
        ['jerusalen', 'ACT.2.14', 'ACT.2.15'], ['jerusalen', 'ACT.9.26', 'ACT.9.27'],
        ['templo-de-jerusalen', 'LUK.2.36', 'LUK.2.38'], ['templo-de-jerusalen', 'LUK.19.45', 'LUK.19.48'],
        ['templo-de-jerusalen', 'LUK.24.52', 'LUK.24.53'], ['templo-de-jerusalen', 'JHN.2.13', 'JHN.2.17'],
        ['templo-de-jerusalen', 'ACT.3.1', 'ACT.3.3'], ['templo-de-jerusalen', 'ACT.21.26', 'ACT.21.27'],
      ]) {
        await verse(edition, last, place(id));
        await follow(page.locator('[data-atlas-ficha]'), reader(edition, first));
      }
      for (const [first, last] of [
        ['GEN.12.10', 'GEN.12.13'], ['GEN.41.39', 'GEN.41.43'], ['GEN.46.5', 'GEN.46.7'],
        ['EXO.12.1', 'EXO.12.3'], ['EXO.12.21', 'EXO.12.23'], ['EXO.13.3', 'EXO.13.3'],
        ['HOS.11.1', 'HOS.11.1'], ['MAT.2.19', 'MAT.2.21'], ['ACT.7.9', 'ACT.7.10'],
        ['ACT.7.12', 'ACT.7.15'], ['1KI.19.8', '1KI.19.9'],
      ]) {
        await verse(edition, last, place(first.startsWith('1KI') ? 'horeb' : 'egipto'));
        await follow(page.locator('[data-atlas-ficha]'), reader(edition, first));
      }
      for (const [locator, path, first] of [['1SA.16.3', event('uncion-de-david'), '1SA.16.1'], ['1SA.16.13', event('uncion-de-david'), '1SA.16.12'],
        ['1SA.17.6', event('combate-de-david-y-goliat'), '1SA.17.4'], ['1SA.17.35', event('combate-de-david-y-goliat'), '1SA.17.32'],
        ['1SA.17.50', event('combate-de-david-y-goliat'), '1SA.17.48'], ['1SA.16.4', place('belen'), '1SA.16.4'],
        ['1SA.17.3', place('valle-de-ela'), '1SA.17.2'], ['1SA.21.9', place('valle-de-ela'), '1SA.21.9'],
        ['1SA.16.5', person('samuel'), '1SA.16.1'], ['1SA.16.12', person('samuel'), '1SA.16.12'], ['1SA.16.2', person('saul'), '1SA.16.1'],
        ['1SA.17.2', person('saul'), '1SA.17.2'], ['1SA.17.11', person('saul'), '1SA.17.8'], ['1SA.17.33', person('saul'), '1SA.17.32'],
        ['1SA.17.10', person('goliath'), '1SA.17.4'], ['1SA.21.9', person('goliath'), '1SA.21.9']]) {
        await verse(edition, locator, path);
        await follow(page.locator('[data-atlas-ficha]'), reader(edition, first));
      }
      // Verses outside the ranges, the other Goliath verse and the Saul of Acts stay without a link.
      for (const [locator, path] of [['1SA.16.6', event('uncion-de-david')], ['1SA.16.11', event('uncion-de-david')], ['1SA.17.1', place('valle-de-ela')],
        ['1SA.17.12', place('belen')], ['1SA.16.12', place('belen')], ['1SA.17.23', person('goliath')],
        ['1SA.17.40', event('combate-de-david-y-goliat')], ['1SA.17.52', event('combate-de-david-y-goliat')],
        ['2SA.21.19', person('goliath')], ['ACT.13.9', person('saul')]]) {
        await visit(reader(edition, locator));
        assert.equal(await page.locator('[data-passage="' + locator + '"] a[href="' + path + '"]').count(), 0, locator);
      }
      for (const [locator, path, first] of [['EXO.3.6', event('zarza-ardiente'), 'EXO.3.1'], ['EXO.3.1', place('horeb'), 'EXO.3.1'],
        ['EXO.19.18', event('alianza-y-ley-en-el-sinai'), 'EXO.19.16'], ['EXO.20.3', event('alianza-y-ley-en-el-sinai'), 'EXO.20.1'],
        ['EXO.20.17', event('alianza-y-ley-en-el-sinai'), 'EXO.20.8'], ['EXO.24.7', event('alianza-y-ley-en-el-sinai'), 'EXO.24.3'],
        ['EXO.24.12', event('alianza-y-ley-en-el-sinai'), 'EXO.24.12'], ['EXO.19.20', place('monte-sinai'), 'EXO.19.16'],
        ['EXO.24.16', place('monte-sinai'), 'EXO.24.15'], ['EXO.4.16', person('aaron'), 'EXO.4.14'], ['EXO.4.30', person('aaron'), 'EXO.4.27'],
        ['EXO.19.24', person('aaron'), 'EXO.19.24'], ['EXO.24.14', person('aaron'), 'EXO.24.14']]) {
        await verse(edition, locator, path);
        await follow(page.locator('[data-atlas-ficha]'), reader(edition, first));
      }
      // The desert, the verses left out and Torres Amat's Horeb in Exodus 4:27 have no place or event link.
      for (const [locator, path] of [['EXO.19.1', place('monte-sinai')], ['EXO.19.1', place('egipto')], ['EXO.3.7', event('zarza-ardiente')], ['EXO.4.27', place('horeb')],
        ['EXO.20.18', event('alianza-y-ley-en-el-sinai')], ['EXO.24.9', event('alianza-y-ley-en-el-sinai')], ['EXO.24.13', place('monte-sinai')], ['EXO.3.6', person('aaron')]]) {
        await visit(reader(edition, locator));
        assert.equal(await page.locator('[data-passage="' + locator + '"] a[href="' + path + '"]').count(), 0, locator);
      }
      // Each new range, from the reader to its ficha and back to the reader.
      for (const [locator, id, first] of [['JHN.4.7', 'encuentro-con-la-samaritana', 'JHN.4.5'], ['JHN.4.14', 'encuentro-con-la-samaritana', 'JHN.4.10'],
        ['JHN.4.18', 'encuentro-con-la-samaritana', 'JHN.4.16'], ['JHN.4.26', 'encuentro-con-la-samaritana', 'JHN.4.20'],
        ['JHN.4.29', 'encuentro-con-la-samaritana', 'JHN.4.27'], ['JHN.4.42', 'encuentro-con-la-samaritana', 'JHN.4.39'],
        ['JHN.5.8', 'curacion-en-la-piscina-de-jerusalen', 'JHN.5.1'], ['JHN.5.16', 'curacion-en-la-piscina-de-jerusalen', 'JHN.5.10'],
        ['JHN.9.7', 'curacion-del-ciego-de-nacimiento', 'JHN.9.1'], ['JHN.9.11', 'curacion-del-ciego-de-nacimiento', 'JHN.9.8'],
        ['JHN.9.17', 'curacion-del-ciego-de-nacimiento', 'JHN.9.13'], ['JHN.9.22', 'curacion-del-ciego-de-nacimiento', 'JHN.9.18'],
        ['JHN.9.25', 'curacion-del-ciego-de-nacimiento', 'JHN.9.24'], ['JHN.9.34', 'curacion-del-ciego-de-nacimiento', 'JHN.9.30'],
        ['JHN.9.38', 'curacion-del-ciego-de-nacimiento', 'JHN.9.35'], ['MAT.16.16', 'confesion-de-pedro', 'MAT.16.13'],
        ['MRK.8.29', 'confesion-de-pedro', 'MRK.8.27'], ['LUK.9.20', 'confesion-de-pedro', 'LUK.9.18'],
        ['LUK.17.14', 'curacion-de-diez-leprosos', 'LUK.17.11'], ['LUK.17.19', 'curacion-de-diez-leprosos', 'LUK.17.15']]) {
        await verse(edition, locator, event(id));
        await follow(page.locator('[data-relation]'), reader(edition, first));
      }
      for (const [locator, id, first] of [['JHN.4.29', 'sicar', 'JHN.4.28'], ['JHN.5.2', 'jerusalen', 'JHN.5.1'],
        ['JHN.5.14', 'templo-de-jerusalen', 'JHN.5.14'], ['LUK.17.11', 'samaria', 'LUK.17.11']]) {
        await verse(edition, locator, place(id));
        await follow(page.locator('[data-atlas-ficha]'), reader(edition, first));
      }
      // Verses outside the events, and names the texts do not support, stay without a link.
      for (const [locator, path] of [['JHN.4.35', event('encuentro-con-la-samaritana')], ['JHN.5.17', event('curacion-en-la-piscina-de-jerusalen')],
        ['MAT.16.21', event('confesion-de-pedro')], ['LUK.9.22', event('confesion-de-pedro')], ['JHN.4.12', person('jacob')],
        ['JHN.5.2', place('betsaida')], ['JHN.9.7', place('jerusalen')], ['LUK.17.12', place('samaria')]]) {
        await visit(reader(edition, locator));
        assert.equal(await page.locator('[data-passage="' + locator + '"] a[href="' + path + '"]').count(), 0, locator);
      }
      for (const [locator, id] of [['JHN.11.3', 'betania-cerca-de-jerusalen'], ['JHN.11.20', 'betania-cerca-de-jerusalen'],
        ['JHN.12.2', 'betania-cerca-de-jerusalen'], ['LUK.19.29', 'betania-cerca-de-jerusalen'], ['MRK.11.11', 'betania-cerca-de-jerusalen'],
        ['MRK.11.11', 'jerusalen'], ['MAT.21.10', 'jerusalen'], ['JHN.12.13', 'jerusalen'], ['JHN.4.50', 'cana'], ['JHN.4.47', 'cafarnaum']]) {
        await verse(edition, locator, place(id));
        await follow(page.locator('[data-atlas-ficha]'), reader(edition, { 'JHN.11.3': 'JHN.11.1', 'JHN.11.20': 'JHN.11.18', 'JHN.12.2': 'JHN.12.1',
          'JHN.12.13': 'JHN.12.12', 'JHN.4.50': 'JHN.4.46', 'JHN.4.47': 'JHN.4.46' }[locator] ?? locator));
      }
      for (const [locator, id, first] of [['JHN.4.6', 'sicar', 'JHN.4.5'], ['JHN.4.42', 'sicar', 'JHN.4.39'], ['JHN.4.7', 'samaria', 'JHN.4.5'],
        ['MAT.4.20', 'mar-de-galilea', 'MAT.4.18'], ['MRK.1.18', 'mar-de-galilea', 'MRK.1.16'], ['JHN.21.2', 'mar-de-galilea', 'JHN.21.1'],
        ['MAT.4.13', 'cafarnaum', 'MAT.4.13'], ['JHN.6.17', 'cafarnaum', 'JHN.6.16'], ['MAT.4.13', 'nazaret', 'MAT.4.13'],
        ['LUK.2.51', 'nazaret', 'LUK.2.51'], ['JHN.1.46', 'nazaret', 'JHN.1.45']]) {
        await verse(edition, locator, place(id));
        await follow(page.locator('[data-atlas-ficha]'), reader(edition, first));
      }
      // Verses that do not support the place stay without its link.
      for (const [locator, id] of [['LUK.9.10', 'betsaida'], ['JHN.4.50', 'cafarnaum'], ['JHN.11.38', 'betania-cerca-de-jerusalen'], ['MRK.11.11', 'templo-de-jerusalen'],
        ['JHN.4.8', 'sicar'], ['JHN.4.43', 'sicar'], ['JHN.6.17', 'mar-de-galilea'], ['MAT.4.21', 'mar-de-galilea'], ['JHN.6.19', 'cafarnaum']]) {
        await visit(reader(edition, locator));
        assert.equal(await page.locator('[data-passage="' + locator + '"] a[href="' + place(id) + '"]').count(), 0, locator);
      }
      await verse(edition, 'JHN.11.16', event('resurreccion-de-lazaro'));
      await follow(page.locator('[data-atlas-ficha]'), person('lazarus-bethany'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'JHN.12.9'));
      await verse(edition, 'JHN.11.16', person('thomas'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'JHN.20.24'));
      await verse(edition, 'JHN.12.3', event('uncion-en-betania'));
      await follow(page.locator('[data-atlas-ficha]'), person('mary-bethany'));
      await verse(edition, 'LUK.10.40', person('martha'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'JHN.11.20'));
      await verse(edition, 'LUK.19.2', event('encuentro-con-zaqueo'));
      await follow(page.locator('[data-atlas-ficha]'), person('zacchaeus'));
      await verse(edition, 'LUK.19.2', place('jerico'));
      await follow(page.locator('[data-atlas-ficha]'), event('curacion-de-bartimeo'));
      await follow(page.locator('[data-atlas-ficha]'), person('bartimaeus'));
      await follow(page.locator('[data-relation]'), reader(edition, 'MRK.10.46'));
      await verse(edition, 'MAT.20.30', place('jerico'));
      await verse(edition, 'JHN.11.54', place('efrain'));
      await verse(edition, 'LUK.19.29', place('betfage'));
      await follow(page.locator('[data-atlas-ficha]'), event('entrada-en-jerusalen'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'JHN.12.12'));
      // Homonyms and unnamed people stay without a link to the new fichas.
      for (const [locator, path] of [['LUK.16.20', person('lazarus-bethany')], ['LUK.18.35', person('bartimaeus')],
        ['MRK.11.1', place('betfage')], ['JHN.20.11', person('mary-bethany')], ['LUK.10.38', place('betania-cerca-de-jerusalen')]]) {
        await visit(reader(edition, locator));
        assert.equal(await page.locator('[data-passage="' + locator + '"] a[href="' + path + '"]').count(), 0, locator);
      }
      await verse(edition, 'MRK.5.22', event('hija-de-jairo'));
      await follow(page.locator('[data-atlas-ficha]'), person('jairus'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'LUK.8.41'));
      await verse(edition, 'LUK.8.2', person('mary-magdalene'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'JHN.20.11'));
      await verse(edition, 'LUK.8.3', person('joanna'));
      await verse(edition, 'LUK.8.3', person('susanna'));
      await verse(edition, 'MAT.9.9', person('matthew'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'ACT.1.13'));
      await verse(edition, 'LUK.7.11', place('nain'));
      await follow(page.locator('[data-atlas-ficha]'), event('hijo-de-la-viuda-de-nain'));
      if (await page.locator('[data-related] summary').count()) await page.locator('[data-related] summary').click();
      await follow(page.locator('[data-related]'), place('nain'));
      await verse(edition, 'JHN.4.50', event('hijo-de-un-funcionario-real'));
      await verse(edition, 'MRK.4.39', event('tempestad-calmada'));
      await verse(edition, 'JHN.6.8', event('multiplicacion-para-cinco-mil'));
      await follow(page.locator('[data-atlas-ficha]'), person('philip'));
      await verse(edition, 'MAT.14.30', event('jesus-camina-sobre-el-mar'));
      await follow(page.locator('[data-atlas-ficha]'), person('peter'));
      await verse(edition, 'MRK.6.53', place('genesaret'));
      await verse(edition, 'LUK.10.13', place('corozain'));
      await verse(edition, 'MAT.4.18', event('llamada-junto-al-mar'));
      await follow(page.locator('[data-atlas-ficha]'), person('andrew'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'JHN.6.8'));
      await verse(edition, 'MRK.3.17', person('james-zebedee'));
      await verse(edition, 'MRK.3.17', person('john-zebedee'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'MAT.17.1'));
      await verse(edition, 'JHN.1.44', place('betsaida'));
      await follow(page.locator('[data-atlas-ficha]'), event('primeros-discipulos-segun-juan'));
      await follow(page.locator('[data-atlas-ficha]'), person('nathanael'));
      await verse(edition, 'JHN.2.1', event('bodas-de-cana'));
      if (await page.locator('[data-related] summary').count()) await page.locator('[data-related] summary').click();
      await follow(page.locator('[data-related]'), place('cana'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'JHN.4.46'));
      await verse(edition, 'JHN.3.9', event('dialogo-con-nicodemo'));
      await follow(page.locator('[data-atlas-ficha]'), person('nicodemus'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'JHN.19.39'));
      await verse(edition, 'JHN.4.5', place('sicar'));
      await verse(edition, 'LUK.4.9', event('tentaciones-de-jesus'));
      await verse(edition, 'LUK.1.39', event('visitacion'));
      await follow(page.locator('[data-atlas-ficha]'), person('elizabeth'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'LUK.1.41'));
      await verse(edition, 'MAT.1.16', person('joseph-husband'));
      await follow(page.locator('[data-atlas-ficha]'), reader(edition, 'MAT.1.16'));
      await verse(edition, 'MAT.2.13', place('egipto'));
      await follow(page.locator('[data-atlas-ficha]'), event('huida-a-egipto'));
      const flightRelated = page.locator('[data-related] summary');
      if (await flightRelated.count()) await flightRelated.click();
      await follow(page.locator('[data-related]'), place('egipto'));
      await verse(edition, 'LUK.2.27', place('templo-de-jerusalen'));
      await follow(page.locator('[data-atlas-ficha]'), event('presentacion-en-el-templo'));
      await follow(page.locator('[data-atlas-ficha]'), person('simeon'));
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
