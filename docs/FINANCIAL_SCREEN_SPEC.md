# Financial-quality screen: baseline specification

Spec version `atlas-screen-spec-0.1`. Written 2026-11-28. **Status: draft for owner review. Nothing in this document is implemented.**

## 1. Purpose and boundaries

A reproducible financial-quality research baseline that reports three metrics with their sources and data-quality flags.

It produces no buy, sell or hold advice, score, rank, threshold or recommendation. It does not feed paper previews, approvals, orders or the cost ledger. It makes no network or model calls. Its results are not evidence of investment performance.

## 2. Universe and inputs

| Company | CIK | Pinned snapshot | Retrieved (UTC) |
|---|---|---|---|
| Microsoft | 0000789019 | `d8672f42114703fef5ca444c027c95fa6506ee568f5a893fc822909ebbe81465` | 2026-11-29 04:16:10 |
| Apple | 0000320193 | `e3046dd175f1851077c2f47cd7ed6b9d5ba890f8ebca057500c87e4496762cba` | 2026-11-29 04:16:49 |

These two companies are engineering test cases. They are not a representative investment universe, and no conclusion about other companies follows from them.

Inputs are `us-gaap:Assets` (instant) and `us-gaap:NetIncomeLoss` (duration), unit exactly `USD`. No conversion, tag substitution or derived inputs.

A run takes:

- Explicit snapshot hashes, one per company. There is no "latest snapshot" default.
- An explicit timezone-aware cutoff `as_of`. There is no "now" default.

Each snapshot is loaded through `SnapshotStore.load`, which re-derives it from the raw bytes. A run stops with an error and produces no output if loading fails, a required concept or unit is absent, two snapshots share a CIK, a `sec_live` snapshot has a CIK outside this table, or `as_of` has no timezone. A `fixture`-origin snapshot is accepted for tests and its output is labeled `NOT_LIVE_SOURCE`.

## 3. Selection rules

Apply the steps in this order.

1. **Visibility.** Keep rows with `available_at <= as_of`. Every later step, including period discovery, flags and consistency checks, uses only visible rows.
2. **Eligibility.** A row is eligible when `form` is exactly `10-K` or `10-K/A`. Exact match: not a prefix, so `10-KT`, `20-F` and others are excluded.
3. **Latest eligible value.** For each key (concept, unit, period start, period end), take the eligible rows with the newest `available_at`. If they hold one distinct value, select it; when several filings tie, cite the greatest accession number and list all of them. If they hold different values, the input is `AMBIGUOUS_REVISION`. Do not fall back to an older value.

Eligibility always comes before choosing the latest revision. A newer 10-Q, 8-K or DEF 14A row never hides an older eligible value.

### Annual periods

A period is listed as annual when a `NetIncomeLoss` key with at least one visible eligible row (whether or not step 3 can select a value) has an inclusive length, `end - start + 1`, of **350 to 380 days**. Identify periods by `period_start` and `period_end`. Never use `fy`, `fp`, `frame` or the filing date to identify a period.

If two distinct annual periods overlap by at least one day, every metric for both is unavailable (`OVERLAPPING_PERIODS`). Quarters, year-to-date periods, transition periods outside the range, trailing twelve months and derived fourth quarters are out of scope. If a company has no annual period at the cutoff, report `NO_ELIGIBLE_ANNUAL_PERIOD` for the company.

### Date alignment

For an annual period `[start, end]`:

| Input | Key |
|---|---|
| Annual net income | `NetIncomeLoss`, exactly `start` and `end` |
| Ending assets | `Assets` dated exactly `end` |
| Beginning assets | `Assets` dated exactly `start - 1 day` |

There is no date tolerance and no nearest-date substitution. A prior annual income period need not exist: the two balance dates already span the measured year.

### Amendments

- A `10-K/A` is an ordinary eligible filing. It supersedes an earlier value only for facts it actually reports, through step 3.
- A fact the amendment omits keeps its earlier eligible value. `companyfacts` cannot show that an amendment withdrew a fact.
- A same-time conflict between a `10-K` and a `10-K/A` is `AMBIGUOUS_REVISION`. The amendment gets no automatic precedence.

