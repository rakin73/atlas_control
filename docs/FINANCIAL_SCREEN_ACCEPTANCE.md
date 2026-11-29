# Financial-screen acceptance packet

[Financial-screen PR #1](https://github.com/rakin73/atlas_control/pull/1) at `04908ee378083ea704a909c28af12a23deea715a`, screen spec 0.2. **Acceptance pending. Reports remain provisional.** On 2026-11-29 the owner authorized QA integration through PR #1 after synchronization and CI. That integration does not complete the filing review or backup-retention acceptance.

## Human filing-review worksheet

Reviewer ____________________  Date and time zone ____________________

Use the [filing links in the independent review](https://github.com/rakin73/atlas_control/blob/04908ee378083ea704a909c28af12a23deea715a/docs/FINANCIAL_SCREEN_REVIEW.md#primary-documents) and [specification §9](https://github.com/rakin73/atlas_control/blob/04908ee378083ea704a909c28af12a23deea715a/docs/FINANCIAL_SCREEN_SPEC.md#9-worked-examples). Record the accession, statement or table, fiscal date or range, unit and observed value for each cited input. Use exactly the beginning balance dated one day before the income period starts. For ratios, confirm that a single eligible filing available at the cutoff shows the selected inputs together. Keep the filing notes and independent arithmetic with this worksheet.

Calculate asset growth as `(end − begin) / begin` and NI / average assets as `2 × NI / (end + begin)` using exact decimal or rational arithmetic. Round once to ten decimal places, half-even. Compare with §9 after recording the independently obtained figures. Amounts below are USD millions. All cutoffs are UTC and use 2026-11-29 04:30 unless shown.

| Case | Company and FY end year | Expected NI / end assets / begin assets | Review focus | Reviewer observations, calculation and outcome |
|---|---|---|---|---|
| E1 | Apple 2026 | 132,175 / 404,548 / 359,241 | All inputs from one 10-K | |
| E2 | Microsoft 2026 | 133,749 / 758,376 / 619,003 | 10-K inputs and eligibility of later repeats | |
| E3 | Apple 2023 | 96,995 / 352,583 / 352,755 | Three cited filings, 2023 common anchor, 53-week year | |
| E4a | Apple 2009 | 5,704 / 53,851 / 39,572 | Original filing at 2010-01-20 12:00 | |
| E4b | Apple 2009 | 8,235 / 47,501 / 36,171 | 10-K/A at 2010-02-01 12:00 | |
| E5 | Microsoft 2016 | 16,798 / 193,694 / 174,472 | At 2016-11-01 12:00, 10-K wins over conflicting 10-Q | |
| E6a | Microsoft 2015 | 12,193 / 176,223 / 172,384 | Original inputs at 2016-07-01 12:00 | |
| E6b | Microsoft 2015 | 12,193 / 174,472 / 172,384 | Verify inputs across three filings and document missing common anchor. Both ratios are `INCONSISTENT_VINTAGE`. | |
| E7 | Apple 2008 | 6,119 / 36,171 / unavailable | Confirm the selected figures. The required beginning balance is absent from the snapshot. Record any filing disclosure separately. Both ratios are `NO_VISIBLE_VALUE`. | |
| E8 | Microsoft 2022 | 72,738 / 364,840 / 333,779 | 2022 anchor, later comparative citations and DEF 14A exclusion | |

For each case, record match, discrepancy or unresolved evidence. Include affected figures, filing locations, calculations and disposition for each discrepancy. Record reviewer, date and findings in `docs/EVALUATION.md` through a feature PR into QA. Item 2 remains pending until a person completes the review and discrepancies are resolved.

## Backup verification

Keep `raw/`, `receipts/`, `normalized/` and the checksum manifest together outside the repository. Existing recovery backups place the store under `checkout/runs/snapshots`. For a fresh backup or a restore to a new destination, follow the [pinned backup procedure](https://github.com/rakin73/atlas_control/blob/04908ee378083ea704a909c28af12a23deea715a/docs/BACKUP.md).

Run the block in Bash from a worktree of the pinned PR commit. Save the block as a script and pass four absolute paths in order: Atlas Python, the base directory for paths listed in the manifest, the backup snapshot store and the manifest file. For the recovery layout the base is the recovery directory and the store is its `checkout/runs/snapshots`. For the dedicated layout both the base and store are the backup's `store` subdirectory. In both layouts the manifest file is at the backup's top level.

```bash
set -euo pipefail
atlas_python=${1:?absolute path to Atlas .venv/bin/python}
backup_root=${2:?absolute path to the base directory for manifest entries}
snapshot_store=${3:?absolute path to the backup snapshot store}
manifest_file=${4:?absolute path to manifest.sha256}
test "$(git rev-parse HEAD)" = 04908ee378083ea704a909c28af12a23deea715a
(cd "$backup_root" && shasum -a 256 -c "$manifest_file" --quiet)

verify_company() {
  local ticker=$1 snapshot=$2
  "$atlas_python" sec_snapshot.py --store "$snapshot_store" show "$snapshot" >/dev/null
  "$atlas_python" screen_report.py --store "$snapshot_store" --snapshot "$snapshot" \
    --as-of 2026-11-29T04:30:00+00:00 --format json | cmp - "examples/screen/$ticker.json"
  "$atlas_python" screen_report.py --store "$snapshot_store" --snapshot "$snapshot" \
    --as-of 2026-11-29T04:30:00+00:00 --format markdown | cmp - "examples/screen/$ticker.md"
}
verify_company aapl e3046dd175f1851077c2f47cd7ed6b9d5ba890f8ebca057500c87e4496762cba
verify_company msft d8672f42114703fef5ca444c027c95fa6506ee568f5a893fc822909ebbe81465
echo "Verified both snapshots and all four reports"
```

Record verification date, destination and results privately. The manifest checks listed bytes. Reloading the pinned hashes reconstructs snapshots from retained raw responses, and byte comparisons verify the reports against Git. An on-device copy can support local recovery. A separate device provides coverage for loss of this disk.

## Verification record

- Automated, 2026-11-29. All 165 tests passed at the pinned PR head with the retained primary responses. The existing same-disk recovery copy passed its manifest check, both snapshot reloads and all four report comparisons.
- Human, pending. Complete the worksheet and have the owner confirm the verified backup location and retention. Preserve provisional report status until acceptance is recorded. PR #1 may be merged into QA under the owner's separate integration authorization.
