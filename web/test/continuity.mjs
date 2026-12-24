// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';

export async function checkContinuity(page, base, synthetic = false) {
  const index = base + '/deep/';
  const leaf = synthetic ? 's73.syn.jhn.002.003.004' : 's73.ref.gen.004';
  const chapter = synthetic ? 's73.syn.gen' : 's73.ref.gen.003';
  const back = page.locator('a.back');
  async function checkTarget(id) {
    await page.waitForURL(index + '#' + id);
    await page.waitForFunction(id => {
      const target = document.getElementById(id);
      const rect = target.getBoundingClientRect();
      return rect.top >= -1 && rect.top < innerHeight && !target.closest('details:not([open])')
        && !target.querySelector(':scope > details:not([open])');
    }, id);
  }
  async function change(hash) {
    await page.evaluate(hash => { location.hash = hash; }, hash);
    await page.waitForURL(url => url.hash === '#' + hash);
  }
  const checkLink = id => page.locator(`a.back[href="/deep/#${id}"]`).waitFor();

  await page.goto(index + '#book-psa');
  await checkTarget('book-psa');
  await page.goto(index + '#' + leaf);
  await checkTarget(leaf);
  await change('book-psa');
  await checkTarget('book-psa');
  const summary = page.locator('#book-psa > summary');
  await summary.press('Enter');
  assert(!await page.locator('#book-psa .index-editions').isVisible());
  await change('%ZZ');
  await change('unknown');
  assert(!await page.locator('#book-psa .index-editions').isVisible());
  await change('book-gen');
  await checkTarget('book-gen');
  await page.goBack();
  await page.waitForURL(index + '#unknown');
  await page.goForward();
  await checkTarget('book-gen');
  await page.goto(base + '/read/webc/gen/#chapter-1');
  await checkLink(chapter);
  await change('GEN.1.1');
  await checkLink('book-gen');
  await page.goBack();
  await checkLink(chapter);
  await page.goForward();
  await checkLink('book-gen');
  if (!synthetic) {
    await change('GEN.2.1');
    await checkLink(leaf);
    await change('GEN.2.2');
    await checkLink('book-gen');
    await change('chapter-2');
    await checkLink('book-gen');
    await change('GEN.2.1');
    await checkLink(leaf);
    await change('%ZZ');
    await checkLink('book-gen');
    await change('GEN.2.1');
    await checkLink(leaf);
  } else {
    await change('chapter-1');
    await checkLink(chapter);
  }
  await back.click();
  await checkTarget(synthetic ? chapter : leaf);
  if (!synthetic) {
    for (const [path, id] of [
      ['webc/lam/#chapter-1', 'book-lam'],
      ['webc/psa/#chapter-4', 's73.ref.psa.065'],
      ['webc/psa/#PSA.4.u11906', 's73.ref.psa.065'],
      ['torres/psa/#PSA.22.1', 'book-psa'],
      ['torres/est/#ESG.16.1', 'book-est'],
      ['torres/dan/#DAG.1.1', 'book-dan'],
    ]) {
      await page.goto(base + '/read/' + path);
      assert.equal(await back.getAttribute('href'), '/deep/#' + id);
      assert(await page.locator(':target').count(), path);
    }
  }
  console.log('Canonical continuity, nested fragments, history and keyboard passed.');
}