### Cross-filing consistency

Selecting each input separately can combine a restated figure with an unrestated one. A ratio is therefore computed only if at least one visible, eligible filing (the **anchor**) reports **all of that metric's inputs, each with exactly its selected value**.

- Asset growth needs an anchor for ending and beginning assets.
- Return on average assets needs an anchor for net income, ending assets and beginning assets.
- The selected citations may come from different later filings that repeat unchanged values, as long as an anchor exists. Output the anchor accession numbers.
- Without an anchor the metric is `INCONSISTENT_VINTAGE`. Do not compute it from mixed values, and do not silently use an older set.
- Net income is a single input and needs no anchor.

A matching anchor shows the numbers were reported together. It does not prove they share one accounting basis in every respect.

## 4. Metrics

| ID | Definition | Requirements | Output |
|---|---|---|---|
| `annual_net_income` | selected net income | input selected | exact USD decimal string; negative and zero are valid values |
| `asset_growth` | `(end - beg) / beg` | both assets selected and `> 0`; anchor | fraction |
| `return_on_average_assets` | `2 × NI / (beg + end)` | NI and both assets selected; both assets `> 0`; anchor | fraction |

Use exact decimal or rational arithmetic, never binary floating point. Round once, at output, to **10 decimal places, half-even**, keeping trailing zeros (`"0.1261186780"`, meaning 12.61%). Do not annualize or adjust for year length.

`NetIncomeLoss` is generally income attributable to the parent, while `Assets` is consolidated. For companies with material noncontrolling interests the ratio mixes the two. Resolve this before adding such a company (section 11).

## 5. Unavailable results

A metric is either `available` with a value, or `unavailable` with no value field and a list of reasons, each naming the input. Never substitute zero, an estimate, a neighboring date or an ineligible value.

| Reason | Meaning |
|---|---|
| `OVERLAPPING_PERIODS` | The annual period overlaps another. Stops all further checks. |
| `NO_VISIBLE_VALUE` | No row for the key is visible at the cutoff. |
| `INELIGIBLE_SOURCES_ONLY` | Rows are visible, but none from an eligible form. |
| `AMBIGUOUS_REVISION` | Newest eligible rows disagree. |
| `NON_POSITIVE_ASSETS` | A selected asset value is zero or negative. |
| `INCONSISTENT_VINTAGE` | All inputs are valid but no anchor exists. Checked only when no other reason applies. |

Report every applicable input reason, sorted by input role then reason. No reason or flag may depend on rows after the cutoff, so there is no "reported later" reason.

## 6. Warnings and flags

Run-level, per company:

| Warning | Condition |
|---|---|
| `RECONSTRUCTED_FROM_LATER_RETRIEVAL` | `as_of` is earlier than either source's retrieval time (`observed_by_as_of: false`). |
| `CUTOFF_AFTER_RETRIEVAL` | `as_of` is later than both retrieval times, so newer filings may be missing. |
| `NOT_LIVE_SOURCE` | Snapshot origin is `fixture`. |

Every output also carries fixed notices: identity (ticker, exchange, names) is as of retrieval; not investment advice; not performance evidence.

Per metric, computed from the selected inputs, whether or not the metric is available:

| Flag | Condition |
|---|---|
| `REVISED` | An input has more than one distinct visible eligible value. |
| `AMENDMENT_SOURCE` | A cited selected value comes from a `10-K/A`. |
| `NO_ACCEPTANCE_TIME` | A cited source has no acceptance time or submissions cross-check. |
| `INELIGIBLE_VALUE_DIFFERS` | A visible ineligible row, no older than the selected one, reports a different value. Selection is unchanged. |
| `MIXED_SOURCE_FILINGS` | Metric is available and its cited inputs come from more than one filing. |
| `NONSTANDARD_YEAR_LENGTH` | Annual period is not 364–366 days (for example a 53-week year). |
| `PERIOD_GAP` | The period does not start the day after the previous listed annual period ends. Not set on the first. |

## 7. Historical integrity

