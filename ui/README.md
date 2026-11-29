# Atlas Research Desk

A local, read-only React + TypeScript app for reading `screen_report.py` output. Python calculates every result; the app only validates and displays it.

![Overview of the Microsoft example report](../docs/ui-screenshots/desktop-overview.png)

## Requirements

- **Node 24 LTS, version 24.15 or later.** The pinned version is in [.nvmrc](.nvmrc) (24.22.3). Older versions are refused at install. Node 22 and 26 are not supported.
- npm, which ships with Node.
- Verified on macOS (Apple silicon) with Node 24.22.3 and in Chrome. CI runs the checks on Linux. Windows, Safari and Firefox are untested.

Check with `node --version`. If it is older, use the [Node.js installer](https://nodejs.org/en/download), which replaces your installed Node, or `nvm install` from this folder. On an Apple silicon Mac you can instead unpack the pinned version beside your current one. This changes `PATH` for the current terminal only:

```bash
NODE=node-v24.22.3-darwin-arm64
mkdir -p "$HOME/.local/atlas-node" && cd "$HOME/.local/atlas-node" &&
curl -fsSLO "https://nodejs.org/dist/v24.22.3/$NODE.tar.gz" &&
curl -fsSL https://nodejs.org/dist/v24.22.3/SHASUMS256.txt | grep " $NODE.tar.gz$" | shasum -a 256 -c - &&
tar -xzf "$NODE.tar.gz" &&
export PATH="$PWD/$NODE/bin:$PATH" &&
cd - >/dev/null
```

In a later terminal, only the `PATH` line is needed: `export PATH="$HOME/.local/atlas-node/node-v24.22.3-darwin-arm64/bin:$PATH"`.

## Install and start

From the project folder:

```bash
cd ui
npm ci
npm run dev
```

Open <http://127.0.0.1:5173>. Stop with Ctrl+C. `npm ci` downloads the locked packages from the npm registry; the app itself needs no network, account or key. [.npmrc](.npmrc) refuses unsupported Node versions and keeps dependency install scripts switched off.

To run the production build instead:

```bash
npm run build
npm run preview
```

Open <http://127.0.0.1:4173>. Both servers listen on this computer only, and stop with an error if the port is busy. Nothing is deployed.

Python is not needed to view the example reports.

The static dashboard is published at <https://atlascontrol.rakin73.workers.dev/>. See the [Workers deployment record](../docs/WORKERS_DEPLOYMENT.md) for the actual build and deploy commands. Local dev/preview commands do not publish a site. The older Pages guide is an alternative plan.

## What you see

| View | Contents |
|---|---|
| Company selector | Microsoft and Apple from [examples/screen/](../examples/screen/), plus any file you open |
| Header | Cutoff, retrieval time, `PROVISIONAL` status, report warnings |
| Overview | What the report shows and what Atlas cannot do, the latest annual period, and every annual period with its three metrics and flags |
| Evidence | For one period and metric: exact value or unavailable reasons, flags, common anchor filings, and each input with accession numbers, dates, hashes and original URL |
| Report & sources | Source responses and SHA-256, snapshot hash, configuration, notices, company identity, exact file contents |
| AI assessment | States that none exists |

The examples are the committed reports at cutoff `2026-11-29T04:30:00+00:00`. They are retained examples, not live market data, and remain provisional until the [acceptance items](../docs/FINANCIAL_SCREEN_ACCEPTANCE.md) are completed. They are built into the app, so restart or rebuild after changing them.

## Open your own report

Use **Open a report (JSON)** and pick a file. The app reads only the file you pick. It never scans folders or `runs/`.

**Without the retained snapshots** (for example, a fresh clone), open a committed file such as `examples/screen/aapl.json`. For an invented company that shows every unavailable reason, open `ui/src/test/fixtures/edge-cases.json`.

**With the pinned snapshots** in `runs/snapshots`, run from the project folder after [Python setup](../README.md#quick-setup-on-your-computer):

```bash
mkdir -p runs
.venv/bin/python screen_report.py \
  --snapshot d8672f42114703fef5ca444c027c95fa6506ee568f5a893fc822909ebbe81465 \
  --snapshot e3046dd175f1851077c2f47cd7ed6b9d5ba890f8ebca057500c87e4496762cba \
  --as-of 2016-11-01T12:00:00+00:00 --format json > runs/report-2016.json
```

Then open `runs/report-2016.json`. This earlier cutoff shows the reconstruction warning. Add `--store PATH` before the other options if your snapshots are elsewhere, such as in another checkout. If the command fails it leaves an empty file, which the app reports as empty.

On Windows, use `.venv\Scripts\python.exe`. Windows PowerShell may save redirected output as UTF-16, which the app rejects; save it as UTF-8. This is untested.

### What import checks

The file must be an `atlas-screen-spec-0.2` JSON report of at most 5 MB with status `PROVISIONAL`. Unknown fields or codes, numbers in place of decimal text, evidence that belongs to another period and similar inconsistencies are rejected with the location of the first problem. A rejected file changes nothing.

**This checks structure, not truth.** The app recalculates nothing and cannot confirm that values, hashes or origins are genuine.

Opened reports stay in the browser tab and disappear on reload. "Local import history" records when you opened each file in this tab; it is not research or filing history. The app sends and stores nothing. The production build also carries a content security policy that blocks network requests from the page; the development server does not apply that policy.

Links open only `https://*.sec.gov` addresses. They show the SEC's current response, which may differ from the retained response identified by its SHA-256.

## Development

```bash
npm run check   # type check, tests, production build
```

| Path | Role |
|---|---|
| `src/report/validate.ts` | Import validation |
| `src/report/types.ts`, `vocabulary.ts` | Report shape and plain-language wording for codes |
| `src/report/format.ts` | Exact-text number display and link filtering |
| `src/components/`, `src/App.tsx` | Views |
| `src/test/` | Tests; reports under `fixtures/` are real screen output on invented data |

Percentages are rounded half-even to two places from the exact decimal text. No financial value is computed in JavaScript.

If `screen.py` changes the report format, spec version or codes, update the validator and wording, then regenerate the fixtures from the project folder with `.venv/bin/python -m tests.test_ui_fixtures`. The Python suite fails when they are out of date.

The development server may read only `ui/` and `examples/screen/`.

## Not included

AI analysis, recommendations, prices, performance, live SEC retrieval, report generation from the browser, approvals, broker actions, saved history, authentication and hosting.
