# Financial-quality screen: baseline specification

Spec version `atlas-screen-spec-0.2`. Written 2026-11-28; owner decisions applied the same day. **Status: implemented in `screen.py` and `screen_report.py`. All reports are provisional: human filing verification is pending. An AI-assisted filing cross-check is documented separately.**

Owner integration decision (2026-11-29): the owner authorized merging the implementation into QA after current checks. This permits development integration with provisional reports; it does not mark acceptance item 2 complete or authorize promotion to Prod, paid research or trading.

## 1. Purpose and boundaries

A reproducible financial-quality research baseline that reports three metrics with their sources and data-quality flags.

It produces no buy, sell or hold advice, score, rank, threshold or recommendation. It does not feed paper previews, approvals, orders or the cost ledger. It makes no network or model calls. Its results are not evidence of investment performance.

## 2. Universe and inputs

| Company | CIK | Pinned snapshot | Retrieved (UTC) |
|---|---|---|---|
| Apple | 0000320193 | `e3046dd175f1851077c2f47cd7ed6b9d5ba890f8ebca057500c87e4496762cba` | 2026-11-29 04:16:49 |
| Microsoft | 0000789019 | `d8672f42114703fef5ca444c027c95fa6506ee568f5a893fc822909ebbe81465` | 2026-11-29 04:16:10 |

These two companies are engineering test cases. They are not a representative investment universe, and no conclusion about other companies follows from them. Universe expansion is deferred.

Inputs are `us-gaap:Assets` (instant) and `us-gaap:NetIncomeLoss` (duration), unit exactly `USD`. No conversion, tag substitution or derived inputs.

A run takes:

- Explicit snapshot hashes, one per company. There is no "latest snapshot" default.
- An explicit timezone-aware cutoff `as_of`. There is no "now" default.
- Optionally a staleness threshold in months (section 7).

The command loads each snapshot through `SnapshotStore.load`, which re-derives it from the raw bytes. The screen also checks each snapshot's schema and hash. A run stops with an error and produces no report if loading fails, a required concept or unit is absent, two snapshots share a CIK, a `sec_live` snapshot has a CIK outside this table, `as_of` has no timezone, or the threshold is invalid. A `fixture`-origin snapshot is accepted for tests and labeled `NOT_LIVE_SOURCE`.

## 3. Selection rules

Apply the steps in this order.

1. **Visibility.** Keep rows with `available_at <= as_of`. Every later step, including period discovery, flags and anchors, uses only visible rows.
2. **Eligibility.** A row is eligible when `form` is exactly `10-K` or `10-K/A`. Exact match, so `10-KT`, `20-F` and others are excluded.
3. **Latest eligible value.** For each key (concept, period start, period end), take the eligible rows with the newest `available_at`. If they hold one distinct value, select it; when several filings tie, cite the greatest accession number and list all of them. If they hold different values, the input is `AMBIGUOUS_REVISION`. Do not fall back to an older value.

Eligibility always comes before choosing the latest revision. A newer 10-Q, 8-K or DEF 14A row never hides an older eligible value.

### Annual periods

A period is listed as annual when a `NetIncomeLoss` key with at least one visible eligible row (whether or not step 3 can select a value) has an inclusive length, `end - start + 1`, of **350 to 380 days**. Identify periods by `period_start` and `period_end`. Never use `fy`, `fp`, `frame` or the filing date to identify a period.

If two distinct annual periods overlap by at least one day, every metric for both is unavailable (`OVERLAPPING_PERIODS`). Quarters, year-to-date periods, periods outside the range, trailing twelve months and derived fourth quarters are out of scope. If a company has no annual period at the cutoff, report `NO_ELIGIBLE_ANNUAL_PERIOD`.

### Date alignment

For an annual period `[start, end]`:

| Input | Key |
|---|---|
| Net income | `NetIncomeLoss`, exactly `start` and `end` |
| Ending assets | `Assets` dated exactly `end` |
| Beginning assets | `Assets` dated exactly `start - 1 day` |

There is no date tolerance and no nearest-date substitution. A prior annual income period need not exist: the two balance dates already span the measured year.

### Amendments

- A `10-K/A` is an ordinary eligible filing. It supersedes an earlier value only for facts it actually reports, through step 3.
- A fact the amendment omits keeps its earlier eligible value. `companyfacts` cannot show that an amendment withdrew a fact.
- Ordering uses only the snapshot's existing conservative `available_at`: the end of the filing date in New York, or the acceptance time when that is later.
- Different values with identical `available_at` are `AMBIGUOUS_REVISION`, whether from two 10-Ks or a 10-K and a 10-K/A. There is **no acceptance-time tie-breaking** in this version and no precedence for amendments.