Availability is the snapshot's conservative `available_at` (end of the filing date in New York, or a later acceptance time). Visibility filtering limits which filings are used; it does not recreate what SEC served on a past date. Retained snapshots were retrieved on 2026-11-29 UTC, so **every earlier cutoff is a reconstruction** and must say so. Results from these snapshots must not be presented as proof of historical performance, historical signals or point-in-time data.

## 8. Output

Deterministic: identical snapshots, cutoff and spec version give byte-identical canonical JSON. No run timestamp or random identifier. Companies are ordered by CIK and periods by end date.

- Run: `spec_version`, `as_of`, fixed notices.
- Company: CIK, entity name, ticker, `snapshot_hash`, source hashes and retrieval times, origin, warnings, company reason if any.
- Period: `period_start`, `period_end`, `period_days`, the three metrics.
- Metric: ID, status, `value` and unit (`USD` or `fraction`) when available, reasons, flags, anchor accessions for ratios, inputs.
- Input: role, concept, unit, period dates, value (when selected), accession and all tied accessions, form, filed date, `accepted_at`, `available_at`, `content_hash`, `source_url`.

## 9. Worked examples

Inputs were read from the raw `companyfacts` rows and calculated by a throwaway script that does not use Atlas's parser. **No person has checked them against the filing documents yet.** That check is an acceptance requirement (section 10). Amounts are USD millions; the output carries full USD.

| ID | Company, period | `as_of` (UTC) | Net income | Ending assets | Beginning assets | Asset growth | Return on average assets |
|---|---|---|---|---|---|---|---|
| E1 | Apple 2025-09-28 – 2026-09-26 | 2026-11-29 12:00 | 132,175 | 404,548 | 359,241 | `0.1261186780` | `0.3461034396` |
| E2 | Microsoft 2025-07-01 – 2026-06-30 | 2026-11-29 12:00 | 133,749 | 758,376 | 619,003 | `0.2251572286` | `0.1942079849` |
| E3 | Apple 2022-09-25 – 2023-09-30 | 2026-11-29 12:00 | 96,995 | 352,583 | 352,755 | `-0.0004875905` | `0.2750312616` |
| E4a | Apple 2008-09-28 – 2009-09-26 | 2010-01-20 12:00 | 5,704 | 53,851 | 39,572 | `0.3608359446` | `0.1221112574` |
| E4b | same period | 2010-02-01 12:00 | 8,235 | 47,501 | 36,171 | `0.3132343590` | `0.1968400421` |
| E5 | Microsoft 2015-07-01 – 2016-06-30 | 2016-11-01 12:00 | 16,798 | 193,694 | 174,472 | `0.1101724059` | `0.0912523155` |
| E6a | Microsoft 2014-07-01 – 2015-06-30 | 2016-07-01 12:00 | 12,193 | 176,223 | 172,384 | `0.0222700483` | `0.0699526975` |
| E6b | same period | 2026-11-29 12:00 | 12,193 | 174,472 | 172,384 | unavailable | unavailable |
| E7 | Apple 2007-09-30 – 2008-09-27 | 2026-11-29 12:00 | 6,119 | 36,171 | none | unavailable | unavailable |
| E8 | Microsoft 2021-07-01 – 2022-06-30 | 2026-11-29 12:00 | 72,738 | 364,840 | 333,779 | `0.0930585807` | `0.2082336724` |

Sources and expected flags. Run-level warning: `CUTOFF_AFTER_RETRIEVAL` at 2026-11-29 12:00, otherwise `RECONSTRUCTED_FROM_LATER_RETRIEVAL`. Flags listed are for the ratios.

