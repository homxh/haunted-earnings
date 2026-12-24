# Data — Haunted Earnings

## What is in `findings.json`

The display dataset for the dashboard: **449 findings across 20 tickers**,
consolidated from the trimmed per-ticker files of the Gate 2 sample run.

- **Source run**: 2026-11-11, telecom DeepSeek `deepseek-v4.1-flash`,
  23 ticker pairs, 92 calls, 2,001 claims verified with 0 digital errors.
- **Coverage**: Q3 2026 10-Q vs prior-quarter 10-Q, quarter-over-quarter
  footnote / MD&A diffs.

## Export schema

Both files contain a JSON object with two required fields, `meta` (object)
and `tickers` (array of objects). Types below describe the bundled exports.
**Required** means the [validator](../scripts/validate_data.py) checks the
field or relies on its presence. **Optional** means it can be omitted for
validation. The [dashboard](../assets/app.js) also needs a string `ticker`
for each symbol and `meta.categories` in `findings.json` for filtering.

### Metadata and ticker records

| File | Field | JSON type | Required | Meaning |
| --- | --- | --- | --- | --- |
| Both | `tickers[].findings` | array of objects | Yes | Records for one ticker |
| Both | `tickers[].ticker` | string | No | Symbol used for navigation and search |
| Both | `meta.project`, `meta.source`, `meta.note` | string | No | Project, run and dataset notes |
| Findings | `meta.display_tickers` | integer | Yes | Length of `tickers` |
| Findings | `meta.display_findings` | integer | Yes | Sum of all findings array lengths |
| Findings | `tickers[].display_count` | integer | Yes | Length of this ticker's findings array |
| Findings | `meta.categories` | object | No | Category names mapped to integer display counts |
| Findings | `meta.full_findings_scored`, `meta.full_pairs` | integer | No | Scored findings and filing pairs in the full run |
| Findings | `meta.coverage`, `meta.full_source_file`, `meta.disclaimer` | string | No | Period, source reference and research notice |
| Findings | `tickers[].analyst` | string | No | Analyst label |
| Findings | `tickers[].claims_current`, `tickers[].claims_prior`, `tickers[].claims_total` | integer | No | Claim counts by quarter and combined |
| Findings | `tickers[].findings_scored`, `tickers[].removed_deduped` | integer | No | Scored and deduplicated removed counts |
| Removed | `tickers[].removed_count` | integer | Yes | Length of this ticker's findings array |
| Removed | `meta.removed_findings` | integer | Yes | Sum of all removed findings array lengths |
| Removed | `meta.no_counterpart` | integer | Yes | Records with explicit `closest_current: null` |
| Removed | `meta.unjoined` | integer | No | Records without a quote join |

Empty arrays are valid with matching totals. Each duplicate record counts
separately. The validator compares counts by equality without checking
their types. When checking both files, the CLI uses a nonempty
`meta.categories` from `findings.json` to check removed category names only.

### Each record in `tickers[].findings`

| File | Field | JSON type | Required | Meaning or check |
| --- | --- | --- | --- | --- |
| Both | `finding` | string | Yes | Nonblank disclosure summary |
| Both | `category` | string | Yes | Nonblank classification |
| Both | `quote` | string | Yes | Nonblank verbatim filing excerpt |
| Both | `accession` | string | Yes | Nonblank SEC filing identifier |
| Both | `char_offset` | integer | Yes | Character position. Booleans fail. No range check. |
| Both | `numbers_covered` | array of strings | Yes | Figures shown in the dashboard. Only the array type is checked. |
| Both | `section` | string | No | Filing section |
| Both | `claim_ids` | array of strings | No | Diagnostic IDs. Missing or empty arrays fall back to the record index. |
| Findings | `numbers_missing` | array of strings | No | Figures missing from coverage |
| Findings | `quote_source` | string | No | Bundled values are `claim` and `sliced_text` |
| Findings | `quote_claim_id` | string or null | No | Claim associated with the quote |
| Findings | `supporting_quotes` | array of objects | No | Additional excerpts, sometimes an empty array |
| Removed | `closest_current` | object or null | Yes | Explicit null for a true ghost, otherwise a match with a nonblank string `finding` |

