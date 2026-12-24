const assert = require('node:assert/strict');
const path = require('node:path');
const { before, after, test } = require('node:test');
const { chromium } = require('playwright');

const root = path.resolve(__dirname, '../..');
const origin = 'https://dashboard.invalid';
const lease = {
  category: 'leases', finding: 'Rent increased', quote: 'Rent | 10',
  accession: 'sample', char_offset: 0, numbers_covered: [10],
};
const debt = { ...lease, category: 'debt', finding: 'Interest increased' };
const current = {
  meta: { display_tickers: 1, display_findings: 2, categories: { leases: 1, debt: 1 } },
  tickers: [{ ticker: 'ABC', display_count: 2, findings_scored: 2, findings: [lease, debt] }],
};
const removed = {
  tickers: [{ ticker: 'ABC', findings: [
    { ...lease, closest_current: null },
    { ...debt, closest_current: { finding: 'Interest decreased' } },
  ] }],
};

let browser;
before(async () => { browser = await chromium.launch(); });
after(async () => { await browser?.close(); });

async function dashboard(t, hash = '', failedPath = '') {
  const page = await browser.newPage({ offline: true });
  t.after(() => page.close());
  page.setDefaultTimeout(5000);
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (url.pathname === failedPath) return route.fulfill({ status: 503 });
    switch (url.pathname) {
      case '/data/findings.json': return route.fulfill({ json: current });
      case '/data/removed.json': return route.fulfill({ json: removed });
      case '/': return route.fulfill({ path: path.join(root, 'index.html') });
      case '/assets/style.css':
      case '/assets/app.js':
      case '/favicon.svg':
        return route.fulfill({ path: path.join(root, url.pathname) });
      default: return route.abort();
    }
  });
  await page.goto(origin + '/' + hash);
  return page;
}

test('ticker detail groups findings and toggles verbatim source evidence', async t => {
  const page = await dashboard(t);
  await page.locator('.ticker-card').click();
  await page.locator('#detail').waitFor();
  assert.equal(new URL(page.url()).hash, '#/ABC');
  assert.equal(await page.locator('#detail details.group').count(), 2);
  const card = page.locator('#detail .finding').filter({ hasText: lease.finding });
  const toggle = card.locator('.expand');
  await toggle.click();
  assert.equal(await card.locator('blockquote').textContent(), lease.quote);
  assert.deepEqual(await card.locator('dd').allTextContents(), [lease.accession, '0']);
  await toggle.click();
  assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
  assert.equal(await card.locator('blockquote').count(), 0);
});

test('deep links combine case-insensitive search with a category and clear resets the grid', async t => {
  const page = await dashboard(t, '#/?q=INCREASED&cat=leases');
  await page.locator('#results').waitFor();
  assert.deepEqual(await page.locator('#results .finding-text').allTextContents(), [lease.finding]);
  await page.fill('#search', 'interest');
  await page.locator('#empty').waitFor();
  await page.click('#clear');
  await page.locator('#ticker-grid').waitFor();
  assert.equal(await page.inputValue('#category'), '');
  assert.equal(await page.inputValue('#search'), '');
});

test('Graveyard distinguishes missing counterparts from current matches', async t => {
  const page = await dashboard(t, '#/graveyard');
  await page.locator('#graveyard').waitFor();
  assert.match(await page.textContent('#result-count'), /2 removed disclosures.*1 true ghost/);
  assert.equal(await page.locator('.ghost .label').textContent(), 'True ghost');
  assert.equal(await page.locator('.afterlife .finding-text').textContent(), 'Interest decreased');
});

for (const [hash, file] of [['#/', 'findings.json'], ['#/graveyard', 'removed.json']]) {
  test(`reports a failed load of ${file}`, async t => {
    const page = await dashboard(t, hash, '/data/' + file);
    await page.locator('#error').waitFor();
    assert.ok((await page.textContent('#error')).includes(`data/${file} (HTTP 503)`));
  });
}