| ID | Cited inputs (NI / end / beg) and anchor | Ratio flags | What it tests |
|---|---|---|---|
| E1 | all `0000320193-26-000026` | none | plain case |
| E2 | all `0001193125-26-323660` | none | later DEF 14A and 10-Q repeats are ignored |
| E3 | `0000320193-25-000079` / `-24-000123` / `-23-000106`; anchor `0000320193-23-000106` | `MIXED_SOURCE_FILINGS`, `NONSTANDARD_YEAR_LENGTH` (371 days) | anchor with unchanged repeats; negative growth |
| E4a | all `0001193125-09-214859` | `NO_ACCEPTANCE_TIME` | before an amendment is available |
| E4b | all `0001193125-10-012091` (10-K/A) | `REVISED`, `AMENDMENT_SOURCE`, `NO_ACCEPTANCE_TIME` | amendment supersedes all three |
| E5 | all `0001193125-16-662209` | `REVISED`, `INELIGIBLE_VALUE_DIFFERS`, `NO_ACCEPTANCE_TIME` | eligibility before selection: a later 10-Q shows ending assets 193,468; the eligible 10-K value 193,694 is used |
| E6a | all `0001193125-15-272806` | `NO_ACCEPTANCE_TIME` | available before a restatement |
| E6b | NI `0001564590-17-014900`; end `0001193125-16-662209`; beg `0001193125-15-272806`; no anchor | `REVISED`, `NO_ACCEPTANCE_TIME` | `INCONSISTENT_VINTAGE`; mixing would give growth of about 1.2% against 2.2% as originally reported |
| E7 | NI and end `0001193125-10-238044`; no 2007-09-29 balance | `REVISED`, `NO_ACCEPTANCE_TIME` | both ratios `NO_VISIBLE_VALUE` for beginning assets; net income still available |
| E8 | `0000950170-24-087843` / `-23-035122` / `0001564590-22-026876`; anchor `0001564590-22-026876` | `MIXED_SOURCE_FILINGS` | newest row overall is a DEF 14A; the latest 10-K row is cited |

E6a and E6b show that a ratio can be available at an early cutoff and unavailable at a later one.

A data profile of the pinned snapshots at the retrieval cutoff, using these selection and anchor rules, gave the following. It is a planning estimate, not a screen result.

| Company | Annual periods | Both ratios available | Missing beginning or ending assets | Inconsistent vintage |
|---|---|---|---|---|
| Microsoft | 19 | 14 | 2 (FY ending 2008, 2009) | 3 (ending 2015, 2016, 2017) |
| Apple | 20 | 17 | 2 (ending 2007, 2008) | 1 (ending 2015) |

No ambiguous revision, overlapping period or period gap appeared in either.

## 10. Evaluation

### Acceptance

1. E1–E8 reproduce exactly: values, statuses, reasons, flags, citations and anchors.
2. A person confirms each example's inputs against the income statement and balance sheet in the cited filings, and recalculates the ratios independently of the implementation. Record who, when and any discrepancy. A discrepancy blocks acceptance until explained.
3. Every period in both pinned snapshots yields a value or a reason for each metric, and an independent calculation from raw rows agrees at every filing-date boundary.
4. **Future invariance:** deleting every row after a cutoff leaves metrics, reasons and flags unchanged (hashes aside).
5. Determinism: two runs give identical bytes.
6. Output contains no advice, score or ranking, and every historical run carries the reconstruction warning.
7. Existing tests pass. No change to approvals, trading behavior or vendor code; no weakened snapshot validation.

### Failure and edge cases (invented fixtures)

| Case | Expected |
|---|---|
| Beginning assets absent, or dated one day off | `NO_VISIBLE_VALUE` |
| Input only in a 10-Q, 8-K or DEF 14A | `INELIGIBLE_SOURCES_ONLY` |
| `10-KT` or `20-F` row | ineligible |
| Newer ineligible value over an older eligible one | older eligible selected, flagged |
| Same-time 10-K and 10-K/A disagree | `AMBIGUOUS_REVISION`, no fallback |
| A later filing resolves that conflict | later value selected |
| Amendment changes net income only | net income updates; return is `INCONSISTENT_VINTAGE`; growth unaffected |
| Value changes A → B → A | latest A selected, `REVISED` |
| Period of 349, 350, 380 or 381 days | excluded, included, included, excluded |
| Overlapping annual periods | `OVERLAPPING_PERIODS` |
| Gap between annual periods | `PERIOD_GAP`; ratios still use exact dates |
| Assets zero or negative | `NON_POSITIVE_ASSETS` |
| Net income zero or negative | valid value |
| One second before, and at, `available_at` | invisible, then visible |
| Only quarterly data visible | `NO_ELIGIBLE_ANNUAL_PERIOD` |
| Naive cutoff, altered snapshot, missing concept, unexpected unit, duplicate company, unlisted live CIK | run error, no output |