### Cross-filing consistency

Selecting each input separately can combine a restated figure with an unrestated one. A ratio is therefore computed only if at least one visible, eligible filing (the **anchor**) reports **all of that metric's inputs, each with exactly its selected value**.

- Asset growth needs an anchor for ending and beginning assets.
- NetIncomeLoss / average Assets needs an anchor for net income, ending assets and beginning assets.
- The cited filings may be different later filings that repeat unchanged values, as long as an anchor exists. All anchors are listed.
- Without an anchor the metric is unavailable with `INCONSISTENT_VINTAGE`. It is never computed from mixed values. Showing an older consistent alternative is deferred.
- Net income is a single input and needs no anchor.

A matching anchor shows the numbers were reported together. It does not prove they share one accounting basis in every respect.

## 4. Metrics

| ID | Label and definition | Requirements | Output |
|---|---|---|---|
| `annual_net_income_loss` | NetIncomeLoss for the annual period | input selected | exact USD decimal string; negative and zero are valid values |
| `asset_growth` | (ending Assets − beginning Assets) / beginning Assets | both assets selected and `> 0`; anchor | fraction |
| `net_income_loss_to_average_assets` | NetIncomeLoss / average Assets, computed as `2 × NI / (beg + end)` | all three selected; both assets `> 0`; anchor | fraction |

The third metric is exactly what its label says. **It is not a shareholder return** and must not be described as one.

**Noncontrolling interests.** `NetIncomeLoss` is generally the amount attributable to the parent, while `Assets` is consolidated and includes assets attributable to noncontrolling interests. Where those interests are material, numerator and denominator cover different ownership. Every report carries this notice. It must be resolved before adding such a company.

Calculations use `Decimal` in a local 100-digit context, never binary floating point. Round once, at output, to **10 decimal places, half-even**, keeping trailing zeros (`"0.1261186780"`, meaning 12.61%). Never output negative zero. Figures are **not annualized or adjusted for year length**.

## 5. Unavailable results

A metric is either `available` with a value, or `unavailable` with no value field and a list of reasons. Never substitute zero, an estimate, a neighboring date or an ineligible value.

| Reason | Meaning |
|---|---|
| `OVERLAPPING_PERIODS` | The annual period overlaps another. No other reason is evaluated. |
| `NO_VISIBLE_VALUE` | No row for the key is visible at the cutoff. |
| `INELIGIBLE_SOURCES_ONLY` | Rows are visible, but none from an eligible form. |
| `AMBIGUOUS_REVISION` | Newest eligible rows disagree. The conflicting accessions are listed. |
| `NON_POSITIVE_ASSETS` | A selected asset value is zero or negative. |
| `INCONSISTENT_VINTAGE` | All inputs are valid but no anchor exists. Evaluated only when no other reason applies. |

Each reason names its input where one applies; reasons are listed in input order. No reason or flag depends on rows after the cutoff, so there is no "reported later" reason.

## 6. Warnings and flags

Company warnings:

| Warning | Condition |
|---|---|
| `RECONSTRUCTED_FROM_LATER_RETRIEVAL` | `as_of` is earlier than the later of the two retrieval times (`observed_by_as_of: false`). |
| `COVERAGE_INCOMPLETE_AFTER_RETRIEVAL` | `as_of` is later than the earlier retrieval time, so filings after retrieval may be missing. Both warnings apply between the two times. |
| `NOT_LIVE_SOURCE` | A source origin is `fixture`. |
| `LATEST_ANNUAL_PERIOD_STALE` | The latest listed period is flagged `STALE_PERIOD`. |

Period flags:

| Flag | Condition |
|---|---|
| `STALE_PERIOD` | Period ends more than the threshold before the cutoff (section 7). |
| `FIFTY_THREE_WEEK_YEAR` | Period is exactly 371 days. |
| `NONSTANDARD_YEAR_LENGTH` | Any other length outside 364–366 days. |
| `PERIOD_GAP` | Period starts later than the day after the previous listed period ends. |

Metric flags, computed from the metric's inputs whether or not it is available:

