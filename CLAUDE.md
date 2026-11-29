# Atlas Control

Owner: Rakin Sarwar. Goal: an owner-directed AI research operation with explicit capital approvals. This project is the v0.2 offline integration milestone.

Read `docs/CURRENT_STATE.md` first. Read targeted source and relevant document sections for the task; do not load the whole repository or vendor tree by default.

- Python 3.11+; tested on Python 3.12 (Linux and macOS arm64).
- Upstream revision: `5c553b5222044f6a5527bd377b4104c50ee0ad28`.
- `setup_atlas.py` fetches dependencies and upstream; do not repeat installation unnecessarily.
- Tests: `.venv/bin/python -m unittest discover -s tests -v`.
- Demo: `.venv/bin/python atlas_control.py demo`.
- Offline financial screen: `screen_report.py`; rules in `docs/FINANCIAL_SCREEN_SPEC.md`. Reports stay provisional.
- UI: React + TypeScript + Vite in `ui/` (owner requirement), read-only; checks are `npm run check` there with Node 24. Details in `ui/README.md`.
- Windows uses `.venv\Scripts\python.exe`.
- Scope: fictional prices/signals, manual local approvals, SQLite records, reusable cache/cost reservations, financial-source snapshots.
- SEC retrieval (`sec_snapshot.py fetch`) stays off by default; never invent or fill in the user-agent contact.
- No live data, paid model calls, orders, account setup, or credentials are needed for this release.
- Preserve atomic commits, expiry, exact-preview hashes, state versions and independent accounting checks.
- Cache identity includes provider/model, prompt/policy version, role, and evidence hash.
- Do not claim authenticated approvals, tamper-proof storage, strategy profitability or real API savings.
- Keep changes focused; run meaningful checks; update `docs/CURRENT_STATE.md` when capabilities change.

Details: `docs/EVALUATION.md`, `README.md`, `docs/NEXT_STEPS.md`.

Git workflow: read `docs/GIT_WORKFLOW.md`. Branch from QA, push feature branches, open PRs into QA, and promote QA to Prod through a separate PR. Never push directly to QA, Prod or legacy master. Server protection is active, Prod is the default, and master is read-only. Respect the required PR checks and admin enforcement; never disable or bypass protection to merge.
