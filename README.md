# Haunted Earnings — Kiroween 2026 Costume Contest

A Halloween-themed interactive dashboard for SEC 10-Q quarter-over-quarter
diffs. 449 quote-verified findings across 20 tickers, each with its verbatim
source quote, accession, and character offset. Static site — no backend, no
login, no API keys.

Live demo: https://homxh.github.io/haunted-earnings/

## Quick start

Built with Kiro. It is a static site with no build step: open `index.html` in
a browser, or serve the repo root with any static file server.

## Data source and export

The dashboard reads `data/findings.json` and `data/removed.json` directly.
The [project notes](.kiro/steering/product.md) identify DomSect Extract API
as the upstream extraction pipeline. This repository contains no exporter
or script to regenerate these files. Run `python3 scripts/validate_data.py`
to check both datasets against the [data rules](data/DATA-README.md).

## Offline tests and CI

Start in the repository root. To match CI, use Python 3.12 and Node.js 24.

The validator tests use only the Python standard library. They check the
local datasets, invalid inputs and the validator's command-line behavior.

```sh
python3 -B -m unittest discover -s tests
```

For the dashboard tests, install Playwright and Chromium once while online.
On Linux systems missing browser libraries, use
`npx playwright install --with-deps chromium` for the Chromium step, as CI does.

```sh
cd tests/pwcheck
npm install --no-package-lock
npx playwright install chromium
cd ../..
```

Run the dashboard suite from the repository root. Playwright intercepts
requests in offline Chromium and serves local assets, test data and simulated
errors. No web server is required.

```sh
node --test tests/pwcheck/dashboard.test.js
```

The [Offline tests workflow](.github/workflows/ci.yml) runs both suites on
Ubuntu 24.04 for pushes and pull requests. Open **Actions → Offline tests**
on GitHub and select a run to see the setup and test logs.

The separate [`npm test` checks](tests/pwcheck/README.md) require a local server.

## Validate findings

Run the [validator](scripts/validate_data.py) from the repository root with
Python 3. It checks required fields and record counts offline.

```sh
python3 scripts/validate_data.py                          # Both bundled datasets
python3 scripts/validate_data.py findings.json            # Findings only
python3 scripts/validate_data.py findings.json removed.json  # Both custom files
```

The command prints `OK` for each dataset that passes. It exits with status 0
on success or 1 on a load or validation error. If findings fail, the command
stops before checking removed disclosures.

### What passes and fails

Save this passing example as `findings.json` in the repository root and run
the findings-only command above.

```json
{
  "meta": {"display_tickers": 1, "display_findings": 1},
  "tickers": [{
    "ticker": "ABC",
    "display_count": 1,
    "findings": [{
      "claim_ids": ["a", "a"],
      "filing_date": "2025-02-29",
      "finding": "Lease renewed",
      "category": "leases",
      "quote": "Our lease was renewed.",
      "accession": "sample",
      "char_offset": 0,
      "numbers_covered": [10, "N/A", null]
    }]
  }]
}
```

The [validator tests](tests/test_validate_data.py) cover these behaviors
for both current and removed disclosures. Duplicate `claim_ids` appear in
diagnostics as `a,a`. The validator ignores `filing_date`, even for an
impossible date like February 29, 2025. It checks that `numbers_covered`
is a list but allows non-numeric entries.

Try each edit separately on the example above.

| Replace one field with | Expected diagnostic |
| --- | --- |
| `"quote": ""` | `FAIL: ABC a,a: 'quote' missing or empty` |
| `"numbers_covered": "N/A"` | `FAIL: ABC a,a: 'numbers_covered' is not a list` |

## What's in here

| Path | What it is |
| --- | --- |
| `data/findings.json` | Display dataset: 20 tickers, 449 findings (399 KB) |
| `data/DATA-README.md` | Provenance, coverage, categories, data rules |
| `.kiro/specs/haunted-earnings/requirements.md` | EARS-style requirements (6 requirements) |
| `.kiro/specs/haunted-earnings/design.md` | Architecture, data model, visual design, testing |
| `.kiro/specs/haunted-earnings/tasks.md` | Implementation plan, 8 sections, checkboxed |
| `.kiro/steering/product.md` | Product + data-integrity steering for Kiro |

Footnote-diff data for research use — not investment advice.
