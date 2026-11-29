# Atlas Control development handoff

Owner: Rakin Sarwar. Atlas is at the v0.2 offline integration milestone. The research operation uses reproducible financial evidence, deterministic calculations, independent checks and explicit owner approvals. Income remains an aspiration. Live trading and paid model use are outside the authorized scope.

## Verified on 2026-11-29

- The public repository is [rakin73/atlas_control](https://github.com/rakin73/atlas_control). The fetched QA and Prod commits were `2e9e42f` and `ec8dafa`. GitHub reported Prod as default and QA, Prod and master as protected. See the [Git workflow](GIT_WORKFLOW.md) for the required check, promotion merge strategy and legacy master lock.
- Both GitHub secret scanning and secret-scanning push protection were initially disabled. The authenticated owner CLI enabled both and a separate read confirmed the saved settings.
- [Financial-screen PR #1](https://github.com/rakin73/atlas_control/pull/1) was open, draft and unmerged into QA at `04908ee`. Its [GitHub check](https://github.com/rakin73/atlas_control/actions/runs/46229812656) passed with 163 tests passing and two skipped. On the Mac, all 165 tests passed at that commit using the retained responses. Both companies' JSON and Markdown reports matched the committed files byte for byte at the pinned cutoff.
- The [financial-screen specification and acceptance table](https://github.com/rakin73/atlas_control/blob/04908ee378083ea704a909c28af12a23deea715a/docs/FINANCIAL_SCREEN_SPEC.md#10-evaluation) and [AI-assisted filing review](https://github.com/rakin73/atlas_control/blob/04908ee378083ea704a909c28af12a23deea715a/docs/FINANCIAL_SCREEN_REVIEW.md) are on the draft branch. QA's current-state document describes the accepted baseline.

## Next task

Keep PR #1 draft and the reports provisional. A human reviewer must check E1–E8 against the cited original filings, independently recalculate the available ratios, and record the reviewer, date and any discrepancies in `docs/EVALUATION.md` on the screen branch. Resolve discrepancies before acceptance.

The owner also needs to confirm a verified backup of both pinned full snapshots. Follow the [backup procedure on the screen branch](https://github.com/rakin73/atlas_control/blob/04908ee378083ea704a909c28af12a23deea715a/docs/BACKUP.md) to verify the manifest, reload each snapshot from raw bytes, and reproduce the reports from the backup copy. The local report comparisons used the primary store. No backup copy was verified during this handoff.

After acceptance, freeze the deterministic baseline under a version. The next engineering prerequisite for paid research is a single metered provider gateway, developed and tested with simulated callbacks before any separately authorized paid usage.