| Flag | Condition |
|---|---|
| `REVISED` | An input has more than one distinct visible eligible value. |
| `AMENDMENT_SOURCE` | A cited selected value comes from a `10-K/A`. |
| `NO_ACCEPTANCE_TIME` | A cited source has no acceptance time or submissions cross-check. |
| `INELIGIBLE_VALUE_DIFFERS` | A visible ineligible row, no older than the selected one, reports a different value. Selection is unchanged. |
| `MIXED_SOURCE_FILINGS` | Metric is available and its cited inputs come from more than one filing. |

## 7. Historical integrity and freshness

Every report shows each source's **retrieval time** and every result's **annual period start, end and actual day count**.

**Staleness** is a configurable research heuristic, not an accounting or regulatory rule. A period is stale when the New York calendar date of `as_of` is later than the period end plus **15 calendar months** (same day of month, clamped to the month's last day). On the limit day it is not stale. The threshold is recorded in the report and can be changed with `--stale-months`. It applies to every listed period, so historical years are normally flagged; `LATEST_ANNUAL_PERIOD_STALE` indicates whether the newest data is old.

Visibility filtering limits which filings are used; it does not recreate what SEC served on a past date. The pinned snapshots were retrieved on 2026-11-29 UTC, so **every earlier cutoff is a reconstruction** and says so. Results must not be presented as proof of historical performance, historical signals or point-in-time data.

Every report is `PROVISIONAL`. This version has no way to mark a report verified.

## 8. Output

Deterministic: identical snapshots, cutoff, configuration and spec version give byte-identical JSON (sorted keys, two-space indent). No run timestamp or random identifier. Companies are ordered by CIK and periods by end date. Markdown output presents the same results with an input-and-source table for checking against filings.

- Run: `spec_version`, `report_status`, `provisional_reason`, `as_of`, `configuration`, `notices`.
- Company: identity, `snapshot_hash`, sources (role, origin, URL, hash, retrieval time), `observed_by_as_of`, latest annual period end, warnings, reasons, periods.
- Period: `period_start`, `period_end`, `period_days`, `flags`, metrics.
- Metric: `id`, `label`, `unit`, `status`, `value` when available, `reasons`, `flags`, `anchors`, `inputs`.
- Input: role, concept, unit, period dates; for a selected value also the value, accession and tied accessions, form, filed date, `accepted_at`, `available_at`, `content_hash` and `source_url`.

## 9. Worked examples

Inputs were first read and calculated from raw `companyfacts` rows by a script that does not use Atlas's parser; the tests assert the implementation reproduces them. **No person has checked them against the filing documents.** Amounts are USD millions; reports carry full USD.

| ID | Company, period | `as_of` (UTC) | Net income | Ending assets | Beginning assets | Asset growth | NI / average assets |
|---|---|---|---|---|---|---|---|
| E1 | Apple 2025-09-28 – 2026-09-26 | 2026-11-29 04:30 | 132,175 | 404,548 | 359,241 | `0.1261186780` | `0.3461034396` |
| E2 | Microsoft 2025-07-01 – 2026-06-30 | 2026-11-29 04:30 | 133,749 | 758,376 | 619,003 | `0.2251572286` | `0.1942079849` |
| E3 | Apple 2022-09-25 – 2023-09-30 | 2026-11-29 04:30 | 96,995 | 352,583 | 352,755 | `-0.0004875905` | `0.2750312616` |
| E4a | Apple 2008-09-28 – 2009-09-26 | 2010-01-20 12:00 | 5,704 | 53,851 | 39,572 | `0.3608359446` | `0.1221112574` |
| E4b | same period | 2010-02-01 12:00 | 8,235 | 47,501 | 36,171 | `0.3132343590` | `0.1968400421` |
| E5 | Microsoft 2015-07-01 – 2016-06-30 | 2016-11-01 12:00 | 16,798 | 193,694 | 174,472 | `0.1101724059` | `0.0912523155` |
| E6a | Microsoft 2014-07-01 – 2015-06-30 | 2016-07-01 12:00 | 12,193 | 176,223 | 172,384 | `0.0222700483` | `0.0699526975` |
| E6b | same period | 2026-11-29 04:30 | 12,193 | 174,472 | 172,384 | unavailable | unavailable |
| E7 | Apple 2007-09-30 – 2008-09-27 | 2026-11-29 04:30 | 6,119 | 36,171 | none | unavailable | unavailable |
| E8 | Microsoft 2021-07-01 – 2022-06-30 | 2026-11-29 04:30 | 72,738 | 364,840 | 333,779 | `0.0930585807` | `0.2082336724` |

Sources and expected flags. Company warning: `COVERAGE_INCOMPLETE_AFTER_RETRIEVAL` at 2026-11-29 04:30, otherwise `RECONSTRUCTED_FROM_LATER_RETRIEVAL`. Metric flags listed are for NI / average assets.

| ID | Cited inputs (NI / end / beg) and anchor | Metric flags | Period flags | What it tests |
|---|---|---|---|---|
| E1 | all `0000320193-26-000026` | none | none | plain case |
| E2 | all `0001193125-26-323660` | none | none | later DEF 14A and 10-Q repeats are ignored |
| E3 | `0000320193-25-000079` / `0000320193-24-000123` / `0000320193-23-000106`; anchor `0000320193-23-000106` | `MIXED_SOURCE_FILINGS` | `FIFTY_THREE_WEEK_YEAR`, `STALE_PERIOD` | anchor with unchanged repeats; negative growth |
| E4a | all `0001193125-09-214859` | `NO_ACCEPTANCE_TIME` | none | before an amendment is available |
| E4b | all `0001193125-10-012091` (10-K/A) | `AMENDMENT_SOURCE`, `NO_ACCEPTANCE_TIME`, `REVISED` | none | amendment supersedes all three |
| E5 | all `0001193125-16-662209` | `INELIGIBLE_VALUE_DIFFERS`, `NO_ACCEPTANCE_TIME`, `REVISED` | none | eligibility before selection: a later 10-Q shows ending assets 193,468; the eligible 10-K value 193,694 is used |
| E6a | all `0001193125-15-272806` | `NO_ACCEPTANCE_TIME` | none | available before a restatement |
| E6b | `0001564590-17-014900` / `0001193125-16-662209` / `0001193125-15-272806`; no anchor | `NO_ACCEPTANCE_TIME`, `REVISED` | `STALE_PERIOD` | `INCONSISTENT_VINTAGE`; mixing would give growth of about 1.2% against 2.2% as originally reported |
| E7 | NI and end `0001193125-10-238044`; no 2007-09-29 balance | `NO_ACCEPTANCE_TIME`, `REVISED` | `STALE_PERIOD` | both ratios `NO_VISIBLE_VALUE` for beginning assets; net income still available |
| E8 | `0000950170-24-087843` / `0000950170-23-035122` / `0001564590-22-026876`; anchor `0001564590-22-026876` | `MIXED_SOURCE_FILINGS` | `STALE_PERIOD` | newest row overall is a DEF 14A; the latest 10-K row is cited |

E6a and E6b show that a ratio can be available at an early cutoff and unavailable at a later one.

At cutoff 2026-11-29 04:30 UTC (full reports in `examples/screen/`):

| Company | Annual periods | Both ratios available | Missing assets | Inconsistent vintage |
|---|---|---|---|---|
| Apple | 20 | 17 | 2 (ending 2007, 2008) | 1 (ending 2015) |
| Microsoft | 19 | 14 | 2 (ending 2008, 2009) | 3 (ending 2015, 2016, 2017) |

No ambiguous revision, overlapping period or period gap appears in either.

## 10. Evaluation

### Acceptance status

| # | Requirement | Status |
|---|---|---|
| 1 | E1–E8 reproduce: values, availability, citations, anchors, flags; reasons for E6b and E7 | met (`test_screen_real.py`) |
| 2 | A person confirms each example's inputs against the income statement and balance sheet in the cited filings, and recalculates independently of the implementation; record who, when and any discrepancy | **pending** |
| 3 | Every period yields a value or a reason, and an independent calculation from raw rows agrees on values, availability and anchors at every annual-filing boundary | met on committed extracts, which matched the pinned full snapshots at every filing boundary when checked on 2026-11-28 |
| 4 | Future invariance: deleting rows after a cutoff changes nothing but hashes | met at five cutoffs per company and on an invented case |
| 5 | Determinism | met |
| 6 | No advice, score or ranking; historical runs carry the reconstruction warning | met |
| 7 | Existing tests pass; no change to approvals, trading behavior, vendor code or snapshot validation | met |

A discrepancy under item 2 blocks acceptance until explained.

### Failure and edge cases (`test_screen.py`, invented data)

| Case | Expected |
|---|---|
| Beginning assets absent, or dated one day off | `NO_VISIBLE_VALUE` |
| Input only in a 10-Q, 8-K or DEF 14A | `INELIGIBLE_SOURCES_ONLY` |
| `10-KT` or `20-F` row | ineligible |
| Newer ineligible value over an older eligible one | older eligible selected, flagged |
| Same-availability conflict, including different acceptance times | `AMBIGUOUS_REVISION`, no fallback |
| A later filing resolves that conflict | later value selected |
| Amendment changes net income only | net income updates; its ratio is `INCONSISTENT_VINTAGE`; growth unaffected |
| Value changes A → B → A | latest A selected, `REVISED` |
| Period of 349, 350, 380 or 381 days | excluded, included, included, excluded |
| 364, 365, 366 / 371 / 360, 370 days | no flag / 53-week / nonstandard; values unadjusted |
| Overlapping annual periods | `OVERLAPPING_PERIODS` |
| Gap between annual periods | `PERIOD_GAP`; ratios still use exact dates |
| Assets zero or negative | `NON_POSITIVE_ASSETS` |
| Net income zero or negative | valid value |
| One second before, and at, `available_at` | invisible, then visible |
| Staleness limit day, the day after, month-end clamping | not stale, stale |
| Cutoff around each retrieval time | reconstruction and coverage warnings |
| Only quarterly data visible | `NO_ELIGIBLE_ANNUAL_PERIOD` |
| Naive cutoff, altered snapshot, missing concept, wrong unit, duplicate company, unlisted live CIK, bad threshold | run error, no report |

### Evidence before expanding the universe

- All acceptance items met for these two companies, including the human check.
- A written selection rule for new companies, fixed before looking at their metrics.
- For each: `check` reports compatible, a manual sample against filings, and a review of every unavailable and flagged result.
- Decisions on noncontrolling interests, non-USD filers, 20-F/40-F eligibility, unusual fiscal calendars and the older paged `submissions` files where they apply.
- Coverage reported as counts of available, unavailable by reason and flagged.

### Evidence before adding AI interpretation

- This baseline is accepted and frozen under a version.
- A single metered provider gateway covers every paid path, with an authorized budget.
- AI output is stored separately, cites the baseline's inputs, and cannot change a value, reason or flag.
- A prespecified comparison measuring citation accuracy, unsupported claims, disagreement with the baseline, cost and latency, with what would count as no improvement.
- No performance claim without a separate forward evaluation; these snapshots cannot supply it.

## 11. Implementation notes and remaining gaps

The screen reads `snapshot["values"]` directly and has its own selection path. `financials.py` is unchanged, so snapshot hashes and `values_as_of` behave as before. The trade-off: `values_as_of` still selects across all forms and must not be used to reproduce screen results.

Remaining gaps:

- No human verification against filings (acceptance item 2).
- Full retained responses exist only under ignored `runs/` unless the owner backs them up (`BACKUP.md`). Committed extracts reproduce these reports' results, but not the full snapshots or their byte-identical output.
- The extracts contain only rows for the periods used here and selected test periods.
- A missing concept or unexpected unit rejects a whole company at snapshot creation, so it cannot be a per-metric reason.
- `companyfacts` coverage limits apply: entity-wide standard-taxonomy facts only, and no withdrawal of facts.
- Older paged `submissions` files are not read.

## 12. Decisions

| Decision | Reason | Cost | Revisit when |
|---|---|---|---|
| Annual 10-K and 10-K/A only | one comparable, audited-report source class | ignores later restatements in 10-Q and 8-K filings (flagged) | flagged differences prove material |
| Eligibility before latest revision | ineligible filings must not hide eligible values | selected value may be older than the newest report | eligibility set changes |
| Anchor required; inconsistent inputs unavailable; no older alternative (owner) | prevents mixed-basis ratios | 4 ratio years lost across the two companies; availability can disappear later | owner wants a labeled alternative |
| Existing availability times; no acceptance tie-break (owner) | no validated ordering rule | possible unavailable results | acceptance-time ordering is validated |
| Metric labeled NetIncomeLoss / average Assets (owner) | says exactly what is computed | less familiar name | numerator or universe changes |
| 53-week years flagged, not adjusted (owner) | report figures as filed | years are not strictly comparable | a comparison needs normalization |
| 15-month staleness, configurable (owner) | simple research heuristic | arbitrary threshold; flags all older history | use shows a better rule |
| Coverage incomplete after the **earlier** retrieval time | facts filed after it may be absent | warns for cutoffs between the two retrievals | sources are retrieved atomically |
| Exact balance dates | no silent substitution | unusual calendars become unavailable | a real case appears |

Still open: who performs the human check, and where the owner keeps the backup.
