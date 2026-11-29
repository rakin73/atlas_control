# Current deployment: Cloudflare Workers static assets

The first published dashboard is <https://atlascontrol.rakin73.workers.dev/>. This supersedes the planned Pages setup as the current deployment record; [the Pages guide](DEPLOYMENT.md) remains an alternative, not the running project.

## Observed release on 2026-11-29

The owner supplied a successful build/deploy log for Worker **`atlascontrol`**, version `7baa4910-67de-4488-b0e6-27c534af56e0`. Node 24.22.3 was selected; automatic dependency installation was skipped; type checking, 92 frontend tests and the Vite build passed. Wrangler uploaded the compiled HTML, CSS and JavaScript from `ui/dist`, not the `ui` source directory. The deployed JavaScript is `index-B7oOc0ek.js` and CSS is `index-FYWB92Jj.css` for this release.

Independent cloud-browser smoke checks opened the live dashboard, selected Microsoft and Apple, opened a financial result's source evidence, returned to the overview and confirmed PROVISIONAL labeling. Those checks were limited; local import, live network/storage inspection, mobile layout, accessibility and rollback were not re-tested on the deployed site. They do not complete research acceptance.

The log does not establish account billing, exact connected branch, GitHub integration permissions or automatic-deployment settings. Verify those in the account; do not claim them independently verified. The target remains hosting budget $0 with no paid add-ons, domain purchase or backend. No Python, provider gateway or AI agents run on this static deployment.

## Exact settings

In the existing Worker's **Settings > Build**, use the original repository `rakin73/atlas_control` (underscore), not the separately created `atlas-control` copy. Configure production branch **Prod**. Confirm automatic production builds are enabled before relying on a Prod merge to update the site; keep preview builds off until explicitly configured and checked.

| Field | Value |
|---|---|
| Worker name | `atlascontrol` (no hyphen) |
| Root / Path | `ui` (the dashboard may display `/ui`) |
| Build command | `npm ci --ignore-scripts && npm run check` |
| Deploy command | `npx wrangler@4.169.0 deploy --name atlascontrol --assets ./dist --compatibility-date 2026-11-27` |
| Build variable | `NODE_VERSION=24.22.3` |
| Build variable | `SKIP_DEPENDENCY_INSTALL=1` |

The repository has no committed Wrangler configuration; name, assets and compatibility date are explicitly passed in the deploy command. Do not replace the deploy command with `dist`: Workers expects a command, whereas Pages has an output-directory field. Do not publish `ui` as the asset directory. Only publish `ui/dist`. Keep Node consistent with `ui/.nvmrc`. Avoid setting `NODE_ENV=production` for dependency installation: the check command needs development tools.

The current CLI warnings state that `workers.dev` and preview URLs default to enabled; they are not deployment errors. Preview URL availability is distinct from automatic preview builds. Confirm the desired public access in the account. Keep telemetry/analytics injection off for the application. Opening a report is intended to read it in the tab; do not add uploads or server-side retention. No secrets, holdings, backups, snapshots or `runs/` belong in frontend assets or `VITE_*` variables.

Continue the protected feature → QA → Prod PR workflow. A connected Git deployment is a separate publisher after a Prod merge; it does not bypass GitHub checks or enable paid calls/trading. Keep the log/deployment ID, source SHA when available, and smoke-check results for each release. For rollback, use the existing Worker's deployment rollback controls for a previous known-good static release, verify the served version, then repair source through QA and Prod so the next build preserves the fix. Dashboard rollback was not exercised in the first release; check current official instructions before an incident rather than assuming Pages rollback controls apply.

Official references checked during setup:

- [Workers Builds settings and deploy command](https://developers.cloudflare.com/workers/ci-cd/builds/configuration/).
- [Wrangler deploy flags](https://developers.cloudflare.com/workers/wrangler/commands/workers/).
- [Static asset directories](https://developers.cloudflare.com/workers/static-assets/binding/).
- [Compatibility dates](https://developers.cloudflare.com/workers/platform/compatibility-dates/).
