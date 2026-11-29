# QA and Prod workflow

## Current activation status

The repository is **public**, its default branch is **Prod**, and automatic branch deletion is disabled. QA and Prod were created from the original master baseline on 2026-11-29. The financial-screen PR targets QA; master is retained as a read-only legacy branch.

**Server protections are active.** QA and Prod require pull requests, the GitHub Actions check `Atlas PR checks`, branches up to date before merging, and resolved conversations. Admin enforcement is enabled; force pushes and branch deletions are blocked. master is locked with admin enforcement. These are classic branch protections, so an empty rulesets list does not mean protection is absent.

Verification on 2026-11-29: the owner's authenticated GitHub read-back confirmed the full protection settings. Independent connector reads confirmed public visibility, default Prod, all three branches protected, and the required QA/Prod check applying to everyone and bound to GitHub Actions (app 15368). The connector cannot read the complete administration-only protection endpoint. No destructive direct-push test was attempted.

Public visibility covers all branches, commits, PRs and public CI logs; public readers do not receive write access. Do not switch back to private on GitHub Free and assume protection will continue: private-repository protection requires an eligible paid plan. No visibility change is needed for normal development.

## Daily work

```bash
git fetch origin
git switch QA
git pull --ff-only origin QA
git switch -c feature/describe-your-change
# edit, test, commit
git push -u origin feature/describe-your-change
gh pr create --base QA --head feature/describe-your-change
```

If QA is not yet local, use `git switch --track origin/QA` once instead of `git switch QA`. Commit or stash existing work before switching branches. Never reset or discard uncommitted work to follow these instructions.

1. Work on a feature/fix/chore branch created from current QA.
2. Push that branch and open a PR into QA.
3. Wait for Atlas PR checks, inspect the diff, resolve discussions, then merge the PR on GitHub.
4. Validate the accepted QA version.
5. Open a promotion PR with base Prod and head QA from this same repository. Re-run checks and inspect the release diff, then merge on GitHub.
6. Use **Create a merge commit** for promotion. This preserves ancestry between long-lived branches. Do not squash or rebase QA-to-Prod promotions.
7. After a promotion, synchronize Prod back into QA with a PR if needed before the next promotion; do not push a local merge directly.

Prod and QA are source branches. The static UI now has a separate Cloudflare Workers publisher: if its connected production branch is Prod and automatic builds are enabled, a Prod merge triggers a UI deployment. Verify those account settings before relying on them; see [the deployment record](WORKERS_DEPLOYMENT.md). No merge enables trading or runs Python/AI agents online.

## Active branch controls

| Branch | Direct push | PR source | Required check |
|---|---|---|---|
| QA | blocked, including admins | feature/fix/chore; Prod allowed for explicit synchronization | Atlas PR checks |
| Prod | blocked, including admins | same-repository QA only | Atlas PR checks |
| master | fully read-only legacy | none | none |

Require pull requests with **zero independent approvals** while Rakin is the only maintainer: GitHub does not allow an author to approve their own PR. Rakin reviews the changes and clicks Merge. Add one required independent approval when another trusted reviewer is available. An AI comment is not an independent human approval.

The routing check validates GitHub event metadata; it is not a substitute for branch protection. It runs from PR code and can itself be changed in a PR, so inspect changes to `.github/`, `scripts/check_pr_route.py` and protection configuration carefully. This setup protects against accidental direct pushes and normal workflow mistakes, not a malicious repository administrator. An administrator can still deliberately edit the settings.

GitHub protection operates server-side and applies to pushes from every computer and client. It cannot distinguish a web Merge click from an authorized `gh pr merge` API request. Both merge a PR; neither is a direct `git push`.

## Owner administration and verification

Initial activation is complete. The commands below are a recovery/reference procedure for the repository owner, not a daily development step. They require the official GitHub CLI signed into Rakin's account with repository administration rights. Do not paste credentials into chat. These commands do not buy a plan or change visibility.

Provisioning order (already completed):
1. Merge the workflow PR into QA and confirm the named CI check passes.
2. Promote only those setup changes through a QA-to-Prod PR, with checks passing.
3. Apply protection to Prod and QA; verify it.
4. Set Prod as default, disable automatic branch deletion (QA must persist), and lock legacy master.

Run from the project checkout **after these configuration files have reached QA and Prod**:

```bash
gh api --method PUT repos/rakin73/atlas_control/branches/Prod/protection --input .github/protection/qa-prod.json
gh api --method PUT repos/rakin73/atlas_control/branches/QA/protection --input .github/protection/qa-prod.json
gh api repos/rakin73/atlas_control/branches/Prod/protection
gh api repos/rakin73/atlas_control/branches/QA/protection
```

Confirm `enforce_admins.enabled=true`, a non-null `required_pull_request_reviews`, `required_status_checks.strict=true`, `Atlas PR checks` required, and force pushes/deletions disabled. Stop on any failed command; do not continue assuming it worked. Confirm the required check is attributed to GitHub Actions in Settings; if another app can report that name, bind it to the observed GitHub Actions app.

Only after both reads confirm protection:

```bash
gh api --method PATCH repos/rakin73/atlas_control -f default_branch=Prod -F delete_branch_on_merge=false
gh api --method PUT repos/rakin73/atlas_control/branches/master/protection --input .github/protection/master.json
gh api repos/rakin73/atlas_control/branches/master/protection
gh repo view rakin73/atlas_control --json defaultBranchRef,isPrivate
git fetch origin
git remote set-head origin -a
```

Confirm `lock_branch.enabled=true` and admin enforcement on master, default branch Prod, and public visibility. No branches are deleted. Do not claim a recovery succeeded until these reads agree. If any command fails, preserve and report the partial state; do not disable an existing protection to get past the error.

## CI and limitations

The workflow runs on PRs targeting QA, Prod and legacy master, including base-branch edits. The route check rejects master and direct feature-to-Prod PRs. Official actions are pinned to observed immutable commit SHAs, checkout credentials are not persisted, and the job has read-only repository permissions. There is no `pull_request_target` execution or secret use.

Setup downloads public Python dependencies and the pinned upstream source, then executes the existing offline tests and synthetic demo. The same job then installs the locked npm packages without install scripts and type-checks, tests and builds the UI. It makes no paid research or broker calls. The full retained SEC responses are not in Git, so their existing tests skip on GitHub. Actions availability, account minutes and first-run settings may affect CI; no extra spending is authorized by this document.

References:
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches
- https://docs.github.com/en/rest/branches/branch-protection#update-branch-protection
- https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility

## Secret scanning administration

On 2026-11-29, the authenticated owner CLI enabled GitHub secret scanning and secret-scanning push protection. A separate owner-admin read confirmed both settings. Branch protection does not replace either feature. The current connector cannot change repository security settings.

The owner can enable the two features with the GitHub CLI, then read back the state:

```bash
gh api --method PATCH repos/rakin73/atlas_control --input - <<'JSON'
{"security_and_analysis":{"secret_scanning":{"status":"enabled"},"secret_scanning_push_protection":{"status":"enabled"}}}
JSON
gh api repos/rakin73/atlas_control --jq '.security_and_analysis | {secret_scanning, secret_scanning_push_protection}'
```

Confirm both statuses are `enabled`; if GitHub refuses or reports a prerequisite, stop and inspect that response. Do not create a token, add secrets to the repository, or change visibility to work around an error. Activation must be confirmed through owner-admin access; documentation alone is not proof.
