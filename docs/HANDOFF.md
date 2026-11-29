# Atlas Control development handoff

Owner: Rakin Sarwar. Atlas is at the v0.2 offline integration milestone. The research operation uses reproducible financial evidence, deterministic calculations, independent checks and explicit owner approvals. Income remains an aspiration. Live trading and paid model use are outside the authorized scope.

## Verified on 2026-11-29

- The public repository is [rakin73/atlas_control](https://github.com/rakin73/atlas_control). The fetched QA and Prod commits were `2e9e42f` and `ec8dafa`. GitHub reported Prod as default and QA, Prod and master as protected. See the [Git workflow](GIT_WORKFLOW.md) for the required check, promotion merge strategy and legacy master lock.
- Both GitHub secret scanning and secret-scanning push protection were initially disabled. The authenticated owner CLI enabled both and a separate read confirmed the saved settings.
- The original reviewed financial-screen implementation is pinned at `04908ee`. On 2026-11-29 the owner explicitly authorized integrating [PR #1](https://github.com/rakin73/atlas_control/pull/1) into QA after current-QA synchronization and required CI. This authorizes provisional development integration, not final research acceptance or promotion to Prod. Its [GitHub check](https://github.com/rakin73/atlas_control/actions/runs/46229812656) passed with 163 tests passing and two skipped. On the Mac, all 165 tests passed at that commit using the retained responses. Both companies' JSON and Markdown reports matched the committed files byte for byte at the pinned cutoff.
- The [financial-screen specification and acceptance table](https://github.com/rakin73/atlas_control/blob/04908ee378083ea704a909c28af12a23deea715a/docs/FINANCIAL_SCREEN_SPEC.md#10-evaluation) and [AI-assisted filing review](https://github.com/rakin73/atlas_control/blob/04908ee378083ea704a909c28af12a23deea715a/docs/FINANCIAL_SCREEN_REVIEW.md) are included with the screen implementation. QA's current-state document records the provisional development baseline.

## Research dashboard (issue #14)

Implemented: a React + TypeScript read-only dashboard under `ui/` over the screen's JSON output; see the [UI instructions](../ui/README.md) and [current state](CURRENT_STATE.md) for verification and limits. Python remains the source of truth. A report-format change needs matching changes to `ui/src/report/` and regenerated fixtures (`python -m tests.test_ui_fixtures`). The required `Atlas PR checks` job now also installs, type-checks, tests and builds the UI.

Planned, not built: AI analyst and critic assessments, which depend on a metered provider gateway and separately authorized paid use. The dashboard does not complete any acceptance item below.

## Gateway and published dashboard

The synthetic demonstration now uses [the bounded simulated research gateway](RESEARCH_GATEWAY.md). It records usage/cost receipts and preserves exact cache and uncertain-cost behavior. No vendor adapter or UI backend is connected. The public React dashboard is hosted as Workers static assets; use [WORKERS_DEPLOYMENT.md](WORKERS_DEPLOYMENT.md), not the older Pages plan. The financial reports remain provisional.

## Next task

Keep the reports provisional. QA integration is authorized; final research acceptance remains pending. A human reviewer must check E1–E8 against the cited original filings, independently recalculate the available ratios, and record the reviewer, date and any discrepancies in `docs/EVALUATION.md` through a feature PR into QA. Resolve discrepancies before acceptance.

A same-disk recovery backup was reported as verified with snapshot reloads and all four report comparisons. The owner still needs to confirm the backup location and retention for both pinned full snapshots. Follow the [backup procedure on the screen branch](https://github.com/rakin73/atlas_control/blob/04908ee378083ea704a909c28af12a23deea715a/docs/BACKUP.md) to verify the manifest, reload each snapshot from raw bytes, and reproduce the reports from the backup copy. The original handoff comparisons used the primary store; subsequent local verification of the recovery copy is recorded in [FINANCIAL_SCREEN_ACCEPTANCE.md](FINANCIAL_SCREEN_ACCEPTANCE.md). No off-device copy or retention decision has been confirmed.

After acceptance, freeze the deterministic baseline under a version. The next engineering prerequisite for paid research is a single metered provider gateway, developed and tested with simulated callbacks before any separately authorized paid usage.