### Evidence before expanding the universe

- All acceptance items met for these two companies, including the human check.
- A written selection rule for the new companies, fixed before looking at their metrics.
- For each: `check` reports compatible, a manual sample against filings, and a review of every unavailable and flagged result.
- Decisions on noncontrolling interests, non-USD filers, 20-F/40-F eligibility, unusual fiscal calendars and the older paged `submissions` files where they apply.
- Coverage reported as counts of available, unavailable by reason and flagged, so exclusions cannot hide.

### Evidence before adding AI interpretation

- This baseline is implemented, accepted and frozen under a version.
- A single metered provider gateway covers every paid path, with an authorized budget.
- AI output is stored separately, cites the baseline's inputs, and cannot change a value, reason or flag.
- A prespecified comparison measuring citation accuracy, unsupported claims, disagreement with the baseline, cost and latency, with what would count as no improvement.
- No performance claim without a separate forward evaluation; these snapshots cannot supply it.

## 11. Gaps against current code

Checked against `financials.py` on 2026-11-28.

| # | Current behavior | Needed |
|---|---|---|
| G1 | `values_as_of` selects the newest row across all forms | filter by exact eligible forms before selection |
| G2 | One same-time conflict raises an error for the whole query | per-key `AMBIGUOUS_REVISION` |
| G3 | Returns only the chosen row | anchor and flag checks need every visible row |
| G4 | `ANNUAL_FORMS` prefix-matches `10-K`, `20-F`, `40-F` for fiscal-year starts | screen uses its own exact form set; it does not need `starts_fiscal_year` |
| G5 | `revised` and `versions_known` count all forms | eligible-only revision flag |
| G6 | `observed_by_as_of` is true for any later cutoff, however late | `CUTOFF_AFTER_RETRIEVAL` |
| G7 | `values_as_of` accepts any dict | screen must load through `SnapshotStore.load` and enforce section 2 |
| G8 | Nothing computes metrics, anchors, reasons, flags or output | new offline module, separate from approval code |
| G9 | Snapshot creation rejects the whole company if either concept is missing or has another unit | acceptable for version 0.1; a missing concept cannot be a per-metric reason |
| G10 | Test extracts fully cover E1, E2 and E7 only | extend extracts with the remaining rows and provenance |
| G11 | Full pinned responses exist only under ignored `runs/` | decide on a durable backup; without them the full-universe checks cannot be repeated |

G1–G3 can live in the new module reading `snapshot["values"]`, leaving `values_as_of` unchanged. That is the recommended approach: lower risk to verified behavior, at the cost of a second selection path that needs its own tests.

## 12. Decisions and open questions

| Decision | Reason | Cost | Revisit when |
|---|---|---|---|
| Annual 10-K and 10-K/A only | one comparable, audited-report source class | ignores later restatements in 10-Q and 8-K filings (flagged) | flagged differences prove material |
| Eligibility before latest revision | ineligible filings must not hide eligible values | selected value may be older than the newest report | eligibility set changes |
| Anchor required for ratios | prevents mixed-basis ratios | loses 4 ratio years across the two companies; availability can disappear later | owner prefers a labeled fallback |
| No amendment precedence at equal times | no verified ordering rule | possible unavailable results | acceptance-time ordering is validated |
| Exact balance dates | no silent substitution | unusual calendars become unavailable | a real case appears |

Open for the owner:

1. For `INCONSISTENT_VINTAGE`, keep returning unavailable (this draft), or also show the latest anchored set, clearly labeled with its older vintage?
2. Should same-time 10-K and 10-K/A conflicts be ordered by acceptance time when both have one?
3. Before expansion, should return on average assets use `ProfitLoss` or exclude companies with material noncontrolling interests?
4. Is flagging 53-week years enough, with no adjustment?
5. Should a company whose latest annual period is old at the cutoff be flagged, and after how many days?
6. Who performs the human check in section 10, and where are the full responses backed up?
