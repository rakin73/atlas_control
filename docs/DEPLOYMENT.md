# Publish Atlas Research Desk for $0

**Current deployment is Workers, not Pages:** see [the verified Workers deployment record and settings](WORKERS_DEPLOYMENT.md). The Pages instructions below describe the original alternative plan and were not used for the first published release.

Prepared on 2026-11-29 as the original Cloudflare Pages Free alternative. No Pages project has been verified; the published Workers site is documented above. Use the included `pages.dev` address. Keep Python report generation on the owner's computer; publish only the static React app and its two intended public SEC example reports.

## Release first

Follow [the repository guide](REPOSITORY_GUIDE.md): feature PR into QA, required `Atlas PR checks`, then a reviewed **QA → Prod merge-commit PR** with fresh required checks. Cloudflare is a separate publisher; its build does not replace GitHub's required Python and frontend checks. Keep the reports PROVISIONAL until research acceptance is recorded.

Before first publication, the owner must sign in to their own Cloudflare account and authorize the GitHub integration for this repository. Do not share credentials in chat or commit them. Repository access authorization is an account step, not a change to the protected-branch policy. No paid plan, domain purchase, Functions, Worker, database or storage service is needed for this release.

## Pages project settings

In Cloudflare **Workers & Pages**, create a **Pages** project using Git integration and select `rakin73/atlas_control`. Use a unique project name; `atlas-research-desk` is a suggestion, not a reserved address. The first save/deploy publishes the selected production commit, so complete the release review first.

| Setting | Value |
|---|---|
| Plan | Free |
| Production branch | `Prod` (case-sensitive) |
| Framework preset | React (Vite); override the build command below |
| Root directory | `ui` |
| Build command | `npm ci --ignore-scripts && npm run check` |
| Build output directory | `dist` (relative to `ui`) |
| Build system | Version 3 |
| Build variable, production and preview | `NODE_VERSION=24.22.3` (match `ui/.nvmrc`) |
| Build variable, production and preview | `SKIP_DEPENDENCY_INSTALL=1` |
| Production automatic deployments | Enabled after the reviewed first release |
| Preview branch control | Custom branches: include `QA`; exclude `master` |
| Analytics / extra script injection | Off |

Skipping the automatic install makes the locked `npm ci` in the build command the only dependency installation. Install scripts remain disabled. Keep development dependencies installed: TypeScript, Vitest and Vite are required by this command. The repository outside `ui` must remain available during the build because the app imports `examples/screen/*.json`; only `ui/dist` is published. No Python, SEC or model command runs during the build.

Use QA previews for checking the integrated app. To enable previews for feature PRs later, add `feature/*` (or an exact branch) to the custom preview includes. Preview builds use the same limits and configuration, and their URLs are public unless separately protected; a private GitHub repository does not make the deployed app private. Do not add private example data. Automatic publication follows Prod merges; disabling production auto-deployment pauses future automatic builds if needed.

The app switches views in memory and has no URL router. Refreshing `/` resets to the examples and clears imports. No redirect file is needed. Pages also falls back to `index.html` for unmatched paths when there is no root `404.html`; if URL routing is added, test a deep-link refresh before releasing it.

## Check the artifact and first deployment

Run `npm ci --ignore-scripts && npm run check` from `ui` with the pinned Node version. Inspect `ui/dist`: this release builds `index.html` plus hashed JS and CSS assets. The JavaScript intentionally includes the public Microsoft and Apple report JSON. Publish **only `ui/dist`**, never the repository root, snapshots, backups, holdings or `runs/`. No keys belong in frontend code or `VITE_*` variables; those variables become public assets.

After Pages reports success, record the actual `https://<project>.pages.dev` URL, deployment ID and Prod SHA. Check both company examples, a result's evidence, an unavailable result, a valid local import, an invalid import, keyboard navigation, phone width and refresh. In browser Network tools, confirm only site assets are requested before deliberately following an SEC link, and that opening a report makes no upload or telemetry request. Imports are read in the current tab and disappear on reload. Check that the built content security policy is present. Do not enable an analytics script that conflicts with that policy or sends report activity elsewhere.

Local tests and a successful build do not verify Cloudflare's account settings, remote build or live browser behavior. Record those results after deployment, not in advance. Future AI/API/backend usage needs a separate design and cost decision.

## Roll back

In the Pages project's **Deployments** list, choose a previous successful **production** deployment, open its actions menu and choose **Rollback to this deployment**. Confirm, then check the production URL and record the target deployment and commit. A preview deployment cannot be used as a production rollback target. Deleted deployments cannot be restored this way.

A Pages rollback changes the served site, not Git history. Open a fix or revert PR into QA and promote it through Prod so the next automatic deployment does not reintroduce the defect. For a first deployment with no prior production target, pause automatic production deployment and fix forward through that workflow. Do not force-push Prod or QA.

## Free limits and sources

Checked against official Cloudflare documentation on 2026-11-29: Free allows 500 builds per month, one build at a time, a 20-minute build timeout, 20,000 files per site and 25 MiB per asset. Deployment retention is 30 days, with the 100 most recent deployments and current production deployment retained beyond that. Preview deployments count toward retention. Recheck before launch or changing plans; stop and reassess rather than buying capacity automatically.

- [Build configuration](https://developers.cloudflare.com/pages/configuration/build-configuration/) and [build image / version overrides](https://developers.cloudflare.com/pages/configuration/build-image/).
- [Branch deployment controls](https://developers.cloudflare.com/pages/configuration/branch-build-controls/).
- [SPA serving behavior](https://developers.cloudflare.com/pages/configuration/serving-pages/).
- [Rollback procedure](https://developers.cloudflare.com/pages/configuration/rollbacks/).
- [Current Pages limits](https://developers.cloudflare.com/pages/platform/limits/).