Each bundled supporting quote has string fields `quote`, `accession` and
`section`, an integer `char_offset` and optionally `part_offsets` (array of
integers). The validator skips these objects. A non-null `closest_current`
can also include `similarity` (number) and `numbers_equal` (boolean).
The [tests](../tests/test_validate_data.py) also cover ignored extra fields
such as `filing_date` and repeated claim IDs.

### Example findings.json

This synthetic example includes the category map and ticker used by the dashboard.

```json
{
  "meta": {
    "display_tickers": 1,
    "display_findings": 1,
    "categories": {"leases": 1},
    "disclaimer": "For research use only."
  },
  "tickers": [{
    "ticker": "ABC",
    "display_count": 1,
    "findings_scored": 1,
    "findings": [{
      "finding": "The lease was extended by 3 years.",
      "category": "leases",
      "section": "notes",
      "claim_ids": ["ABC-1-01"],
      "quote": "We extended the lease by 3 years.",
      "accession": "0000000000-26-000001",
      "char_offset": 0,
      "numbers_covered": ["3"]
    }]
  }]
}
```

## Display set vs full set

- Display set (this file): 449 trimmed, quote-verified current-side
  findings — the same findings approved for the Gate 2 outreach emails.
- Full set (reference only, NOT shipped): 1,557 findings scored
  (840 current-side + 717 removed) across 23 pairs, in
  `track-d-gate1/sample-diffs/work/system_diff_findings.json` (2.6 MB).
  Removed-side findings are counted in per-ticker meta here and listed
  separately in `removed.json` (see below).
- 3 of the 23 pairs (EQPT, PLTR, TSLA) have no trimmed file and are not in
  the display set.

## What is in `removed.json`

The dataset behind the Graveyard view: **717 removed disclosures across 23
tickers** (the 20 display tickers plus EQPT, PLTR, TSLA). These are the
removed side of the same Gate 2 run: prior-quarter disclosures that vanished
in Q3 2026. They are never current-quarter facts.

- **Structure**: `meta` (`removed_findings` 717, `no_counterpart` 71,
  `unjoined` 0) and `tickers[]` with `ticker`, `removed_count`, `findings[]`.
- **Per finding**: `finding` (prior-quarter text), `category` (same 12 as
  above), `section`, `claim_ids`, verbatim `quote`, `accession`,
  `char_offset`, `numbers_covered`, and `closest_current`.
- **`closest_current`**: the nearest current-quarter text, as an object with
  `finding`, `similarity`, `numbers_equal`. It is a nearest match, not a
  confirmed restatement. The app shows only its `finding` text.
- **`closest_current: null`** means the disclosure disappeared with no
  counterpart in the current quarter: a true ghost (71 of 717). The app
  labels these "True ghost".
- **Quote join**: each quote was joined from the verified claims file
  (2,001 claims, 0 digital errors) by `claim_id` plus finding text; 0 entries
  are unjoined.
- Per-ticker `removed_deduped` in `findings.json` equals `removed_count`
  here for the 20 display tickers.
- Check with `python3 scripts/validate_data.py` (validates both files).

## Categories (12)

debt and covenants 89 · revenue recognition 62 · equity comp and dilution
54 · contingent liabilities and litigation 44 · impairments and
restructuring 40 · income taxes 40 · subsequent events, going concern,
material weaknesses 37 · acquisitions, divestitures and discontinued ops
32 · related parties 21 · leases 16 · segment changes 13 · pensions 1.

## Rules

- Numbers shown in the app must come only from `numbers_covered`.
- Quotes are verbatim; do not edit them.
- Sign audit: 37 negative `numbers_covered` values in `removed.json` were checked against their finding text and quotes. Kept a minus only for accounting negatives (parenthesized or negative figures in financial statements or tax-rate text, 15 values). Removed the minus from 4 plain amounts (ACMR, CHMX) and dropped 18 fragments of case numbers, ASU/note/series labels and ranges (e.g. `26-2-02879-6`, `ASU 2023-09`). `findings.json` has no negative values.
- Footnote-diff data for research use — not investment advice.
