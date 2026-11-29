# Atlas Control

Rakin Sarwar owns Atlas, an offline investment-research project built around reproducible evidence, deterministic calculations, independent checks, controlled AI costs and explicit capital approvals.

- Start with [current state](docs/CURRENT_STATE.md) and the [development handoff](docs/HANDOFF.md). Read only the code and evidence relevant to the task.
- Follow the [Git workflow](docs/GIT_WORKFLOW.md). Branch from current QA, open a PR into QA, and promote QA to Prod by merge-commit PR after checks pass. Preserve both long-lived branches and the legacy master lock.
- The owner requires a React UI. It is React + TypeScript with Vite under [ui/](ui/README.md): a locally runnable and publicly hosted read-only viewer of screen reports. Python remains the source of truth; never recompute financial results in JavaScript. For UI or report-format changes, run `npm run check` in `ui/` with Node 24.
- Reuse the existing Python 3.11+ environment and pinned upstream revision `5c553b5222044f6a5527bd377b4104c50ee0ad28`. Run `.venv/bin/python -m unittest discover -s tests -v` and report skips.
- Keep live trading, paid model calls and live SEC retrieval outside routine development. Preserve raw SEC evidence and source availability times. Keep retained snapshots under ignored `runs/` and financial-screen reports provisional pending acceptance.
- Preserve exact-preview hashes, expiry, portfolio versions, atomic SQLite recording and independent accounting checks. Cache identity includes provider, model, prompt and policy versions, role and evidence hash.
- Describe simulation and local operator records accurately. Software checks establish neither investment profitability nor authenticated approvals. Update current state when capabilities change.
- Research fixtures use `research_gateway.py`; read [its contract](docs/RESEARCH_GATEWAY.md) before extending it. It has no paid adapter or vendor tokenizer. Preserve known-cost recording and uncertain reservations. Hosting is now Workers static assets; use [the actual deployment record](docs/WORKERS_DEPLOYMENT.md), not the older Pages plan. The React app has no gateway/backend connection.
