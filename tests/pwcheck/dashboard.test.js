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

async function dashboard(t, hash = '', { findings = current, graveyard = removed, failedPath = '' } = {}) {
  const page = await browser.newPage({ offline: true });
  t.after(() => page.close());
  page.setDefaultTimeout(5000);
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (url.pathname === failedPath) return route.fulfill({ status: 503 });
    switch (url.pathname) {
      case '/data/findings.json': return route.fulfill({ json: findings });
      case '/data/removed.json': return route.fulfill({ json: graveyard });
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

test('category rankings break ties alphabetically at the two-chip cutoff and keep group order', async t => {
  const records = [
    { ...lease, category: 'tax', finding: 'Tax increased' },
    { ...lease, finding: 'Warehouse rent increased' },
    debt,
    { ...lease, finding: 'Office rent increased' },
  ];
  const page = await dashboard(t, '', { findings: {
    meta: { display_tickers: 1, display_findings: 4, categories: { tax: 1, leases: 2, debt: 1 } },
    tickers: [{ ticker: 'ABC', display_count: 4, findings_scored: 4, findings: records }],
  } });
  const card = page.locator('.ticker-card');
  await card.waitFor();
  assert.deepEqual(await card.locator('.chip').allTextContents(), ['leases', 'debt']);
  assert.deepEqual(await page.locator('#category option').allTextContents(), [
    'All categories', 'leases (2)', 'debt (1)', 'tax (1)',
  ]);

  await card.click();
  await page.locator('#detail').waitFor();
  const groups = page.locator('#detail details.group');
  assert.deepEqual(await groups.locator('summary .chip').allTextContents(), ['leases', 'debt', 'tax']);
  assert.deepEqual(await groups.locator('summary .count').allTextContents(), ['(2)', '(1)', '(1)']);
  assert.deepEqual(await groups.first().locator('.finding-text').allTextContents(), [
    'Warehouse rent increased', 'Office rent increased',
  ]);
});

test('filtered findings retain ticker and record order and show numeric values without rounding', async t => {
  const page = await dashboard(t, '#/?q=increased&cat=leases', { findings: {
    meta: { display_tickers: 2, display_findings: 5, categories: { leases: 4, debt: 1 } },
    tickers: [
      { ticker: 'XYZ', display_count: 3, findings_scored: 3, findings: [
        { ...lease, finding: 'Warehouse rent increased', numbers_covered: [-2.675, 0] },
        debt,
        { ...lease, finding: 'Office rent increased', numbers_covered: [2.675] },
      ] },
      { ticker: 'ABC', display_count: 2, findings_scored: 2, findings: [
        { ...lease, finding: 'Rent decreased' },
        { ...lease, finding: 'Annual rent increased', numbers_covered: [0.0049] },
      ] },
    ],
  } });
  const results = page.locator('#results');
  await results.waitFor();
  assert.equal(await page.textContent('#result-count'), '3 findings across all tickers');
  assert.deepEqual(await results.locator('.finding-text').allTextContents(), [
    'Warehouse rent increased', 'Office rent increased', 'Annual rent increased',
  ]);
  assert.deepEqual(await results.locator('.numbers li').allTextContents(), ['-2.675', '0', '2.675', '0.0049']);
});

test('current and removed figures keep zero, signs and exact decimal precision', async t => {
  const amounts = ['0.00', '-0.005', '1.005', '9007199254740993.01'];
  const record = { ...lease, numbers_covered: amounts };
  const page = await dashboard(t, '#/ABC', {
    findings: {
      ...current,
      tickers: [{ ...current.tickers[0], findings: [record, debt] }],
    },
    graveyard: {
      tickers: [{ ticker: 'ABC', findings: [{ ...record, closest_current: null }] }],
    },
  });
  const card = page.locator('#detail .finding').filter({ hasText: lease.finding });
  await card.waitFor();
  assert.deepEqual(await card.locator('.numbers li').allTextContents(), amounts);

  await page.goto(origin + '/#/graveyard');
  await page.locator('#graveyard').waitFor();
  assert.deepEqual(await page.locator('#graveyard .numbers li').allTextContents(), amounts);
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

test('live status suppresses consecutive equal counts but announces a returning count', async t => {
  const page = await dashboard(t);
  const status = page.locator('#live-status');
  await status.filter({ hasText: '2 findings across 1 ticker' }).waitFor({ state: 'attached' });
  await page.clock.install();
  // Rewriting identical text can trigger another announcement, so observe DOM writes.
  const announcements = await status.evaluateHandle(element => {
    const messages = [];
    new MutationObserver(() => messages.push(element.textContent))
      .observe(element, { childList: true, characterData: true, subtree: true });
    return messages;
  });

  for (const query of ['rent', 'interest', 'increased', 'rent']) {
    await page.fill('#search', query);
    await page.clock.fastForward(1000);
  }
  assert.deepEqual(await announcements.jsonValue(), [
    '1 finding across all tickers',
    '2 findings across all tickers',
    '1 finding across all tickers',
  ]);
});

test('timestamp searches round-trip a UTC offset and show verbatim date/time evidence', async t => {
  const timestamp = '2024-02-29T23:45:00+05:30';
  const datedLease = {
    ...lease,
    finding: `Lease renewed at ${timestamp}`,
    quote: `Renewed at | ${timestamp}\nEffective date | 2024-03-01`,
  };
  const page = await dashboard(t, '', { findings: {
    ...current,
    tickers: [{ ...current.tickers[0], findings: [datedLease, debt] }],
  } });
  await page.locator('#ticker-grid').waitFor();
  await page.fill('#search', timestamp);
  await page.locator('#results').waitFor();
  assert.equal(new URLSearchParams(new URL(page.url()).hash.split('?')[1]).get('q'), timestamp);

  await page.reload();
  await page.locator('#results').waitFor();
  assert.equal(await page.inputValue('#search'), timestamp);
  assert.deepEqual(await page.locator('#results .finding-text').allTextContents(), [datedLease.finding]);
  await page.locator('#results .expand').click();
  assert.equal(await page.locator('#results blockquote').textContent(), datedLease.quote);
});

test('empty Graveyard reports zero totals and clears current category options', async t => {
  const page = await dashboard(t, '#/graveyard', { graveyard: { tickers: [] } });
  await page.locator('#empty').waitFor();
  assert.equal(await page.textContent('#result-count'),
    '0 removed disclosures across 0 tickers · 0 true ghosts with no counterpart');
  assert.deepEqual(await page.locator('#category option').allTextContents(), ['All categories']);
  assert.equal(await page.locator('#graveyard .grave').count(), 0);
});

test('Graveyard distinguishes missing counterparts from current matches', async t => {
  const page = await dashboard(t, '#/graveyard');
  await page.locator('#graveyard').waitFor();
  assert.match(await page.textContent('#result-count'), /2 removed disclosures.*1 true ghost/);
  assert.equal(await page.locator('.ghost .label').textContent(), 'True ghost');
  assert.equal(await page.locator('.afterlife .finding-text').textContent(), 'Interest decreased');
});

test('Graveyard keeps separate source records with shared claim IDs in input order', async t => {
  const records = [
    { finding: 'Lease renewal in March', quote: 'Renewed 2026-03-15', char_offset: 200 },
    { finding: 'Lease renewal in January', quote: 'Renewed 2026-01-15', char_offset: 10 },
    { finding: 'Lease renewal in February', quote: 'Renewed 2026-02-15', char_offset: 100 },
  ].map(record => ({ ...lease, claim_ids: ['a'], closest_current: null, ...record }));
  const page = await dashboard(t, '#/graveyard?q=renewal', { graveyard: {
    tickers: [{ ticker: 'ABC', removed_count: 3, findings: records }],
  } });
  await page.locator('#graveyard').waitFor();

  assert.equal(await page.textContent('#result-count'), '3 removed disclosures of 3');
  const cards = page.locator('#graveyard .grave');
  assert.deepEqual(await cards.locator('.finding-text').allTextContents(), records.map(record => record.finding));
  assert.deepEqual(await cards.locator('blockquote').allTextContents(), records.map(record => record.quote));
});

for (const [hash, file] of [['#/', 'findings.json'], ['#/graveyard', 'removed.json']]) {
  test(`reports a failed load of ${file}`, async t => {
    const page = await dashboard(t, hash, { failedPath: '/data/' + file });
    await page.locator('#error').waitFor();
    assert.ok((await page.textContent('#error')).includes(`data/${file} (HTTP 503)`));
  });
}
