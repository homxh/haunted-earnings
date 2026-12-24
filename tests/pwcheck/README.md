# Playwright checks

Headless Chromium checks for the section 7 verification pass in
`.kiro/specs/haunted-earnings/tasks.md`: ticker cards and counts, category
filters, search, detail view and quotes, back/forward, deep links, responsive
columns (1440, 1000, 360 px) and the load error state.

## Run

After [installing Playwright and Chromium](../../README.md#offline-tests-and-ci),
serve the site from the repository root:

```
python3 -m http.server 8123 --bind 127.0.0.1
```

In a second terminal, run `check.js` from the repository root:

```
npm --prefix tests/pwcheck test
```

Check every result for `PASS` or `FAIL`. A failed assertion can still produce
a zero exit status.

## Troubleshooting

- **Connection refused.** Keep the server running. If using another port,
  include the trailing slash in `BASE_URL`, for example
  `BASE_URL=http://127.0.0.1:8000/ npm --prefix tests/pwcheck test`.
- **Missing data after an interrupted run.** The error checks temporarily
  rename `data/findings.json` and `data/removed.json` one at a time. Once
  the script stops, restore any missing file by removing the `.bak` suffix
  from its backup in `data/`.
